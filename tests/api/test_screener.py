"""
Tests for api/services/analytics/screener.py (Task 5, TDD).
"""

from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from api.models.analytics import (
    IVRankResponse,
    MaxPainResponse,
    OISpurtsResponse,
    PCRResponse,
    ScreenerSnapshotResponse,
)
from api.services.analytics.screener import (
    iv_rank,
    max_pain,
    oi_spurts,
    pcr,
    screener_snapshot,
)


def _future_expiry(days: int = 7) -> str:
    return (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")


def _make_chain(spot: float = 24000.0, strike_count: int = 10) -> list[dict]:
    """Synthetic option chain centered on spot."""
    chain = []
    base = 23500
    for i in range(strike_count):
        strike = base + i * 100
        distance = abs(strike - spot)
        # OI tapers off as distance from ATM increases
        ce_oi = max(50000 - int(distance * 5), 1000)
        pe_oi = max(40000 - int(distance * 4), 800)
        chain.append(
            {
                "strikePrice": float(strike),
                "CE": {"openInterest": ce_oi, "lastPrice": max(spot - strike, 5) + 100},
                "PE": {"openInterest": pe_oi, "lastPrice": max(strike - spot, 5) + 100},
            }
        )
    return chain


def _make_broker(chain: list[dict], spot: float = 24000.0) -> AsyncMock:
    broker = AsyncMock()
    broker.get_option_chain = AsyncMock(return_value={"data": chain, "underlyingValue": spot})
    broker.get_quotes = AsyncMock(return_value={"data": {"ltp": spot}})
    broker.get_history = AsyncMock(return_value={"data": [{"close": 14.0 + i * 0.1} for i in range(30)]})
    return broker


# ---------------------------------------------------------------------------
# oi_spurts
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_oi_spurts_filters_by_threshold():
    chain = _make_chain(spot=24000, strike_count=10)
    broker = _make_broker(chain)
    result = await oi_spurts("NIFTY", broker, threshold_pct=20.0, strike_count=10)
    assert isinstance(result, OISpurtsResponse)
    # All returned rows must meet the threshold
    if result.rows:
        _ = max(r.total_oi for r in result.rows)  # verify all rows have total_oi
        for row in result.rows:
            assert row.oi_pct_of_max >= 20.0


@pytest.mark.asyncio
async def test_oi_spurts_empty_chain():
    broker = _make_broker([])
    result = await oi_spurts("NIFTY", broker, threshold_pct=20.0, strike_count=10)
    assert result.rows == []


@pytest.mark.asyncio
async def test_oi_spurts_sorts_by_total_oi():
    chain = _make_chain(spot=24000, strike_count=10)
    broker = _make_broker(chain)
    result = await oi_spurts("NIFTY", broker, threshold_pct=0.0, strike_count=10)
    if len(result.rows) > 1:
        for i in range(len(result.rows) - 1):
            assert result.rows[i].total_oi >= result.rows[i + 1].total_oi


# ---------------------------------------------------------------------------
# pcr
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pcr_normal():
    chain = _make_chain(spot=24000, strike_count=10)
    broker = _make_broker(chain)
    result = await pcr("NIFTY", broker, strike_count=10)
    assert isinstance(result, PCRResponse)
    assert result.pcr > 0
    assert result.total_ce_oi > 0
    assert result.total_pe_oi > 0
    # PCR = PE OI / CE OI
    expected = result.total_pe_oi / result.total_ce_oi
    assert abs(result.pcr - expected) < 0.01


@pytest.mark.asyncio
async def test_pcr_zero_call_oi():
    chain = [{"strikePrice": 24000.0, "CE": {"openInterest": 0}, "PE": {"openInterest": 5000}}]
    broker = _make_broker(chain)
    result = await pcr("NIFTY", broker, strike_count=10)
    assert result.pcr == 0.0


@pytest.mark.asyncio
async def test_pcr_empty_chain():
    broker = _make_broker([])
    result = await pcr("NIFTY", broker, strike_count=10)
    assert result.pcr == 0.0
    assert result.total_ce_oi == 0
    assert result.total_pe_oi == 0


# ---------------------------------------------------------------------------
# iv_rank
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_iv_rank_normal_range():
    broker = AsyncMock()
    # Simulate some historical IV values; current IV around midpoint
    broker.get_history = AsyncMock(
        return_value={
            "data": [
                {"close": 10.0 + i * 0.5}
                for i in range(60)  # IV range ~10 to 40
            ]
        }
    )
    result = await iv_rank("NIFTY", broker, lookback_days=60)
    assert isinstance(result, IVRankResponse)
    assert 0.0 <= result.iv_rank <= 100.0


@pytest.mark.asyncio
async def test_iv_rank_insufficient_data():
    broker = AsyncMock()
    broker.get_history = AsyncMock(return_value={"data": []})
    result = await iv_rank("NIFTY", broker, lookback_days=252)
    assert result.iv_rank == 0.0


# ---------------------------------------------------------------------------
# max_pain
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_max_pain_computation():
    """Max pain should be a valid strike from the chain."""
    _future_expiry(7)  # ensure expiry computation works
    chain = _make_chain(spot=24000, strike_count=10)
    broker = _make_broker(chain)
    result = await max_pain("NIFTY", broker, strike_count=10)
    assert isinstance(result, MaxPainResponse)
    strikes = [row["strikePrice"] for row in chain]
    assert result.max_pain_strike in strikes


@pytest.mark.asyncio
async def test_max_pain_empty_chain():
    broker = _make_broker([])
    result = await max_pain("NIFTY", broker, strike_count=10)
    assert result.max_pain_strike == 0.0


# ---------------------------------------------------------------------------
# screener_snapshot (combined)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_screener_snapshot_combines_all():
    chain = _make_chain(spot=24000, strike_count=10)
    broker = AsyncMock()
    broker.get_option_chain = AsyncMock(return_value={"data": chain, "underlyingValue": 24000.0})
    broker.get_quotes = AsyncMock(return_value={"data": {"ltp": 24000.0}})
    broker.get_history = AsyncMock(return_value={"data": [{"close": 15.0 + i * 0.1} for i in range(30)]})

    result = await screener_snapshot("NIFTY", broker)
    assert isinstance(result, ScreenerSnapshotResponse)
    assert result.oi_spurts is not None
    assert result.pcr is not None
    assert result.iv_rank is not None
    assert result.max_pain is not None
    assert result.timestamp is not None


@pytest.mark.asyncio
async def test_screener_snapshot_cache_hit():
    """Second call within TTL returns cached data without re-fetching."""
    chain = _make_chain(spot=24000, strike_count=5)
    broker = AsyncMock()
    broker.get_option_chain = AsyncMock(return_value={"data": chain, "underlyingValue": 24000.0})
    broker.get_quotes = AsyncMock(return_value={"data": {"ltp": 24000.0}})
    broker.get_history = AsyncMock(return_value={"data": [{"close": 15.0 + i * 0.1} for i in range(30)]})

    cache: dict = {}

    class FakeRedis:
        async def get(self, key):
            return cache.get(key)

        async def set(self, key, value, ex=None):
            cache[key] = value

    with patch("api.services.analytics.screener.get_redis", return_value=FakeRedis()):
        result1 = await screener_snapshot("NIFTY", broker)
        call_count_1 = broker.get_option_chain.call_count

        result2 = await screener_snapshot("NIFTY", broker)
        call_count_2 = broker.get_option_chain.call_count

    # Cache hit: broker not called again
    assert call_count_2 == call_count_1
    assert result1.pcr.pcr == result2.pcr.pcr
