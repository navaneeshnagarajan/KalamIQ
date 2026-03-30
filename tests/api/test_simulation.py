"""
Tests for Phase 8B: MiroFish Market Simulation.

Covers:
- Pydantic model validation
- Scenario engine
- Agent personality + pool creation
- Simulated order book
- Agent decision + memory
- Simulation log (SQLite CRUD)
- API endpoints
"""

import pytest

from api.models.simulation import (
    AgentAction,
    AgentPersona,
    AgentState,
    ConsensusPrediction,
    ScenarioInjectRequest,
    SimulationConfig,
    SimulationRunRequest,
    SimulationRunResponse,
    SimulationStatus,
)

# ── Model Validation ────────────────────────────────────────────


def test_simulation_config_defaults():
    cfg = SimulationConfig()
    assert cfg.agent_count == 50
    assert cfg.ticks_per_run == 100
    assert cfg.llm_provider == "lmstudio"
    assert cfg.report_provider == "claude"
    assert sum(cfg.agent_distribution.values()) == 50


def test_simulation_config_validation():
    with pytest.raises(Exception):
        SimulationConfig(agent_count=3)  # min 5

    with pytest.raises(Exception):
        SimulationConfig(agent_count=201)  # max 200


def test_simulation_run_request():
    req = SimulationRunRequest(
        symbol="NIFTY",
        market_date="2024-06-15",
    )
    assert req.symbol == "NIFTY"
    assert req.scenario_text == ""


def test_simulation_run_request_date_validation():
    with pytest.raises(Exception):
        SimulationRunRequest(market_date="not-a-date")


def test_agent_persona_enum():
    assert AgentPersona.FII == "FII"
    assert AgentPersona.RETAIL == "RETAIL"
    assert AgentPersona.MARKET_MAKER == "MARKET_MAKER"


def test_simulation_status_enum():
    assert SimulationStatus.RUNNING == "running"
    assert SimulationStatus.COMPLETED == "completed"


def test_agent_action_enum():
    assert AgentAction.BUY == "BUY"
    assert AgentAction.CLOSE == "CLOSE"


def test_consensus_prediction_defaults():
    c = ConsensusPrediction()
    assert c.direction == "NEUTRAL"
    assert c.confidence == 0.5
    assert c.minority_report is None


def test_agent_state_defaults():
    a = AgentState(id="a1", persona=AgentPersona.FII, name="FII Alpha")
    assert a.position_side == "FLAT"
    assert a.pnl == 0.0
    assert a.last_action == "HOLD"


def test_scenario_inject_request():
    req = ScenarioInjectRequest(scenario_text="RBI cuts rates", severity=0.7)
    assert req.severity == 0.7

    with pytest.raises(Exception):
        ScenarioInjectRequest(scenario_text="hi", severity=0.5)  # too short


def test_simulation_run_response():
    resp = SimulationRunResponse(
        id="run-1",
        status=SimulationStatus.RUNNING,
        symbol="NIFTY",
        market_date="2024-06-15",
        agent_count=50,
    )
    assert resp.consensus is None
    assert resp.total_ticks == 0


# ── Scenario Engine ─────────────────────────────────────────────


def test_predefined_scenario_lookup():
    from api.services.ai.scenarios import get_predefined_scenario

    effect = get_predefined_scenario("rbi_rate_cut")
    assert effect is not None
    assert effect.price_shock_pct > 0
    assert effect.duration_ticks == 20


def test_predefined_scenario_not_found():
    from api.services.ai.scenarios import get_predefined_scenario

    assert get_predefined_scenario("nonexistent") is None


def test_custom_scenario_negative():
    from api.services.ai.scenarios import create_custom_scenario

    effect = create_custom_scenario("Market crash due to global recession", 0.8)
    assert effect.price_shock_pct < 0  # negative scenario
    assert effect.retail_panic_factor > 0
    assert effect.duration_ticks > 15


def test_custom_scenario_positive():
    from api.services.ai.scenarios import create_custom_scenario

    effect = create_custom_scenario("Strong GDP growth reported", 0.6)
    assert effect.price_shock_pct > 0
    assert effect.retail_panic_factor == 0.0


def test_scenario_decay():
    from api.services.ai.scenarios import apply_scenario_to_state, get_predefined_scenario

    effect = get_predefined_scenario("rbi_rate_cut")
    assert effect is not None
    state = {"price": 24000, "vix": 12}

    # At injection (tick 0)
    modified = apply_scenario_to_state(state, effect, ticks_since_injection=0)
    assert modified["scenario_active"] is True
    assert modified["price_shock_pct"] == effect.price_shock_pct

    # Halfway through
    mid = apply_scenario_to_state(state, effect, ticks_since_injection=10)
    assert mid["price_shock_pct"] < effect.price_shock_pct
    assert mid["price_shock_pct"] > 0

    # Expired
    expired = apply_scenario_to_state(state, effect, ticks_since_injection=effect.duration_ticks)
    assert "scenario_active" not in expired


