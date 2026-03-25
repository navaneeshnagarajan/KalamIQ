"""
api/services/backtest/worker.py — ARQ background worker for backtests (Phase 5).

Long-running backtest jobs enqueued via ARQ (Redis task queue).
Job lifecycle:
  1. enqueue_backtest() sets status to 'queued' in Redis
  2. run_backtest_job() is called by ARQ worker
  3. Status updated to 'running', then 'complete' or 'failed'

Redis key patterns:
  backtest:{job_id}:status    — "queued" | "running" | "complete" | "failed" (TTL 24h)
  backtest:{job_id}:progress  — 0-100 (TTL 24h)
  backtest:{job_id}:error     — error message (TTL 24h, only set on failure)
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from api.core.redis import get_redis_pool
from api.models.backtest import BacktestRunRequest, BacktestStatus
from api.services.backtest.engine import BacktestEngine

_TTL = int(timedelta(hours=24).total_seconds())


def get_redis():
    """Thin wrapper so tests can patch it easily."""
    try:
        return get_redis_pool()
    except RuntimeError:
        return None


async def enqueue_backtest(request: BacktestRunRequest, redis=None) -> str:
    """Set initial 'queued' status in Redis and return a job ID.

    The caller is responsible for actually submitting the ARQ task.
    This function just creates the Redis tracking keys.
    """
    job_id = str(uuid.uuid4())
    r = redis or get_redis()
    if r:
        await r.set(f"backtest:{job_id}:status", "queued", ex=_TTL)
        await r.set(f"backtest:{job_id}:progress", "0", ex=_TTL)
    return job_id


async def run_backtest_job(ctx: dict, job_id: str, request: BacktestRunRequest) -> None:
    """ARQ task: run the backtest engine and update Redis with progress/results.

    Args:
        ctx: ARQ context dict (contains 'redis' key from ARQ WorkerSettings).
        job_id: The unique job identifier.
        request: BacktestRunRequest.
    """
    redis = get_redis() or ctx.get("redis")

    async def _set(key: str, value: str) -> None:
        if redis:
            await redis.set(key, value, ex=_TTL)

    await _set(f"backtest:{job_id}:status", "running")
    await _set(f"backtest:{job_id}:progress", "10")

    try:
        engine = BacktestEngine(request)
        await _set(f"backtest:{job_id}:progress", "30")

        result = await engine.run()
        await _set(f"backtest:{job_id}:progress", "90")

        if result.status == BacktestStatus.failed:
            await _set(f"backtest:{job_id}:status", "failed")
            await _set(f"backtest:{job_id}:error", result.error or "Unknown error")
        else:
            # Store result JSON in Redis for quick access (supplemented by DuckDB for full data)
            if redis:
                await redis.set(
                    f"backtest:{job_id}:result",
                    result.model_dump_json(),
                    ex=_TTL,
                )
            await _set(f"backtest:{job_id}:status", "complete")
            await _set(f"backtest:{job_id}:progress", "100")

    except Exception as e:
        await _set(f"backtest:{job_id}:status", "failed")
        await _set(f"backtest:{job_id}:error", str(e))


# ARQ WorkerSettings — used when running `arq api.services.backtest.worker.WorkerSettings`
class WorkerSettings:
    functions = [run_backtest_job]
    # Redis settings picked up from ARQ_REDIS_SETTINGS env or default localhost
