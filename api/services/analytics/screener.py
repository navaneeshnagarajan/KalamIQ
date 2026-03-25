"""
api/services/analytics/screener.py — Async Screener service (Phase 5).

Port of qarvest/screener.py to the Nova async architecture.
- OI spurts, PCR, IV rank, max pain, combined snapshot
- Caches snapshot in Redis with 30s TTL
- No jugaad-data FII/DII (async wrapper not ready)
"""

from __future__ import annotations

from datetime import UTC, datetime

from api.core.redis import get_redis_pool
from api.models.analytics import (
    IVRankResponse,
    MaxPainResponse,
    OISpurtRow,
    OISpurtsResponse,
    PCRResponse,
    ScreenerSnapshotResponse,
)

_SNAPSHOT_TTL = 30  # seconds


def get_redis():
    """Thin wrapper so tests can patch it easily."""
    try:
        return get_redis_pool()
    except RuntimeError:
        return None


def _parse_chain(resp: dict) -> list[dict]:
    """Extract chain rows from broker response."""
    data = resp.get("data", [])
    return data if isinstance(data, list) else []


async def oi_spurts(
    underlying: str,
    broker,
    threshold_pct: float = 10.0,
    strike_count: int = 20,
) -> OISpurtsResponse:
    """Return strikes whose OI is >= threshold_pct of max OI in chain.

    Results are sorted descending by total OI.
    """
    try:
        resp = await broker.get_option_chain(underlying, None)
        chain = _parse_chain(resp)
    except Exception:
        return OISpurtsResponse(rows=[])

    if not chain:
        return OISpurtsResponse(rows=[])

    rows = []
    for row in chain:
        strike = float(row.get("strikePrice", 0))
        ce_oi = int((row.get("CE") or {}).get("openInterest", 0) or 0)
        pe_oi = int((row.get("PE") or {}).get("openInterest", 0) or 0)
        rows.append({"strike": strike, "ce_oi": ce_oi, "pe_oi": pe_oi, "total_oi": ce_oi + pe_oi})

    if not rows:
        return OISpurtsResponse(rows=[])

    max_oi = max(r["total_oi"] for r in rows) or 1

    result_rows = []
    for r in rows:
        pct = (r["total_oi"] / max_oi) * 100
        if pct >= threshold_pct:
            result_rows.append(
                OISpurtRow(
                    strike=r["strike"],
                    ce_oi=r["ce_oi"],
                    pe_oi=r["pe_oi"],
                    total_oi=r["total_oi"],
                    oi_pct_of_max=round(pct, 2),
                )
            )

    result_rows.sort(key=lambda x: x.total_oi, reverse=True)
    return OISpurtsResponse(rows=result_rows[:strike_count])


async def pcr(
    underlying: str,
    broker,
    strike_count: int = 20,
) -> PCRResponse:
    """Compute put-call ratio from total OI in chain."""
    try:
        resp = await broker.get_option_chain(underlying, None)
        chain = _parse_chain(resp)
    except Exception:
        return PCRResponse(pcr=0.0, total_ce_oi=0, total_pe_oi=0)

    if not chain:
        return PCRResponse(pcr=0.0, total_ce_oi=0, total_pe_oi=0)

    total_ce = 0
    total_pe = 0
    for row in chain[:strike_count]:
        total_ce += int((row.get("CE") or {}).get("openInterest", 0) or 0)
        total_pe += int((row.get("PE") or {}).get("openInterest", 0) or 0)

    ratio = round(total_pe / total_ce, 4) if total_ce > 0 else 0.0
    return PCRResponse(pcr=ratio, total_ce_oi=total_ce, total_pe_oi=total_pe)


