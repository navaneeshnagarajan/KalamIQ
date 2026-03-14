"""
qarvest/portfolio_greeks.py — Aggregate Portfolio Risk Analytics

Comprehensive portfolio-level Greeks, VaR, scenario analysis, and risk
monitoring. Connects to OpenAlgo for live positions and uses Black-76
Greeks from qarvest.greeks.

All money in INR. All times in IST.
"""

import argparse
import json
import logging
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from openalgo import api as OpenAlgoAPI
from qarvest.greeks import compute_greeks, compute_iv, _time_to_expiry, _to_flag

IST = ZoneInfo("Asia/Kolkata")

logger = logging.getLogger("portfolio_greeks")

# NIFTY/BANKNIFTY lot sizes (update as NSE changes them)
LOT_SIZES = {
    "NIFTY": 75,
    "BANKNIFTY": 30,
    "FINNIFTY": 65,
    "MIDCPNIFTY": 120,
    "SENSEX": 20,
    "BANKEX": 30,
}

# Default risk-free rate (RBI repo rate proxy)
DEFAULT_RFR = 0.065


class PortfolioAnalyzer:
    """Portfolio-level Greeks and risk analytics using OpenAlgo positions.

    Usage:
        pa = PortfolioAnalyzer("http://10.10.10.1:5000", "your-api-key")
        summary = pa.risk_summary()
        print(json.dumps(summary, indent=2))
    """

    def __init__(
        self,
        openalgo_host: str,
        openalgo_api_key: str,
        risk_free_rate: float = DEFAULT_RFR,
    ):
        """Connect to OpenAlgo for live position data.

        Args:
            openalgo_host: OpenAlgo base URL (e.g. 'http://10.10.10.1:5000').
            openalgo_api_key: OpenAlgo API key.
            risk_free_rate: Annualised risk-free rate (default 6.5%).
        """
        self.host = openalgo_host.rstrip("/")
        self.api_key = openalgo_api_key
        self.rfr = risk_free_rate
        self.client = OpenAlgoAPI(host_url=self.host, api_key=self.api_key)

    # ------------------------------------------------------------------
    # Position fetching
    # ------------------------------------------------------------------

    def fetch_positions(self) -> list[dict]:
        """Fetch open positions from OpenAlgo positionbook.

        Returns:
            List of position dicts, each with keys: symbol, exchange,
            product, quantity, average_price, ltp, pnl, and parsed fields
            (underlying, strike, option_type, expiry_date) where possible.
        """
        response = self.client.positionbook()
        positions_raw = response.get("data", response.get("positions", []))

        if not positions_raw:
            logger.info("No open positions found.")
            return []

        positions = []
        for pos in positions_raw:
            qty = int(pos.get("quantity", pos.get("netQty", pos.get("net_qty", 0))))
            if qty == 0:
                continue

            parsed = {
                "symbol": pos.get("symbol", pos.get("tradingsymbol", "")),
                "exchange": pos.get("exchange", "NFO"),
                "product": pos.get("product", pos.get("productType", "")),
                "quantity": qty,
                "average_price": float(pos.get("average_price", pos.get("averagePrice", 0))),
                "ltp": float(pos.get("ltp", pos.get("lastPrice", 0))),
                "pnl": float(pos.get("pnl", pos.get("realizedProfit", 0))),
            }

            # Parse option details from symbol (e.g. NIFTY28MAR26XXXXXCE)
            symbol_info = self._parse_option_symbol(parsed["symbol"])
            parsed.update(symbol_info)

            positions.append(parsed)

        logger.info("Fetched %d open positions.", len(positions))
        return positions

    def _parse_option_symbol(self, symbol: str) -> dict:
        """Parse NSE option symbol to extract underlying, expiry, strike, type.

        Handles formats like:
            NIFTY28MAR2624000CE
            BANKNIFTY28MAR2651000PE

        Returns:
            Dict with underlying, expiry_date, strike, option_type.
            Returns empty values if parsing fails.
        """
        result = {
            "underlying": "",
            "expiry_date": "",
            "strike": 0.0,
            "option_type": "",
        }

        if not symbol:
            return result

        # Try to find CE/PE at the end
        sym_upper = symbol.upper()
        option_type = ""
        if sym_upper.endswith("CE"):
            option_type = "CE"
            remainder = sym_upper[:-2]
        elif sym_upper.endswith("PE"):
            option_type = "PE"
            remainder = sym_upper[:-2]
        else:
            # Not an option symbol (could be futures or equity)
            result["underlying"] = symbol
            return result

        result["option_type"] = option_type

        # Extract strike price (digits at the end before CE/PE)
        strike_str = ""
        i = len(remainder) - 1
        while i >= 0 and (remainder[i].isdigit() or remainder[i] == "."):
            strike_str = remainder[i] + strike_str
            i -= 1

        if strike_str:
            try:
                result["strike"] = float(strike_str)
            except ValueError:
                pass

        date_and_underlying = remainder[:i + 1]

        # Extract expiry date (DDMMMYY format, e.g. 28MAR26)
        # Find the date pattern: 2 digits + 3 alpha + 2 digits
        for known_underlying in LOT_SIZES:
            if date_and_underlying.startswith(known_underlying):
                expiry_part = date_and_underlying[len(known_underlying):]
                result["underlying"] = known_underlying
                if len(expiry_part) >= 5:
                    result["expiry_date"] = expiry_part
                break
        else:
            # Try generic parsing: find where digits start after alpha prefix
            for j in range(len(date_and_underlying)):
                if date_and_underlying[j].isdigit():
                    result["underlying"] = date_and_underlying[:j]
                    result["expiry_date"] = date_and_underlying[j:]
                    break

        return result

    # ------------------------------------------------------------------
    # Greeks computation
    # ------------------------------------------------------------------

    def compute_portfolio_greeks(
        self,
        positions: list[dict],
        spot: float,
    ) -> dict:
        """Aggregate Greeks across all option legs.

        Args:
            positions: List of position dicts (from fetch_positions).
            spot: Current underlying/spot price.

        Returns:
            Dict with 'total' (aggregated delta/gamma/theta/vega) and
            'positions' (per-leg breakdown).
        """
        total = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
        breakdown = []

        for pos in positions:
            if not pos.get("option_type") or not pos.get("strike"):
                # Skip non-option positions (futures, equity)
                continue

            expiry = pos.get("expiry_date", "")
            if not expiry:
                continue

            qty = pos.get("quantity", 0)
            ltp = pos.get("ltp", 0)

            # Compute IV from market price if not provided
            iv = pos.get("iv", 0.0)
            if iv <= 0 and ltp > 0:
                iv = compute_iv(
                    spot=spot,
                    strike=pos["strike"],
                    expiry_date=expiry,
                    option_type=pos["option_type"],
                    market_price=ltp,
                    risk_free_rate=self.rfr,
                )

            greeks = compute_greeks(
                spot=spot,
                strike=pos["strike"],
                expiry_date=expiry,
                option_type=pos["option_type"],
                iv=iv,
                risk_free_rate=self.rfr,
            )

            pos_greeks = {
                "symbol": pos.get("symbol", ""),
                "underlying": pos.get("underlying", ""),
                "strike": pos["strike"],
                "option_type": pos["option_type"],
                "expiry_date": expiry,
                "quantity": qty,
                "ltp": ltp,
                "iv": round(iv, 6),
                "delta": round(greeks["delta"] * qty, 4),
                "gamma": round(greeks["gamma"] * qty, 6),
                "theta": round(greeks["theta"] * qty, 2),
                "vega": round(greeks["vega"] * qty, 2),
                "theoretical_price": greeks["price"],
            }

            total["delta"] += pos_greeks["delta"]
            total["gamma"] += pos_greeks["gamma"]
            total["theta"] += pos_greeks["theta"]
            total["vega"] += pos_greeks["vega"]

            breakdown.append(pos_greeks)

        total = {k: round(v, 4) for k, v in total.items()}
        return {"total": total, "positions": breakdown}

    def net_delta(self, positions: list[dict], spot: float) -> float:
        """Portfolio net delta.

        Args:
            positions: List of position dicts.
            spot: Current spot price.

        Returns:
            Net delta as a float.
        """
        result = self.compute_portfolio_greeks(positions, spot)
        return result["total"]["delta"]

    def net_gamma(self, positions: list[dict], spot: float) -> float:
        """Portfolio net gamma.

        Args:
            positions: List of position dicts.
            spot: Current spot price.

        Returns:
            Net gamma as a float.
        """
        result = self.compute_portfolio_greeks(positions, spot)
        return result["total"]["gamma"]

    # ------------------------------------------------------------------
    # Risk projections
    # ------------------------------------------------------------------

    def theta_decay_curve(
        self,
        positions: list[dict],
        spot: float,
        days: int = 5,
    ) -> list[dict]:
        """Project theta decay over N days.

        Recomputes Greeks for each day forward, showing how time decay
        erodes or benefits the portfolio.

        Args:
            positions: List of position dicts.
            spot: Current spot price.
            days: Number of days to project (default 5).

        Returns:
            List of dicts, each with 'day', 'date', 'theta', 'cumulative_theta',
            'portfolio_value'.
        """
        projections = []
        cumulative_theta = 0.0
        now = datetime.now(IST)

        for d in range(days + 1):
            target_date = now + timedelta(days=d)
            daily_theta = 0.0
            portfolio_value = 0.0

            for pos in positions:
                if not pos.get("option_type") or not pos.get("strike"):
                    continue

                expiry = pos.get("expiry_date", "")
                if not expiry:
                    continue

                qty = pos.get("quantity", 0)
                iv = pos.get("iv", 0.0)
                ltp = pos.get("ltp", 0)

                if iv <= 0 and ltp > 0:
                    iv = compute_iv(spot, pos["strike"], expiry, pos["option_type"], ltp, self.rfr)

                if iv <= 0:
                    continue

                # Compute time to expiry from the projected date
                for fmt in ("%Y-%m-%d", "%d%b%y"):
                    try:
                        expiry_dt = datetime.strptime(expiry, fmt)
                        break
                    except ValueError:
                        continue
                else:
                    continue

                expiry_dt = expiry_dt.replace(hour=15, minute=30, second=0, tzinfo=IST)
                t_years = (expiry_dt - target_date).total_seconds() / (365.25 * 24 * 3600)
                t_years = max(t_years, 1.0 / (365.25 * 24 * 60))

                flag = _to_flag(pos["option_type"])
                F = float(spot)
                K = float(pos["strike"])

                try:
                    from py_vollib.black.greeks.analytical import theta as _theta
                    from py_vollib.black import black as _black_price

                    th = _theta(flag, F, K, t_years, self.rfr, float(iv))
                    price = _black_price(flag, F, K, t_years, self.rfr, float(iv))

                    daily_theta += th * qty
                    portfolio_value += price * qty
                except Exception:
                    continue

            cumulative_theta += daily_theta

            projections.append({
                "day": d,
                "date": target_date.strftime("%Y-%m-%d"),
                "theta": round(daily_theta, 2),
                "cumulative_theta": round(cumulative_theta, 2),
                "portfolio_value": round(portfolio_value, 2),
            })

        return projections

    def delta_exposure_at(
        self,
        positions: list[dict],
        spot: float,
        spot_range_pct: float = 5.0,
    ) -> list[dict]:
        """Delta exposure across a range of spot prices.

        Args:
            positions: List of position dicts.
            spot: Current spot price.
            spot_range_pct: Range as percentage of spot (default 5%).

        Returns:
            List of dicts with 'spot', 'delta', 'gamma' at each spot level.
        """
        step_pct = 0.5  # 0.5% steps
        steps = int(spot_range_pct / step_pct)
        results = []

        for i in range(-steps, steps + 1):
            test_spot = spot * (1 + i * step_pct / 100.0)
            greeks = self.compute_portfolio_greeks(positions, test_spot)

            results.append({
                "spot": round(test_spot, 2),
                "spot_change_pct": round(i * step_pct, 2),
                "delta": greeks["total"]["delta"],
                "gamma": greeks["total"]["gamma"],
            })

        return results

    # ------------------------------------------------------------------
    # Risk metrics
    # ------------------------------------------------------------------

    def var_estimate(
        self,
        positions: list[dict],
        spot: float,
        confidence: float = 0.95,
    ) -> dict:
        """Simple parametric Value at Risk (VaR) estimate.

        Uses delta-gamma approximation with historical NIFTY daily
        volatility (~1.2% daily std as proxy).

        Args:
            positions: List of position dicts.
            spot: Current spot price.
            confidence: Confidence level (default 0.95 for 95% VaR).

        Returns:
            Dict with var_1day, var_5day (in INR), and inputs used.
        """
        greeks = self.compute_portfolio_greeks(positions, spot)
        net_d = greeks["total"]["delta"]
        net_g = greeks["total"]["gamma"]

        # Historical NIFTY daily volatility proxy (~1.2% annualised ~19%)
        daily_vol = 0.012
        z_score = _norm_ppf(confidence)

        # Delta-normal VaR
        spot_move = spot * daily_vol * z_score

        # Delta-gamma VaR: P&L ~ delta * dS + 0.5 * gamma * dS^2
        var_1day = abs(net_d * spot_move + 0.5 * net_g * spot_move ** 2)
        var_5day = var_1day * math.sqrt(5)

        return {
            "confidence": confidence,
            "daily_vol_assumed": daily_vol,
            "z_score": round(z_score, 4),
            "spot_move_1sd": round(spot_move, 2),
            "net_delta": net_d,
            "net_gamma": net_g,
            "var_1day_inr": round(var_1day, 2),
            "var_5day_inr": round(var_5day, 2),
        }

    def scenario_pnl(
        self,
        positions: list[dict],
        spot: float,
        spot_moves: list[float] | None = None,
        iv_changes: list[float] | None = None,
    ) -> list[dict]:
        """P&L under various spot and IV scenarios.

        Args:
            positions: List of position dicts.
            spot: Current spot price.
            spot_moves: Spot percentage moves to test (default [-3, -2, -1, 0, 1, 2, 3]).
            iv_changes: IV absolute changes to test (default [-0.10, -0.05, 0, 0.05, 0.10]).

        Returns:
            List of scenario dicts with spot_move_pct, iv_change, pnl.
        """
        if spot_moves is None:
            spot_moves = [-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0]
        if iv_changes is None:
            iv_changes = [-0.10, -0.05, 0.0, 0.05, 0.10]

        # Compute current portfolio value
        current_value = self._portfolio_value(positions, spot, iv_offset=0.0)

        scenarios = []
        for spot_pct in spot_moves:
            for iv_chg in iv_changes:
                new_spot = spot * (1 + spot_pct / 100.0)
                new_value = self._portfolio_value(positions, new_spot, iv_offset=iv_chg)
                pnl = new_value - current_value

                scenarios.append({
                    "spot_move_pct": spot_pct,
                    "iv_change": iv_chg,
                    "new_spot": round(new_spot, 2),
                    "portfolio_value": round(new_value, 2),
                    "pnl": round(pnl, 2),
                })

        return scenarios

    def _portfolio_value(
        self,
        positions: list[dict],
        spot: float,
        iv_offset: float = 0.0,
    ) -> float:
        """Compute total theoretical portfolio value at a given spot and IV offset."""
        from py_vollib.black import black as _black_price

        total_value = 0.0

        for pos in positions:
            if not pos.get("option_type") or not pos.get("strike"):
                continue

            expiry = pos.get("expiry_date", "")
            if not expiry:
                continue

            qty = pos.get("quantity", 0)
            iv = pos.get("iv", 0.0)
            ltp = pos.get("ltp", 0)

            if iv <= 0 and ltp > 0:
                iv = compute_iv(spot, pos["strike"], expiry, pos["option_type"], ltp, self.rfr)

            adjusted_iv = max(iv + iv_offset, 0.01)

            try:
                t = _time_to_expiry(expiry)
                flag = _to_flag(pos["option_type"])
                price = _black_price(flag, float(spot), float(pos["strike"]), t, self.rfr, float(adjusted_iv))
                total_value += price * qty
            except Exception:
                continue

        return total_value

    def max_loss(self, positions: list[dict], spot: float) -> dict:
        """Estimate worst-case loss across extreme scenarios.

        Tests spot moves from -10% to +10% with IV spikes.

        Args:
            positions: List of position dicts.
            spot: Current spot price.

        Returns:
            Dict with max_loss (INR), worst_spot, worst_iv_change.
        """
        current_value = self._portfolio_value(positions, spot)

        worst_pnl = 0.0
        worst_spot = spot
        worst_iv_change = 0.0

        # Test extreme scenarios
        for spot_pct in np.arange(-10, 10.5, 0.5):
            for iv_chg in [-0.15, -0.10, -0.05, 0.0, 0.05, 0.10, 0.15, 0.20]:
                new_spot = spot * (1 + spot_pct / 100.0)
                new_value = self._portfolio_value(positions, new_spot, iv_offset=iv_chg)
                pnl = new_value - current_value

                if pnl < worst_pnl:
                    worst_pnl = pnl
                    worst_spot = new_spot
                    worst_iv_change = iv_chg

        return {
            "max_loss_inr": round(worst_pnl, 2),
            "worst_spot": round(worst_spot, 2),
            "worst_spot_change_pct": round((worst_spot / spot - 1) * 100, 2),
            "worst_iv_change": worst_iv_change,
            "current_value": round(current_value, 2),
        }

    def margin_utilization(self, funds: dict | None = None) -> dict:
        """Calculate margin utilization from OpenAlgo funds API.

        Args:
            funds: Pre-fetched funds dict. If None, fetches from OpenAlgo.

        Returns:
            Dict with available, used, utilization_pct.
        """
        if funds is None:
            try:
                funds_resp = self.client.funds()
                funds = funds_resp.get("data", funds_resp)
            except Exception as e:
                logger.error("Failed to fetch funds: %s", e)
                return {"error": str(e)}

        # Try various key formats across brokers
        available = float(
            funds.get("availablecash",
                funds.get("available_cash",
                    funds.get("net",
                        funds.get("equity", {}).get("available", {}).get("cash", 0))))
        )
        used = float(
            funds.get("utiliseddebits",
                funds.get("used_margin",
                    funds.get("margin_used", 0)))
        )

        total = available + used
        utilization_pct = round((used / total * 100) if total > 0 else 0.0, 2)

        return {
            "available_inr": round(available, 2),
            "used_inr": round(used, 2),
            "total_inr": round(total, 2),
            "utilization_pct": utilization_pct,
        }

    # ------------------------------------------------------------------
    # One-call summary
    # ------------------------------------------------------------------

    def risk_summary(self, spot: float | None = None) -> dict:
        """Full risk report: fetches positions, computes everything.

        Args:
            spot: Current spot price. If None, attempts to fetch from
                  OpenAlgo quotes (NIFTY index).

        Returns:
            Dict with greeks, var, scenarios, theta_projection, max_loss,
            margin, and timestamp.
        """
        positions = self.fetch_positions()

        if not positions:
            return {
                "timestamp": datetime.now(IST).isoformat(),
                "status": "no_positions",
                "message": "No open positions found.",
            }

        # Determine spot price
        if spot is None:
            # Try to get spot from the first position's underlying
            underlying = positions[0].get("underlying", "NIFTY")
            try:
                quote = self.client.quotes(symbol=underlying, exchange="NSE_INDEX")
                spot = float(quote.get("ltp", quote.get("data", {}).get("ltp", 0)))
            except Exception:
                logger.warning("Could not fetch spot price. Using LTP-based estimate.")
                # Fallback: estimate from ATM option prices
                spot = 0.0
                for p in positions:
                    if p.get("strike", 0) > 0:
                        spot = p["strike"]
                        break

        if spot <= 0:
            return {
                "timestamp": datetime.now(IST).isoformat(),
                "status": "error",
                "message": "Could not determine spot price.",
            }

        # Compute everything
        greeks = self.compute_portfolio_greeks(positions, spot)
        var = self.var_estimate(positions, spot)
        scenarios = self.scenario_pnl(positions, spot)
        theta_curve = self.theta_decay_curve(positions, spot, days=5)
        worst = self.max_loss(positions, spot)
        margin = self.margin_utilization()

        # Unrealised P&L
        unrealised_pnl = sum(p.get("pnl", 0) for p in positions)

        return {
            "timestamp": datetime.now(IST).isoformat(),
            "status": "ok",
            "spot": spot,
            "position_count": len(positions),
            "unrealised_pnl_inr": round(unrealised_pnl, 2),
            "greeks": greeks,
            "var": var,
            "max_loss": worst,
            "theta_projection": theta_curve,
            "scenarios": scenarios,
            "margin": margin,
        }


