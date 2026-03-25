"""
Async Feature Engineering Service (Phase 6).

Ports zeptiq/features.py to async architecture.
- All computation is CPU-bound (pandas/numpy), runs sync inside asyncio.to_thread()
- Accepts OHLCV data as list of dicts (from Phase 2 broker or DuckDB)
- Returns FeatureResponse with latest bar's features + full DataFrame for training
"""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd

from api.models.ai import FeatureResponse

logger = logging.getLogger(__name__)

# Minimum bars for reliable feature computation (SMA-200 needs 200 bars)
MIN_BARS = 200


class FeatureEngineer:
    """
    Constructs 35+ features for LightGBM signal generation from OHLCV and options data.

    Price features (14): returns, SMAs, EMAs, Bollinger %B, high/low distance
    Momentum features (4): RSI-14, MACD, MACD signal, MACD histogram
    Volume features (4): vol SMA, relative vol, rolling VWAP, dist from VWAP
    Options features (up to 8): OI change, OI z-score, IV change, IV rank, ATM distance
    Temporal features (5): min_from_open, time_sin, time_cos, day_sin, day_cos
    """

    def _compute_price_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Returns, SMAs, EMAs, Bollinger %B, high/low distance (14 features)."""
        out = pd.DataFrame(index=df.index)

        # Returns (4)
        for window in [1, 5, 15, 60]:
            out[f"ret_{window}"] = df["close"].pct_change(window)

        # Moving averages: dist_sma only (4 features instead of SMA+EMA+dist = 12)
        for window in [9, 21, 50, 200]:
            sma = df["close"].rolling(window=window).mean()
            out[f"dist_sma_{window}"] = df["close"] / (sma + 1e-8) - 1.0

        # Bollinger Bands %B (1)
        sma20 = df["close"].rolling(20).mean()
        std20 = df["close"].rolling(20).std()
        upper = sma20 + 2 * std20
        lower = sma20 - 2 * std20
        out["bb_pct_b"] = (df["close"] - lower) / (upper - lower + 1e-8)

        # High/Low distance (2)
        out["dist_high"] = df["close"] / (df["high"].rolling(20).max() + 1e-8) - 1.0
        out["dist_low"] = df["close"] / (df["low"].rolling(20).min() + 1e-8) - 1.0

        return out

    def _compute_momentum_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """RSI-14, MACD, MACD signal, MACD histogram (4 features)."""
        out = pd.DataFrame(index=df.index)

        # RSI (14)
        delta = df["close"].diff()
        gain = delta.where(delta > 0, 0.0).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0.0)).rolling(window=14).mean()
        rs = gain / (loss + 1e-8)
        out["rsi_14"] = 100 - (100 / (1 + rs))

        # MACD (12, 26, 9)
        ema12 = df["close"].ewm(span=12, adjust=False).mean()
        ema26 = df["close"].ewm(span=26, adjust=False).mean()
        out["macd"] = ema12 - ema26
        out["macd_signal"] = out["macd"].ewm(span=9, adjust=False).mean()
        out["macd_hist"] = out["macd"] - out["macd_signal"]

        return out

    def _compute_volume_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Volume SMA, relative volume, rolling VWAP, dist from VWAP (4 features)."""
        out = pd.DataFrame(index=df.index)

        vol_sma20 = df["volume"].rolling(20).mean()
        out["vol_sma_20"] = vol_sma20
        out["rel_vol_20"] = df["volume"] / (vol_sma20 + 1e-8)

        # Rolling VWAP (20 bars)
        typ_price = (df["high"] + df["low"] + df["close"]) / 3
        rolling_vp = (typ_price * df["volume"]).rolling(20).sum()
        rolling_v = df["volume"].rolling(20).sum()
        vwap_20 = rolling_vp / (rolling_v + 1e-8)
        out["vwap_20"] = vwap_20
        out["dist_vwap"] = df["close"] / (vwap_20 + 1e-8) - 1.0

        return out

    def _compute_options_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """OI change, OI z-score, IV change, IV rank, ATM distance (up to 8 features)."""
        out = pd.DataFrame(index=df.index)

        if "oi" in df.columns:
            out["oi_change_1"] = df["oi"].pct_change(1)
            out["oi_change_5"] = df["oi"].pct_change(5)
            out["oi_change_15"] = df["oi"].pct_change(15)
            out["oi_zscore_20"] = (df["oi"] - df["oi"].rolling(20).mean()) / (df["oi"].rolling(20).std() + 1e-8)

        if "iv" in df.columns:
            out["iv_change_1"] = df["iv"].pct_change(1)
            iv_min = df["iv"].rolling(252, min_periods=20).min()
            iv_max = df["iv"].rolling(252, min_periods=20).max()
            out["iv_rank"] = (df["iv"] - iv_min) / (iv_max - iv_min + 1e-8)
            out["iv_zscore_20"] = (df["iv"] - df["iv"].rolling(20).mean()) / (df["iv"].rolling(20).std() + 1e-8)

        if "spot" in df.columns and "strike" in df.columns:
            out["atm_distance"] = df["strike"] / (df["spot"] + 1e-8) - 1.0

        return out

    def _compute_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Cyclic time-of-day, day-of-week (5 features)."""
        out = pd.DataFrame(index=df.index)

        if isinstance(df.index, pd.DatetimeIndex):
            hour = df.index.hour
            minute = df.index.minute
            day_of_week = df.index.dayofweek

            # Minutes from market open 9:15 AM IST
            min_from_open = (hour - 9) * 60 + minute - 15
            out["min_from_open"] = np.clip(min_from_open, 0, 375)

            # Cyclic time of day (375 minutes in Indian market)
            theta_time = 2 * np.pi * out["min_from_open"] / 375.0
            out["time_sin"] = np.sin(theta_time)
            out["time_cos"] = np.cos(theta_time)

            # Cyclic day of week (5 days)
            theta_day = 2 * np.pi * day_of_week / 5.0
            out["day_sin"] = np.sin(theta_day)
            out["day_cos"] = np.cos(theta_day)

        return out

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Full feature engineering pipeline.

        Raises ValueError if fewer than MIN_BARS (200) rows.
        Cleans up inf/NaN in final output.
        """
        if len(df) < MIN_BARS:
            raise ValueError(
                f"Insufficient data: {len(df)} bars. "
                f"Minimum {MIN_BARS} bars required for reliable feature computation."
            )

        df = df.copy()

        feature_groups = [
            self._compute_price_features(df),
            self._compute_momentum_features(df),
            self._compute_volume_features(df),
            self._compute_options_features(df),
            self._compute_temporal_features(df),
        ]

        df_feat = pd.concat(feature_groups, axis=1)

        # Clean up inf and NaN — ffill then bfill, then zero-fill any remaining
        df_feat = df_feat.replace([np.inf, -np.inf], np.nan)
        df_feat = df_feat.ffill().bfill()
        df_feat = df_feat.fillna(0.0)

        return df_feat


