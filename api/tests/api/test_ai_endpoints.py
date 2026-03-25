"""
Integration tests for AI REST endpoints (TDD — Phase 6 Task 7).
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.models.ai import (
    ForecastResponse,
    RAGIngestResponse,
    RAGQueryResponse,
    RLActionResponse,
    SignalResponse,
)

# ================================================================
# Helpers
# ================================================================


def _mock_user():
    return {"sub": "1", "email": "test@kalamiq.com"}


async def _mock_get_current_user():
    return _mock_user()


def _make_signal_response() -> SignalResponse:
    return SignalResponse(
        symbol="NIFTY",
        direction="BULLISH",
        probability=0.72,
        confidence="HIGH",
        top_features=[],
        timestamp=datetime.now(UTC).isoformat(),
        cached=False,
    )


def _make_forecast_response(symbol="NIFTY", horizon=12) -> ForecastResponse:
    return ForecastResponse(
        symbol=symbol,
        timeframe="5m",
        horizon=horizon,
        backend_used="ibm_ttm",
        mean=[22000.0 + i for i in range(horizon)],
        low=[21950.0 + i for i in range(horizon)],
        high=[22050.0 + i for i in range(horizon)],
        current_price=22000.0,
        timestamp=datetime.now(UTC).isoformat(),
        cached=False,
    )


def _make_rl_response() -> RLActionResponse:
    return RLActionResponse(
        action=0,
        action_name="HOLD",
        confidence=0.72,
        state_summary={
            "delta": 0.1,
            "gamma": 0.01,
            "vega": 500.0,
            "theta": -200.0,
            "unrealised_pnl": 1500.0,
            "dte": 14.0,
            "iv": 0.18,
            "vix": 14.5,
        },
        timestamp=datetime.now(UTC).isoformat(),
    )


def _make_app_with_auth():
    """Create test app with auth dependency overridden."""
    from api.core.auth import get_current_user
    from api.routers.ai import router

    app = FastAPI()
    app.include_router(router, prefix="/api/ai")
    app.dependency_overrides[get_current_user] = _mock_get_current_user
    return app


# ================================================================
# Signal endpoint tests
# ================================================================


def test_signal_endpoint_returns_200():
    mock_signal = _make_signal_response()

    with patch("api.routers.ai.get_lgbm_signal", new=AsyncMock(return_value=mock_signal)):
        app = _make_app_with_auth()
        with TestClient(app) as client:
            resp = client.post("/api/ai/signal", json={"symbol": "NIFTY"})
            assert resp.status_code == 200
            data = resp.json()
            assert data["symbol"] == "NIFTY"
            assert data["direction"] in ("BULLISH", "BEARISH", "NEUTRAL")


def test_signal_endpoint_requires_auth():
    from api.routers.ai import router

    app = FastAPI()
    app.include_router(router, prefix="/api/ai")

    with TestClient(app) as client:
        resp = client.post("/api/ai/signal", json={"symbol": "NIFTY"})
        # Without auth cookie, should get 401 or 403
        assert resp.status_code in (401, 403)


def test_signal_endpoint_model_not_found():
    with patch(
        "api.routers.ai.get_lgbm_signal",
        new=AsyncMock(side_effect=FileNotFoundError("model.txt not found")),
    ):
        app = _make_app_with_auth()
        with TestClient(app) as client:
            resp = client.post("/api/ai/signal", json={"symbol": "NIFTY"})
            assert resp.status_code == 503


# ================================================================
# Forecast endpoint tests
# ================================================================


def test_forecast_endpoint_returns_200():
    mock_forecast = _make_forecast_response()

    with patch("api.routers.ai.get_forecast", new=AsyncMock(return_value=mock_forecast)):
        app = _make_app_with_auth()
        with TestClient(app) as client:
            resp = client.post("/api/ai/forecast", json={"symbol": "NIFTY", "horizon": 12})
            assert resp.status_code == 200
            data = resp.json()
            assert len(data["mean"]) == 12


def test_forecast_endpoint_invalid_backend():
    app = _make_app_with_auth()
    with TestClient(app) as client:
        resp = client.post(
            "/api/ai/forecast",
            json={"symbol": "NIFTY", "backend": "invalid_backend"},
        )
        assert resp.status_code == 422


# ================================================================
# RL action endpoint tests
# ================================================================


def test_rl_action_endpoint_returns_200():
    mock_rl = _make_rl_response()

    with patch("api.routers.ai.get_rl_action", new=AsyncMock(return_value=mock_rl)):
        app = _make_app_with_auth()
        with TestClient(app) as client:
            resp = client.post("/api/ai/rl-action", json={"symbol": "NIFTY"})
            assert resp.status_code == 200
            data = resp.json()
            assert data["action_name"] == "HOLD"


def test_rl_action_raw_endpoint():
    mock_rl = _make_rl_response()

    with patch("api.routers.ai.get_rl_action_raw", new=AsyncMock(return_value=mock_rl)):
        app = _make_app_with_auth()
        with TestClient(app) as client:
            resp = client.post(
                "/api/ai/rl-action/raw",
                json={
                    "delta": 0.1,
                    "gamma": 0.01,
                    "vega": 500.0,
                    "theta": -200.0,
                    "unrealised_pnl": 1500.0,
                    "dte": 14.0,
                    "iv": 0.18,
                    "vix": 14.5,
                },
            )
            assert resp.status_code == 200


# ================================================================
# RAG endpoint tests
# ================================================================


def test_rag_query_endpoint_returns_200():
    mock_rag = RAGQueryResponse(
        answer="A straddle involves buying CE and PE at the same strike.",
        sources=[],
        query_time_ms=123.4,
    )

    with patch("api.routers.ai.query_rag", new=AsyncMock(return_value=mock_rag)):
        app = _make_app_with_auth()
        with TestClient(app) as client:
            resp = client.post("/api/ai/rag/query", json={"query": "What is a straddle?"})
            assert resp.status_code == 200
            data = resp.json()
            assert "answer" in data


def test_rag_ingest_endpoint_returns_200():
    mock_ingest = RAGIngestResponse(
        documents_indexed=5,
        collection="kalamiq_knowledge",
        message="Indexed 5 document(s)",
    )

    with patch("api.routers.ai.ingest_documents", new=AsyncMock(return_value=mock_ingest)):
        app = _make_app_with_auth()
        with TestClient(app) as client:
            resp = client.post("/api/ai/rag/ingest", json={"directory_path": "/docs"})
            assert resp.status_code == 200
            data = resp.json()
            assert data["documents_indexed"] == 5


# ================================================================
# Overlay endpoint tests
# ================================================================


def test_overlay_endpoint_combines_signal_and_forecast():
    mock_signal = _make_signal_response()
    mock_forecast = _make_forecast_response()

    with patch("api.routers.ai.get_lgbm_signal", new=AsyncMock(return_value=mock_signal)):
        with patch("api.routers.ai.get_forecast", new=AsyncMock(return_value=mock_forecast)):
            app = _make_app_with_auth()
            with TestClient(app) as client:
                resp = client.get("/api/ai/overlay/NIFTY")
                assert resp.status_code == 200
                data = resp.json()
                assert "signal" in data
                assert "forecast" in data


def test_overlay_endpoint_partial_failure():
    """Signal fails but forecast succeeds — still returns partial data."""
    mock_forecast = _make_forecast_response()

    with patch(
        "api.routers.ai.get_lgbm_signal",
        new=AsyncMock(side_effect=Exception("model not loaded")),
    ):
        with patch("api.routers.ai.get_forecast", new=AsyncMock(return_value=mock_forecast)):
            app = _make_app_with_auth()
            with TestClient(app) as client:
                resp = client.get("/api/ai/overlay/NIFTY")
                assert resp.status_code == 200
                data = resp.json()
                assert data["signal"] is None
                assert data["forecast"] is not None


# ================================================================
# Status endpoint test
# ================================================================


def test_status_endpoint():
    with patch("api.services.ai.lgbm_signal._is_model_loaded", return_value=False):
        with patch("api.services.ai.chronos._is_forecaster_loaded", return_value=False):
            with patch("api.services.ai.finrl_agent._is_manager_loaded", return_value=False):
                with patch("api.services.ai.rag._knowledge_base", None):
                    app = _make_app_with_auth()
                    with TestClient(app) as client:
                        resp = client.get("/api/ai/status")
                        assert resp.status_code == 200
                        data = resp.json()
                        assert "lgbm_loaded" in data
                        assert "chronos_loaded" in data
                        assert "finrl_loaded" in data
                        assert "rag_initialized" in data
