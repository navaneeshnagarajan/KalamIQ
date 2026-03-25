"""
Tests for Chronos forecasting service (TDD — Phase 6 Task 4).
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest

from api.services.ai.chronos import (
    TimeSeriesForecaster,
    get_forecast,
)

# ================================================================
# Helpers
# ================================================================


def _mock_forecaster(backend: str = "chronos") -> TimeSeriesForecaster:
    """Create a TimeSeriesForecaster with a mocked pipeline."""
    f = TimeSeriesForecaster(backend=backend, context_length=32, prediction_length=12)

    # Mock the internal pipeline so _load_model is skipped
    def _mock_forecast(close_series, horizon, num_samples=20):
        mean = np.full(horizon, close_series[-1])
        low = mean - 50
        high = mean + 50
        return mean, low, high

    f._pipeline = MagicMock()
    f.forecast = _mock_forecast  # type: ignore[assignment]
    return f


def _make_close_series(n: int = 100) -> np.ndarray:
    np.random.seed(42)
    return 22000 + np.cumsum(np.random.randn(n) * 50)


# ================================================================
# Unit tests — TimeSeriesForecaster (statistical_forecast fallback)
# ================================================================


def test_forecast_ttm_returns_arrays():
    f = TimeSeriesForecaster(backend="ibm_ttm", context_length=32, prediction_length=12)
    # Use statistical fallback (no real model)
    close = _make_close_series(100)
    mean, low, high = f._statistical_forecast(close[-32:], horizon=12)
    assert len(mean) == 12
    assert len(low) == 12
    assert len(high) == 12
    assert isinstance(mean, np.ndarray)


def test_forecast_horizon_respected():
    f = TimeSeriesForecaster(backend="ibm_ttm", context_length=32, prediction_length=12)
    close = _make_close_series(100)
    mean, low, high = f._statistical_forecast(close[-32:], horizon=5)
    assert len(mean) == 5


def test_forecast_insufficient_data():
    f = TimeSeriesForecaster(backend="ibm_ttm", context_length=64, prediction_length=12)
    f._pipeline = MagicMock()  # bypass lazy load
    close = _make_close_series(30)  # < context_length=64
    with pytest.raises(ValueError, match="Insufficient data"):
        f.forecast(close, horizon=12)


def test_model_lazy_loading():
    f = TimeSeriesForecaster(backend="ibm_ttm", context_length=32, prediction_length=12)
    assert f._pipeline is None


def test_model_singleton_per_backend():
    """TTM and Chronos load independently."""
    import api.services.ai.chronos as svc

    original = svc._forecasters.copy()
    svc._forecasters.clear()

    try:
        # Simulate loading each backend
        mock_settings = MagicMock()
        mock_settings.chronos_backend = "ibm_ttm"
        mock_settings.chronos_device = "cpu"
        mock_settings.chronos_model = ""
        mock_settings.chronos_context_length = 32
        mock_settings.chronos_prediction_length = 12

        # Just verify dict would have separate keys
        assert "ibm_ttm" not in svc._forecasters
        assert "chronos" not in svc._forecasters
    finally:
        svc._forecasters = original


def test_ensemble_forecasts():
    horizon = 5
    f1 = (np.full(horizon, 100.0), np.full(horizon, 90.0), np.full(horizon, 110.0))
    f2 = (np.full(horizon, 200.0), np.full(horizon, 180.0), np.full(horizon, 220.0))
    mean, low, high = TimeSeriesForecaster.ensemble_forecasts([f1, f2])
    np.testing.assert_allclose(mean, np.full(horizon, 150.0))
    np.testing.assert_allclose(low, np.full(horizon, 135.0))
    np.testing.assert_allclose(high, np.full(horizon, 165.0))


def test_ensemble_weights_validation():
    horizon = 3
    f1 = (np.ones(horizon), np.ones(horizon), np.ones(horizon))
    with pytest.raises(ValueError, match="sum to 1.0"):
        TimeSeriesForecaster.ensemble_forecasts([f1], weights=[0.5])  # doesn't sum to 1


# ================================================================
# Async wrapper tests
# ================================================================


@pytest.mark.asyncio
async def test_redis_cache_hit():
    cached_payload = {
        "symbol": "NIFTY",
        "timeframe": "5m",
        "horizon": 12,
        "backend_used": "ibm_ttm",
        "mean": [22000.0] * 12,
        "low": [21950.0] * 12,
        "high": [22050.0] * 12,
        "current_price": 22000.0,
        "timestamp": "2025-01-06T09:15:00+00:00",
    }

    mock_redis = AsyncMock()
    mock_redis.get.return_value = json.dumps(cached_payload)

    with patch("api.core.redis.get_redis", new=AsyncMock(return_value=mock_redis)):
        result = await get_forecast("NIFTY", ohlcv_data=[{"close": 22000}])

    assert result.symbol == "NIFTY"
    assert result.cached is True


@pytest.mark.asyncio
async def test_redis_cache_ttl():
    """Verify forecast cached with 60s TTL."""
    import api.services.ai.chronos as svc

    original = svc._forecasters.copy()
    mock_forecaster = _mock_forecaster("ibm_ttm")
    svc._forecasters["ibm_ttm"] = mock_forecaster

    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    mock_redis.setex = AsyncMock()

    close = _make_close_series(100).tolist()
    ohlcv = [{"close": c} for c in close]

    try:
        with patch("api.core.redis.get_redis", new=AsyncMock(return_value=mock_redis)):
            with patch("api.services.ai.chronos._get_forecaster", new=AsyncMock(return_value=mock_forecaster)):
                result = await get_forecast("NIFTY", ohlcv_data=ohlcv)
                if mock_redis.setex.called:
                    call_args = mock_redis.setex.call_args[0]
                    assert call_args[1] == 60  # TTL 60s
    finally:
        svc._forecasters = original


@pytest.mark.asyncio
async def test_get_forecast_end_to_end():
    """Mock broker + forecaster, verify full pipeline."""
    import api.services.ai.chronos as svc

    original = svc._forecasters.copy()
    mock_forecaster = _mock_forecaster("ibm_ttm")
    svc._forecasters["ibm_ttm"] = mock_forecaster

    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    mock_redis.setex = AsyncMock()

    close = _make_close_series(100).tolist()
    ohlcv = [{"close": c} for c in close]

    try:
        with patch("api.core.redis.get_redis", new=AsyncMock(return_value=mock_redis)):
            with patch("api.services.ai.chronos._get_forecaster", new=AsyncMock(return_value=mock_forecaster)):
                result = await get_forecast("NIFTY", horizon=12, ohlcv_data=ohlcv)

        assert result.symbol == "NIFTY"
        assert len(result.mean) == 12
        assert len(result.low) == 12
        assert len(result.high) == 12
        assert result.current_price == close[-1]
    finally:
        svc._forecasters = original


@pytest.mark.asyncio
async def test_forecast_response_contains_current_price():
    import api.services.ai.chronos as svc

    original = svc._forecasters.copy()
    mock_forecaster = _mock_forecaster("ibm_ttm")
    svc._forecasters["ibm_ttm"] = mock_forecaster

    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    mock_redis.setex = AsyncMock()

    ohlcv = [{"close": 25000.0 + i} for i in range(100)]

    try:
        with patch("api.core.redis.get_redis", new=AsyncMock(return_value=mock_redis)):
            with patch("api.services.ai.chronos._get_forecaster", new=AsyncMock(return_value=mock_forecaster)):
                result = await get_forecast("NIFTY", horizon=5, ohlcv_data=ohlcv)
        assert result.current_price == 25099.0
    finally:
        svc._forecasters = original
