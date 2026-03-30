"""
Simulation → Execution bridge (Phase 8C).

Connects Phase 8B simulation predictions to Phase 4 strategy decisions:
- Fetches latest completed simulation consensus for a symbol
- Converts consensus into strategy entry/exit signals
- Generates Monte Carlo price paths from simulation data
- Provides simulation-informed confidence scores for the AI overlay
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass
from datetime import UTC, datetime

import aiosqlite

from api.core.database import get_db_path
from api.models.simulation import ConsensusPrediction

logger = logging.getLogger("kalamiq.simulation.bridge")


@dataclass
class SimulationSignal:
    """A strategy signal derived from simulation consensus."""

    symbol: str
    direction: str  # BULLISH, BEARISH, NEUTRAL
    confidence: float  # 0.0 - 1.0
    entry_bias: str  # BUY, SELL, HOLD
    price_target: float
    price_target_low: float
    price_target_high: float
    reasoning: str
    simulation_run_id: str
    timestamp: str


@dataclass
class MonteCarloPath:
    """A single simulated price path for fan chart visualization."""

    percentile: int  # 5, 25, 50, 75, 95
    prices: list[float]


@dataclass
class MonteCarloFan:
    """Monte Carlo probability fan for chart overlay."""

    symbol: str
    current_price: float
    steps: int
    paths: list[MonteCarloPath]  # 5 percentile paths
    timestamp: str


# ── Signal Generation ───────────────────────────────────────────


def consensus_to_signal(
    consensus: ConsensusPrediction,
    symbol: str,
    run_id: str,
) -> SimulationSignal:
    """Convert simulation consensus into a trading signal.

    Rules:
    - BULLISH with confidence > 0.6 → BUY signal
    - BEARISH with confidence > 0.6 → SELL signal
    - Otherwise → HOLD
    - Confidence scaled by bull/bear agreement ratio
    """
    direction = consensus.direction
    conf = consensus.confidence

    # Adjust confidence by agreement strength
    if direction == "BULLISH":
        agreement = consensus.bull_pct / max(consensus.bull_pct + consensus.bear_pct, 0.01)
        adjusted_conf = conf * agreement
        entry_bias = "BUY" if adjusted_conf > 0.6 else "HOLD"
        reasoning = (
            f"Simulation consensus: {consensus.bull_pct:.0%} bullish, "
            f"confidence {adjusted_conf:.0%}. "
            f"Bull case: {consensus.strongest_bull_argument}"
        )
    elif direction == "BEARISH":
        agreement = consensus.bear_pct / max(consensus.bull_pct + consensus.bear_pct, 0.01)
        adjusted_conf = conf * agreement
        entry_bias = "SELL" if adjusted_conf > 0.6 else "HOLD"
        reasoning = (
            f"Simulation consensus: {consensus.bear_pct:.0%} bearish, "
            f"confidence {adjusted_conf:.0%}. "
            f"Bear case: {consensus.strongest_bear_argument}"
        )
    else:
        adjusted_conf = conf * 0.5
        entry_bias = "HOLD"
        reasoning = "Simulation consensus: NEUTRAL — no strong directional bias."

    return SimulationSignal(
        symbol=symbol,
        direction=direction,
        confidence=round(min(adjusted_conf, 1.0), 3),
        entry_bias=entry_bias,
        price_target=consensus.price_target,
        price_target_low=consensus.price_target_low,
        price_target_high=consensus.price_target_high,
        reasoning=reasoning,
        simulation_run_id=run_id,
        timestamp=datetime.now(UTC).isoformat(),
    )


# ── Monte Carlo Fan Generation ──────────────────────────────────


def generate_monte_carlo_fan(
    current_price: float,
    consensus: ConsensusPrediction,
    steps: int = 20,
    n_simulations: int = 500,
) -> MonteCarloFan:
    """Generate Monte Carlo probability fan from simulation consensus.

    Uses consensus direction and confidence to bias the random walk.
    Returns 5 percentile paths (5th, 25th, 50th, 75th, 95th).
    """
    # Derive drift and volatility from consensus
    if consensus.price_target > 0 and current_price > 0:
        expected_move = (consensus.price_target - current_price) / current_price
    else:
        expected_move = 0.0

    # Daily drift from expected move, spread over steps
    drift_per_step = expected_move / max(steps, 1)

    # Volatility from confidence interval width
    if consensus.price_target_high > 0 and consensus.price_target_low > 0 and current_price > 0:
        ci_width = (consensus.price_target_high - consensus.price_target_low) / current_price
        vol_per_step = ci_width / (2 * 1.96 * math.sqrt(max(steps, 1)))
    else:
        vol_per_step = 0.005  # default ~0.5% per step

    # Confidence scales the drift (higher confidence → more directional)
    drift_per_step *= consensus.confidence

    # Run simulations
    all_paths: list[list[float]] = []
    for _ in range(n_simulations):
        path = [current_price]
        price = current_price
        for _ in range(steps):
            shock = random.gauss(drift_per_step, vol_per_step)
            price = price * (1 + shock)
            price = max(price, current_price * 0.8)  # floor at -20%
            path.append(round(price, 2))
        all_paths.append(path)

    # Extract percentiles at each step
    percentiles = [5, 25, 50, 75, 95]
    percentile_paths: list[MonteCarloPath] = []

    for pct in percentiles:
        path_at_pct: list[float] = []
        for step_idx in range(steps + 1):
            values = sorted(p[step_idx] for p in all_paths)
            idx = int(len(values) * pct / 100)
            idx = min(idx, len(values) - 1)
            path_at_pct.append(values[idx])
        percentile_paths.append(MonteCarloPath(percentile=pct, prices=path_at_pct))

    return MonteCarloFan(
        symbol=consensus.direction,  # Will be set by caller
        current_price=current_price,
        steps=steps,
        paths=percentile_paths,
        timestamp=datetime.now(UTC).isoformat(),
    )


# ── Database Queries ─────────────────────────────────────────────


async def get_latest_simulation(
    symbol: str,
    user_id: int,
) -> tuple[dict | None, ConsensusPrediction | None]:
    """Fetch the most recent completed simulation run for a symbol.

    Returns (run_row, consensus) or (None, None) if no completed simulation exists.
    """
    async with aiosqlite.connect(get_db_path()) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """SELECT * FROM simulation_runs
               WHERE user_id = ? AND symbol = ? AND status = 'completed'
               AND consensus_direction IS NOT NULL
               ORDER BY completed_at DESC LIMIT 1""",
            (user_id, symbol),
        )
        row = await cursor.fetchone()
        if not row:
            return None, None

        run = dict(row)
        consensus = ConsensusPrediction(
            direction=run.get("consensus_direction", "NEUTRAL"),
            confidence=run.get("consensus_confidence", 0.5) or 0.5,
            price_target=run.get("consensus_price_target", 0.0) or 0.0,
        )

        # Try to get full consensus from DuckDB
        try:
            import duckdb

            from api.core.config import get_settings

            settings = get_settings()
            conn = duckdb.connect(settings.duckdb_path, read_only=True)
            result = conn.execute(
                """SELECT agent_actions_json FROM simulation_results
                   WHERE run_id = ? ORDER BY tick DESC LIMIT 1""",
                [run["id"]],
            ).fetchone()
            conn.close()
            if result and result[0]:
                # Parse last tick data for more detail
                pass  # Basic consensus from SQLite is sufficient
        except Exception:
            pass

        return run, consensus


async def get_simulation_signal(
    symbol: str,
    user_id: int,
) -> SimulationSignal | None:
    """Get the latest simulation-derived trading signal for a symbol."""
    run, consensus = await get_latest_simulation(symbol, user_id)
    if not run or not consensus:
        return None

    return consensus_to_signal(consensus, symbol, run["id"])


async def get_simulation_monte_carlo(
    symbol: str,
    user_id: int,
    current_price: float,
    steps: int = 20,
) -> MonteCarloFan | None:
    """Get Monte Carlo fan chart data based on latest simulation."""
    run, consensus = await get_latest_simulation(symbol, user_id)
    if not run or not consensus:
        return None

    fan = generate_monte_carlo_fan(current_price, consensus, steps=steps)
    fan.symbol = symbol
    return fan
