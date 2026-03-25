"""
Async LightGBM Signal Service (Phase 6).

Ports zeptiq/lgbm_signal.py to async with:
- Lazy model loading (singleton pattern with asyncio.Lock)
- Redis caching (5min TTL, key: ai:signal:{symbol}:{timeframe})
- Thread pool inference (asyncio.to_thread)
- Feature engineering integration
"""

import asyncio
import json
import logging
import os
from datetime import UTC, datetime

from api.models.ai import FeatureImportance, SignalResponse
from api.services.ai.features import FeatureEngineer, _ohlcv_to_dataframe

logger = logging.getLogger(__name__)

# Confidence thresholds
PROB_HIGH = 0.65
PROB_MEDIUM = 0.55
PROB_BULLISH = 0.55
PROB_BEARISH = 0.45

# ================================================================
# LightGBM model (sync core)
# ================================================================


class LightGBMSignalModel:
    """
    Directional signal model using LightGBM.
    Designed to be used as a singleton — training is an offline ARQ job.
    """

    def __init__(self, objective: str = "binary", **kwargs):
        self.objective = objective
        self.params = {
            "objective": objective,
            "metric": "binary_logloss" if objective == "binary" else "rmse",
            "boosting_type": "gbdt",
            "learning_rate": kwargs.get("learning_rate", 0.05),
            "num_leaves": kwargs.get("num_leaves", 31),
            "max_depth": kwargs.get("max_depth", -1),
            "feature_fraction": kwargs.get("feature_fraction", 0.8),
            "bagging_fraction": kwargs.get("bagging_fraction", 0.8),
            "bagging_freq": 5,
            "verbose": -1,
            "random_state": 42,
        }
        self.model = None
        self.feature_names: list[str] | None = None

    def train(self, X, y, n_splits: int = 5) -> None:  # noqa: N803
        """Train with TimeSeriesSplit (no lookahead bias)."""
        import lightgbm as lgb
        from sklearn.model_selection import TimeSeriesSplit

        self.feature_names = X.columns.tolist()
        tscv = TimeSeriesSplit(n_splits=n_splits)
        best_models = []

        logger.info("Training LightGBM on %d samples with %d features", len(X), X.shape[1])

        for fold, (train_idx, val_idx) in enumerate(tscv.split(X)):
            X_train, y_train = X.iloc[train_idx], y.iloc[train_idx]  # noqa: N806
            X_val, y_val = X.iloc[val_idx], y.iloc[val_idx]  # noqa: N806

            train_data = lgb.Dataset(X_train, label=y_train)
            val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)

            callbacks = [lgb.early_stopping(stopping_rounds=50, verbose=False)]
            gbm = lgb.train(
                self.params,
                train_data,
                num_boost_round=1000,
                valid_sets=[train_data, val_data],
                callbacks=callbacks,
            )
            best_models.append(gbm)

        # Last fold sees most recent data
        self.model = best_models[-1]
        logger.info("Training complete. Best iteration: %d", self.model.best_iteration)

    def predict(self, X, top_n: int = 5) -> tuple[float, list[FeatureImportance]]:  # noqa: N803
        """
        Predict directional probability for latest bar.

        Returns:
            probability (float in [0,1]) where >0.5 = bullish
            top_features (list[FeatureImportance])
        """
        if self.model is None:
            raise RuntimeError("Model not loaded. Call load() or train() first.")

        # Ensure correct column order
        X = X[self.feature_names]  # noqa: N806

        prob_arr = self.model.predict(X, num_iteration=self.model.best_iteration)
        prob = float(prob_arr[-1])  # latest bar

        # Feature importances
        importance_vals = self.model.feature_importance(importance_type="split")
        last_row = X.iloc[-1]
        paired = sorted(
            zip(self.feature_names, importance_vals, last_row.values),
            key=lambda x: x[1],
            reverse=True,
        )
        top_features = [
            FeatureImportance(name=name, importance=float(imp), value=float(val)) for name, imp, val in paired[:top_n]
        ]
        return prob, top_features

    def get_feature_importance(self):
        """Return DataFrame of features sorted by importance."""
        if self.model is None:
            raise RuntimeError("Model not loaded.")
        import pandas as pd

        importance = self.model.feature_importance(importance_type="split")
        return pd.DataFrame({"Feature": self.feature_names, "Importance": importance}).sort_values(
            "Importance", ascending=False
        )

    def save(self, filepath: str) -> None:
        import joblib

        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        self.model.save_model(filepath)
        joblib.dump(self.feature_names, f"{filepath}_features.pkl")
        logger.info("Model saved to %s", filepath)

    def load(self, filepath: str) -> None:
        import joblib
        import lightgbm as lgb

        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Model file not found: {filepath}")

        self.model = lgb.Booster(model_file=filepath)
        feat_file = f"{filepath}_features.pkl"
        if os.path.exists(feat_file):
            self.feature_names = joblib.load(feat_file)
        else:
            self.feature_names = self.model.feature_name()
        logger.info("Model loaded from %s", filepath)


