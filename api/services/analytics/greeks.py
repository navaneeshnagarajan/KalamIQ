"""
api/services/analytics/greeks.py — Black-76 Greeks service (Phase 5).

Port of qarvest/greeks.py to the Nova async architecture.
Pure computation — no broker calls, no I/O.
All times in IST, all money in INR.
"""

from __future__ import annotations

import math
from datetime import datetime
from zoneinfo import ZoneInfo

from py_vollib.black import black as _black_price
from py_vollib.black.greeks.analytical import delta as _delta
from py_vollib.black.greeks.analytical import gamma as _gamma
from py_vollib.black.greeks.analytical import theta as _theta
from py_vollib.black.greeks.analytical import vega as _vega
from py_vollib.black.implied_volatility import implied_volatility as _iv_fn

from api.models.analytics import (
    GreeksBreakdown,
    GreeksResponse,
    PortfolioGreeksResponse,
    PortfolioGreeksTotals,
)

IST = ZoneInfo("Asia/Kolkata")

# Minimum time to expiry — avoids division-by-zero (roughly 1 minute)
MIN_T = 1.0 / (365.25 * 24 * 60)


def _time_to_expiry(expiry_date: str) -> float:
    """Calculate time to expiry in years (IST now → expiry at 15:30 IST).

    Args:
        expiry_date: 'YYYY-MM-DD' or 'DDMMMYY' (e.g. '28MAR26').

    Returns:
        Positive float (years). Returns MIN_T if already expired.
    """
    now = datetime.now(IST)

    for fmt in ("%Y-%m-%d", "%d%b%y"):
        try:
            expiry_dt = datetime.strptime(expiry_date, fmt)
            break
        except ValueError:
            continue
    else:
        raise ValueError(
            f"Cannot parse expiry_date '{expiry_date}'. " "Use 'YYYY-MM-DD' or 'DDMMMYY' (e.g. '28MAR26')."
        )

    expiry_dt = expiry_dt.replace(hour=15, minute=30, second=0, tzinfo=IST)
    t_years = (expiry_dt - now).total_seconds() / (365.25 * 24 * 3600)
    return max(t_years, MIN_T)


def _to_flag(option_type: str) -> str:
    """Convert option type string to py_vollib flag ('c' or 'p')."""
    ot = option_type.upper().strip()
    if ot in ("CE", "C", "CALL"):
        return "c"
    if ot in ("PE", "P", "PUT"):
        return "p"
    raise ValueError(f"Invalid option_type '{option_type}'. Use 'CE' or 'PE'.")


def compute_greeks(
    spot: float,
    strike: float,
    expiry_date: str,
    option_type: str,
    iv: float,
    risk_free_rate: float = 0.065,
) -> GreeksResponse:
    """Compute Black-76 Greeks for a single option.

    In Black-76, the underlying price F is the futures price. We use spot
    as a proxy (standard for near-month NSE index options).

    Returns:
        GreeksResponse with delta, gamma, theta, vega, rho, iv, price, t_years.
        All zeros if iv <= 0.
    """
    if iv <= 0:
        return GreeksResponse(
            delta=0.0,
            gamma=0.0,
            theta=0.0,
            vega=0.0,
            rho=0.0,
            iv=0.0,
            price=0.0,
            t_years=0.0,
        )

    flag = _to_flag(option_type)
    t = _time_to_expiry(expiry_date)
    F = float(spot)  # noqa: N806 — conventional finance notation
    K = float(strike)  # noqa: N806 — conventional finance notation
    r = float(risk_free_rate)
    sigma = float(iv)

    try:
        d = _delta(flag, F, K, t, r, sigma)
        g = _gamma(flag, F, K, t, r, sigma)
        th = _theta(flag, F, K, t, r, sigma)
        v = _vega(flag, F, K, t, r, sigma)
        price = _black_price(flag, F, K, t, r, sigma)
    except Exception:
        return GreeksResponse(
            delta=0.0,
            gamma=0.0,
            theta=0.0,
            vega=0.0,
            rho=0.0,
            iv=sigma,
            price=0.0,
            t_years=t,
        )

    # Approximate rho via finite difference (py_vollib Black-76 has no analytical rho)
    dr = 0.0001
    try:
        price_up = _black_price(flag, F, K, t, r + dr, sigma)
        rho = (price_up - price) / dr
    except Exception:
        rho = 0.0

    return GreeksResponse(
        delta=round(d, 6),
        gamma=round(g, 6),
        theta=round(th, 4),
        vega=round(v, 4),
        rho=round(rho, 4),
        iv=round(sigma, 6),
        price=round(price, 2),
        t_years=round(t, 8),
    )


def compute_iv(
    spot: float,
    strike: float,
    expiry_date: str,
    option_type: str,
    market_price: float,
    risk_free_rate: float = 0.065,
) -> float:
    """Compute implied volatility from market price using Black-76.

    Returns:
        IV as a decimal (e.g. 0.15 for 15%). Returns 0.0 if computation fails.
    """
    if market_price <= 0:
        return 0.0

    flag = _to_flag(option_type)
    t = _time_to_expiry(expiry_date)
    F = float(spot)  # noqa: N806 — conventional finance notation
    K = float(strike)  # noqa: N806 — conventional finance notation
    r = float(risk_free_rate)

    # py_vollib Black-76 expects discounted option price
    discounted_price = float(market_price) * math.exp(-r * t)

    try:
        iv_val = _iv_fn(discounted_price, F, K, r, t, flag)
        return round(max(iv_val, 0.0), 6)
    except Exception:
        return 0.0


def portfolio_greeks(positions: list[dict], spot: float) -> PortfolioGreeksResponse:
    """Aggregate Greeks across a portfolio of option positions.

    Args:
        positions: List of dicts with keys:
            strike, expiry_date, option_type, iv, lots, lot_size,
            risk_free_rate (optional, default 0.065).
        spot: Current underlying price.

    Returns:
        PortfolioGreeksResponse with aggregated totals and per-leg breakdown.
    """
    totals = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
    breakdown: list[GreeksBreakdown] = []

    for pos in positions:
        rfr = pos.get("risk_free_rate", 0.065) or 0.065
        greeks = compute_greeks(
            spot=spot,
            strike=pos["strike"],
            expiry_date=pos["expiry_date"],
            option_type=pos["option_type"],
            iv=pos["iv"],
            risk_free_rate=rfr,
        )

        qty = pos.get("lots", 1) * pos.get("lot_size", 1)

        leg = GreeksBreakdown(
            strike=pos["strike"],
            option_type=pos["option_type"],
            expiry_date=pos["expiry_date"],
            lots=pos.get("lots", 1),
            qty=qty,
            delta=round(greeks.delta * qty, 4),
            gamma=round(greeks.gamma * qty, 6),
            theta=round(greeks.theta * qty, 2),
            vega=round(greeks.vega * qty, 2),
        )

        totals["delta"] += leg.delta
        totals["gamma"] += leg.gamma
        totals["theta"] += leg.theta
        totals["vega"] += leg.vega
        breakdown.append(leg)

    return PortfolioGreeksResponse(
        total=PortfolioGreeksTotals(
            delta=round(totals["delta"], 4),
            gamma=round(totals["gamma"], 4),
            theta=round(totals["theta"], 4),
            vega=round(totals["vega"], 4),
        ),
        positions=breakdown,
    )