# ------------------------------------------------------------------
# Utility: inverse normal CDF (avoid scipy dependency)
# ------------------------------------------------------------------

def _norm_ppf(p: float) -> float:
    """Approximate inverse normal CDF using rational approximation.

    Accurate to ~4.5e-4 for 0.01 < p < 0.99. Sufficient for VaR.
    Abramowitz and Stegun approximation 26.2.23.
    """
    if p <= 0 or p >= 1:
        raise ValueError(f"p must be in (0, 1), got {p}")

    if p < 0.5:
        return -_norm_ppf(1 - p)

    # Rational approximation for upper tail
    t = math.sqrt(-2.0 * math.log(1 - p))
    c0, c1, c2 = 2.515517, 0.802853, 0.010328
    d1, d2, d3 = 1.432788, 0.189269, 0.001308

    return t - (c0 + c1 * t + c2 * t ** 2) / (1 + d1 * t + d2 * t ** 2 + d3 * t ** 3)


# ------------------------------------------------------------------
# CLI entry point
# ------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Portfolio Greeks and risk analytics via OpenAlgo",
    )
    parser.add_argument(
        "--host", required=True,
        help="OpenAlgo host URL (e.g. http://10.10.10.1:5000)",
    )
    parser.add_argument(
        "--apikey", required=True,
        help="OpenAlgo API key",
    )
    parser.add_argument(
        "--spot", type=float, default=None,
        help="Override spot price (auto-fetched if omitted)",
    )
    parser.add_argument(
        "--format", choices=["json", "table"], default="json",
        help="Output format (default: json)",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    analyzer = PortfolioAnalyzer(
        openalgo_host=args.host,
        openalgo_api_key=args.apikey,
    )

    summary = analyzer.risk_summary(spot=args.spot)

    if args.format == "json":
        print(json.dumps(summary, indent=2, default=str))
    else:
        # Simple table output for key metrics
        print("=" * 60)
        print("PORTFOLIO RISK SUMMARY")
        print("=" * 60)
        print(f"Timestamp:    {summary.get('timestamp', 'N/A')}")
        print(f"Status:       {summary.get('status', 'N/A')}")
        print(f"Spot:         {summary.get('spot', 'N/A')}")
        print(f"Positions:    {summary.get('position_count', 0)}")
        print(f"Unrealised:   INR {summary.get('unrealised_pnl_inr', 0):,.2f}")
        print()

        greeks = summary.get("greeks", {}).get("total", {})
        print("--- Portfolio Greeks ---")
        print(f"  Delta:  {greeks.get('delta', 0):>10.4f}")
        print(f"  Gamma:  {greeks.get('gamma', 0):>10.6f}")
        print(f"  Theta:  {greeks.get('theta', 0):>10.2f}")
        print(f"  Vega:   {greeks.get('vega', 0):>10.2f}")
        print()

        var_data = summary.get("var", {})
        print("--- Value at Risk ---")
        print(f"  1-day VaR (95%): INR {var_data.get('var_1day_inr', 0):>12,.2f}")
        print(f"  5-day VaR (95%): INR {var_data.get('var_5day_inr', 0):>12,.2f}")
        print()

        worst = summary.get("max_loss", {})
        print("--- Worst Case ---")
        print(f"  Max Loss:    INR {worst.get('max_loss_inr', 0):>12,.2f}")
        print(f"  At Spot:     {worst.get('worst_spot', 0):>10,.2f} ({worst.get('worst_spot_change_pct', 0):+.1f}%)")
        print(f"  IV Change:   {worst.get('worst_iv_change', 0):+.2f}")
        print()

        margin = summary.get("margin", {})
        if "error" not in margin:
            print("--- Margin ---")
            print(f"  Available:   INR {margin.get('available_inr', 0):>12,.2f}")
            print(f"  Used:        INR {margin.get('used_inr', 0):>12,.2f}")
            print(f"  Utilization: {margin.get('utilization_pct', 0):.1f}%")

        print("=" * 60)


if __name__ == "__main__":
    main()
