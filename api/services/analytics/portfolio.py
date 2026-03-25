"""
api/services/analytics/portfolio.py — Async Portfolio Analytics service (Phase 5).

Port of qarvest/portfolio_greeks.py to the Nova async architecture.
- Stateless service (no class with its own client)
- Position fetching done upstream by router
- Greeks via Task 3 greeks service
- VaR, scenarios, theta decay, max loss — pure math
- No scipy: _norm_ppf avoids external dependency
"""

from __future__ import annotations

import math
import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from api.models.analytics import (
    PortfolioGreeksResponse,
    RiskSummaryResponse,
    ScenarioPoint,
    ThetaDecayPoint,
    VaRResponse,
)
from api.services.analytics.greeks import (
    compute_greeks,
    compute_iv,
    portfolio_greeks,
)

IST = ZoneInfo("Asia/Kolkata")

# Default scenario ranges
_DEFAULT_SPOT_MOVES = [-0.10, -0.05, -0.03, 0.0, 0.03, 0.05, 0.07]
_DEFAULT_IV_CHANGES = [-0.05, -0.02, 0.0, 0.02, 0.05]


# ---------------------------------------------------------------------------
# Symbol parsing
# ---------------------------------------------------------------------------

# Pattern: UNDERLYING + DDMMMYY + STRIKE + CE/PE
# e.g. NIFTY28MAR2624000CE, BANKNIFTY28MAR2651000PE
_OPTION_PATTERN = re.compile(
    r"^([A-Z]+?)(\d{2}[A-Z]{3}\d{2})(\d+)(CE|PE)$",
    re.IGNORECASE,
)


def parse_option_symbol(symbol: str) -> dict:
    """Extract underlying, expiry, strike, option_type from an NSE option symbol.

    Returns:
        Dict with keys: underlying, expiry, strike, option_type.
        option_type is '' if symbol is not an option.
    """
    m = _OPTION_PATTERN.match(symbol.upper())
    if not m:
        return {"underlying": symbol, "expiry": "", "strike": 0.0, "option_type": ""}

    return {
        "underlying": m.group(1),
        "expiry": m.group(2),
        "strike": float(m.group(3)),
        "option_type": m.group(4).upper(),
    }


# ---------------------------------------------------------------------------
# Normal quantile (no scipy)
# ---------------------------------------------------------------------------


def _norm_ppf(p: float) -> float:
    """Rational approximation of the standard normal quantile (Abramowitz & Stegun).

    Accurate to ~1e-4 for 0.5 <= p < 0.9999.
    Returns the z-score such that Phi(z) = p.
    """
    if p < 0.5:
        return -_norm_ppf(1.0 - p)
    if p == 0.5:
        return 0.0

    # Beasley-Springer-Moro algorithm
    t = math.sqrt(-2 * math.log(1 - p))
    c = [2.515517, 0.802853, 0.010328]
    d = [1.432788, 0.189269, 0.001308]
    numerator = c[0] + c[1] * t + c[2] * t * t
    denominator = 1 + d[0] * t + d[1] * t * t + d[2] * t * t * t
    return t - numerator / denominator


# ---------------------------------------------------------------------------
# Portfolio Greeks (async — computes IV from LTP if needed)
# ---------------------------------------------------------------------------


async def compute_portfolio_greeks(
    positions: list[dict],
    spot: float,
    broker=None,
) -> PortfolioGreeksResponse:
    """Aggregate Greeks across portfolio, computing IV from LTP if missing.

    Positions that are not options (no option_type) are skipped.
    """
    enriched = []
    for pos in positions:
        ot = pos.get("option_type", "")
        if ot not in ("CE", "PE"):
            continue  # skip futures or equity

        iv = float(pos.get("iv", 0.0) or 0.0)
        if iv <= 0 and broker:
            ltp = float(pos.get("ltp", 0.0) or 0.0)
            if ltp > 0:
                iv = compute_iv(
                    spot=spot,
                    strike=pos["strike"],
                    expiry_date=pos["expiry_date"],
                    option_type=ot,
                    market_price=ltp,
                )

        enriched.append(
            {
                "strike": pos["strike"],
                "expiry_date": pos["expiry_date"],
                "option_type": ot,
                "iv": iv,
                "lots": pos.get("lots", 1),
                "lot_size": pos.get("lot_size", 75),
                "risk_free_rate": pos.get("risk_free_rate", None),
            }
        )

    return portfolio_greeks(enriched, spot)


