"""
Tests for Phase 8A: Strategy Optimizer.

Covers:
- Pydantic model validation
- Program parser (rule-based)
- Scoring function
- Mutation generators
- Experiment log (SQLite CRUD)
- API endpoints (with mocked auth)
- Convergence detection
"""

import pytest

from api.models.optimize import (
    ExperimentResponse,
    MutationMode,
    OptimizationObjective,
    OptimizeRunRequest,
    OptimizeRunResponse,
    OptimizeStatus,
    ParameterBound,
    ParameterSpace,
)

# ── Model Validation ────────────────────────────────────────────


def test_optimize_run_request_defaults():
    req = OptimizeRunRequest(
        program_text="Maximize sharpe for straddle",
        strategy_id="straddle",
        from_date="2024-01-01",
        to_date="2024-12-31",
    )
    assert req.symbol == "NIFTY"
    assert req.mutation_mode == MutationMode.LLM
    assert req.max_iterations == 50
    assert req.concurrency == 4


def test_optimize_run_request_validation():
    with pytest.raises(Exception):
        OptimizeRunRequest(
            program_text="too short",
            strategy_id="straddle",
            from_date="2024-01-01",
            to_date="2024-12-31",
        )


def test_optimize_run_request_max_iterations_bounds():
    req = OptimizeRunRequest(
        program_text="Maximize sharpe for straddle on NIFTY",
        strategy_id="straddle",
        from_date="2024-01-01",
        to_date="2024-12-31",
        max_iterations=200,
        concurrency=8,
    )
    assert req.max_iterations == 200
    assert req.concurrency == 8

    with pytest.raises(Exception):
        OptimizeRunRequest(
            program_text="Maximize sharpe for straddle on NIFTY",
            strategy_id="straddle",
            from_date="2024-01-01",
            to_date="2024-12-31",
            max_iterations=201,
        )


def test_optimization_objective_defaults():
    obj = OptimizationObjective()
    assert obj.maximize == ["sharpe_ratio"]
    assert obj.minimize == ["max_drawdown"]
    assert obj.constraints == {}


def test_parameter_bound_fields():
    bound = ParameterBound(
        name="roll_threshold_pct",
        min_val=0.001,
        max_val=0.05,
        step=0.001,
        current=0.004,
    )
    assert bound.name == "roll_threshold_pct"
    assert bound.min_val == 0.001
    assert bound.max_val == 0.05
    assert bound.step == 0.001
    assert bound.current == 0.004


def test_parameter_space_bounds():
    space = ParameterSpace(
        bounds=[
            ParameterBound(name="a", min_val=0, max_val=1, current=0.5),
            ParameterBound(name="b", min_val=10, max_val=100, step=10, current=50),
        ]
    )
    assert len(space.bounds) == 2


def test_optimize_status_enum():
    assert OptimizeStatus.RUNNING == "running"
    assert OptimizeStatus.CONVERGED == "converged"
    assert OptimizeStatus.FAILED == "failed"


def test_mutation_mode_enum():
    assert MutationMode.LLM == "llm"
    assert MutationMode.RANDOM == "random"
    assert MutationMode.GRID == "grid"


def test_experiment_response_optional_fields():
    exp = ExperimentResponse(
        id="test-1",
        run_id="run-1",
        iteration=0,
        config={"roll_threshold_pct": 0.004},
        status="complete",
        created_at="2024-01-01T00:00:00",
    )
    assert exp.score is None
    assert exp.stats is None
    assert exp.mutation_source is None


def test_optimize_run_response_model():
    resp = OptimizeRunResponse(
        id="run-1",
        status=OptimizeStatus.RUNNING,
        strategy_id="straddle",
        symbol="NIFTY",
        program_text="Maximize sharpe",
        mutation_mode=MutationMode.LLM,
        max_iterations=50,
    )
    assert resp.total_experiments == 0
    assert resp.best_score is None
    assert resp.best_config is None


# ── Program Parser ──────────────────────────────────────────────


def test_parse_maximize_sharpe():
    from api.services.ai.auto_optimize import parse_program_rules

    obj, space = parse_program_rules("Maximize sharpe_ratio for straddle", "straddle")
    assert "sharpe_ratio" in obj.maximize


def test_parse_minimize_drawdown():
    from api.services.ai.auto_optimize import parse_program_rules

    obj, space = parse_program_rules("Minimize max_drawdown", "straddle")
    assert "max_drawdown" in obj.minimize


def test_parse_constraint_upper():
    from api.services.ai.auto_optimize import parse_program_rules

    obj, _ = parse_program_rules("Keep max_drawdown under 5%", "straddle")
    assert "max_drawdown" in obj.constraints
    assert obj.constraints["max_drawdown"][1] == 0.05


