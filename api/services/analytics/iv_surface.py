"""
api/services/analytics/iv_surface.py — Async IV Surface service (Phase 5).

Port of qarvest/iv_surface.py to the Nova async architecture.
- Fetches option chain via OpenAlgoBroker (async httpx)
- Computes IV using Black-76 (greeks service)
- Returns structured data (IVSurfaceResponse / IVSmileResponse)
- Caches in Redis with 60s TTL
- No Plotly — frontend handles visualisation
"""

from __future__ import annotations

import hashlib
from zoneinfo import ZoneInfo

from api.core.redis import get_redis_pool
from api.models.analytics import (
    IVSmileResponse,
    IVSurfacePoint,
    IVSurfaceResponse,
)
from api.services.analytics.greeks import _time_to_expiry, compute_iv

IST = ZoneInfo("Asia/Kolkata")

_SURFACE_TTL = 60  # seconds
_SMILE_TTL = 60  # seconds


def get_redis():
    """Thin wrapper so tests can patch it easily."""
    try:
        return get_redis_pool()
    except RuntimeError:
        return None


def _dte(expiry_date: str) -> float:
    """Days to expiry (float)."""
    t_years = _time_to_expiry(expiry_date)
    return t_years * 365.25


async def fetch_chain_iv(underlying: str, expiry_date: str, broker) -> list[dict]:
    """Fetch option chain and compute IV for each strike.

    Args:
        underlying: e.g. 'NIFTY'.
        expiry_date: e.g. '2026-03-28'.
        broker: OpenAlgoBroker instance.

    Returns:
        List of dicts with keys: strike, ce_iv, pe_iv, ce_ltp, pe_ltp.
        Returns [] on error or empty chain.
    """
    try:
        resp = await broker.get_option_chain(underlying, expiry_date)
        raw_chain = resp.get("data", [])
    except Exception:
        return []

    if not raw_chain:
        return []

    results = []
    # Best-effort: get approximate spot from ATM strikes
    # We use 24000 as fallback — IV computation uses spot as futures proxy
    spots = [row.get("underlyingValue", 0.0) for row in raw_chain if row.get("underlyingValue")]
    spot = float(spots[0]) if spots else 24000.0

    for row in raw_chain:
        strike = float(row.get("strikePrice", 0))
        if strike <= 0:
            continue

        ce_data = row.get("CE", {}) or {}
        pe_data = row.get("PE", {}) or {}
        ce_ltp = float(ce_data.get("lastPrice", 0.0) or 0.0)
        pe_ltp = float(pe_data.get("lastPrice", 0.0) or 0.0)

        # Try to use provided IV from chain first; fall back to computing
        ce_iv_raw = float(ce_data.get("impliedVolatility", 0.0) or 0.0)
        pe_iv_raw = float(pe_data.get("impliedVolatility", 0.0) or 0.0)

        # NSE provides IV as percentage (15.0 = 15%) — convert to decimal
        if ce_iv_raw > 1.0:
            ce_iv = ce_iv_raw / 100.0
        elif ce_iv_raw > 0.0:
            ce_iv = ce_iv_raw
        else:
            ce_iv = compute_iv(spot, strike, expiry_date, "CE", ce_ltp) if ce_ltp > 0 else 0.0

        if pe_iv_raw > 1.0:
            pe_iv = pe_iv_raw / 100.0
        elif pe_iv_raw > 0.0:
            pe_iv = pe_iv_raw
        else:
            pe_iv = compute_iv(spot, strike, expiry_date, "PE", pe_ltp) if pe_ltp > 0 else 0.0

        results.append(
            {
                "strike": strike,
                "ce_iv": ce_iv,
                "pe_iv": pe_iv,
                "ce_ltp": ce_ltp,
                "pe_ltp": pe_ltp,
            }
        )

    return results


async def iv_smile_data(
    underlying: str,
    expiry_date: str,
    broker,
    strike_count: int = 20,
) -> IVSmileResponse:
    """2D IV smile for a single expiry.

    Returns:
        IVSmileResponse with strikes filtered to non-zero IV entries.
    """
    redis = get_redis()
    cache_key = f"analytics:iv_smile:{underlying}:{expiry_date}"

    if redis:
        try:
            cached = await redis.get(cache_key)
            if cached:
                return IVSmileResponse.model_validate_json(cached)
        except Exception:
            pass

    chain = await fetch_chain_iv(underlying, expiry_date, broker)
    dte = _dte(expiry_date)

    # Filter zero-IV, limit to strike_count, sort by strike
    valid = [r for r in chain if r["ce_iv"] > 0 or r["pe_iv"] > 0]
    valid.sort(key=lambda x: x["strike"])

    # Centre around ATM if too many strikes
    if len(valid) > strike_count:
        mid = len(valid) // 2
        half = strike_count // 2
        valid = valid[max(0, mid - half) : mid + half]

    response = IVSmileResponse(
        underlying=underlying,
        expiry_date=expiry_date,
        dte=round(dte, 2),
        strikes=[r["strike"] for r in valid],
        ce_ivs=[r["ce_iv"] for r in valid],
        pe_ivs=[r["pe_iv"] for r in valid],
    )

    if redis:
        try:
            await redis.set(cache_key, response.model_dump_json(), ex=_SMILE_TTL)
        except Exception:
            pass

    return response


async def iv_surface_data(
    underlying: str,
    expiry_dates: list[str],
    broker,
    strike_count: int = 20,
) -> IVSurfaceResponse:
    """3D IV surface across multiple expiries.

    Returns:
        IVSurfaceResponse with points, unique strikes, and expiries.
    """
    expiry_hash = hashlib.md5(":".join(sorted(expiry_dates)).encode()).hexdigest()[:8]
    cache_key = f"analytics:iv_surface:{underlying}:{expiry_hash}"

    redis = get_redis()
    if redis:
        try:
            cached = await redis.get(cache_key)
            if cached:
                return IVSurfaceResponse.model_validate_json(cached)
        except Exception:
            pass

    all_points: list[IVSurfacePoint] = []
    seen_strikes: set[float] = set()
    seen_expiries: list[str] = []

    for expiry in expiry_dates:
        chain = await fetch_chain_iv(underlying, expiry, broker)
        if not chain:
            continue

        dte = _dte(expiry)
        valid = [r for r in chain if r["ce_iv"] > 0 or r["pe_iv"] > 0]
        valid.sort(key=lambda x: x["strike"])

        if len(valid) > strike_count:
            mid = len(valid) // 2
            half = strike_count // 2
            valid = valid[max(0, mid - half) : mid + half]

        if valid:
            seen_expiries.append(expiry)

        for r in valid:
            all_points.append(
                IVSurfacePoint(
                    strike=r["strike"],
                    expiry_date=expiry,
                    dte=round(dte, 2),
                    ce_iv=r["ce_iv"],
                    pe_iv=r["pe_iv"],
                )
            )
            seen_strikes.add(r["strike"])

    response = IVSurfaceResponse(
        underlying=underlying,
        points=all_points,
        strikes=sorted(seen_strikes),
        expiries=seen_expiries,
    )

    if redis:
        try:
            await redis.set(cache_key, response.model_dump_json(), ex=_SURFACE_TTL)
        except Exception:
            pass

    return response
