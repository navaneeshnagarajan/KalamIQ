"""
Simulation log for the MiroFish multi-agent market simulation (Phase 8B).

Handles persistence of simulation runs, agents, and trades across SQLite.
Follows the exact pattern of experiment_log.py from Phase 8A.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

import aiosqlite
from fastapi import HTTPException

from api.core.database import get_db_path

logger = logging.getLogger("kalamiq.simulation.log")


class SimulationLog:
    """Persistent tracking for simulation runs, agents, and trades."""

    def __init__(self, run_id: str):
        self.run_id = run_id

    # ── Agent-level operations ──────────────────────────────────────

    async def create_agents_bulk(self, agents: list[dict]) -> None:
        """Bulk-insert agent records into SQLite.

        Each dict must have: id, persona, name, personality_json (optional).
        """
        if not agents:
            return
        async with aiosqlite.connect(get_db_path()) as db:
            await db.executemany(
                """INSERT OR IGNORE INTO simulation_agents
                   (id, run_id, persona, name, personality_json,
                    position_side, position_size, entry_price, pnl,
                    confidence, accuracy_score, last_action, last_reasoning, memory_json)
                   VALUES (?, ?, ?, ?, ?, 'FLAT', 0, 0, 0, 0.5, 0.5, 'HOLD', '', '[]')""",
                [
                    (
                        a["id"],
                        self.run_id,
                        a["persona"],
                        a["name"],
                        json.dumps(a.get("personality_json", {})),
                    )
                    for a in agents
                ],
            )
            await db.commit()

    async def update_agent(self, agent_id: str, **kwargs) -> None:
        """Update a single agent's mutable state fields.

        Accepted kwargs: position_side, position_size, entry_price, pnl,
        confidence, accuracy_score, last_action, last_reasoning, memory_json.
        """
        allowed = {
            "position_side",
            "position_size",
            "entry_price",
            "pnl",
            "confidence",
            "accuracy_score",
            "last_action",
            "last_reasoning",
            "memory_json",
        }
        fields = {k: v for k, v in kwargs.items() if k in allowed}
        if not fields:
            return
        sets = ", ".join(f"{k} = ?" for k in fields)
        params = list(fields.values()) + [agent_id]
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                f"UPDATE simulation_agents SET {sets} WHERE id = ?",  # noqa: S608
                params,
            )
            await db.commit()

    async def get_agents(self) -> list[dict]:
        """Fetch all agents for this simulation run."""
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM simulation_agents WHERE run_id = ? ORDER BY persona, name",
                [self.run_id],
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    # ── Trade-level operations ──────────────────────────────────────

    async def record_trade(
        self,
        agent_id: str,
        tick: int,
        action: str,
        quantity: int,
        price: float,
        reasoning: str = "",
        confidence: float = 0.5,
    ) -> None:
        """Insert a single agent trade record."""
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """INSERT INTO simulation_agent_trades
                   (run_id, agent_id, tick, action, quantity, price, reasoning, confidence)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.run_id,
                    agent_id,
                    tick,
                    action,
                    quantity,
                    price,
                    reasoning,
                    confidence,
                ),
            )
            await db.commit()

    async def get_trades(self, limit: int = 200) -> list[dict]:
        """Fetch recent trades for this simulation run, newest first."""
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT t.*, a.name AS agent_name, a.persona
                   FROM simulation_agent_trades t
                   JOIN simulation_agents a ON a.id = t.agent_id
                   WHERE t.run_id = ?
                   ORDER BY t.tick DESC, t.id DESC
                   LIMIT ?""",
                (self.run_id, limit),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    # ── Run-level operations ────────────────────────────────────────

    @staticmethod
    async def create_run(
        run_id: str,
        user_id: int,
        symbol: str,
        market_date: str,
        agent_count: int,
        scenario_text: str,
        config_json: str,
    ) -> None:
        """Create a new simulation run record with status='pending'."""
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """INSERT INTO simulation_runs
                   (id, user_id, symbol, market_date, agent_count,
                    scenario_text, config_json, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')""",
                (
                    run_id,
                    user_id,
                    symbol,
                    market_date,
                    agent_count,
                    scenario_text,
                    config_json,
                ),
            )
            await db.commit()

    @staticmethod
    async def update_run_status(
        run_id: str,
        status: str,
        total_ticks: int | None = None,
        consensus_direction: str | None = None,
        consensus_confidence: float | None = None,
        consensus_price_target: float | None = None,
        report_markdown: str | None = None,
        error: str | None = None,
    ) -> None:
        """Update run status and result fields."""
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(get_db_path()) as db:
            sets: list[str] = ["status = ?"]
            params: list = [status]

            if total_ticks is not None:
                sets.append("total_ticks = ?")
                params.append(total_ticks)
            if consensus_direction is not None:
                sets.append("consensus_direction = ?")
                params.append(consensus_direction)
            if consensus_confidence is not None:
                sets.append("consensus_confidence = ?")
                params.append(consensus_confidence)
            if consensus_price_target is not None:
                sets.append("consensus_price_target = ?")
                params.append(consensus_price_target)
            if report_markdown is not None:
                sets.append("report_markdown = ?")
                params.append(report_markdown)
            if error is not None:
                sets.append("error = ?")
                params.append(error)
            if status == "running":
                sets.append("started_at = ?")
                params.append(now)
            if status in ("completed", "stopped", "failed"):
                sets.append("completed_at = ?")
                params.append(now)

            params.append(run_id)
            await db.execute(
                f"UPDATE simulation_runs SET {', '.join(sets)} WHERE id = ?",  # noqa: S608
                params,
            )
            await db.commit()

    @staticmethod
    async def get_run(run_id: str) -> dict | None:
        """Fetch a single simulation run by id."""
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM simulation_runs WHERE id = ?", [run_id])
            row = await cursor.fetchone()
            return dict(row) if row else None

    @staticmethod
    async def list_runs(user_id: int, limit: int = 20, offset: int = 0) -> list[dict]:
        """List all simulation runs for a user, newest first."""
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT * FROM simulation_runs
                   WHERE user_id = ?
                   ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                (user_id, limit, offset),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    async def delete_run(run_id: str) -> bool:
        """Delete a simulation run and all associated agents and trades."""
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute("DELETE FROM simulation_agent_trades WHERE run_id = ?", [run_id])
            await db.execute("DELETE FROM simulation_agents WHERE run_id = ?", [run_id])
            cursor = await db.execute("DELETE FROM simulation_runs WHERE id = ?", [run_id])
            await db.commit()
            return (cursor.rowcount or 0) > 0

    @staticmethod
    async def verify_run_ownership(run_id: str, user_id: int) -> dict:
        """Fetch run and verify it belongs to the requesting user.

        Returns the run dict if ownership is confirmed.

        Raises:
            HTTPException: 404 if run not found or does not belong to user.
        """
        row = await SimulationLog.get_run(run_id)
        if not row or row["user_id"] != user_id:
            raise HTTPException(
                status_code=404,
                detail=f"Simulation run '{run_id}' not found",
            )
        return row