def test_parse_constraint_lower():
    from api.services.ai.auto_optimize import parse_program_rules

    obj, _ = parse_program_rules("Keep win_rate above 50%", "straddle")
    assert "win_rate" in obj.constraints
    assert obj.constraints["win_rate"][0] == 0.5


def test_parse_parameter_range():
    from api.services.ai.auto_optimize import parse_program_rules

    _, space = parse_program_rules("Test roll_threshold_pct from 0.002 to 0.02", "straddle")
    bound = next((b for b in space.bounds if b.name == "roll_threshold_pct"), None)
    assert bound is not None
    assert bound.min_val == 0.002
    assert bound.max_val == 0.02


def test_parse_multiple_objectives():
    from api.services.ai.auto_optimize import parse_program_rules

    obj, _ = parse_program_rules(
        "Maximize sharpe_ratio and maximize win_rate. Minimize drawdown.",
        "straddle",
    )
    assert "sharpe_ratio" in obj.maximize
    assert "win_rate" in obj.maximize
    assert "max_drawdown" in obj.minimize


def test_parse_defaults_when_empty():
    from api.services.ai.auto_optimize import parse_program_rules

    obj, space = parse_program_rules("Optimize straddle for NIFTY please", "straddle")
    # Should have defaults
    assert "sharpe_ratio" in obj.maximize
    assert "max_drawdown" in obj.minimize
    assert len(space.bounds) > 0


# ── Scoring Function ────────────────────────────────────────────


def test_compute_score_basic():
    from api.services.ai.auto_optimize import compute_score

    obj = OptimizationObjective()
    stats = {
        "sharpe_ratio": 1.5,
        "total_pnl": 50000,
        "win_rate": 0.6,
        "profit_factor": 1.5,
        "max_drawdown": 0.03,
    }
    score = compute_score(stats, obj)
    assert score > 0


def test_compute_score_constraint_penalty():
    from api.services.ai.auto_optimize import compute_score

    obj = OptimizationObjective(
        constraints={"max_drawdown": [None, 0.05]},
    )
    # Good: within constraint
    stats_good = {
        "sharpe_ratio": 1.0,
        "total_pnl": 10000,
        "win_rate": 0.55,
        "profit_factor": 1.2,
        "max_drawdown": 0.03,
    }
    # Bad: violates constraint
    stats_bad = {
        "sharpe_ratio": 1.0,
        "total_pnl": 10000,
        "win_rate": 0.55,
        "profit_factor": 1.2,
        "max_drawdown": 0.10,
    }
    score_good = compute_score(stats_good, obj)
    score_bad = compute_score(stats_bad, obj)
    assert score_good > score_bad


def test_compute_score_maximize_boost():
    from api.services.ai.auto_optimize import compute_score

    obj_default = OptimizationObjective()
    obj_boosted = OptimizationObjective(maximize=["sharpe_ratio"])

    stats = {
        "sharpe_ratio": 2.0,
        "total_pnl": 50000,
        "win_rate": 0.6,
        "profit_factor": 1.5,
        "max_drawdown": 0.02,
    }
    score_default = compute_score(stats, obj_default)
    score_boosted = compute_score(stats, obj_boosted)
    # Boosted sharpe weight should give higher score
    assert score_boosted >= score_default


# ── Mutation Generators ─────────────────────────────────────────


def test_random_mutations_within_bounds():
    from api.services.ai.auto_optimize import generate_random_mutations

    space = ParameterSpace(
        bounds=[
            ParameterBound(name="x", min_val=0.0, max_val=1.0, current=0.5),
            ParameterBound(name="y", min_val=10, max_val=100, step=10, current=50),
        ]
    )
    base = {"x": 0.5, "y": 50, "other": "keep"}
    mutations = generate_random_mutations(base, space, 10)
    assert len(mutations) == 10
    for m in mutations:
        assert 0.0 <= m["x"] <= 1.0
        assert 10 <= m["y"] <= 100
        assert m["other"] == "keep"  # non-mutated params preserved


def test_random_mutations_integer_step():
    from api.services.ai.auto_optimize import generate_random_mutations

    space = ParameterSpace(
        bounds=[
            ParameterBound(name="max_rolls", min_val=0, max_val=6, step=1, current=3),
        ]
    )
    mutations = generate_random_mutations({"max_rolls": 3}, space, 20)
    for m in mutations:
        assert isinstance(m["max_rolls"], int)
        assert 0 <= m["max_rolls"] <= 6


