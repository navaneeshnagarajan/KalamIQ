"""
Backtest REST endpoints (Phase 5).

All endpoints are auth-protected.
POST /api/backtest/run         — enqueue a backtest job
GET  /api/backtest/runs        — list all backtest runs
GET  /api/backtest/{id}        — get backtest status and results
GET  /api/backtest/{id}/progress — lightweight progress check
POST /api/backtest/compare     — compare multiple runs side-by-side
DELETE /api/backtest/{id}      — delete a backtest run

Rate limit: POST /api/backtest/run max 3/minute (backtests are expensive).
"""

import asyncio
import json

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query

from api.core.auth import get_current_user
from api.core.database import get_db_path
from api.core.redis import get_redis_pool
from api.models.backtest import (
    BacktestCompareRequest,
    BacktestListResponse,
    BacktestResult,
    BacktestRunRequest,
    BacktestStatus,
)
from api.services.backtest.worker import enqueue_backtest, run_backtest_job

# Store background task refs to prevent GC (review B4)
_bg_tasks: set[asyncio.Task] = set()

router = APIRouter(prefix="/api/backtest", tags=["backtest"])


def _get_redis():
    try:
        return get_redis_pool()
    except RuntimeError:
        return None


async def _get_result_from_redis(job_id: str) -> BacktestResult | None:
    """Try to get a backtest result from Redis (fast path)."""
    redis = _get_redis()
    if not redis:
        return None
    try:
        data = await redis.get(f"backtest:{job_id}:result")
        if data:
            return BacktestResult.model_validate_json(data)
        status = await redis.get(f"backtest:{job_id}:status")
        if status:
            error = await redis.get(f"backtest:{job_id}:error") or None
            return BacktestResult(
                id=job_id,
                strategy_id="",
                status=BacktestStatus(status),
                symbol="",
                from_date="",
                to_date="",
                error=error,
            )
    except Exception:
        pass
    return None


async def _get_result_from_db(job_id: str) -> BacktestResult | None:
    """Load backtest run metadata from SQLite."""
    try:
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM backtest_runs WHERE id = ?", [job_id])
            row = await cursor.fetchone()
            if not row:
                return None
            return BacktestResult(
                id=row["id"],
                strategy_id=row["strategy_id"],
                status=BacktestStatus(row["status"]),
                symbol=row["symbol"],
                from_date=row["from_date"],
                to_date=row["to_date"],
                config=json.loads(row["config_json"] or "{}"),
                error=row["error"] or None,
                started_at=row["started_at"],
                completed_at=row["completed_at"],
            )
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/run")
async def run_backtest(
    req: BacktestRunRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    """Enqueue a backtest job. Returns job ID and status='queued'."""
    redis = _get_redis()
    job_id = await enqueue_backtest(req, redis)

    # Write metadata to SQLite
    try:
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """INSERT OR IGNORE INTO backtest_runs
                   (id, strategy_id, symbol, from_date, to_date, config_json, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'queued')""",
                [job_id, req.strategy_id, req.symbol, req.from_date, req.to_date, json.dumps(req.config or {})],
            )
            await db.commit()
    except Exception:
        pass

    # Run in background — store task ref to prevent GC + log errors
    ctx = {"redis": redis}
    task = asyncio.create_task(run_backtest_job(ctx, job_id, req))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)

    return {"id": job_id, "status": "queued"}


@router.get("/runs", response_model=BacktestListResponse)
async def list_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(get_current_user),
) -> BacktestListResponse:
    """List all backtest runs (paginated), newest first."""
    runs: list[BacktestResult] = []
    try:
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT * FROM backtest_runs
                   ORDER BY started_at DESC LIMIT ? OFFSET ?""",
                [limit, offset],
            )
            rows = await cursor.fetchall()
            for row in rows:
                runs.append(
                    BacktestResult(
                        id=row["id"],
                        strategy_id=row["strategy_id"],
                        status=BacktestStatus(row["status"]),
                        symbol=row["symbol"],
                        from_date=row["from_date"],
                        to_date=row["to_date"],
                        config=json.loads(row["config_json"] or "{}"),
                        error=row["error"] or None,
                        started_at=row["started_at"],
                        completed_at=row["completed_at"],
                    )
                )
    except Exception:
        pass
    return BacktestListResponse(runs=runs)


@router.get("/{id}", response_model=BacktestResult)
async def get_backtest(
    id: str,
    user: dict = Depends(get_current_user),
) -> BacktestResult:
    """Get backtest status and full results by job ID."""
    # Try Redis first (fast path for running jobs)
    result = await _get_result_from_redis(id)
    if result:
        return result

    # Fall back to SQLite
    result = await _get_result_from_db(id)
    if result:
        return result

    raise HTTPException(status_code=404, detail=f"Backtest job '{id}' not found")


@router.get("/{id}/progress")
async def get_progress(
    id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    """Lightweight progress check for a running backtest job."""
    redis = _get_redis()
    status = "unknown"
    progress = 0

    if redis:
        try:
            status = await redis.get(f"backtest:{id}:status") or "unknown"
            prog = await redis.get(f"backtest:{id}:progress")
            progress = int(prog) if prog else 0
        except Exception:
            pass

    return {"id": id, "status": status, "progress": progress}


@router.post("/compare")
async def compare_runs(
    req: BacktestCompareRequest,
    user: dict = Depends(get_current_user),
) -> list[BacktestResult]:
    """Compare multiple backtest runs side-by-side (up to 4)."""
    results = []
    for run_id in req.run_ids:
        result = await _get_result_from_redis(run_id)
        if not result:
            result = await _get_result_from_db(run_id)
        if result:
            results.append(result)
        else:
            raise HTTPException(status_code=404, detail=f"Backtest run '{run_id}' not found")
    return results


@router.delete("/{id}")
async def delete_backtest(
    id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    """Delete a backtest run and its results."""
    deleted = False

    # Delete from SQLite
    try:
        async with aiosqlite.connect(get_db_path()) as db:
            cursor = await db.execute("DELETE FROM backtest_runs WHERE id = ?", [id])
            await db.commit()
            deleted = cursor.rowcount > 0
    except Exception:
        pass

    # Clean up Redis keys
    redis = _get_redis()
    if redis:
        try:
            for suffix in ("status", "progress", "result", "error"):
                await redis.delete(f"backtest:{id}:{suffix}")
        except Exception:
            pass

    if not deleted:
        raise HTTPException(status_code=404, detail=f"Backtest run '{id}' not found")

    return {"deleted": id}
