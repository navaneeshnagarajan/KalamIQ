"""
Zeptiq Chronos Forecast — Time Series Forecasting Engine
=========================================================
Uses IBM TTM (Tiny Time Mixer) and Chronos-Bolt for predicting
price/indicator trajectories from OHLCV + feature windows.

Dependencies:
    pip install torch transformers pandas numpy
"""

import os
import logging
import numpy as np
import pandas as pd
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)


class TimeSeriesForecaster:
    """
    Wrapper around time series foundation models for financial forecasting.
    
    Supported backends:
        - ibm_ttm   : IBM Tiny Time Mixer (1M params, CPU-capable)
        - chronos   : Amazon Chronos-Bolt (120M params, GPU-recommended)
    
    Usage:
        forecaster = TimeSeriesForecaster(backend="ibm_ttm")
        predictions = forecaster.forecast(price_series, horizon=5)
    """

    SUPPORTED_BACKENDS = ("ibm_ttm", "chronos")

    def __init__(
        self,
        backend: str = "ibm_ttm",
        model_name: Optional[str] = None,
        device: str = "cpu",
        context_length: int = 64,
        prediction_length: int = 5,
    ):
        """
        Args:
            backend: One of 'ibm_ttm' or 'chronos'.
            model_name: HuggingFace model id override. Defaults per backend:
                        ibm_ttm  → 'ibm/TTM-v2'
                        chronos  → 'amazon/chronos-t5-small'
            device: 'cpu', 'cuda', or 'mps'.
            context_length: Number of past time steps fed to the model.
            prediction_length: Number of future time steps to predict.
        """
        if backend not in self.SUPPORTED_BACKENDS:
            raise ValueError(
                f"Unsupported backend '{backend}'. "
                f"Choose from {self.SUPPORTED_BACKENDS}"
            )

        self.backend = backend
        self.device = device
        self.context_length = context_length
        self.prediction_length = prediction_length

        # Resolve default model names
        _defaults = {
            "ibm_ttm": "ibm/TTM-v2",
            "chronos": "amazon/chronos-t5-small",
        }
        self.model_name = model_name or _defaults[backend]

        self.model = None
        self.pipeline = None
        self._loaded = False

        logger.info(
            "TimeSeriesForecaster initialised  backend=%s  model=%s  device=%s",
            self.backend,
            self.model_name,
            self.device,
        )

    # ------------------------------------------------------------------
    # Lazy loading — models are large; only download when first needed.
    # ------------------------------------------------------------------
    def _load_model(self):
        """Load the underlying model on first call."""
        if self._loaded:
            return

        if self.backend == "ibm_ttm":
            self._load_ttm()
        elif self.backend == "chronos":
            self._load_chronos()

        self._loaded = True
        logger.info("Model loaded: %s", self.model_name)

    def _load_ttm(self):
        """Load IBM Tiny Time Mixer via transformers."""
        try:
            from transformers import (
                AutoConfig,
                AutoModelForCausalLM,
            )

            # TTM is tiny enough to always fit on CPU
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                trust_remote_code=True,
            )
            self.model.eval()
            logger.info("IBM TTM loaded successfully")
        except Exception as exc:
            logger.error("Failed to load IBM TTM: %s", exc)
            raise

    def _load_chronos(self):
        """Load Chronos-Bolt pipeline."""
        try:
            from chronos import ChronosPipeline  # type: ignore[import]

            self.pipeline = ChronosPipeline.from_pretrained(
                self.model_name,
                device_map=self.device,
            )
            logger.info("Chronos pipeline loaded successfully")
        except ImportError:
            logger.warning(
                "chronos package not installed. "
                "Install via: pip install chronos-forecasting"
            )
            raise
        except Exception as exc:
            logger.error("Failed to load Chronos: %s", exc)
            raise

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def forecast(
        self,
        series: pd.Series,
        horizon: Optional[int] = None,
        num_samples: int = 20,
    ) -> Dict[str, Any]:
        """
        Generate forecasts from a univariate time series.

        Args:
            series: A pandas Series of float values (e.g. close prices).
                    Must have at least `context_length` data points.
            horizon: Steps ahead to predict (defaults to self.prediction_length).
            num_samples: Number of probabilistic sample paths (Chronos only).

        Returns:
            dict with keys:
                mean     – np.ndarray of shape (horizon,)
                low      – np.ndarray  (10th percentile)
                high     – np.ndarray  (90th percentile)
                samples  – np.ndarray of shape (num_samples, horizon) if available
        """
        horizon = horizon or self.prediction_length

        # Validate input before loading model (avoids unnecessary downloads)
        if len(series) < self.context_length:
            raise ValueError(
                f"Series length {len(series)} < context_length "
                f"{self.context_length}. Provide more data."
            )
        # Lazy-load model after validation passes
        self._load_model()

        # Take the most recent window
        window = series.values[-self.context_length :].astype(np.float32)

        if self.backend == "ibm_ttm":
            return self._forecast_ttm(window, horizon)
        elif self.backend == "chronos":
            return self._forecast_chronos(window, horizon, num_samples)
        else:
            raise RuntimeError(f"Unknown backend: {self.backend}")

    def _forecast_ttm(
        self, window: np.ndarray, horizon: int
    ) -> Dict[str, Any]:
        """Run IBM TTM inference."""
        import torch

        # TTM expects shape (batch, context_length, 1)
        x = torch.tensor(window).unsqueeze(0).unsqueeze(-1)

        with torch.no_grad():
            output = self.model(x)

        # Extract predictions — TTM returns logits or next-step predictions
        if hasattr(output, "prediction_outputs"):
            preds = output.prediction_outputs.squeeze().cpu().numpy()
        elif hasattr(output, "logits"):
            preds = output.logits.squeeze().cpu().numpy()
        else:
            preds = output[0].squeeze().cpu().numpy() if isinstance(output, tuple) else output.squeeze().cpu().numpy()

        # TTM may produce more or fewer steps than requested
        preds = preds[:horizon] if len(preds) >= horizon else np.pad(
            preds, (0, horizon - len(preds)), mode="edge"
        )

        return {
            "mean": preds,
            "low": preds * 0.98,   # simple 2% band for TTM (no native CI)
            "high": preds * 1.02,
            "samples": None,
        }

    def _forecast_chronos(
        self, window: np.ndarray, horizon: int, num_samples: int
    ) -> Dict[str, Any]:
        """Run Chronos-Bolt inference with probabilistic samples."""
        import torch

        context = torch.tensor(window).unsqueeze(0)  # (1, context_length)

        samples = self.pipeline.predict(
            context, prediction_length=horizon, num_samples=num_samples
        )  # (1, num_samples, horizon)

        samples_np = samples.squeeze(0).cpu().numpy()  # (num_samples, horizon)

        return {
            "mean": np.mean(samples_np, axis=0),
            "low": np.percentile(samples_np, 10, axis=0),
            "high": np.percentile(samples_np, 90, axis=0),
            "samples": samples_np,
        }

    # ------------------------------------------------------------------
    # Ensemble helper
    # ------------------------------------------------------------------
    @staticmethod
    def ensemble_forecasts(
        forecasts: List[Dict[str, Any]],
        weights: Optional[List[float]] = None,
    ) -> Dict[str, Any]:
        """
        Combine forecasts from multiple models via weighted average.

        Args:
            forecasts: List of forecast dicts (each with 'mean', 'low', 'high').
            weights: Optional weights (must sum to 1). Equal weighting if None.

        Returns:
            Combined forecast dict.
        """
        n = len(forecasts)
        if weights is None:
            weights = [1.0 / n] * n

        assert len(weights) == n, "weights length must match forecasts length"
        assert abs(sum(weights) - 1.0) < 1e-6, "weights must sum to 1"

        combined_mean = sum(
            w * f["mean"] for w, f in zip(weights, forecasts)
        )
        combined_low = sum(
            w * f["low"] for w, f in zip(weights, forecasts)
        )
        combined_high = sum(
            w * f["high"] for w, f in zip(weights, forecasts)
        )

        return {
            "mean": combined_mean,
            "low": combined_low,
            "high": combined_high,
            "samples": None,
        }
