"""
Async Chronos/TTM Forecasting Service (Phase 6).

Ports zeptiq/chronos_forecast.py to async with:
- Lazy model loading (one singleton per backend)
- Redis caching (1min TTL, key: ai:forecast:{symbol}:{timeframe}:{horizon})
- Thread pool inference (asyncio.to_thread)
- Device auto-detection: MPS (Mac M4) > CUDA > CPU
"""

import asyncio
import json
import logging
from datetime import UTC, datetime

import numpy as np

from api.models.ai import ForecastResponse

logger = logging.getLogger(__name__)

# ================================================================
# Device detection
# ================================================================


def _detect_device(override: str = "cpu") -> str:
    """Auto-detect best available device unless override is explicit."""
    if override not in ("cpu", ""):
        return override

    try:
        import torch

        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except ImportError:
        pass

    return "cpu"


# ================================================================
# TimeSeriesForecaster (sync core)
# ================================================================


class TimeSeriesForecaster:
    """
    Wraps TTM (IBM Tiny Time Mixer) and Chronos-Bolt for time series forecasting.
    Lazy-loads the model on first forecast() call.
    """

    def __init__(
        self,
        backend: str = "ibm_ttm",
        model_name: str = "",
        device: str = "cpu",
        context_length: int = 64,
        prediction_length: int = 12,
    ):
        self.backend = backend
        self.model_name = model_name or self._default_model_name(backend)
        self.device = device
        self.context_length = context_length
        self.prediction_length = prediction_length
        self._pipeline = None

    @staticmethod
    def _default_model_name(backend: str) -> str:
        if backend == "ibm_ttm":
            return "ibm/TTM"
        return "amazon/chronos-bolt-tiny"

    def _load_model(self) -> None:
        """Load model weights. Called synchronously inside thread pool."""
        if self.backend == "ibm_ttm":
            self._load_ttm()
        else:
            self._load_chronos()

    def _load_ttm(self) -> None:
        """Load IBM Tiny Time Mixer (TTM) via transformers."""
        try:
            from transformers import AutoConfig, AutoModelForSeq2SeqLM  # noqa: F401
            from transformers import pipeline as hf_pipeline
        except ImportError:
            raise ImportError("transformers not installed: pip install transformers")

        try:
            # TTM uses a seq2seq architecture exposed via huggingface pipeline
            from transformers import pipeline as hf_pipeline

            self._pipeline = hf_pipeline(
                "text2text-generation",
                model=self.model_name,
                device=self.device if self.device != "mps" else -1,
                trust_remote_code=True,
            )
            logger.info("TTM model loaded: %s on %s", self.model_name, self.device)
        except Exception as e:
            logger.warning("TTM load failed (%s), falling back to Chronos", e)
            self.backend = "chronos"
            self.model_name = "amazon/chronos-bolt-tiny"
            self._load_chronos()

    def _load_chronos(self) -> None:
        """Load Chronos forecasting pipeline."""
        try:
            from chronos import ChronosPipeline
        except ImportError:
            raise ImportError("chronos-forecasting not installed: pip install chronos-forecasting")

        self._pipeline = ChronosPipeline.from_pretrained(
            self.model_name,
            device_map=self.device,
            torch_dtype="auto",
        )
        logger.info("Chronos model loaded: %s on %s", self.model_name, self.device)

    def forecast(
        self,
        close_series: np.ndarray,
        horizon: int,
        num_samples: int = 20,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Produce forecast.

        Returns:
            (mean, low, high) each of shape (horizon,)
        """
        if self._pipeline is None:
            self._load_model()

        if len(close_series) < self.context_length:
            raise ValueError(
                f"Insufficient data: {len(close_series)} bars. " f"Need at least {self.context_length} for forecasting."
            )

        # Use last context_length bars
        context = close_series[-self.context_length :]

        if self.backend == "chronos":
            return self._forecast_chronos(context, horizon, num_samples)
        else:
            return self._forecast_ttm(context, horizon)

    def _forecast_chronos(
        self, context: np.ndarray, horizon: int, num_samples: int
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Chronos-specific forecast returning mean/low/high bands."""
        import torch

        ctx_tensor = torch.tensor(context, dtype=torch.float32).unsqueeze(0)
        forecast = self._pipeline.predict(ctx_tensor, prediction_length=horizon, num_samples=num_samples)
        # forecast shape: (1, num_samples, horizon)
        samples = forecast[0].numpy()
        mean = samples.mean(axis=0)
        low = np.quantile(samples, 0.1, axis=0)
        high = np.quantile(samples, 0.9, axis=0)
        return mean, low, high

    def _forecast_ttm(self, context: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """TTM-specific forecast — falls back to simple statistical forecast if TTM unavailable."""
        try:
            # TTM via HuggingFace pipeline — attempt structured output
            # Format context as a sequence string for text2text
            ctx_str = " ".join(f"{v:.2f}" for v in context)
            result = self._pipeline(ctx_str, max_new_tokens=horizon * 10)
            generated = result[0]["generated_text"]
            tokens = [float(t) for t in generated.split() if _is_number(t)]
            tokens = tokens[:horizon]
            if len(tokens) < horizon:
                # Pad with last value
                tokens += [tokens[-1] if tokens else context[-1]] * (horizon - len(tokens))
            mean = np.array(tokens)
            std_est = np.std(context[-20:]) if len(context) >= 20 else np.std(context)
            low = mean - 1.28 * std_est
            high = mean + 1.28 * std_est
            return mean, low, high
        except Exception:
            # Fallback: trend-extrapolation with noise bands
            return self._statistical_forecast(context, horizon)

    def _statistical_forecast(self, context: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Simple linear-trend + std-band fallback."""
        n = len(context)
        x = np.arange(n)
        poly = np.polyfit(x, context, 1)
        future_x = np.arange(n, n + horizon)
        mean = np.polyval(poly, future_x)
        std_est = np.std(np.diff(context)) if n > 1 else 1.0
        low = mean - 1.28 * std_est
        high = mean + 1.28 * std_est
        return mean, low, high

    @staticmethod
    def ensemble_forecasts(
        forecasts: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
        weights: list[float] | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Equal-weight or weighted ensemble of multiple forecasts."""
        if not forecasts:
            raise ValueError("No forecasts to ensemble")

        n = len(forecasts)
        if weights is None:
            weights = [1.0 / n] * n

        if abs(sum(weights) - 1.0) > 1e-6:
            raise ValueError(f"Weights must sum to 1.0 (got {sum(weights)})")

        mean = sum(w * m for w, (m, _, _) in zip(weights, forecasts))
        low = sum(w * lo for w, (_, lo, _) in zip(weights, forecasts))
        high = sum(w * hi for w, (_, _, hi) in zip(weights, forecasts))
        return mean, low, high


def _is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


# ================================================================
# Singleton per backend
# ================================================================

_forecasters: dict[str, TimeSeriesForecaster] = {}
_forecaster_lock = asyncio.Lock()


async def _get_forecaster(backend: str, settings) -> TimeSeriesForecaster:
    """Lazy-load forecaster singleton per backend."""
    if backend not in _forecasters:
        async with _forecaster_lock:
            if backend not in _forecasters:
                device = _detect_device(settings.chronos_device)
                forecaster = TimeSeriesForecaster(
                    backend=backend,
                    model_name=settings.chronos_model,
                    device=device,
                    context_length=settings.chronos_context_length,
                    prediction_length=settings.chronos_prediction_length,
                )
                # Load model in thread pool
                await asyncio.to_thread(forecaster._load_model)
                _forecasters[backend] = forecaster
    return _forecasters[backend]


def _is_forecaster_loaded(backend: str) -> bool:
    return backend in _forecasters and _forecasters[backend]._pipeline is not None


# ================================================================
# Async forecast service
# ================================================================


async def get_forecast(
    symbol: str,
    timeframe: str = "5m",
    horizon: int = 12,
    backend: str | None = None,
    num_samples: int = 20,
    ohlcv_data: list | None = None,
) -> ForecastResponse:
    """
    Get time series forecast with Redis caching.

    Args:
        symbol: Trading symbol
        timeframe: Chart timeframe
        horizon: Number of bars to forecast
        backend: "ibm_ttm" or "chronos" (None = use config default)
        num_samples: Number of Monte Carlo samples (Chronos only)
        ohlcv_data: Optional OHLCV list; if None, fetches from broker
    """
    from api.core.config import get_settings

    settings = get_settings()
    backend = backend or settings.chronos_backend
    cache_key = f"ai:forecast:{symbol}:{timeframe}:{horizon}"
    ttl = settings.ai_cache_ttl_forecast

    # Check Redis cache
    try:
        from api.core.redis import get_redis

        redis = await get_redis()
        if redis:
            cached = await redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                data["cached"] = True
                return ForecastResponse(**data)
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
            raise RuntimeError(f"Cannot fetch OHLCV for {symbol}: {e}") from e

    # Extract close prices
    if isinstance(ohlcv_data[0], dict):
        close_series = np.array([float(b.get("close", b.get("c", 0))) for b in ohlcv_data])
    else:
        close_series = np.array(ohlcv_data, dtype=float)

    current_price = float(close_series[-1]) if len(close_series) > 0 else 0.0

    # Load forecaster and predict
    forecaster = await _get_forecaster(backend, settings)
    mean, low, high = await asyncio.to_thread(forecaster.forecast, close_series, horizon, num_samples)

    response = ForecastResponse(
        symbol=symbol,
        timeframe=timeframe,
        horizon=horizon,
        backend_used=forecaster.backend,
        mean=mean.tolist(),
        low=low.tolist(),
        high=high.tolist(),
        current_price=current_price,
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
