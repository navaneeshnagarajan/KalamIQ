"""
Option chain fetcher for Indian F&O.

Fetches live option chain from OpenAlgo or falls back to jugaad-data
for NSE public data when OpenAlgo doesn't have the endpoint.

Used by strategies to get real strike prices, OI, IV, and premiums.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger("kalamiq.broker.option_chain")


async def fetch_option_chain(
    symbol: str,
    expiry: str | None = None,
) -> dict[str, Any]:
    """Fetch option chain for a symbol from the best available source.

    Tries OpenAlgo first; falls back to jugaad-data (NSE public endpoint).

    Args:
        symbol: Underlying symbol, e.g. "NIFTY", "BANKNIFTY".
        expiry: Optional expiry date string (e.g. "28-Mar-2026").
                Defaults to current expiry if not specified.

    Returns:
        Dict with keys:
            "underlying" (str): Symbol name.
            "spot" (float): Last traded price of the underlying.
            "expiry" (str): Expiry date string used for the chain.
            "strikes" (list[dict]): Each entry has:
                strike, ce_ltp, ce_oi, ce_iv, pe_ltp, pe_oi, pe_iv.
        Returns empty dict on complete failure.
    """
    # Try OpenAlgo first — it has real-time data from the connected broker
    try:
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        payload: dict[str, Any] = {"symbol": symbol, "exchange": "NFO"}
        if expiry:
            payload["expiry"] = expiry

        response = await broker._request("POST", "/api/v1/optionchain", json=payload)
        if response.get("status") == "success" and response.get("data"):
            return response["data"]
    except Exception as e:
        logger.debug("OpenAlgo option chain unavailable, trying jugaad: %s", e)

    # Fallback: NSE public option chain via jugaad-data
    try:
        return await _fetch_nse_chain(symbol)
    except Exception as e:
        logger.warning("Option chain fetch failed entirely for %s: %s", symbol, e)
        return {}


async def _fetch_nse_chain(symbol: str) -> dict[str, Any]:
    """Fetch option chain from NSE website via jugaad-data.

    Runs the blocking jugaad call in a thread so it doesn't block the event loop.

    Args:
        symbol: Underlying symbol like "NIFTY".

    Returns:
        Normalised option chain dict, or empty dict on failure.
    """
    try:
        from jugaad_data.nse import NSELive  # type: ignore[import]

        nse = NSELive()

        def _blocking_fetch() -> dict[str, Any]:
            return nse.option_chain(symbol)  # type: ignore[no-any-return]

        raw = await asyncio.to_thread(_blocking_fetch)
        if not raw:
            return {}

        records = raw.get("records", {})
        data = records.get("data", [])
        spot = float(records.get("underlyingValue", 0))
        expiry_dates = records.get("expiryDates", [])

        strikes: list[dict[str, Any]] = []
        for row in data:
            strike = row.get("strikePrice", 0)
            if not strike:
                continue
            ce = row.get("CE") or {}
            pe = row.get("PE") or {}
            strikes.append(
                {
                    "strike": float(strike),
                    "ce_ltp": float(ce.get("lastPrice", 0)),
                    "ce_oi": int(ce.get("openInterest", 0)),
                    "ce_iv": float(ce.get("impliedVolatility", 0)),
                    "pe_ltp": float(pe.get("lastPrice", 0)),
                    "pe_oi": int(pe.get("openInterest", 0)),
                    "pe_iv": float(pe.get("impliedVolatility", 0)),
                }
            )

        return {
            "underlying": symbol,
            "spot": spot,
            "expiry": expiry_dates[0] if expiry_dates else "",
            "strikes": strikes,
        }

    except ImportError:
        logger.warning("jugaad-data not installed — NSE option chain unavailable")
        return {}
    except Exception as e:
        logger.warning("NSE option chain fetch failed for %s: %s", symbol, e)
        return {}


def find_atm_strike(chain: dict[str, Any], spot: float | None = None) -> float:
    """Find ATM strike from option chain data.

    Args:
        chain: Option chain dict as returned by fetch_option_chain().
        spot: Override spot price. Uses chain["spot"] if not given.

    Returns:
        Strike price closest to spot, or 0.0 if chain is empty.
    """
    strikes_data = chain.get("strikes")
    if not strikes_data:
        return 0.0

    if spot is None:
        spot = float(chain.get("spot", 0))
    if spot <= 0:
        return 0.0

    strikes = [s["strike"] for s in strikes_data if s.get("strike", 0) > 0]
    if not strikes:
        return 0.0

    return min(strikes, key=lambda s: abs(s - spot))


def find_otm_strikes(
    chain: dict[str, Any],
    spot: float,
    ce_offset_points: float = 200.0,
    pe_offset_points: float = 200.0,
) -> tuple[float, float]:
    """Find OTM call and put strikes from option chain for a strangle.

    Looks up strikes closest to (spot + ce_offset) for CE and
    (spot - pe_offset) for PE.  Falls back to exact offsets if the
    chain is empty.

    Args:
        chain: Option chain dict as returned by fetch_option_chain().
        spot: Current spot price.
        ce_offset_points: Points above spot for CE strike target.
        pe_offset_points: Points below spot for PE strike target.

    Returns:
        Tuple of (ce_strike, pe_strike).
    """
    ce_target = spot + ce_offset_points
    pe_target = spot - pe_offset_points

    strikes_data = chain.get("strikes", [])
    if not strikes_data:
        return (ce_target, pe_target)

    strikes = [s["strike"] for s in strikes_data if s.get("strike", 0) > 0]
    if not strikes:
        return (ce_target, pe_target)

    ce_strike = min(strikes, key=lambda s: abs(s - ce_target))
    pe_strike = min(strikes, key=lambda s: abs(s - pe_target))

    return (ce_strike, pe_strike)


def find_highest_oi_strikes(
    chain: dict[str, Any],
    spot: float,
    min_otm_offset: float = 100.0,
) -> tuple[float, float]:
    """Find OTM strikes with the highest Open Interest (for OI-based strangle).

    Looks for the CE strike above spot with the highest OI and the PE
    strike below spot with the highest OI.

    Args:
        chain: Option chain dict as returned by fetch_option_chain().
        spot: Current spot price.
        min_otm_offset: Minimum distance from spot (to avoid near-ATM).

    Returns:
        Tuple of (ce_strike, pe_strike) with highest OI.
        Falls back to (spot + min_otm_offset, spot - min_otm_offset) on empty chain.
    """
    strikes_data = chain.get("strikes", [])
    if not strikes_data:
        return (spot + min_otm_offset, spot - min_otm_offset)

    otm_ce = [s for s in strikes_data if s.get("strike", 0) >= spot + min_otm_offset]
    otm_pe = [s for s in strikes_data if s.get("strike", 0) <= spot - min_otm_offset]

    if not otm_ce or not otm_pe:
        return (spot + min_otm_offset, spot - min_otm_offset)

    best_ce = max(otm_ce, key=lambda s: s.get("ce_oi", 0))
    best_pe = max(otm_pe, key=lambda s: s.get("pe_oi", 0))

    return (float(best_ce["strike"]), float(best_pe["strike"]))