def test_grid_mutations_deterministic():
    from api.services.ai.auto_optimize import generate_grid_mutations

    space = ParameterSpace(
        bounds=[
            ParameterBound(name="x", min_val=0.0, max_val=1.0, step=0.1, current=0.5),
        ]
    )
    m1 = generate_grid_mutations({"x": 0.5}, space, iteration=0, count=3)
    m2 = generate_grid_mutations({"x": 0.5}, space, iteration=0, count=3)
    # Same iteration → same configs
    assert m1 == m2


def test_grid_mutations_different_iterations():
    from api.services.ai.auto_optimize import generate_grid_mutations

    space = ParameterSpace(
        bounds=[
            ParameterBound(name="x", min_val=0.0, max_val=1.0, step=0.1, current=0.5),
        ]
    )
    m1 = generate_grid_mutations({"x": 0.5}, space, iteration=0, count=3)
    m2 = generate_grid_mutations({"x": 0.5}, space, iteration=1, count=3)
    # Different iterations should produce different configs
    assert m1 != m2


# ── Default Config ──────────────────────────────────────────────


def test_get_default_config_straddle():
    from api.services.ai.auto_optimize import _get_default_config

    cfg = _get_default_config("straddle")
    assert "roll_threshold_pct" in cfg
    assert cfg["symbol"] == "NIFTY"


def test_get_default_config_unknown():
    from api.services.ai.auto_optimize import _get_default_config

    cfg = _get_default_config("nonexistent")
    assert cfg == {}


def test_get_default_bounds_straddle():
    from api.services.ai.auto_optimize import _get_default_bounds

    space = _get_default_bounds("straddle")
    names = [b.name for b in space.bounds]
    assert "roll_threshold_pct" in names
    assert "max_rolls" in names


# ── Experiment Log (SQLite) ─────────────────────────────────────


@pytest.mark.asyncio
async def test_experiment_log_create_run(tmp_path):
    """Test creating an optimization run in SQLite."""
    from api.core.database import init_db, override_db_path
    from api.services.ai.experiment_log import ExperimentLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await ExperimentLog.create_run(
        run_id="test-run-1",
        user_id=1,
        program_text="Maximize sharpe",
        strategy_id="straddle",
        symbol="NIFTY",
        from_date="2024-01-01",
        to_date="2024-12-31",
        mutation_mode="llm",
        max_iterations=50,
        concurrency=4,
        goal_json="{}",
        baseline_config_json="{}",
    )

    run = await ExperimentLog.get_run("test-run-1")
    assert run is not None
    assert run["strategy_id"] == "straddle"
    assert run["status"] == "pending"


@pytest.mark.asyncio
async def test_experiment_log_create_experiment(tmp_path):
    """Test creating and completing an experiment."""
    from api.core.database import init_db, override_db_path
    from api.services.ai.experiment_log import ExperimentLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    # Create run first
    await ExperimentLog.create_run(
        run_id="test-run-2",
        user_id=1,
        program_text="Maximize sharpe",
        strategy_id="straddle",
        symbol="NIFTY",
        from_date="2024-01-01",
        to_date="2024-12-31",
        mutation_mode="random",
        max_iterations=10,
        concurrency=2,
        goal_json="{}",
        baseline_config_json="{}",
    )

    log = ExperimentLog("test-run-2")
    exp_id = await log.create_experiment(
        iteration=0,
        config={"roll_threshold_pct": 0.004},
        mutation_source="baseline",
        reasoning="Default config",
    )
    assert exp_id is not None

    # Complete it
    await log.complete_experiment(
        exp_id,
        stats={"sharpe_ratio": 1.5, "total_pnl": 50000},
        score=0.75,
    )

    # Verify
    top = await log.get_top_experiments(limit=5)
    assert len(top) == 1
    assert top[0]["score"] == 0.75


@pytest.mark.asyncio
async def test_experiment_log_top_experiments_ordering(tmp_path):
    """Test that top experiments are ordered by score DESC."""
    from api.core.database import init_db, override_db_path
    from api.services.ai.experiment_log import ExperimentLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await ExperimentLog.create_run(
        run_id="test-run-3",
        user_id=1,
        program_text="Maximize sharpe",
        strategy_id="straddle",
        symbol="NIFTY",
        from_date="2024-01-01",
        to_date="2024-12-31",
        mutation_mode="random",
        max_iterations=10,
        concurrency=2,
        goal_json="{}",
        baseline_config_json="{}",
    )

    log = ExperimentLog("test-run-3")

    # Create 3 experiments with different scores
    for i, score in enumerate([0.3, 0.9, 0.6]):
        exp_id = await log.create_experiment(
            iteration=i,
            config={"x": i},
            mutation_source="random",
        )
        await log.complete_experiment(exp_id, stats={"sharpe_ratio": score}, score=score)

    top = await log.get_top_experiments(limit=2)
    assert len(top) == 2
    assert top[0]["score"] == 0.9
    assert top[1]["score"] == 0.6


