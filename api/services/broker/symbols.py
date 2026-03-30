"""
NSE option symbol builder and expiry utilities for Indian F&O.

Generates correct option symbols like NIFTY28MAR2624800CE.
Handles weekly/monthly expiry lookup.

NSE option symbol format: {SYMBOL}{DDMMMYY}{STRIKE}{CE/PE}
Example: NIFTY28MAR2624800CE  (28 March 2026, strike 24800, Call)
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

# Lot sizes for major indices
LOT_SIZES: dict[str, int] = {
    "NIFTY": 75,
    "BANKNIFTY": 30,
    "FINNIFTY": 40,
    "MIDCPNIFTY": 50,
    "SENSEX": 20,
    "BANKEX": 30,
}

# Strike intervals per symbol
STRIKE_INTERVALS: dict[str, int] = {
    "NIFTY": 50,
    "BANKNIFTY": 100,
    "FINNIFTY": 50,
    "MIDCPNIFTY": 25,
    "SENSEX": 100,
    "BANKEX": 100,
}

# Index symbols that have weekly expiries on NSE
WEEKLY_EXPIRY_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY"}

# Month codes for symbol formatting
MONTH_CODES: dict[int, str] = {
    1: "JAN",
    2: "FEB",
    3: "MAR",
    4: "APR",
    5: "MAY",
    6: "JUN",
    7: "JUL",
    8: "AUG",
    9: "SEP",
    10: "OCT",
    11: "NOV",
    12: "DEC",
}


def get_lot_size(symbol: str) -> int:
    """Return the lot size for a symbol. Default 1 for unknown symbols."""
    return LOT_SIZES.get(symbol.upper(), 1)


def get_strike_interval(symbol: str) -> int:
    """Return the strike price interval for option chain display."""
    return STRIKE_INTERVALS.get(symbol.upper(), 100)


def round_to_strike(price: float, interval: int) -> int:
    """Round a price to the nearest strike."""
    return round(price / interval) * interval


def get_atm_strike(spot: float, symbol: str) -> float:
    """Round spot to nearest strike interval based on symbol.

    Args:
        spot: Current spot price of the underlying.
        symbol: Underlying symbol (NIFTY, BANKNIFTY, etc.).

    Returns:
        ATM strike price rounded to the nearest valid interval.
    """
    interval = STRIKE_INTERVALS.get(symbol.upper(), 50)
    return float(round(spot / interval) * interval)


def _next_thursday(from_date: date) -> date:
    """Get the next Thursday from a given date (inclusive).

    If from_date is already a Thursday, returns from_date.
    """
    days_ahead = 3 - from_date.weekday()  # Thursday = weekday 3
    if days_ahead < 0:
        days_ahead += 7
    return from_date + timedelta(days=days_ahead)


def _last_thursday_of_month(year: int, month: int) -> date:
    """Get the last Thursday of a given month."""
    if month == 12:
        next_month_first = date(year + 1, 1, 1)
    else:
        next_month_first = date(year, month + 1, 1)
    d = next_month_first - timedelta(days=1)
    while d.weekday() != 3:  # Thursday = 3
        d -= timedelta(days=1)
    return d


def get_current_weekly_expiry(from_date: date | None = None) -> date:
    """Get the current week's Thursday expiry.

    If today is already Thursday, returns today.
    If today is past Thursday, returns next Thursday.

    Args:
        from_date: Reference date (defaults to today in IST).

    Returns:
        The nearest upcoming Thursday expiry date.
    """
    today = from_date or datetime.now(IST).date()
    return _next_thursday(today)


def get_current_monthly_expiry(from_date: date | None = None) -> date:
    """Get the current month's last Thursday expiry.

    If this month's expiry has already passed, returns next month's expiry.

    Args:
        from_date: Reference date (defaults to today in IST).

    Returns:
        The current or next monthly expiry date.
    """
    today = from_date or datetime.now(IST).date()
    expiry = _last_thursday_of_month(today.year, today.month)
    if expiry < today:
        # Already past this month's expiry — get next month's
        if today.month == 12:
            expiry = _last_thursday_of_month(today.year + 1, 1)
        else:
            expiry = _last_thursday_of_month(today.year, today.month + 1)
    return expiry


def build_option_symbol(
    underlying: str,
    strike: float | int,
    option_type: str,
    expiry: date | None = None,
    weekly: bool = True,
) -> str:
    """Build a valid NSE option symbol in OpenAlgo format.

    Format: {SYMBOL}{DDMMMYY}{STRIKE}{CE/PE}
    Example: NIFTY28MAR2624800CE

    Args:
        underlying: NIFTY, BANKNIFTY, FINNIFTY, SENSEX, or stock symbol.
        strike: Strike price (will be converted to int).
        option_type: "CE" or "PE".
        expiry: Specific expiry date. If None, auto-selects based on symbol type.
        weekly: If True and no expiry given, use weekly expiry for index symbols.
                If False or symbol is a stock, use monthly expiry.

    Returns:
        NSE option symbol string like NIFTY28MAR2624800CE.
    """
    underlying = underlying.upper()
    option_type = option_type.upper()

    if expiry is None:
        if weekly and underlying in WEEKLY_EXPIRY_SYMBOLS:
            expiry = get_current_weekly_expiry()
        else:
            expiry = get_current_monthly_expiry()

    day = f"{expiry.day:02d}"
    month = MONTH_CODES[expiry.month]
    year = expiry.strftime("%y")
    strike_str = str(int(strike))

    return f"{underlying}{day}{month}{year}{strike_str}{option_type}"


def parse_option_symbol(symbol: str) -> dict | None:
    """Parse an NSE option symbol into components.

    Args:
        symbol: NSE option symbol string like NIFTY28MAR2624800CE.

    Returns:
        Dict with keys: prefix, strike, option_type, raw.
        Returns None if symbol is not a recognised option format.
    """
    for opt_type in ("CE", "PE"):
        if symbol.endswith(opt_type):
            base = symbol[:-2]  # Remove CE/PE suffix
            # Extract trailing numeric strike
            i = len(base) - 1
            while i >= 0 and base[i].isdigit():
                i -= 1
            if i < len(base) - 1:
                strike_str = base[i + 1 :]
                prefix = base[: i + 1]
                return {
                    "prefix": prefix,
                    "strike": int(strike_str),
                    "option_type": opt_type,
                    "raw": symbol,
                }
    return None
