"""
Strategy management endpoints.

GET  /api/strategies           — list all strategies with status
GET  /api/strategies/{id}      — get specific strategy status
POST /api/strategies/{id}/start — start a strategy
POST /api/strategies/{id}/stop  — stop a strategy
PUT  /api/strategies/{id}/config — update strategy config
GET  /api/strategies/regime     — get current market regime

Rate limit: start/stop max 5/minute (SEBI compliance)
"""

from fastapi import APIRouter, Depends, HTTPException

from api.core.auth import get_current_user
from api.core.rate_limit import rate_limit
from api.models.strategy import (
    RegimeResponse,
    StartStrategyRequest,
    StrategyId,
    StrategyListResponse,
    StrategyStatusResponse,
    UpdateStrategyConfigRequest,
)
from api.services.broker.openalgo import get_broker
from api.services.strategies.manager import get_strategy_manager
from api.services.strategies.regime import RegimeDetector

router = APIRouter(prefix="/api/strategies", tags=["strategies"])


@router.get("", response_model=StrategyListResponse)
async def list_strategies(user: dict = Depends(get_current_user)):
    """List all strategies with their current status."""
    manager = get_strategy_manager()
    statuses = manager.get_all_statuses()

    # Try to get current regime
    regime = None
    try:
        broker = get_broker()
        detector = RegimeDetector(broker)
        regime = await detector.detect()
    except Exception:
        pass

    return StrategyListResponse(strategies=statuses, regime=regime)


@router.get("/regime", response_model=RegimeResponse)
async def get_regime(user: dict = Depends(get_current_user)):
    """Get current market regime classification."""
    try:
        broker = get_broker()
        detector = RegimeDetector(broker)
        return await detector.detect()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to detect regime: {e}")


@router.get("/{strategy_id}", response_model=StrategyStatusResponse)
async def get_strategy(
    strategy_id: str,
    user: dict = Depends(get_current_user),
):
    """Get status of a specific strategy."""
    # Validate strategy ID
    try:
        StrategyId(strategy_id)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Unknown strategy: {strategy_id}")

    manager = get_strategy_manager()
    return manager.get_status(strategy_id)


@router.post(
    "/{strategy_id}/start",
    response_model=StrategyStatusResponse,
    dependencies=[Depends(rate_limit("strategy_control", limit=5, window_seconds=60))],
)
async def start_strategy(
    strategy_id: str,
    req: StartStrategyRequest,
    user: dict = Depends(get_current_user),
):
    """Start a strategy in the specified mode."""
    try:
        StrategyId(strategy_id)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Unknown strategy: {strategy_id}")

    manager = get_strategy_manager()
    try:
        return await manager.start(
            strategy_id=strategy_id,
            mode=req.mode,
            config_overrides=req.config,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start strategy: {e}")


@router.post(
    "/{strategy_id}/stop",
    response_model=StrategyStatusResponse,
    dependencies=[Depends(rate_limit("strategy_control", limit=5, window_seconds=60))],
)
async def stop_strategy(
    strategy_id: str,
    user: dict = Depends(get_current_user),
):
    """Stop a running strategy."""
    try:
        StrategyId(strategy_id)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Unknown strategy: {strategy_id}")

    manager = get_strategy_manager()
    try:
        return await manager.stop(strategy_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to stop strategy: {e}")


@router.put(
    "/{strategy_id}/config",
    response_model=dict,
)
async def update_strategy_config(
    strategy_id: str,
    req: UpdateStrategyConfigRequest,
    user: dict = Depends(get_current_user),
):
    """Update strategy configuration. Strategy must be stopped."""
    try:
        StrategyId(strategy_id)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Unknown strategy: {strategy_id}")

    manager = get_strategy_manager()
    try:
        config = await manager.update_config(strategy_id, req.config)
        return {"status": "success", "config": config}
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