# ================================================================
# Singleton + lazy loading
# ================================================================

_model: LightGBMSignalModel | None = None
_model_lock = asyncio.Lock()
_engineer = FeatureEngineer()


def _load_model(filepath: str) -> LightGBMSignalModel:
    """Synchronous model load — called inside asyncio.to_thread."""
    m = LightGBMSignalModel()
    m.load(filepath)
    return m


async def _get_model(filepath: str) -> LightGBMSignalModel:
    """Lazy-load model singleton."""
    global _model
    if _model is None:
        async with _model_lock:
            if _model is None:
                _model = await asyncio.to_thread(_load_model, filepath)
    return _model


def _is_model_loaded() -> bool:
    return _model is not None


# ================================================================
# Direction + confidence helpers
# ================================================================


def _probability_to_direction(prob: float) -> str:
    if prob > PROB_BULLISH:
        return "BULLISH"
    elif prob < PROB_BEARISH:
        return "BEARISH"
    return "NEUTRAL"


def _probability_to_confidence(prob: float) -> str:
    distance = abs(prob - 0.5)
    if distance >= (PROB_HIGH - 0.5):
        return "HIGH"
    elif distance >= (PROB_MEDIUM - 0.5):
        return "MEDIUM"
    return "LOW"


# ================================================================
# Async signal service
# ================================================================


async def get_lgbm_signal(
    symbol: str,
    timeframe: str = "5m",
    ohlcv_data: list | None = None,
    model_path: str | None = None,
) -> SignalResponse:
    """
    Get LightGBM direction signal with Redis caching.

    Args:
        symbol: Trading symbol
        timeframe: Chart timeframe
        ohlcv_data: Optional OHLCV data; if None, fetches from broker
        model_path: Override model filepath from config
    """
    from api.core.config import get_settings

    settings = get_settings()
    filepath = model_path or settings.lgbm_model_path
    cache_key = f"ai:signal:{symbol}:{timeframe}"
    ttl = settings.ai_cache_ttl_signal

    # Check Redis cache
    try:
        from api.core.redis import get_redis

        redis = await get_redis()
        if redis:
            cached = await redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                data["cached"] = True
                return SignalResponse(**data)
    except Exception as e:
        logger.debug("Redis cache check failed: %s", e)

    # Fetch OHLCV if not provided
    if ohlcv_data is None:
        try:
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
            ohlcv_data = await broker.get_candles(symbol, timeframe, limit=300)
        except Exception as e:
            logger.warning("Broker OHLCV fetch failed for %s: %s", symbol, e)
            # Return graceful error
            return SignalResponse(
                symbol=symbol,
                direction="NEUTRAL",
                probability=0.5,
                confidence="LOW",
                top_features=[],
                timestamp=datetime.now(UTC).isoformat(),
                cached=False,
            )

    # Compute features
    try:
        df = _ohlcv_to_dataframe(ohlcv_data)
        df_feat = await asyncio.to_thread(_engineer.process, df)
    except ValueError as e:
        raise ValueError(str(e)) from e

    # Load model and predict
    try:
        model = await _get_model(filepath)
    except FileNotFoundError:
        raise FileNotFoundError(f"LightGBM model not found at {filepath}")

    prob, top_features = await asyncio.to_thread(model.predict, df_feat)
    direction = _probability_to_direction(prob)
    confidence = _probability_to_confidence(prob)

    response = SignalResponse(
        symbol=symbol,
        direction=direction,
        probability=prob,
        confidence=confidence,
        top_features=top_features,
        timestamp=datetime.now(UTC).isoformat(),
        cached=False,
    )

    # Cache in Redis
    try:
        from api.core.redis import get_redis

        redis = await get_redis()
        if redis:
            payload = response.model_dump()
            payload.pop("cached", None)
            await redis.setex(cache_key, ttl, json.dumps(payload))
    except Exception as e:
        logger.debug("Redis cache write failed: %s", e)

    return response