def test_scenario_prompt_building():
    from api.services.ai.scenarios import build_scenario_prompt, get_predefined_scenario

    effect = get_predefined_scenario("vix_spike")
    assert effect is not None

    prompt = build_scenario_prompt(effect, ticks_since=2)
    assert "BREAKING" in prompt or "ONGOING" in prompt
    assert "VIX" in prompt

    # Expired prompt
    expired = build_scenario_prompt(effect, ticks_since=100)
    assert expired == ""


# ── Agent Pool ──────────────────────────────────────────────────


def test_create_agent_pool_count():
    from api.services.ai.market_sim import create_agent_pool

    cfg = SimulationConfig(agent_distribution={"FII": 3, "DII": 4, "RETAIL": 8, "ALGO": 3, "MARKET_MAKER": 2})
    agents = create_agent_pool(cfg)
    assert len(agents) == 20


def test_create_agent_pool_personas():
    from api.services.ai.market_sim import create_agent_pool

    cfg = SimulationConfig(agent_distribution={"FII": 2, "RETAIL": 3})
    agents = create_agent_pool(cfg)
    personas = [a.personality.persona for a in agents]
    assert personas.count(AgentPersona.FII) == 2
    assert personas.count(AgentPersona.RETAIL) == 3


def test_agent_has_personality_traits():
    from api.services.ai.market_sim import create_agent_pool

    cfg = SimulationConfig(agent_distribution={"ALGO": 1})
    agents = create_agent_pool(cfg)
    agent = agents[0]
    p = agent.personality
    assert p.persona == AgentPersona.ALGO
    assert 1 <= p.risk_appetite <= 10
    assert p.name  # has a name
    assert p.system_prompt  # has system prompt


# ── Simulated Order Book ────────────────────────────────────────


def test_order_book_initial_price():
    from api.services.ai.market_sim import SimulatedOrderBook

    book = SimulatedOrderBook(initial_price=24000.0)
    assert book.price == 24000.0


def test_order_book_add_and_compute():
    from api.services.ai.market_sim import SimulatedOrderBook

    book = SimulatedOrderBook(initial_price=24000.0)
    book.add_order("BUY", lots=10, confidence=0.8, accuracy=0.7)
    book.add_order("SELL", lots=5, confidence=0.6, accuracy=0.5)

    new_price = book.compute_next_price()
    assert new_price > 24000.0  # net buy pressure


def test_order_book_neutral_pressure():
    from api.services.ai.market_sim import SimulatedOrderBook

    book = SimulatedOrderBook(initial_price=24000.0)
    book.add_order("BUY", lots=10, confidence=0.5, accuracy=0.5)
    book.add_order("SELL", lots=10, confidence=0.5, accuracy=0.5)

    new_price = book.compute_next_price()
    assert abs(new_price - 24000.0) < 50.0  # nearly neutral (within small tolerance)


def test_order_book_clear():
    from api.services.ai.market_sim import SimulatedOrderBook

    book = SimulatedOrderBook(initial_price=24000.0)
    book.add_order("BUY", lots=10, confidence=0.8, accuracy=0.7)
    book.clear()
    assert len(book._buy_orders) == 0
    assert len(book._sell_orders) == 0


# ── Agent Decision ──────────────────────────────────────────────


def test_agent_rule_based_decision():
    from api.services.ai.market_sim import create_agent_pool

    cfg = SimulationConfig(agent_distribution={"ALGO": 1})
    agents = create_agent_pool(cfg)
    agent = agents[0]

    result = agent.apply_rule_based_decision(24000.0, 23950.0, {"vix": 15})
    assert result["action"] in ("BUY", "SELL", "HOLD", "CLOSE")
    assert 0 <= result["confidence"] <= 1
    assert len(result["reasoning"]) > 0


def test_agent_decision_memory():
    from api.services.ai.market_sim import create_agent_pool

    cfg = SimulationConfig(agent_distribution={"RETAIL": 1})
    agents = create_agent_pool(cfg)
    agent = agents[0]

    # Add decisions to memory
    for i in range(5):
        agent.decision_memory.append(f"Tick {i}: HOLD")

    assert len(agent.decision_memory) <= 10


# ── Simulation Log (SQLite) ─────────────────────────────────────


@pytest.mark.asyncio
async def test_simulation_log_create_run(tmp_path):
    from api.core.database import init_db, override_db_path
    from api.services.ai.simulation_log import SimulationLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await SimulationLog.create_run(
        run_id="sim-1",
        user_id=1,
        symbol="NIFTY",
        market_date="2024-06-15",
        agent_count=50,
        scenario_text="",
        config_json="{}",
    )

    run = await SimulationLog.get_run("sim-1")
    assert run is not None
    assert run["symbol"] == "NIFTY"
    assert run["status"] == "pending"


