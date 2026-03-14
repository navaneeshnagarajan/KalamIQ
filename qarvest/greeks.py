"""
qarvest/greeks.py — Black-76 Greeks Calculator

Uses py_vollib Black-76 model for European options on futures.
All times in IST, all money in INR.
"""

import math
from datetime import datetime
from zoneinfo import ZoneInfo

from py_vollib.black.greeks.analytical import delta as _delta
from py_vollib.black.greeks.analytical import gamma as _gamma
from py_vollib.black.greeks.analytical import theta as _theta
from py_vollib.black.greeks.analytical import vega as _vega
from py_vollib.black import black as _black_price
from py_vollib.black.implied_volatility import implied_volatility as _iv

IST = ZoneInfo("Asia/Kolkata")

# Minimum time to expiry to avoid division-by-zero issues (roughly 1 minute)
MIN_T = 1.0 / (365.25 * 24 * 60)


def _time_to_expiry(expiry_date: str) -> float:
    """Calculate time to expiry in years from IST now to expiry date 15:30 IST.

    Args:
        expiry_date: Expiry date as 'YYYY-MM-DD' or 'DDMMMYY' (e.g. '28MAR26').

    Returns:
        Time to expiry in years. Returns MIN_T if already expired.
    """
    now = datetime.now(IST)

    # Parse expiry date
    for fmt in ("%Y-%m-%d", "%d%b%y"):
        try:
            expiry_dt = datetime.strptime(expiry_date, fmt)
            break
        except ValueError:
            continue
    else:
        raise ValueError(
            f"Cannot parse expiry_date '{expiry_date}'. "
            "Use 'YYYY-MM-DD' or 'DDMMMYY' (e.g. '28MAR26')."
        )

    # Set expiry to 15:30 IST on expiry day
    expiry_dt = expiry_dt.replace(hour=15, minute=30, second=0, tzinfo=IST)

    t_years = (expiry_dt - now).total_seconds() / (365.25 * 24 * 3600)
    return max(t_years, MIN_T)


def _to_flag(option_type: str) -> str:
    """Convert 'CE'/'PE'/'c'/'p' to py_vollib flag 'c' or 'p'."""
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
) -> dict:
    """Compute Black-76 Greeks for a single option.

    In Black-76 the underlying price F is the futures price. We use spot
    as a proxy (common for near-month index options).

    Args:
        spot: Current underlying/futures price.
        strike: Option strike price.
        expiry_date: Expiry as 'YYYY-MM-DD' or 'DDMMMYY'.
        option_type: 'CE' or 'PE'.
        iv: Implied volatility as a decimal (e.g. 0.15 for 15%).
        risk_free_rate: Annualised risk-free rate (default 6.5%).

    Returns:
        Dict with keys: delta, gamma, theta, vega, rho, iv, price, t_years.
    """
    if iv <= 0:
        return {
            "delta": 0.0,
            "gamma": 0.0,
            "theta": 0.0,
            "vega": 0.0,
            "rho": 0.0,
            "iv": 0.0,
            "price": 0.0,
            "t_years": 0.0,
        }

    flag = _to_flag(option_type)
    t = _time_to_expiry(expiry_date)
    F = float(spot)
    K = float(strike)
    r = float(risk_free_rate)
    sigma = float(iv)

    try:
        d = _delta(flag, F, K, t, r, sigma)
        g = _gamma(flag, F, K, t, r, sigma)
        th = _theta(flag, F, K, t, r, sigma)
        v = _vega(flag, F, K, t, r, sigma)
        price = _black_price(flag, F, K, t, r, sigma)
    except Exception:
        return {
            "delta": 0.0,
            "gamma": 0.0,
            "theta": 0.0,
            "vega": 0.0,
            "rho": 0.0,
            "iv": sigma,
            "price": 0.0,
            "t_years": t,
        }

    # Approximate rho via finite difference (py_vollib Black doesn't expose rho)
    dr = 0.0001
    try:
        price_up = _black_price(flag, F, K, t, r + dr, sigma)
        rho = (price_up - price) / dr
    except Exception:
        rho = 0.0

    return {
        "delta": round(d, 6),
        "gamma": round(g, 6),
        "theta": round(th, 4),
        "vega": round(v, 4),
        "rho": round(rho, 4),
        "iv": round(sigma, 6),
        "price": round(price, 2),
        "t_years": round(t, 8),
    }


def compute_iv(
    spot: float,
    strike: float,
    expiry_date: str,
    option_type: str,
    market_price: float,
    risk_free_rate: float = 0.065,
) -> float:
    """Compute implied volatility from market price using Black-76.

    Args:
        spot: Current underlying/futures price.
        strike: Option strike price.
        expiry_date: Expiry as 'YYYY-MM-DD' or 'DDMMMYY'.
        option_type: 'CE' or 'PE'.
        market_price: Observed market price of the option.
        risk_free_rate: Annualised risk-free rate (default 6.5%).

    Returns:
        Implied volatility as a decimal (e.g. 0.15 for 15%).
        Returns 0.0 if IV cannot be computed.
    """
    if market_price <= 0:
        return 0.0

    flag = _to_flag(option_type)
    t = _time_to_expiry(expiry_date)
    F = float(spot)
    K = float(strike)
    r = float(risk_free_rate)

    # py_vollib expects discounted option price for Black model
    discounted_price = float(market_price) * math.exp(-r * t)

    try:
        iv_val = _iv(discounted_price, F, K, r, t, flag)
        return round(max(iv_val, 0.0), 6)
    except Exception:
        return 0.0


def portfolio_greeks(positions: list[dict], spot: float) -> dict:
    """Aggregate Greeks across a portfolio of option positions.

    Args:
        positions: List of position dicts, each containing:
            - strike (float)
            - expiry_date (str)
            - option_type ('CE' or 'PE')
            - iv (float, decimal)
            - lots (int, positive for long, negative for short)
            - lot_size (int, e.g. 75 for NIFTY)
            - risk_free_rate (float, optional, default 0.065)
        spot: Current underlying price.

    Returns:
        Dict with aggregated delta, gamma, theta, vega and per-position breakdown.
    """
    total = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
    breakdown = []

    for pos in positions:
        rfr = pos.get("risk_free_rate", 0.065)
        greeks = compute_greeks(
            spot=spot,
            strike=pos["strike"],
            expiry_date=pos["expiry_date"],
            option_type=pos["option_type"],
            iv=pos["iv"],
            risk_free_rate=rfr,
        )

        qty = pos.get("lots", 1) * pos.get("lot_size", 1)

        pos_greeks = {
            "strike": pos["strike"],
            "option_type": pos["option_type"],
            "expiry_date": pos["expiry_date"],
            "lots": pos.get("lots", 1),
            "qty": qty,
            "delta": round(greeks["delta"] * qty, 4),
            "gamma": round(greeks["gamma"] * qty, 6),
            "theta": round(greeks["theta"] * qty, 2),
            "vega": round(greeks["vega"] * qty, 2),
        }

        total["delta"] += pos_greeks["delta"]
        total["gamma"] += pos_greeks["gamma"]
        total["theta"] += pos_greeks["theta"]
        total["vega"] += pos_greeks["vega"]

        breakdown.append(pos_greeks)

    total = {k: round(v, 4) for k, v in total.items()}
    return {"total": total, "positions": breakdown}
