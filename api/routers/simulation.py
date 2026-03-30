"""
MiroFish Market Simulation REST endpoints (Phase 8B).

All endpoints are auth-protected. Follows the exact pattern of optimize.py.

POST   /api/simulation/run              — start a simulation run
GET    /api/simulation/runs             — list all simulation runs
GET    /api/simulation/{id}             — get run status + consensus
GET    /api/simulation/{id}/agents      — get agent states
GET    /api/simulation/{id}/predictions — get predictions + price path + trades
POST   /api/simulation/{id}/inject      — inject a live scenario
POST   /api/simulation/{id}/stop        — stop a running simulation
DELETE /api/simulation/{id}             — delete a simulation run
GET    /api/simulation/{id}/report      — get or generate the report
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from api.core.auth import get_current_user
from api.core.redis import get_redis_pool
from api.models.simulation import (
    AgentAction,
    AgentPersona,
    AgentState,
    AgentTradeRecord,
    ConsensusPrediction,
    ScenarioInjectRequest,
    SimulationAgentsResponse,
    SimulationListResponse,
    SimulationPredictionsResponse,
    SimulationReportResponse,
    SimulationRunRequest,
    SimulationRunResponse,
    SimulationStatus,
)
from api.services.ai.simulation_log import SimulationLog

# Store background task refs to prevent GC (mirrors optimize.py)
_bg_tasks: set[asyncio.Task] = set()

# Registry of active MarketSimulation instances by run_id
# Used for live scenario injection and stop signals
_active_simulations: dict[str, Any] = {}

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


def _get_redis():
    """Get Redis pool safely — returns None if Redis is not initialised."""
    try:
        return get_redis_pool()
    except RuntimeError:
        return None


async def _verify_run_ownership(run_id: str, user_id: int) -> dict:
    """Fetch run and verify it belongs to the user.

    Returns the run dict on success, raises HTTP 404 otherwise.
    Delegates to SimulationLog.verify_run_ownership for consistent error messaging.
    """
    return await SimulationLog.verify_run_ownership(run_id, user_id)


def _row_to_response(row: dict) -> SimulationRunResponse:
    """Convert a simulation_runs SQLite row to SimulationRunResponse."""
    consensus: ConsensusPrediction | None = None
    if row.get("consensus_direction"):
        consensus = ConsensusPrediction(
            direction=row["consensus_direction"],
            confidence=row.get("consensus_confidence") or 0.5,
            price_target=row.get("consensus_price_target") or 0.0,
        )
    return SimulationRunResponse(
        id=row["id"],
        status=SimulationStatus(row["status"]),
        symbol=row["symbol"],
        market_date=row["market_date"],
        agent_count=row.get("agent_count", 50),
        scenario_text=row.get("scenario_text", ""),
        total_ticks=row.get("total_ticks", 0),
        consensus=consensus,
        started_at=row.get("started_at"),
        completed_at=row.get("completed_at"),
        error=row.get("error"),
    )


def _row_to_agent_state(row: dict) -> AgentState:
    """Convert a simulation_agents SQLite row to AgentState."""
    return AgentState(
        id=row["id"],
        persona=AgentPersona(row["persona"]),
        name=row["name"],
        position_side=row.get("position_side", "FLAT"),
        position_size=row.get("position_size", 0),
        pnl=row.get("pnl", 0.0),
        confidence=row.get("confidence", 0.5),
        accuracy_score=row.get("accuracy_score", 0.5),
        last_action=row.get("last_action", "HOLD"),
        last_reasoning=row.get("last_reasoning", ""),
    )


def _row_to_trade_record(row: dict) -> AgentTradeRecord:
    """Convert a simulation_agent_trades row (with joined agent fields) to AgentTradeRecord."""
    return AgentTradeRecord(
        agent_id=row["agent_id"],
        agent_name=row.get("agent_name", ""),
        persona=AgentPersona(row["persona"]),
        tick=row["tick"],
        action=AgentAction(row["action"]),
        quantity=row.get("quantity", 0),
        price=row.get("price", 0.0),
        reasoning=row.get("reasoning", ""),
        confidence=row.get("confidence", 0.5),
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/run")
async def start_simulation(
    req: SimulationRunRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    """Parse request, create run record, and launch background simulation.

    Rate limited to 2 concurrent active runs per user.

    Returns run id and initial status='pending'.
    """
    # Rate limit: max 2 concurrent active runs per user
    active_runs = await SimulationLog.list_runs(user["id"], limit=10, offset=0)
    active_count = sum(1 for r in active_runs if r["status"] in ("pending", "running"))
    if active_count >= 2:
        raise HTTPException(
            status_code=429,
            detail="Maximum 2 concurrent simulation runs. Stop or delete existing runs first.",
        )

    run_id = str(uuid.uuid4())
    config = req.config

    # Persist run metadata
    await SimulationLog.create_run(
        run_id=run_id,
        user_id=user["id"],
        symbol=req.symbol,
        market_date=req.market_date,
        agent_count=config.agent_count,
        scenario_text=req.scenario_text,
        config_json=json.dumps(config.model_dump()),
    )

    # Build simulation instance
    redis = _get_redis()
    from api.services.ai.market_sim import MarketSimulation

    simulation = MarketSimulation(
        run_id=run_id,
        request=req,
        redis=redis,
    )

    # Register for live injection/stop access
    _active_simulations[run_id] = simulation

    # Launch background task — store ref to prevent GC
    task = asyncio.create_task(simulation.run(), name=f"simulation-{run_id}")
    _bg_tasks.add(task)

    def _cleanup(t: asyncio.Task) -> None:
        _bg_tasks.discard(t)
        _active_simulations.pop(run_id, None)

    task.add_done_callback(_cleanup)

    return {"id": run_id, "status": "pending"}


@router.get("/runs", response_model=SimulationListResponse)
async def list_simulations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(get_current_user),
) -> SimulationListResponse:
    """List all simulation runs for the current user, newest first."""
    rows = await SimulationLog.list_runs(user["id"], limit, offset)
    return SimulationListResponse(runs=[_row_to_response(row) for row in rows])


@router.get("/{id}", response_model=SimulationRunResponse)
async def get_simulation(
    id: str,
    user: dict = Depends(get_current_user),
) -> SimulationRunResponse:
    """Get simulation run status, consensus, and metadata."""
    row = await _verify_run_ownership(id, user["id"])
    response = _row_to_response(row)

    # If simulation is still active, enrich consensus from live state
    sim = _active_simulations.get(id)
    if sim and sim._consensus:
        response.consensus = sim._consensus

    return response


@router.get("/{id}/agents", response_model=SimulationAgentsResponse)
async def get_simulation_agents(
    id: str,
    user: dict = Depends(get_current_user),
) -> SimulationAgentsResponse:
    """Get current agent states for a simulation run.

    For running simulations, returns live in-memory state.
    For completed simulations, returns persisted SQLite state.
    """
    await _verify_run_ownership(id, user["id"])

    # Check live simulation first
    sim = _active_simulations.get(id)
    if sim and sim._agents:
        agents = [
            AgentState(
                id=a.personality.id,
                persona=a.personality.persona,
                name=a.personality.name,
                position_side=a.position_side,
                position_size=a.position_size,
                pnl=round(a.pnl, 2),
                confidence=round(a.confidence, 4),
                accuracy_score=round(a.accuracy_score, 4),
                last_action=a.last_action,
                last_reasoning=a.last_reasoning,
            )
            for a in sim.get_current_agents()
        ]
        return SimulationAgentsResponse(agents=agents)

    # Fall back to SQLite
    log = SimulationLog(id)
    rows = await log.get_agents()
    return SimulationAgentsResponse(agents=[_row_to_agent_state(row) for row in rows])


@router.get("/{id}/predictions", response_model=SimulationPredictionsResponse)
async def get_simulation_predictions(
    id: str,
    user: dict = Depends(get_current_user),
) -> SimulationPredictionsResponse:
    """Get consensus predictions, price path, and agent trades for a run."""
    row = await _verify_run_ownership(id, user["id"])

    # Resolve consensus
    consensus: ConsensusPrediction
    sim = _active_simulations.get(id)
    if sim and sim._consensus:
        consensus = sim._consensus
    elif row.get("consensus_direction"):
        consensus = ConsensusPrediction(
            direction=row["consensus_direction"],
            confidence=row.get("consensus_confidence") or 0.5,
            price_target=row.get("consensus_price_target") or 0.0,
        )
    else:
        consensus = ConsensusPrediction()

    # Price path from live simulation or empty (DuckDB query could be added later)
    price_path: list[dict] = []
    if sim:
        price_path = sim.get_price_path()

    # Trades from SQLite
    log = SimulationLog(id)
    trade_rows = await log.get_trades(limit=200)
    trades = [_row_to_trade_record(r) for r in trade_rows]

    return SimulationPredictionsResponse(
        consensus=consensus,
        price_path=price_path,
        agent_trades=trades,
    )


@router.post("/{id}/inject")
async def inject_scenario(
    id: str,
    req: ScenarioInjectRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    """Inject a live market scenario into a running simulation.

    The scenario shifts agent sentiment and price dynamics for a duration
    proportional to severity.
    """
    row = await _verify_run_ownership(id, user["id"])
    if row["status"] != "running":
        raise HTTPException(
            status_code=400,
            detail=f"Simulation is not currently running (status={row['status']})",
        )

    sim = _active_simulations.get(id)
    if not sim:
        raise HTTPException(
            status_code=404,
            detail="Simulation process not found. It may have completed.",
        )

    from api.services.ai.scenarios import (
        create_custom_scenario,
        get_predefined_scenario,
    )

    effect = get_predefined_scenario(req.scenario_text)
    if effect is None:
        effect = create_custom_scenario(req.scenario_text, req.severity)

    sim.inject_scenario(effect)

    return {
        "id": id,
        "message": f"Scenario injected: {effect.description}",
        "duration_ticks": effect.duration_ticks,
    }


@router.post("/{id}/stop")
async def stop_simulation(
    id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    """Signal a running simulation to stop after the current tick."""
    row = await _verify_run_ownership(id, user["id"])
    if row["status"] != "running":
        raise HTTPException(
            status_code=400,
            detail=f"Simulation is not currently running (status={row['status']})",
        )

    # Set in-memory stop flag (works even without Redis)
    sim = _active_simulations.get(id)
    if sim:
        sim._stop_requested = True

    # Also set Redis stop signal for redundancy
    redis = _get_redis()
    if redis:
        try:
            await redis.set(f"simulation:stop:{id}", "1", ex=86400)
        except Exception:
            pass

    return {"id": id, "message": "Stop signal sent"}


@router.delete("/{id}")
async def delete_simulation(
    id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    """Delete a simulation run and all associated agents and trades."""
    row = await _verify_run_ownership(id, user["id"])

    # Cancel live task if still running
    if row["status"] in ("pending", "running"):
        sim = _active_simulations.get(id)
        if sim:
            redis = _get_redis()
            if redis:
                try:
                    await redis.set(f"simulation:stop:{id}", "1", ex=86400)
                except Exception:
                    pass

    deleted = await SimulationLog.delete_run(id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"Simulation run '{id}' not found",
        )
    _active_simulations.pop(id, None)
    return {"deleted": id}


@router.get("/{id}/report", response_model=SimulationReportResponse)
async def get_simulation_report(
    id: str,
    regenerate: bool = Query(default=False, description="Force regeneration even if cached"),
    user: dict = Depends(get_current_user),
) -> SimulationReportResponse:
    """Get or generate the AI report for a completed simulation.

    If a cached report exists and regenerate=False, returns the cached version.
    Otherwise calls Claude (with template fallback) to generate a fresh report.

    The simulation must be in 'completed' or 'stopped' status.
    """
    row = await _verify_run_ownership(id, user["id"])
    if row["status"] not in ("completed", "stopped"):
        raise HTTPException(
            status_code=400,
            detail=f"Report only available for completed/stopped runs (status={row['status']})",
        )

    # Return cached report if available and not forcing regeneration
    if row.get("report_markdown") and not regenerate:
        consensus = ConsensusPrediction(
            direction=row.get("consensus_direction", "NEUTRAL"),
            confidence=row.get("consensus_confidence") or 0.5,
            price_target=row.get("consensus_price_target") or 0.0,
        )
        return SimulationReportResponse(
            report_markdown=row["report_markdown"],
            consensus=consensus,
            generated_by="cache",
        )

    # Build consensus from DB
    consensus = ConsensusPrediction(
        direction=row.get("consensus_direction", "NEUTRAL"),
        confidence=row.get("consensus_confidence") or 0.5,
        price_target=row.get("consensus_price_target") or 0.0,
    )

    # Fetch agent states
    log = SimulationLog(id)
    agent_rows = await log.get_agents()
    agent_states = [_row_to_agent_state(r) for r in agent_rows]

    # Price path from live sim if available, otherwise empty
    sim = _active_simulations.get(id)
    price_path = sim.get_price_path() if sim else []

    # Generate report
    from api.services.ai.report_agent import generate_simulation_report

    report_markdown, provider_used = await generate_simulation_report(
        run_id=id,
        symbol=row["symbol"],
        market_date=row["market_date"],
        consensus=consensus,
        agent_states=agent_states,
        price_path=price_path,
        scenario_text=row.get("scenario_text", ""),
    )

    # Cache the report
    await SimulationLog.update_run_status(
        id,
        row["status"],
        report_markdown=report_markdown,
    )

    return SimulationReportResponse(
        report_markdown=report_markdown,
        consensus=consensus,
        generated_by=provider_used,
    )


# ── Phase 8C: Simulation → Execution Bridge ─────────────────────


@router.get("/bridge/{symbol}")
async def get_simulation_bridge(
    symbol: str,
    current_price: float = Query(default=0, description="Current spot price for Monte Carlo"),
    steps: int = Query(default=20, ge=5, le=50),
    user: dict = Depends(get_current_user),
) -> dict:
    """Get simulation-derived signal + Monte Carlo fan for a symbol.

    Fetches the latest completed simulation for this symbol/user and returns:
    - Trading signal (direction, confidence, entry bias, price targets)
    - Monte Carlo probability fan (5 percentile paths)

    Returns empty if no completed simulation exists for this symbol.
    """
    from api.models.simulation_bridge import (
        MonteCarloFanResponse,
        MonteCarloPathResponse,
        SimulationBridgeResponse,
        SimulationSignalResponse,
    )
    from api.services.ai.simulation_bridge import (
        get_simulation_monte_carlo,
        get_simulation_signal,
    )

    signal = await get_simulation_signal(symbol, user["id"])
    signal_resp = None
    if signal:
        signal_resp = SimulationSignalResponse(
            symbol=signal.symbol,
            direction=signal.direction,
            confidence=signal.confidence,
            entry_bias=signal.entry_bias,
            price_target=signal.price_target,
            price_target_low=signal.price_target_low,
            price_target_high=signal.price_target_high,
            reasoning=signal.reasoning,
            simulation_run_id=signal.simulation_run_id,
            timestamp=signal.timestamp,
        )

    mc_resp = None
    if current_price > 0:
        mc = await get_simulation_monte_carlo(symbol, user["id"], current_price, steps)
        if mc:
            mc_resp = MonteCarloFanResponse(
                symbol=mc.symbol,
                current_price=mc.current_price,
                steps=mc.steps,
                paths=[MonteCarloPathResponse(percentile=p.percentile, prices=p.prices) for p in mc.paths],
                timestamp=mc.timestamp,
            )

    return SimulationBridgeResponse(
        signal=signal_resp,
        monte_carlo=mc_resp,
        has_simulation=signal is not None,
    ).model_dump()