@pytest.mark.asyncio
async def test_simulation_log_update_status(tmp_path):
    from api.core.database import init_db, override_db_path
    from api.services.ai.simulation_log import SimulationLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await SimulationLog.create_run(
        run_id="sim-2",
        user_id=1,
        symbol="NIFTY",
        market_date="2024-06-15",
        agent_count=50,
        scenario_text="",
        config_json="{}",
    )

    await SimulationLog.update_run_status("sim-2", "running")
    run = await SimulationLog.get_run("sim-2")
    assert run["status"] == "running"
    assert run["started_at"] is not None

    await SimulationLog.update_run_status("sim-2", "completed", total_ticks=100)
    run = await SimulationLog.get_run("sim-2")
    assert run["status"] == "completed"
    assert run["completed_at"] is not None


@pytest.mark.asyncio
async def test_simulation_log_agents(tmp_path):
    from api.core.database import init_db, override_db_path
    from api.services.ai.simulation_log import SimulationLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await SimulationLog.create_run(
        run_id="sim-3",
        user_id=1,
        symbol="NIFTY",
        market_date="2024-06-15",
        agent_count=2,
        scenario_text="",
        config_json="{}",
    )

    log = SimulationLog("sim-3")
    await log.create_agents_bulk(
        [
            {"id": "a1", "run_id": "sim-3", "persona": "FII", "name": "FII Alpha"},
            {"id": "a2", "run_id": "sim-3", "persona": "RETAIL", "name": "Retail Ravi"},
        ]
    )

    agents = await log.get_agents()
    assert len(agents) == 2
    names = {a["name"] for a in agents}
    assert "FII Alpha" in names


@pytest.mark.asyncio
async def test_simulation_log_trades(tmp_path):
    from api.core.database import init_db, override_db_path
    from api.services.ai.simulation_log import SimulationLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await SimulationLog.create_run(
        run_id="sim-4",
        user_id=1,
        symbol="NIFTY",
        market_date="2024-06-15",
        agent_count=1,
        scenario_text="",
        config_json="{}",
    )

    log = SimulationLog("sim-4")
    # Must create agent first (trades JOIN agents)
    await log.create_agents_bulk(
        [
            {"id": "a1", "run_id": "sim-4", "persona": "FII", "name": "FII Alpha"},
        ]
    )
    await log.record_trade(
        agent_id="a1",
        tick=1,
        action="BUY",
        quantity=5,
        price=24000,
        reasoning="Bullish",
        confidence=0.8,
    )
    await log.record_trade(
        agent_id="a1",
        tick=2,
        action="SELL",
        quantity=5,
        price=24100,
        reasoning="Taking profit",
        confidence=0.7,
    )

    trades = await log.get_trades(limit=10)
    assert len(trades) == 2


@pytest.mark.asyncio
async def test_simulation_log_delete_run(tmp_path):
    from api.core.database import init_db, override_db_path
    from api.services.ai.simulation_log import SimulationLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await SimulationLog.create_run(
        run_id="sim-5",
        user_id=1,
        symbol="NIFTY",
        market_date="2024-06-15",
        agent_count=1,
        scenario_text="",
        config_json="{}",
    )

    deleted = await SimulationLog.delete_run("sim-5")
    assert deleted is True

    run = await SimulationLog.get_run("sim-5")
    assert run is None


@pytest.mark.asyncio
async def test_simulation_log_list_runs(tmp_path):
    from api.core.database import init_db, override_db_path
    from api.services.ai.simulation_log import SimulationLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    for i in range(3):
        await SimulationLog.create_run(
            run_id=f"sim-list-{i}",
            user_id=42,
            symbol="NIFTY",
            market_date="2024-06-15",
            agent_count=50,
            scenario_text="",
            config_json="{}",
        )

    runs = await SimulationLog.list_runs(user_id=42)
    assert len(runs) == 3

    runs_other = await SimulationLog.list_runs(user_id=99)
    assert len(runs_other) == 0


# ── API Endpoint Tests ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_simulation_run_endpoint(authed_client):
    resp = await authed_client.post(
        "/api/simulation/run",
        json={
            "symbol": "NIFTY",
            "market_date": "2024-06-15",
            "config": {"agent_count": 5, "ticks_per_run": 10},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "id" in data
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_simulation_runs_list(authed_client):
    resp = await authed_client.get("/api/simulation/runs")
    assert resp.status_code == 200
    data = resp.json()
    assert "runs" in data


@pytest.mark.asyncio
async def test_simulation_get_not_found(authed_client):
    resp = await authed_client.get("/api/simulation/nonexistent-id")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_simulation_stop_not_found(authed_client):
    resp = await authed_client.post("/api/simulation/nonexistent-id/stop")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_simulation_delete_not_found(authed_client):
    resp = await authed_client.delete("/api/simulation/nonexistent-id")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_simulation_agents_not_found(authed_client):
    resp = await authed_client.get("/api/simulation/nonexistent-id/agents")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_simulation_inject_not_found(authed_client):
    resp = await authed_client.post(
        "/api/simulation/nonexistent-id/inject",
        json={"scenario_text": "RBI cuts rates by 50bps", "severity": 0.7},
    )
    assert resp.status_code == 404
