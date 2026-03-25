"""
Tests for api/services/analytics/iv_surface.py (Task 4, TDD).
"""

from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from api.models.analytics import IVSmileResponse, IVSurfaceResponse
from api.services.analytics.iv_surface import (
    fetch_chain_iv,
    iv_smile_data,
    iv_surface_data,
)


def _future_expiry(days: int = 30) -> str:
    return (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")


def _make_mock_chain(strikes: list[float], expiry: str) -> list[dict]:
    """Build a synthetic option chain for testing."""
    chain = []
    spot = 24000.0
    for strike in strikes:
        chain.append(
            {
                "strikePrice": strike,
                "expiryDate": expiry,
                "CE": {
                    "lastPrice": max(spot - strike, 50) + 200,
                    "openInterest": 10000,
                    "impliedVolatility": 15.0,
                },
                "PE": {
                    "lastPrice": max(strike - spot, 50) + 200,
                    "openInterest": 8000,
                    "impliedVolatility": 16.0,
                },
            }
        )
    return chain


def _make_mock_broker(chain_data: list[dict]) -> AsyncMock:
    broker = AsyncMock()
    broker.get_option_chain = AsyncMock(return_value={"data": chain_data})
    return broker


# ---------------------------------------------------------------------------
# fetch_chain_iv
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_chain_iv_returns_list():
    expiry = _future_expiry(30)
    strikes = [23500 + i * 100 for i in range(10)]
    chain = _make_mock_chain(strikes, expiry)
    broker = _make_mock_broker(chain)

    result = await fetch_chain_iv("NIFTY", expiry, broker)
    assert isinstance(result, list)
    assert len(result) > 0


@pytest.mark.asyncio
async def test_fetch_chain_iv_has_required_columns():
    expiry = _future_expiry(30)
    strikes = [23500, 24000, 24500]
    chain = _make_mock_chain(strikes, expiry)
    broker = _make_mock_broker(chain)

    result = await fetch_chain_iv("NIFTY", expiry, broker)
    for row in result:
        assert "strike" in row
        assert "ce_iv" in row
        assert "pe_iv" in row


@pytest.mark.asyncio
async def test_fetch_chain_iv_empty_chain():
    broker = _make_mock_broker([])
    result = await fetch_chain_iv("NIFTY", _future_expiry(30), broker)
    assert result == []


@pytest.mark.asyncio
async def test_fetch_chain_iv_broker_error_returns_empty():
    broker = AsyncMock()
    broker.get_option_chain = AsyncMock(side_effect=Exception("Broker unavailable"))
    result = await fetch_chain_iv("NIFTY", _future_expiry(30), broker)
    assert result == []


# ---------------------------------------------------------------------------
# iv_smile_data
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_iv_smile_data_structure():
    expiry = _future_expiry(30)
    strikes = [23500 + i * 100 for i in range(10)]
    chain = _make_mock_chain(strikes, expiry)
    broker = _make_mock_broker(chain)

    result = await iv_smile_data("NIFTY", expiry, broker, strike_count=10)
    assert isinstance(result, IVSmileResponse)
    assert result.underlying == "NIFTY"
    assert result.expiry_date == expiry
    assert result.dte >= 0
    assert len(result.strikes) > 0
    assert len(result.ce_ivs) == len(result.strikes)
    assert len(result.pe_ivs) == len(result.strikes)


@pytest.mark.asyncio
async def test_iv_smile_data_filters_zero_iv():
    """Strikes with zero IV AND zero LTP (no data) should be excluded."""
    expiry = _future_expiry(30)
    # Strike 23000 has zero IV and zero LTP — no data at all
    chain = [
        {
            "strikePrice": 23000,
            "expiryDate": expiry,
            "CE": {"lastPrice": 0.0, "openInterest": 0, "impliedVolatility": 0.0},
            "PE": {"lastPrice": 0.0, "openInterest": 0, "impliedVolatility": 0.0},
        },
        {
            "strikePrice": 24000,
            "expiryDate": expiry,
            "CE": {"lastPrice": 500, "openInterest": 10000, "impliedVolatility": 15.0},
            "PE": {"lastPrice": 480, "openInterest": 8000, "impliedVolatility": 16.0},
        },
    ]
    broker = _make_mock_broker(chain)

    result = await iv_smile_data("NIFTY", expiry, broker, strike_count=20)
    # Only the 24000 strike has non-zero IV
    assert 23000.0 not in result.strikes


@pytest.mark.asyncio
async def test_iv_smile_data_empty_chain():
    broker = _make_mock_broker([])
    result = await iv_smile_data("NIFTY", _future_expiry(30), broker, strike_count=20)
    assert result.strikes == []
    assert result.ce_ivs == []
    assert result.pe_ivs == []


# ---------------------------------------------------------------------------
# iv_surface_data
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_iv_surface_data_multiple_expiries():
    expiry1 = _future_expiry(7)
    expiry2 = _future_expiry(30)
    strikes = [23500 + i * 100 for i in range(5)]

    broker = AsyncMock()
    broker.get_option_chain = AsyncMock(
        side_effect=lambda underlying, expiry: {"data": _make_mock_chain(strikes, expiry)}
    )

    result = await iv_surface_data("NIFTY", [expiry1, expiry2], broker, strike_count=5)
    assert isinstance(result, IVSurfaceResponse)
    assert result.underlying == "NIFTY"
    assert len(result.points) > 0
    assert expiry1 in result.expiries or expiry2 in result.expiries


@pytest.mark.asyncio
async def test_iv_surface_data_no_data():
    broker = AsyncMock()
    broker.get_option_chain = AsyncMock(return_value={"data": []})

    result = await iv_surface_data("NIFTY", [_future_expiry(30)], broker, strike_count=20)
    assert isinstance(result, IVSurfaceResponse)
    assert result.points == []


@pytest.mark.asyncio
async def test_iv_surface_data_point_structure():
    expiry = _future_expiry(30)
    strikes = [23500, 24000, 24500]
    chain = _make_mock_chain(strikes, expiry)
    broker = _make_mock_broker(chain)

    result = await iv_surface_data("NIFTY", [expiry], broker, strike_count=5)
    if result.points:
        pt = result.points[0]
        assert hasattr(pt, "strike")
        assert hasattr(pt, "expiry_date")
        assert hasattr(pt, "dte")
        assert hasattr(pt, "ce_iv")
        assert hasattr(pt, "pe_iv")


@pytest.mark.asyncio
async def test_iv_surface_redis_cache_miss_then_hit():
    """First call computes; second call returns cached result."""
    expiry = _future_expiry(30)
    strikes = [23500, 24000, 24500]
    chain = _make_mock_chain(strikes, expiry)
    broker = _make_mock_broker(chain)

    # Use a fake redis that stores in memory
    cache: dict = {}

    class FakeRedis:
        async def get(self, key):
            return cache.get(key)

        async def set(self, key, value, ex=None):
            cache[key] = value

    with patch("api.services.analytics.iv_surface.get_redis", return_value=FakeRedis()):
        result1 = await iv_surface_data("NIFTY", [expiry], broker, strike_count=5)
        # broker should be called once
        call_count_after_first = broker.get_option_chain.call_count

        result2 = await iv_surface_data("NIFTY", [expiry], broker, strike_count=5)
        # broker should NOT be called again (cache hit)
        assert broker.get_option_chain.call_count == call_count_after_first

    assert result1.underlying == result2.underlying