# ---------------------------------------------------------------------------
# VaR (parametric, pure math)
# ---------------------------------------------------------------------------


def var_estimate(
    net_delta: float,
    net_gamma: float,
    spot: float,
    confidence: float = 0.95,
) -> VaRResponse:
    """Parametric VaR using delta-gamma approximation.

    Assumes daily volatility of 1.0% for index (conservative for Nifty).
    VaR_1day = z_score × |net_delta| × spot × daily_vol
    VaR_5day = VaR_1day × sqrt(5)
    """
    daily_vol = 0.01  # 1% daily vol assumption for NSE index
    z = _norm_ppf(confidence)
    spot_move_1sd = spot * daily_vol

    var_1day = z * abs(net_delta) * spot_move_1sd
    var_5day = var_1day * math.sqrt(5)

    return VaRResponse(
        confidence=confidence,
        daily_vol_assumed=daily_vol,
        z_score=round(z, 4),
        spot_move_1sd=round(spot_move_1sd, 2),
        net_delta=round(net_delta, 4),
        net_gamma=round(net_gamma, 6),
        var_1day_inr=round(var_1day, 2),
        var_5day_inr=round(var_5day, 2),
    )


# ---------------------------------------------------------------------------
# Scenario P&L
# ---------------------------------------------------------------------------


def scenario_pnl(
    positions: list[dict],
    spot: float,
    spot_moves: list[float] | None = None,
    iv_changes: list[float] | None = None,
) -> list[ScenarioPoint]:
    """Compute P&L matrix for combinations of spot move and IV change.

    Args:
        positions: list of position dicts (strike, expiry_date, option_type, iv, lots, lot_size).
        spot: current spot price.
        spot_moves: list of spot move fractions (e.g. [-0.05, 0.0, 0.05]).
            Default: 7 standard moves.
        iv_changes: list of IV additive changes (e.g. [-0.05, 0.0, 0.05]).
            Default: 5 standard changes.

    Returns:
        List of ScenarioPoint covering all combinations.
    """
    if spot_moves is None:
        spot_moves = _DEFAULT_SPOT_MOVES
    if iv_changes is None:
        iv_changes = _DEFAULT_IV_CHANGES

    # Compute current portfolio value
    def _portfolio_value(s: float, iv_shift: float) -> float:
        total = 0.0
        for pos in positions:
            ot = pos.get("option_type", "")
            if ot not in ("CE", "PE"):
                continue
            iv = float(pos.get("iv", 0.0) or 0.0)
            adjusted_iv = max(iv + iv_shift, 0.001)
            g = compute_greeks(
                spot=s,
                strike=pos["strike"],
                expiry_date=pos["expiry_date"],
                option_type=ot,
                iv=adjusted_iv,
            )
            qty = pos.get("lots", 1) * pos.get("lot_size", 1)
            total += g.price * qty
        return total

    base_value = _portfolio_value(spot, 0.0)
    results = []

    for sm in spot_moves:
        new_spot = spot * (1 + sm)
        for ivc in iv_changes:
            new_value = _portfolio_value(new_spot, ivc)
            results.append(
                ScenarioPoint(
                    spot_move_pct=round(sm * 100, 2),
                    iv_change=round(ivc, 4),
                    new_spot=round(new_spot, 2),
                    portfolio_value=round(new_value, 2),
                    pnl=round(new_value - base_value, 2),
                )
            )

    return results


# ---------------------------------------------------------------------------
# Theta Decay
# ---------------------------------------------------------------------------