@pytest.mark.asyncio
async def test_experiment_log_update_run_status(tmp_path):
    """Test updating run status."""
    from api.core.database import init_db, override_db_path
    from api.services.ai.experiment_log import ExperimentLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await ExperimentLog.create_run(
        run_id="test-run-4",
        user_id=1,
        program_text="Maximize sharpe",
        strategy_id="straddle",
        symbol="NIFTY",
        from_date="2024-01-01",
        to_date="2024-12-31",
        mutation_mode="random",
        max_iterations=10,
        concurrency=2,
        goal_json="{}",
        baseline_config_json="{}",
    )

    await ExperimentLog.update_run_status(
        "test-run-4",
        "running",
    )
    run = await ExperimentLog.get_run("test-run-4")
    assert run["status"] == "running"
    assert run["started_at"] is not None

    await ExperimentLog.update_run_status(
        "test-run-4",
        "converged",
        best_score=0.85,
        total_experiments=20,
    )
    run = await ExperimentLog.get_run("test-run-4")
    assert run["status"] == "converged"
    assert run["best_score"] == 0.85
    assert run["completed_at"] is not None


@pytest.mark.asyncio
async def test_experiment_log_delete_run(tmp_path):
    """Test deleting a run cascades to experiments."""
    from api.core.database import init_db, override_db_path
    from api.services.ai.experiment_log import ExperimentLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    await ExperimentLog.create_run(
        run_id="test-run-5",
        user_id=1,
        program_text="Maximize sharpe",
        strategy_id="straddle",
        symbol="NIFTY",
        from_date="2024-01-01",
        to_date="2024-12-31",
        mutation_mode="random",
        max_iterations=10,
        concurrency=2,
        goal_json="{}",
        baseline_config_json="{}",
    )

    log = ExperimentLog("test-run-5")
    await log.create_experiment(iteration=0, config={}, mutation_source="baseline")

    deleted = await ExperimentLog.delete_run("test-run-5")
    assert deleted is True

    run = await ExperimentLog.get_run("test-run-5")
    assert run is None

    exps = await log.get_all_experiments()
    assert len(exps) == 0


@pytest.mark.asyncio
async def test_experiment_log_list_runs(tmp_path):
    """Test listing runs for a user."""
    from api.core.database import init_db, override_db_path
    from api.services.ai.experiment_log import ExperimentLog

    db_path = str(tmp_path / "test.db")
    override_db_path(db_path)
    await init_db()

    for i in range(3):
        await ExperimentLog.create_run(
            run_id=f"test-run-list-{i}",
            user_id=42,
            program_text=f"Run {i}",
            strategy_id="straddle",
            symbol="NIFTY",
            from_date="2024-01-01",
            to_date="2024-12-31",
            mutation_mode="random",
            max_iterations=10,
            concurrency=2,
            goal_json="{}",
            baseline_config_json="{}",
        )

    runs = await ExperimentLog.list_runs(user_id=42)
    assert len(runs) == 3

    # Other user sees nothing
    runs_other = await ExperimentLog.list_runs(user_id=99)
    assert len(runs_other) == 0


# ── API Endpoint Tests ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_optimize_run_endpoint(authed_client):
    """Test POST /api/optimize/run creates a run."""
    resp = await authed_client.post(
        "/api/optimize/run",
        json={
            "program_text": "Maximize sharpe_ratio for straddle",
            "strategy_id": "straddle",
            "from_date": "2024-01-01",
            "to_date": "2024-12-31",
            "mutation_mode": "random",
            "max_iterations": 2,
            "concurrency": 1,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "id" in data
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_optimize_runs_list_endpoint(authed_client):
    """Test GET /api/optimize/runs returns a list."""
    resp = await authed_client.get("/api/optimize/runs")
    assert resp.status_code == 200
    data = resp.json()
    assert "runs" in data
    assert isinstance(data["runs"], list)


@pytest.mark.asyncio
async def test_optimize_get_not_found(authed_client):
    """Test GET /api/optimize/{id} returns 404 for missing run."""
    resp = await authed_client.get("/api/optimize/nonexistent-id")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_optimize_delete_not_found(authed_client):
    """Test DELETE /api/optimize/{id} returns 404 for missing run."""
    resp = await authed_client.delete("/api/optimize/nonexistent-id")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_optimize_stop_not_found(authed_client):
    """Test POST /api/optimize/{id}/stop returns 404 for missing run."""
    resp = await authed_client.post("/api/optimize/nonexistent-id/stop")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_optimize_experiments_not_found(authed_client):
    """Test GET /api/optimize/{id}/experiments returns 404 for missing run."""
    resp = await authed_client.get("/api/optimize/nonexistent-id/experiments")
    assert resp.status_code == 404
