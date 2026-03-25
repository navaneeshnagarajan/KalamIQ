"""
AI/ML REST endpoints (Phase 6).

All endpoints require JWT authentication.

POST /api/ai/signal          — LightGBM direction signal
POST /api/ai/forecast        — Chronos time series forecast
POST /api/ai/rl-action       — RL position action (auto-constructs state)
POST /api/ai/rl-action/raw   — RL action from explicit state vector
POST /api/ai/rag/query       — RAG trading knowledge query
POST /api/ai/rag/ingest      — Index documents into RAG
POST /api/ai/features        — Compute feature vector
GET  /api/ai/overlay/{symbol} — Combined AI overlay data for chart
GET  /api/ai/status          — Model load status
"""

import logging
import os
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.core.auth import get_current_user
from api.models.ai import (
    AIOverlayResponse,
    AIStatusResponse,
    FeatureRequest,
    FeatureResponse,
    ForecastRequest,
    ForecastResponse,
    PredictedLevel,
    RAGIngestRequest,
    RAGIngestResponse,
    RAGQueryRequest,
    RAGQueryResponse,
    RLActionResponse,
    RLStateRequest,
    RLSymbolRequest,
    SignalRequest,
    SignalResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ================================================================
# Signal endpoint
# ================================================================


async def get_lgbm_signal(symbol: str, timeframe: str = "5m"):
    from api.services.ai.lgbm_signal import get_lgbm_signal as _get_lgbm_signal

    return await _get_lgbm_signal(symbol, timeframe)


async def get_forecast(symbol: str, timeframe: str = "5m", horizon: int = 12, backend=None, num_samples: int = 20):
    from api.services.ai.chronos import get_forecast as _get_forecast

    return await _get_forecast(symbol, timeframe, horizon, backend, num_samples)


async def get_rl_action(symbol: str):
    from api.services.ai.finrl_agent import get_rl_action as _get_rl_action

    return await _get_rl_action(symbol)


async def get_rl_action_raw(state_req):
    from api.services.ai.finrl_agent import get_rl_action_raw as _get_rl_action_raw

    return await _get_rl_action_raw(state_req)


async def query_rag(query: str, top_k: int = 4, collection: str = "kalamiq_knowledge"):
    from api.services.ai.rag import query_rag as _query_rag

    return await _query_rag(query, top_k, collection)


async def ingest_documents(
    directory_path=None, text=None, metadata=None, extensions=None, collection="kalamiq_knowledge"
):
    from api.services.ai.rag import ingest_documents as _ingest_documents

    return await _ingest_documents(directory_path, text, metadata, extensions, collection)


@router.post("/signal", response_model=SignalResponse)
async def get_signal(
    req: SignalRequest,
    user: dict = Depends(get_current_user),
) -> SignalResponse:
    """Get LightGBM direction signal for a symbol."""
    try:
        return await get_lgbm_signal(req.symbol, req.timeframe)
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"LightGBM model not found: {e}. Train the model first via the retrain job.",
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        logger.error("Signal endpoint error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Signal service error: {str(e)}",
        )


# ================================================================
# Forecast endpoint
# ================================================================


@router.post("/forecast", response_model=ForecastResponse)
async def get_forecast_endpoint(
    req: ForecastRequest,
    user: dict = Depends(get_current_user),
) -> ForecastResponse:
    """Get time series forecast for a symbol."""
    valid_backends = {"ibm_ttm", "chronos", None}
    if req.backend is not None and req.backend not in valid_backends:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid backend '{req.backend}'. Use 'ibm_ttm' or 'chronos'.",
        )

    try:
        return await get_forecast(
            symbol=req.symbol,
            timeframe=req.timeframe,
            horizon=req.horizon,
            backend=req.backend,
            num_samples=req.num_samples,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        logger.error("Forecast endpoint error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Forecast service error: {str(e)}",
        )


# ================================================================
# RL action endpoints
# ================================================================


@router.post("/rl-action", response_model=RLActionResponse)
async def get_rl_action_endpoint(
    req: RLSymbolRequest,
    user: dict = Depends(get_current_user),
) -> RLActionResponse:
    """Get RL position action (auto-constructs state from live positions/Greeks)."""
    try:
        return await get_rl_action(req.symbol)
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"FinRL model not found: {e}. Train the model first.",
        )
    except Exception as e:
        logger.error("RL action endpoint error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"RL action service error: {str(e)}",
        )


@router.post("/rl-action/raw", response_model=RLActionResponse)
async def get_rl_action_raw_endpoint(
    req: RLStateRequest,
    user: dict = Depends(get_current_user),
) -> RLActionResponse:
    """Get RL action from explicit 8-dimensional state vector."""
    try:
        return await get_rl_action_raw(req)
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"FinRL model not found: {e}. Train the model first.",
        )
    except Exception as e:
        logger.error("RL action raw endpoint error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"RL action service error: {str(e)}",
        )


