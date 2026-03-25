"""
Symbol mapping and expiry utilities for NSE F&O.

NSE option symbol format: NIFTY28MAR26XXXXXCE
"""
from datetime import datetime, date, timedelta
from functools import lru_cache

# Lot sizes for major indices
LOT_SIZES: dict[str, int] = {
    "NIFTY": 75,
    "BANKNIFTY": 30,
    "FINNIFTY": 65,
    "MIDCPNIFTY": 120,
    "SENSEX": 20,
    "BANKEX": 30,
}

# Strike intervals
STRIKE_INTERVALS: dict[str, int] = {
    "NIFTY": 50,
    "BANKNIFTY": 100,
    "FINNIFTY": 50,
    "MIDCPNIFTY": 25,
    "SENSEX": 100,
    "BANKEX": 100,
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


def build_option_symbol(
    underlying: str,
    expiry: date,
    strike: int,
    option_type: str,  # "CE" or "PE"
) -> str:
    """
    Build an NSE option symbol.
    Example: NIFTY28MAR26XXXXXCE -> NIFTY2603260024800CE
    OpenAlgo format: NIFTY28MAR2624800CE
    """
    expiry_str = expiry.strftime("%d%b%y").upper()
    return f"{underlying}{expiry_str}{strike}{option_type}"


def parse_option_symbol(symbol: str) -> dict | None:
    """
    Parse an NSE option symbol into components.
    Returns None if not a recognized option symbol.
    """
    for opt_type in ("CE", "PE"):
        if symbol.endswith(opt_type):
            base = symbol[:-2]  # Remove CE/PE
            # Try to extract strike (last numeric portion)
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