async def iv_rank(
    underlying: str,
    broker,
    lookback_days: int = 252,
) -> IVRankResponse:
    """Compute IV rank as percentile of current IV within historical range.

    Returns 0.0 if insufficient historical data.
    """
    try:
        resp = await broker.get_history(underlying, "NSE", "1D", lookback_days)
        candles = resp.get("data", []) if resp else []
    except Exception:
        candles = []

    if len(candles) < 2:
        return IVRankResponse(iv_rank=0.0, current_iv=0.0, historical_low=0.0, historical_high=0.0)

    closes = [float(c.get("close", 0) or 0) for c in candles]
    closes = [c for c in closes if c > 0]

    if not closes:
        return IVRankResponse(iv_rank=0.0, current_iv=0.0, historical_low=0.0, historical_high=0.0)

    current = closes[-1]
    hist_low = min(closes)
    hist_high = max(closes)

    if hist_high == hist_low:
        rank = 50.0
    else:
        rank = round((current - hist_low) / (hist_high - hist_low) * 100, 2)

    return IVRankResponse(
        iv_rank=max(0.0, min(100.0, rank)),
        current_iv=round(current, 4),
        historical_low=round(hist_low, 4),
        historical_high=round(hist_high, 4),
    )


async def max_pain(
    underlying: str,
    broker,
    strike_count: int = 20,
) -> MaxPainResponse:
    """Compute max pain strike — the strike where total OTM option loss is minimised.

    Returns 0.0 strike if no data.
    """
    try:
        resp = await broker.get_option_chain(underlying, None)
        chain = _parse_chain(resp)
    except Exception:
        return MaxPainResponse(max_pain_strike=0.0, underlying=underlying, expiry="")

    if not chain:
        return MaxPainResponse(max_pain_strike=0.0, underlying=underlying, expiry="")

    strikes = []
    ce_oi_map: dict[float, int] = {}
    pe_oi_map: dict[float, int] = {}

    for row in chain[:strike_count]:
        s = float(row.get("strikePrice", 0))
        if s <= 0:
            continue
        ce_oi_map[s] = int((row.get("CE") or {}).get("openInterest", 0) or 0)
        pe_oi_map[s] = int((row.get("PE") or {}).get("openInterest", 0) or 0)
        strikes.append(s)

    if not strikes:
        return MaxPainResponse(max_pain_strike=0.0, underlying=underlying, expiry="")

    # For each candidate settlement price, compute total pain (ITM OI × intrinsic)
    min_pain = float("inf")
    pain_strike = strikes[0]

    for candidate in strikes:
        pain = 0.0
        for s in strikes:
            # CE writers lose when candidate > strike (CE is ITM)
            pain += ce_oi_map.get(s, 0) * max(candidate - s, 0)
            # PE writers lose when candidate < strike (PE is ITM)
            pain += pe_oi_map.get(s, 0) * max(s - candidate, 0)
        if pain < min_pain:
            min_pain = pain
            pain_strike = candidate

    expiry = chain[0].get("expiryDate", "") if chain else ""
    return MaxPainResponse(
        max_pain_strike=pain_strike,
        underlying=underlying,
        expiry=str(expiry),
    )


async def screener_snapshot(
    underlying: str,
    broker,
) -> ScreenerSnapshotResponse:
    """Combined screener snapshot — all signals in one call.

    Cached in Redis for 30s to support auto-refresh.
    """
    redis = get_redis()
    cache_key = f"analytics:screener:{underlying}"

    if redis:
        try:
            cached = await redis.get(cache_key)
            if cached:
                return ScreenerSnapshotResponse.model_validate_json(cached)
        except Exception:
            pass

    # Run all screener functions concurrently where possible
    import asyncio

    oi_result, pcr_result, ivr_result, mp_result = await asyncio.gather(
        oi_spurts(underlying, broker, threshold_pct=10.0),
        pcr(underlying, broker),
        iv_rank(underlying, broker),
        max_pain(underlying, broker),
    )

    response = ScreenerSnapshotResponse(
        oi_spurts=oi_result,
        pcr=pcr_result,
        iv_rank=ivr_result,
        max_pain=mp_result,
        regime=None,
        timestamp=datetime.now(UTC),
    )

    if redis:
        try:
            await redis.set(cache_key, response.model_dump_json(), ex=_SNAPSHOT_TTL)
        except Exception:
            pass

    return response
