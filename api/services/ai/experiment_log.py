"""
Experiment log for the strategy optimizer (Phase 8A).

Handles persistence of optimization runs and individual experiments
across SQLite (metadata) and DuckDB (analytical results).
"""

import json
import logging
import uuid
from datetime import UTC, datetime

import aiosqlite

from api.core.database import get_db_path

logger = logging.getLogger("kalamiq.optimize.log")


class ExperimentLog:
    """Persistent experiment tracking for optimization runs."""

    def __init__(self, run_id: str):
        self.run_id = run_id

    # ── Experiment-level operations ─────────────────────────────────

    async def create_experiment(
        self,
        iteration: int,
        config: dict,
        mutation_source: str,
        reasoning: str = "",
        parent_id: str | None = None,
        backtest_job_id: str = "",
    ) -> str:
        """Insert a new experiment into SQLite. Returns experiment_id."""
        experiment_id = str(uuid.uuid4())
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """INSERT INTO optimization_experiments
                   (id, run_id, iteration, config_json, status,
                    mutation_source, mutation_reasoning, parent_experiment_id, backtest_job_id)
                   VALUES (?, ?, ?, ?, 'queued', ?, ?, ?, ?)""",
                (
                    experiment_id,
                    self.run_id,
                    iteration,
                    json.dumps(config),
                    mutation_source,
                    reasoning,
                    parent_id,
                    backtest_job_id,
                ),
            )
            await db.commit()
        return experiment_id

    async def complete_experiment(
        self,
        experiment_id: str,
        stats: dict,
        score: float,
        equity_curve: list | None = None,
    ) -> None:
        """Mark experiment complete in SQLite + store in DuckDB."""
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """UPDATE optimization_experiments
                   SET status = 'complete', score = ?, stats_json = ?, completed_at = ?
                   WHERE id = ?""",
                (score, json.dumps(stats), now, experiment_id),
            )
            await db.commit()

        # Store in DuckDB for analytical queries (run in thread to avoid blocking)
        try:
            import asyncio

            # Fetch iteration/config from SQLite first (async)
            async with aiosqlite.connect(get_db_path()) as db:
                db.row_factory = aiosqlite.Row
                cursor = await db.execute(
                    "SELECT iteration, config_json FROM optimization_experiments WHERE id = ?",
                    [experiment_id],
                )
                row = await cursor.fetchone()

            if row:
                run_id = self.run_id
                iteration = row["iteration"]
                config_json = row["config_json"]
                stats_json = json.dumps(stats)
                curve_json = json.dumps(equity_curve or [])

                def _write_duckdb():
                    import duckdb

                    from api.core.config import get_settings

                    settings = get_settings()
                    conn = duckdb.connect(settings.duckdb_path)
                    conn.execute(
                        """INSERT OR REPLACE INTO optimization_results
                           (experiment_id, run_id, iteration, config_json, stats_json, equity_curve_json, score)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (experiment_id, run_id, iteration, config_json, stats_json, curve_json, score),
                    )
                    conn.close()

                await asyncio.to_thread(_write_duckdb)
        except Exception as e:
            logger.warning("DuckDB write failed (non-fatal): %s", e)

    async def fail_experiment(self, experiment_id: str, error: str) -> None:
        """Mark experiment as failed."""
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """UPDATE optimization_experiments
                   SET status = 'failed', mutation_reasoning = ?, completed_at = ?
                   WHERE id = ?""",
                (f"FAILED: {error}", now, experiment_id),
            )
            await db.commit()

    async def get_top_experiments(self, limit: int = 10) -> list[dict]:
        """Get top experiments by score for LLM analysis."""
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT * FROM optimization_experiments
                   WHERE run_id = ? AND status = 'complete' AND score IS NOT NULL
                   ORDER BY score DESC LIMIT ?""",
                (self.run_id, limit),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_all_experiments(
        self,
        sort_by: str = "score",
        order: str = "desc",
        limit: int = 50,
    ) -> list[dict]:
        """Get all experiments for a run."""
        valid_sorts = {"score", "iteration", "created_at"}
        col = sort_by if sort_by in valid_sorts else "score"
        direction = "DESC" if order == "desc" else "ASC"
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                f"""SELECT * FROM optimization_experiments
                    WHERE run_id = ?
                    ORDER BY {col} {direction} NULLS LAST
                    LIMIT ?""",  # noqa: S608
                (self.run_id, limit),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def count_experiments(self) -> int:
        """Count total experiments for this run."""
        async with aiosqlite.connect(get_db_path()) as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM optimization_experiments WHERE run_id = ?",
                [self.run_id],
            )
            row = await cursor.fetchone()
            return row[0] if row else 0

    # ── Run-level operations ────────────────────────────────────────

    @staticmethod
    async def create_run(
        run_id: str,
        user_id: int,
        program_text: str,
        strategy_id: str,
        symbol: str,
        from_date: str,
        to_date: str,
        mutation_mode: str,
        max_iterations: int,
        concurrency: int,
        goal_json: str,
        baseline_config_json: str,
    ) -> None:
        """Create a new optimization run record."""
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """INSERT INTO optimization_runs
                   (id, user_id, program_text, strategy_id, symbol, from_date, to_date,
                    status, mutation_mode, max_iterations, concurrency,
                    goal_json, baseline_config_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)""",
                (
                    run_id,
                    user_id,
                    program_text,
                    strategy_id,
                    symbol,
                    from_date,
                    to_date,
                    mutation_mode,
                    max_iterations,
                    concurrency,
                    goal_json,
                    baseline_config_json,
                ),
            )
            await db.commit()

    @staticmethod
    async def update_run_status(
        run_id: str,
        status: str,
        best_experiment_id: str | None = None,
        best_score: float | None = None,
        total_experiments: int | None = None,
        error: str | None = None,
    ) -> None:
        """Update run status and best result."""
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(get_db_path()) as db:
            sets: list[str] = ["status = ?"]
            params: list = [status]
            if best_experiment_id is not None:
                sets.append("best_experiment_id = ?")
                params.append(best_experiment_id)
            if best_score is not None:
                sets.append("best_score = ?")
                params.append(best_score)
            if total_experiments is not None:
                sets.append("total_experiments = ?")
                params.append(total_experiments)
            if error is not None:
                sets.append("error = ?")
                params.append(error)
            if status == "running":
                sets.append("started_at = ?")
                params.append(now)
            if status in ("converged", "stopped", "failed"):
                sets.append("completed_at = ?")
                params.append(now)
            params.append(run_id)
            await db.execute(
                f"UPDATE optimization_runs SET {', '.join(sets)} WHERE id = ?",  # noqa: S608
                params,
            )
            await db.commit()

    @staticmethod
    async def get_run(run_id: str) -> dict | None:
        """Get a single optimization run."""
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM optimization_runs WHERE id = ?", [run_id])
            row = await cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    async def list_runs(user_id: int, limit: int = 20, offset: int = 0) -> list[dict]:
        """List all runs for a user, newest first."""
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT * FROM optimization_runs
                   WHERE user_id = ?
                   ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                (user_id, limit, offset),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    async def delete_run(run_id: str) -> bool:
        """Delete a run and all its experiments."""
        async with aiosqlite.connect(get_db_path()) as db:
            # Delete experiments first (no FK constraint, but tidy)
            await db.execute("DELETE FROM optimization_experiments WHERE run_id = ?", [run_id])
            cursor = await db.execute("DELETE FROM optimization_runs WHERE id = ?", [run_id])
            await db.commit()
            return (cursor.rowcount or 0) > 0
