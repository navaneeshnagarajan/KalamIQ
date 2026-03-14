"""
Tests for zeptiq/chronos_forecast.py
Uses mock model outputs to avoid downloading large HuggingFace models.
"""

import unittest
import numpy as np
import pandas as pd
from unittest.mock import patch, MagicMock

from zeptiq.chronos_forecast import TimeSeriesForecaster


class TestTimeSeriesForecaster(unittest.TestCase):
    """Unit tests for the TimeSeriesForecaster class."""

    def test_invalid_backend_raises(self):
        with self.assertRaises(ValueError):
            TimeSeriesForecaster(backend="invalid_model")

    def test_supported_backends(self):
        for backend in TimeSeriesForecaster.SUPPORTED_BACKENDS:
            f = TimeSeriesForecaster(backend=backend)
            self.assertEqual(f.backend, backend)
            self.assertFalse(f._loaded)

    def test_short_series_raises(self):
        f = TimeSeriesForecaster(backend="ibm_ttm", context_length=64)
        short_series = pd.Series(np.random.randn(10))
        with self.assertRaises(ValueError):
            f.forecast(short_series)

    @patch("zeptiq.chronos_forecast.TimeSeriesForecaster._load_model")
    def test_forecast_ttm_mock(self, mock_load):
        """Smoke test TTM forecast with a mocked _forecast_ttm."""
        f = TimeSeriesForecaster(backend="ibm_ttm", context_length=32, prediction_length=5)
        f._loaded = True  # pretend model is loaded

        # Mock _forecast_ttm to return dummy predictions
        dummy_result = {
            "mean": np.ones(5),
            "low": np.ones(5) * 0.98,
            "high": np.ones(5) * 1.02,
            "samples": None,
        }
        with patch.object(f, "_forecast_ttm", return_value=dummy_result):
            series = pd.Series(np.random.randn(64))
            result = f.forecast(series, horizon=5)

        self.assertEqual(len(result["mean"]), 5)
        self.assertIn("low", result)
        self.assertIn("high", result)

    def test_ensemble_forecasts(self):
        f1 = {"mean": np.array([1.0, 2.0]), "low": np.array([0.9, 1.9]), "high": np.array([1.1, 2.1])}
        f2 = {"mean": np.array([3.0, 4.0]), "low": np.array([2.9, 3.9]), "high": np.array([3.1, 4.1])}

        combined = TimeSeriesForecaster.ensemble_forecasts([f1, f2])

        np.testing.assert_allclose(combined["mean"], [2.0, 3.0])
        np.testing.assert_allclose(combined["low"], [1.9, 2.9])
        np.testing.assert_allclose(combined["high"], [2.1, 3.1])

    def test_ensemble_weighted(self):
        f1 = {"mean": np.array([10.0]), "low": np.array([9.0]), "high": np.array([11.0])}
        f2 = {"mean": np.array([20.0]), "low": np.array([19.0]), "high": np.array([21.0])}

        combined = TimeSeriesForecaster.ensemble_forecasts(
            [f1, f2], weights=[0.7, 0.3]
        )
        np.testing.assert_allclose(combined["mean"], [13.0])


if __name__ == "__main__":
    unittest.main()
