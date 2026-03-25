import sys
from unittest.mock import MagicMock, patch

# Mock all external dependencies before importing the module under test
mock_numpy = MagicMock()
sys.modules["numpy"] = mock_numpy

mock_openalgo = MagicMock()
sys.modules["openalgo"] = mock_openalgo

mock_py_vollib = MagicMock()
sys.modules["py_vollib"] = mock_py_vollib
sys.modules["py_vollib.black"] = MagicMock()
sys.modules["py_vollib.black.greeks"] = MagicMock()
sys.modules["py_vollib.black.greeks.analytical"] = MagicMock()
sys.modules["py_vollib.black.implied_volatility"] = MagicMock()

import pytest
from qarvest.portfolio_greeks import PortfolioAnalyzer

def test_risk_summary_no_positions():
    """Verify risk_summary returns no_positions status when fetch_positions is empty."""
    analyzer = PortfolioAnalyzer("http://localhost:5000", "test_key")

    # Mock fetch_positions to return an empty list
    with patch.object(analyzer, 'fetch_positions', return_value=[]):
        summary = analyzer.risk_summary()

        assert summary["status"] == "no_positions"
        assert summary["message"] == "No open positions found."
        assert "timestamp" in summary

def test_fetch_positions_empty():
    """Verify fetch_positions returns an empty list when OpenAlgo returns no data."""
    analyzer = PortfolioAnalyzer("http://localhost:5000", "test_key")

    # Mock the OpenAlgo client's positionbook method
    # PortfolioAnalyzer.client is an instance of OpenAlgoAPI
    with patch.object(analyzer.client, 'positionbook', return_value={"status": "success", "data": []}):
        positions = analyzer.fetch_positions()
        assert positions == []

    # Test with alternative key "positions"
    with patch.object(analyzer.client, 'positionbook', return_value={"status": "success", "positions": []}):
        positions = analyzer.fetch_positions()
        assert positions == []

    # Test with totally empty response
    with patch.object(analyzer.client, 'positionbook', return_value={}):
        positions = analyzer.fetch_positions()
        assert positions == []