# ================================================================
# RAG endpoints
# ================================================================


@router.post("/rag/query", response_model=RAGQueryResponse)
async def rag_query_endpoint(
    req: RAGQueryRequest,
    user: dict = Depends(get_current_user),
) -> RAGQueryResponse:
    """Query the trading knowledge base via RAG."""
    try:
        return await query_rag(req.query, top_k=req.top_k, collection=req.collection)
    except Exception as e:
        logger.error("RAG query endpoint error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"RAG service error (is LM Studio running?): {str(e)}",
        )


@router.post("/rag/ingest", response_model=RAGIngestResponse)
async def rag_ingest_endpoint(
    req: RAGIngestRequest,
    user: dict = Depends(get_current_user),
) -> RAGIngestResponse:
    """Index documents into the RAG knowledge base."""
    if not req.directory_path and not req.text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either 'directory_path' or 'text' to ingest.",
        )

    try:
        return await ingest_documents(
            directory_path=req.directory_path,
            text=req.text,
            metadata=req.metadata,
            extensions=req.extensions,
        )
    except Exception as e:
        logger.error("RAG ingest endpoint error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"RAG ingest error: {str(e)}",
        )


# ================================================================
# Features endpoint
# ================================================================


@router.post("/features", response_model=FeatureResponse)
async def compute_features_endpoint(
    req: FeatureRequest,
    user: dict = Depends(get_current_user),
) -> FeatureResponse:
    """Compute feature vector for a symbol."""
    try:
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        ohlcv_data = await broker.get_candles(req.symbol, req.timeframe, limit=req.lookback_bars)

        from api.services.ai.features import compute_features

        return await compute_features(ohlcv_data, req.symbol, req.timeframe)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        logger.error("Features endpoint error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Feature computation error: {str(e)}",
        )


# ================================================================
# Overlay endpoint
# ================================================================


@router.get("/overlay/{symbol}", response_model=AIOverlayResponse)
async def get_ai_overlay(
    symbol: str,
    timeframe: str = Query(default="5m"),
    user: dict = Depends(get_current_user),
) -> AIOverlayResponse:
    """Get combined AI overlay data (signal + forecast + predicted levels) for chart rendering."""
    signal = None
    forecast = None
    predicted_levels: list[PredictedLevel] = []

    # Fetch signal (partial failure OK)
    try:
        signal = await get_lgbm_signal(symbol, timeframe)
    except Exception as e:
        logger.debug("Overlay: signal fetch failed for %s: %s", symbol, e)

    # Fetch forecast (partial failure OK)
    try:
        forecast = await get_forecast(symbol, timeframe)
    except Exception as e:
        logger.debug("Overlay: forecast fetch failed for %s: %s", symbol, e)

    # Derive predicted levels from signal and forecast
    if signal and signal.probability > 0.55:
        predicted_levels.append(
            PredictedLevel(
                price=0.0,  # filled by frontend from current price
                label="target",
                confidence=signal.probability,
                source="lgbm",
            )
        )

    if forecast and forecast.mean:
        predicted_levels.append(
            PredictedLevel(
                price=float(forecast.mean[-1]),
                label="target",
                confidence=0.7,
                source="chronos",
            )
        )
        predicted_levels.append(
            PredictedLevel(
                price=float(forecast.low[-1]),
                label="support",
                confidence=0.6,
                source="chronos",
            )
        )
        predicted_levels.append(
            PredictedLevel(
                price=float(forecast.high[-1]),
                label="resistance",
                confidence=0.6,
                source="chronos",
            )
        )

    return AIOverlayResponse(
        signal=signal,
        forecast=forecast,
        predicted_levels=predicted_levels,
        timestamp=datetime.now(UTC).isoformat(),
    )


# ================================================================
# Status endpoint
# ================================================================


@router.get("/status", response_model=AIStatusResponse)
async def get_ai_status(
    user: dict = Depends(get_current_user),
) -> AIStatusResponse:
    """Check which AI/ML models are loaded and their status."""
    from api.core.config import get_settings

    settings = get_settings()

    import api.services.ai.chronos as _chronos_svc
    import api.services.ai.finrl_agent as _finrl_svc
    import api.services.ai.lgbm_signal as _lgbm_svc
    import api.services.ai.rag as _rag_svc

    return AIStatusResponse(
        lgbm_loaded=_lgbm_svc._is_model_loaded(),
        chronos_loaded=_chronos_svc._is_forecaster_loaded(settings.chronos_backend),
        finrl_loaded=_finrl_svc._is_manager_loaded(),
        rag_initialized=_rag_svc._knowledge_base is not None and _rag_svc._knowledge_base.is_initialized(),
        models_dir_exists=os.path.isdir(os.path.dirname(settings.lgbm_model_path)),
    )