def theta_decay_curve(
    positions: list[dict],
    spot: float,
    days: int = 5,
) -> list[ThetaDecayPoint]:
    """Project portfolio value over the next N days assuming flat spot and IV."""
    result = []
    cumulative = 0.0
    today = date.today()

    for d in range(1, days + 1):
        theta_sum = 0.0
        for pos in positions:
            ot = pos.get("option_type", "")
            if ot not in ("CE", "PE"):
                continue
            iv = float(pos.get("iv", 0.0) or 0.0)
            if iv <= 0:
                continue
            g = compute_greeks(
                spot=spot,
                strike=pos["strike"],
                expiry_date=pos["expiry_date"],
                option_type=ot,
                iv=iv,
            )
            qty = pos.get("lots", 1) * pos.get("lot_size", 1)
            theta_sum += g.theta * qty

        cumulative += theta_sum
        proj_date = today + timedelta(days=d)

        result.append(
            ThetaDecayPoint(
                day=d,
                date=proj_date.strftime("%Y-%m-%d"),
                theta=round(theta_sum, 2),
                cumulative_theta=round(cumulative, 2),
                portfolio_value=0.0,  # would require full revaluation; placeholder
            )
        )

    return result


# ---------------------------------------------------------------------------
# Max Loss Estimate
# ---------------------------------------------------------------------------


def max_loss_estimate(
    positions: list[dict],
    spot: float,
) -> dict:
    """Scan extreme spot/IV scenarios to estimate worst-case loss.

    Returns dict with max_loss (negative) and worst_spot.
    """
    if not positions:
        return {"max_loss": 0.0, "worst_spot": spot}

    spot_range = [spot * (1 + sm) for sm in [-0.20, -0.15, -0.10, -0.05, 0, 0.05, 0.10, 0.15, 0.20]]
    iv_shifts = [-0.10, 0.0, 0.10, 0.20]

    base_value = sum(
        compute_greeks(
            spot=spot,
            strike=pos["strike"],
            expiry_date=pos["expiry_date"],
            option_type=pos.get("option_type", "CE"),
            iv=float(pos.get("iv", 0.01) or 0.01),
        ).price
        * pos.get("lots", 1)
        * pos.get("lot_size", 1)
        for pos in positions
        if pos.get("option_type", "") in ("CE", "PE")
    )

    worst_pnl = 0.0
    worst_spot = spot

    for s in spot_range:
        for ivc in iv_shifts:
            total = 0.0
            for pos in positions:
                ot = pos.get("option_type", "")
                if ot not in ("CE", "PE"):
                    continue
                iv = float(pos.get("iv", 0.01) or 0.01)
                adj_iv = max(iv + ivc, 0.001)
                g = compute_greeks(
                    spot=s,
                    strike=pos["strike"],
                    expiry_date=pos["expiry_date"],
                    option_type=ot,
                    iv=adj_iv,
                )
                qty = pos.get("lots", 1) * pos.get("lot_size", 1)
                total += g.price * qty

            pnl = total - base_value
            if pnl < worst_pnl:
                worst_pnl = pnl
                worst_spot = s

    return {"max_loss": round(worst_pnl, 2), "worst_spot": round(worst_spot, 2)}


# ---------------------------------------------------------------------------
# Full Risk Summary
# ---------------------------------------------------------------------------


async def risk_summary(
    positions: list[dict],
    spot: float,
    broker=None,
) -> RiskSummaryResponse:
    """Compute full risk report for current positions."""
    greeks = await compute_portfolio_greeks(positions, spot, broker)

    unrealised_pnl = sum(
        (float(p.get("ltp", 0) or 0) - float(p.get("avg_price", 0) or 0)) * p.get("lots", 1) * p.get("lot_size", 1)
        for p in positions
        if p.get("option_type", "") in ("CE", "PE")
    )

    var_resp = var_estimate(greeks.total.delta, greeks.total.gamma, spot)
    scenarios = scenario_pnl(positions, spot)
    theta_proj = theta_decay_curve(positions, spot, days=5)
    max_loss_dict = max_loss_estimate(positions, spot)

    return RiskSummaryResponse(
        spot=spot,
        position_count=len([p for p in positions if p.get("option_type", "") in ("CE", "PE")]),
        unrealised_pnl_inr=round(unrealised_pnl, 2),
        greeks=greeks,
        var=var_resp,
        max_loss=max_loss_dict["max_loss"],
        theta_projection=theta_proj,
        scenarios=scenarios,
        margin=None,
        timestamp=datetime.now(UTC),
    )
