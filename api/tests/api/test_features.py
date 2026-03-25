"""
Tests for feature engineering service (TDD — Phase 6 Task 2).
"""

from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from api.services.ai.features import (
    MIN_BARS,
    FeatureEngineer,
    compute_features,
)

# ================================================================
# Helpers
# ================================================================


def _make_df(n: int = 300, with_options: bool = False) -> pd.DataFrame:
    """Generate synthetic OHLCV DataFrame with DatetimeIndex."""
    base_ts = datetime(2025, 1, 6, 9, 15, tzinfo=UTC)
    idx = [base_ts + timedelta(minutes=i * 5) for i in range(n)]
    np.random.seed(42)
    close = 22000 + np.cumsum(np.random.randn(n) * 50)
    data = {
        "open": close + np.random.randn(n) * 10,
        "high": close + np.abs(np.random.randn(n) * 20),
        "low": close - np.abs(np.random.randn(n) * 20),
        "close": close,
        "volume": np.random.randint(1000, 50000, n).astype(float),
    }
    if with_options:
        data["iv"] = 0.2 + np.random.rand(n) * 0.1
        data["oi"] = 100000 + np.random.randint(-5000, 5000, n).astype(float)
        data["spot"] = close
        data["strike"] = 22000.0
    return pd.DataFrame(data, index=pd.DatetimeIndex(idx, tz=UTC))


def _make_ohlcv_list(n: int = 300) -> list[dict]:
    df = _make_df(n)
    df = df.reset_index()
    df = df.rename(columns={"index": "timestamp"})
    df["timestamp"] = df["timestamp"].astype(str)
    return df.to_dict(orient="records")


# ================================================================
# Price feature tests
# ================================================================


def test_price_features_returns_columns():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng._compute_price_features(df)
    expected_cols = [
        "ret_1",
        "ret_5",
        "ret_15",
        "ret_60",
        "dist_sma_9",
        "dist_sma_21",
        "dist_sma_50",
        "dist_sma_200",
        "bb_pct_b",
        "dist_high",
        "dist_low",
    ]
    for col in expected_cols:
        assert col in out.columns, f"Missing column: {col}"


def test_price_features_sma_values():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng._compute_price_features(df)
    # dist_sma_9 should be ~0 when close ≈ SMA9 — verify it's a finite float
    last = out["dist_sma_9"].iloc[-1]
    assert np.isfinite(last)
    # dist_sma_9 = close/sma9 - 1; if close==sma9, should be 0
    # Spot check: compute manually for last row
    sma9 = df["close"].rolling(9).mean().iloc[-1]
    expected = df["close"].iloc[-1] / (sma9 + 1e-8) - 1.0
    assert abs(last - expected) < 1e-6


# ================================================================
# Momentum feature tests
# ================================================================


def test_momentum_rsi_range():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng._compute_momentum_features(df)
    rsi = out["rsi_14"].dropna()
    assert (rsi >= 0).all() and (rsi <= 100).all()


def test_momentum_macd_sign():
    eng = FeatureEngineer()
    # Construct strictly rising series so EMA-12 > EMA-26
    idx = pd.date_range("2025-01-06 09:15", periods=300, freq="5min", tz="UTC")
    close = pd.Series(np.linspace(1000, 2000, 300), index=idx)
    df = pd.DataFrame(
        {
            "open": close,
            "high": close + 1,
            "low": close - 1,
            "close": close,
            "volume": np.ones(300) * 1000,
        }
    )
    out = eng._compute_momentum_features(df)
    # For a monotonically increasing series, MACD > 0 (EMA12 > EMA26)
    assert out["macd"].iloc[-1] > 0


# ================================================================
# Volume feature tests
# ================================================================


def test_volume_relative_vol():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng._compute_volume_features(df)
    # When volume equals the 20-bar average, rel_vol should be ~1.0
    # Use the exact vol_sma_20 to construct a test scenario
    rel_vol = out["rel_vol_20"].dropna()
    assert (rel_vol >= 0).all()  # rel_vol is always non-negative


# ================================================================
# Options feature tests
# ================================================================


def test_options_features_missing_columns():
    eng = FeatureEngineer()
    df = _make_df(with_options=False)
    out = eng._compute_options_features(df)
    # Without oi/iv/spot/strike, result should be empty DataFrame
    assert out.empty or len(out.columns) == 0


def test_options_iv_rank_range():
    eng = FeatureEngineer()
    df = _make_df(n=300, with_options=True)
    out = eng._compute_options_features(df)
    iv_rank = out["iv_rank"].dropna()
    assert (iv_rank >= 0).all() and (iv_rank <= 1).all()


# ================================================================
# Temporal feature tests
# ================================================================


def test_temporal_features_cyclic():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng._compute_temporal_features(df)
    for col in ("time_sin", "time_cos", "day_sin", "day_cos"):
        vals = out[col].dropna()
        assert (vals >= -1.0 - 1e-9).all() and (vals <= 1.0 + 1e-9).all()


def test_temporal_features_market_open():
    eng = FeatureEngineer()
    # Create a single row at exactly 9:15 AM
    idx = pd.DatetimeIndex(["2025-01-06 09:15:00+00:00"])
    df = pd.DataFrame(
        {
            "open": [22000],
            "high": [22010],
            "low": [21990],
            "close": [22000],
            "volume": [5000],
        },
        index=idx,
    )
    out = eng._compute_temporal_features(df)
    assert out["min_from_open"].iloc[0] == 0


# ================================================================
# process() tests
# ================================================================


def test_process_no_nans():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng.process(df)
    assert not out.isnull().any().any()


def test_process_no_infs():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng.process(df)
    assert not np.isinf(out.values).any()


def test_process_minimum_bars():
    eng = FeatureEngineer()
    df = _make_df(n=MIN_BARS - 1)
    with pytest.raises(ValueError, match="Insufficient data"):
        eng.process(df)


def test_process_feature_count():
    eng = FeatureEngineer()
    df = _make_df()
    out = eng.process(df)
    # Without options columns:
    # 4 returns + 4 dist_sma + bb + dist_high + dist_low = 11 price
    # + 4 momentum + 4 volume + 5 temporal = 24 columns minimum
    assert len(out.columns) >= 24


# ================================================================
# Async wrapper tests
# ================================================================


@pytest.mark.asyncio
async def test_async_compute_features():
    ohlcv = _make_ohlcv_list(300)
    result = await compute_features(ohlcv, "NIFTY", "5m")
    assert result.symbol == "NIFTY"
    assert result.timeframe == "5m"
    assert result.feature_count > 0
    assert len(result.features) == result.feature_count
    assert result.timestamp


@pytest.mark.asyncio
async def test_async_compute_features_insufficient_bars():
    ohlcv = _make_ohlcv_list(MIN_BARS - 1)
    with pytest.raises(ValueError, match="Insufficient data"):
        await compute_features(ohlcv, "NIFTY", "5m")
