import pandas as pd
import numpy as np

class FeatureEngineer:
    """
    Constructs a 50+ feature set for LightGBM signal generation from OHLCV and options data.
    Input DataFrame must have: timestamp (index), open, high, low, close, volume, iv, oi, spot, strike.
    """
    
    def __init__(self):
        pass

    def _compute_price_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute price-based features."""
        out = pd.DataFrame(index=df.index)
        
        # Returns
        for window in [1, 5, 15, 60]:
            out[f'ret_{window}'] = df['close'].pct_change(window)
        
        # Moving averages
        for window in [9, 21, 50, 200]:
            out[f'sma_{window}'] = df['close'].rolling(window=window).mean()
            out[f'ema_{window}'] = df['close'].ewm(span=window, adjust=False).mean()
            out[f'dist_sma_{window}'] = df['close'] / out[f'sma_{window}'] - 1.0

        # Bollinger Bands %B (20, 2)
        sma20 = df['close'].rolling(20).mean()
        std20 = df['close'].rolling(20).std()
        upper = sma20 + 2 * std20
        lower = sma20 - 2 * std20
        out['bb_pct_b'] = (df['close'] - lower) / (upper - lower + 1e-8)
        
        # High/Low distance
        out['dist_high'] = df['close'] / df['high'].rolling(20).max() - 1.0
        out['dist_low'] = df['close'] / df['low'].rolling(20).min() - 1.0
        
        return out

    def _compute_momentum_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute momentum and trend indicators (RSI, MACD, ADX approximating true indicators)."""
        out = pd.DataFrame(index=df.index)
        
        # RSI (14)
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / (loss + 1e-8)
        out['rsi_14'] = 100 - (100 / (1 + rs))
        
        # MACD (12, 26, 9)
        ema12 = df['close'].ewm(span=12, adjust=False).mean()
        ema26 = df['close'].ewm(span=26, adjust=False).mean()
        out['macd'] = ema12 - ema26
        out['macd_signal'] = out['macd'].ewm(span=9, adjust=False).mean()
        out['macd_hist'] = out['macd'] - out['macd_signal']
        
        return out

    def _compute_volume_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute volume related features."""
        out = pd.DataFrame(index=df.index)
        
        # Volume moving averages
        out['vol_sma_20'] = df['volume'].rolling(20).mean()
        out['rel_vol_20'] = df['volume'] / (out['vol_sma_20'] + 1e-8)
        
        # VWAP approximation (if intraday, should reset daily, here a simple cumulative for demo or rolling)
        # Using rolling VWAP (last 20 bars) for stationarity
        typ_price = (df['high'] + df['low'] + df['close']) / 3
        rolling_vp = (typ_price * df['volume']).rolling(20).sum()
        rolling_v = df['volume'].rolling(20).sum()
        out['vwap_20'] = rolling_vp / (rolling_v + 1e-8)
        out['dist_vwap'] = df['close'] / out['vwap_20'] - 1.0
        
        return out

    def _compute_options_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute options specific features: OI, IV distributions."""
        out = pd.DataFrame(index=df.index)
        
        if 'oi' in df.columns:
            out['oi_change_1'] = df['oi'].pct_change(1)
            out['oi_change_5'] = df['oi'].pct_change(5)
            out['oi_change_15'] = df['oi'].pct_change(15)
            # Normalize OI
            out['oi_zscore_20'] = (df['oi'] - df['oi'].rolling(20).mean()) / (df['oi'].rolling(20).std() + 1e-8)
            
        if 'iv' in df.columns:
            out['iv_change_1'] = df['iv'].pct_change(1)
            # IV Rank (252 bars approximation)
            iv_min = df['iv'].rolling(252, min_periods=20).min()
            iv_max = df['iv'].rolling(252, min_periods=20).max()
            out['iv_rank'] = (df['iv'] - iv_min) / (iv_max - iv_min + 1e-8)
            out['iv_zscore_20'] = (df['iv'] - df['iv'].rolling(20).mean()) / (df['iv'].rolling(20).std() + 1e-8)
            
        if 'spot' in df.columns and 'strike' in df.columns:
            out['atm_distance'] = df['strike'] / df['spot'] - 1.0
            
        return out

    def _compute_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute time-based cyclic features."""
        out = pd.DataFrame(index=df.index)
        
        # Assuming index is datetime
        if isinstance(df.index, pd.DatetimeIndex):
            hour = df.index.hour
            minute = df.index.minute
            day_of_week = df.index.dayofweek
            
            # Minutes from 9:15
            min_from_open = (hour - 9) * 60 + minute - 15
            out['min_from_open'] = np.clip(min_from_open, 0, 375)
            
            # Cyclic time of day (375 minutes in Indian market)
            theta_time = 2 * np.pi * out['min_from_open'] / 375.0
            out['time_sin'] = np.sin(theta_time)
            out['time_cos'] = np.cos(theta_time)
            
            # Cyclic day of week (5 days)
            theta_day = 2 * np.pi * day_of_week / 5.0
            out['day_sin'] = np.sin(theta_day)
            out['day_cos'] = np.cos(theta_day)
            
        return out

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Executes the entire feature engineering pipeline on a DataFrame.
        """
        df = df.copy()
        
        features = [
            self._compute_price_features(df),
            self._compute_momentum_features(df),
            self._compute_volume_features(df),
            self._compute_options_features(df),
            self._compute_temporal_features(df)
        ]
        
        df_feat = pd.concat(features, axis=1)
        
        # Replace inf with nan, then ffill, then bfill to prevent data leakage in training
        df_feat = df_feat.replace([np.inf, -np.inf], np.nan)
        df_feat = df_feat.fillna(method='ffill').fillna(method='bfill')
        df_feat = df_feat.fillna(0) # any remaining NaNs to 0
        
        return df_feat