# ================================================================
# Async wrapper
# ================================================================

_engineer = FeatureEngineer()


def _ohlcv_to_dataframe(ohlcv_data: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert list of OHLCV dicts to a DataFrame with DatetimeIndex."""
    df = pd.DataFrame(ohlcv_data)

    # Normalise timestamp to DatetimeIndex
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        df = df.set_index("timestamp")
    elif "time" in df.columns:
        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        df = df.set_index("time")
    else:
        df.index = pd.to_datetime(df.index, utc=True)

    # Ensure required columns
    for col in ("open", "high", "low", "close", "volume"):
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")

    df = df.sort_index()
    return df


async def compute_features(ohlcv_data: list[dict[str, Any]], symbol: str, timeframe: str = "5m") -> FeatureResponse:
    """
    Async wrapper: converts OHLCV list to DataFrame, computes features,
    returns FeatureResponse with latest bar's features.
    """
    df = _ohlcv_to_dataframe(ohlcv_data)
    df_feat = await asyncio.to_thread(_engineer.process, df)

    latest = df_feat.iloc[-1]
    features = {col: float(val) for col, val in latest.items() if not (np.isnan(val) or np.isinf(val))}

    return FeatureResponse(
        symbol=symbol,
        timeframe=timeframe,
        feature_count=len(features),
        features=features,
        timestamp=datetime.now(UTC).isoformat(),
    )
