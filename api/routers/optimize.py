"""
Strategy Optimizer REST endpoints (Phase 8A).

All endpoints are auth-protected.
POST /api/optimize/run              — start an optimization run
GET  /api/optimize/runs             — list all optimization runs
GET  /api/optimize/{id}             — get optimization run status + results
GET  /api/optimize/{id}/experiments — list experiments in a run
POST /api/optimize/{id}/stop        — stop a running optimization
DELETE /api/optimize/{id}           — delete an optimization run
"""

from __future__ import annotations

import asyncio
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from api.core.auth import get_current_user
from api.core.redis import get_redis_pool
from api.models.optimize import (
    ExperimentResponse,
    MutationMode,
    OptimizeExperimentsResponse,
    OptimizeListResponse,
    OptimizeRunRequest,
    OptimizeRunResponse,
    OptimizeStatus,
)
from api.services.ai.auto_optimize import (
    StrategyOptimizer,
    _get_default_config,
    parse_program,
)
from api.services.ai.experiment_log import ExperimentLog

# Store background task refs to prevent GC
_bg_tasks: set[asyncio.Task] = set()

router = APIRouter(prefix="/api/optimize", tags=["optimize"])


def _get_redis():
    try:
        return get_redis_pool()
    except RuntimeError:
        return None


async def _verify_run_ownership(run_id: str, user_id: int) -> dict:
    """Fetch run and verify it belongs to the user. Returns run dict or raises 404."""
    row = await ExperimentLog.get_run(run_id)
    if not row or row["user_id"] != user_id:
        raise HTTPException(status_code=404, detail=f"Optimization run '{run_id}' not found")
    return row


def _run_to_response(row: dict) -> OptimizeRunResponse:
    """Convert a database row dict to OptimizeRunResponse."""
    return OptimizeRunResponse(
        id=row["id"],
        status=OptimizeStatus(row["status"]),
        strategy_id=row["strategy_id"],
        symbol=row["symbol"],
        from_date=row.get("from_date", ""),
        to_date=row.get("to_date", ""),
        program_text=row["program_text"],
        mutation_mode=MutationMode(row.get("mutation_mode", "llm")),
        max_iterations=row.get("max_iterations", 50),
        total_experiments=row.get("total_experiments", 0),
        best_score=row.get("best_score"),
        best_config=None,  # Populated on demand in GET /{id}
        baseline_config=json.loads(row.get("baseline_config_json", "{}")),
        started_at=row.get("started_at"),
        completed_at=row.get("completed_at"),
        error=row.get("error"),
    )


def _exp_to_response(row: dict) -> ExperimentResponse:
    """Convert an experiment row dict to ExperimentResponse."""
    return ExperimentResponse(
        id=row["id"],
        run_id=row["run_id"],
        iteration=row["iteration"],
        config=json.loads(row.get("config_json", "{}")),
        status=row["status"],
        score=row.get("score"),
        stats=json.loads(row.get("stats_json", "{}")) or None,
        mutation_source=row.get("mutation_source"),
        mutation_reasoning=row.get("mutation_reasoning"),
        parent_experiment_id=row.get("parent_experiment_id"),
        backtest_job_id=row.get("backtest_job_id"),
        created_at=row.get("created_at", ""),
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/run")
async def start_optimization(
    req: OptimizeRunRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    """Parse program, create run, launch background optimizer.

    Returns run id and initial status='pending'.
    """
    # Rate limit: max 2 concurrent active runs per user
    active_runs = await ExperimentLog.list_runs(user["id"], limit=10, offset=0)
    active_count = sum(1 for r in active_runs if r["status"] in ("pending", "running"))
    if active_count >= 2:
        raise HTTPException(status_code=429, detail="Maximum 2 concurrent optimization runs")

    # Parse the natural language program
    objective, param_space = await parse_program(req.program_text, req.strategy_id)

    # Get baseline config (defaults + any overrides from request)
    baseline_config = _get_default_config(req.strategy_id)
    if req.config_overrides:
        baseline_config.update(req.config_overrides)

    run_id = str(uuid.uuid4())

    # Persist run metadata to SQLite
    await ExperimentLog.create_run(
        run_id=run_id,
        user_id=user["id"],
        program_text=req.program_text,
        strategy_id=req.strategy_id,
        symbol=req.symbol,
        from_date=req.from_date,
        to_date=req.to_date,
        mutation_mode=req.mutation_mode.value,
        max_iterations=req.max_iterations,
        concurrency=req.concurrency,
        goal_json=json.dumps(objective.model_dump()),
        baseline_config_json=json.dumps(baseline_config),
    )

    # Create optimizer
    redis = _get_redis()
    optimizer = StrategyOptimizer(
        run_id=run_id,
        request=req,
        objective=objective,
        param_space=param_space,
        baseline_config=baseline_config,
        redis=redis,
    )

    # Launch as background task; store ref to prevent GC
    task = asyncio.create_task(optimizer.run(), name=f"optimize-{run_id}")
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)

    return {"id": run_id, "status": "pending"}


@router.get("/runs", response_model=OptimizeListResponse)
async def list_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(get_current_user),
) -> OptimizeListResponse:
    """List all optimization runs for the current user, newest first."""
    rows = await ExperimentLog.list_runs(user["id"], limit, offset)
    return OptimizeListResponse(runs=[_run_to_response(row) for row in rows])


@router.get("/{id}", response_model=OptimizeRunResponse)
async def get_run(
    id: str,
    user: dict = Depends(get_current_user),
) -> OptimizeRunResponse:
    """Get optimization run status and best result."""
    row = await _verify_run_ownership(id, user["id"])
    response = _run_to_response(row)

    # If a best experiment exists, fetch its config
    if row.get("best_experiment_id"):
        log = ExperimentLog(id)
        top = await log.get_top_experiments(limit=1)
        if top:
            response.best_config = json.loads(top[0].get("config_json", "{}"))

    return response


@router.get("/{id}/experiments", response_model=OptimizeExperimentsResponse)
async def list_experiments(
    id: str,
    sort_by: str = Query(default="score"),
    order: str = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=200),
    user: dict = Depends(get_current_user),
) -> OptimizeExperimentsResponse:
    """List all experiments in a run, sortable by score/iteration/created_at."""
    await _verify_run_ownership(id, user["id"])

    log = ExperimentLog(id)
    rows = await log.get_all_experiments(sort_by=sort_by, order=order, limit=limit)
    total = await log.count_experiments()

    return OptimizeExperimentsResponse(
        experiments=[_exp_to_response(row) for row in rows],
        total=total,
    )


@router.post("/{id}/stop")
async def stop_optimization(
    id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    """Signal a running optimization to stop after the current iteration."""
    run = await _verify_run_ownership(id, user["id"])
    if run["status"] != "running":
        raise HTTPException(
            status_code=400,
            detail=f"Run is not currently running (status={run['status']})",
        )

    redis = _get_redis()
    if redis:
        await redis.set(f"optimize:stop:{id}", "1", ex=86400)

    return {"id": id, "message": "Stop signal sent"}


@router.delete("/{id}")
async def delete_optimization(
    id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    """Delete an optimization run and all its experiments."""
    await _verify_run_ownership(id, user["id"])
    deleted = await ExperimentLog.delete_run(id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Optimization run '{id}' not found")
    return {"deleted": id}
