"""
Autoresearch-style Strategy Optimizer (Phase 8A).

Autonomous loop: parse program -> mutate params -> backtest -> evaluate -> iterate.
Inspired by Karpathy's autoresearch project.

Mutation modes:
- random: uniform random sampling within parameter bounds
- grid: systematic step through parameter space
- llm: LLM analyzes top results and suggests next mutations (falls back to random)
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import random
import re
from typing import Any

from api.core.config import get_settings
from api.models.backtest import BacktestRunRequest
from api.models.optimize import (
    MutationMode,
    OptimizationObjective,
    OptimizeRunRequest,
    ParameterBound,
    ParameterSpace,
)
from api.models.strategy import STRATEGY_CONFIG_MAP, StrategyId
from api.services.ai.experiment_log import ExperimentLog
from api.services.backtest.worker import enqueue_backtest, run_backtest_job

logger = logging.getLogger("kalamiq.optimize")

# Default parameter bounds per strategy
DEFAULT_BOUNDS: dict[str, list[dict[str, Any]]] = {
    "straddle": [
        {"name": "roll_threshold_pct", "min_val": 0.001, "max_val": 0.05, "step": 0.001},
        {"name": "max_rolls", "min_val": 0, "max_val": 6, "step": 1},
        {"name": "lot_size", "min_val": 25, "max_val": 300, "step": 25},
    ],
    "strangle": [
        {"name": "premium_double_factor", "min_val": 1.2, "max_val": 5.0, "step": 0.2},
        {"name": "max_adjustments", "min_val": 0, "max_val": 10, "step": 1},
        {"name": "lot_size", "min_val": 25, "max_val": 300, "step": 25},
    ],
    "orb_scalp": [
        {"name": "target_pct", "min_val": 0.1, "max_val": 2.0, "step": 0.1},
        {"name": "stoploss_pct", "min_val": 0.05, "max_val": 0.8, "step": 0.05},
        {"name": "lot_size", "min_val": 25, "max_val": 300, "step": 25},
    ],
}

# Convergence patience — stop after N iterations without improvement
CONVERGENCE_PATIENCE = 10


def _get_default_config(strategy_id: str) -> dict:
    """Get default config dict for a strategy."""
    try:
        sid = StrategyId(strategy_id)
        config_cls = STRATEGY_CONFIG_MAP[sid]
        return config_cls().model_dump()
    except (ValueError, KeyError):
        return {}


def _get_default_bounds(strategy_id: str) -> ParameterSpace:
    """Get default parameter bounds for a strategy."""
    bounds_defs = DEFAULT_BOUNDS.get(strategy_id, [])
    default_config = _get_default_config(strategy_id)
    bounds = []
    for b in bounds_defs:
        current = default_config.get(b["name"], (b["min_val"] + b["max_val"]) / 2)
        bounds.append(
            ParameterBound(
                name=b["name"],
                min_val=b["min_val"],
                max_val=b["max_val"],
                step=b.get("step"),
                current=float(current),
            )
        )
    return ParameterSpace(bounds=bounds)


# ══════════════════════════════════════════════════════════════════
# Program parser (rule-based + optional LLM)
# ══════════════════════════════════════════════════════════════════

_MAXIMIZE_PATTERN = re.compile(
    r"maximize?\s+(sharpe(?:_ratio)?|pnl|total_pnl|win_rate|profit_factor|annualized_return)",
    re.I,
)
_MINIMIZE_PATTERN = re.compile(
    r"minimize?\s+(max_drawdown|drawdown|max_loss)",
    re.I,
)
_CONSTRAINT_PATTERN = re.compile(
    r"(?:keep|limit|cap|ensure)\s+(\w+)\s*(?:<|under|below)\s*([\d.]+)",
    re.I,
)
_CONSTRAINT_MIN_PATTERN = re.compile(
    r"(?:keep|ensure|maintain)\s+(\w+)\s*(?:>|above|over|at least)\s*([\d.]+)",
    re.I,
)
_PARAM_RANGE_PATTERN = re.compile(
    r"(?:test|vary|try|sweep)\s+(\w+)\s+(?:from|between)\s+([\d.]+)\s*(?:to|-)\s*([\d.]+)",
    re.I,
)

_METRIC_ALIASES: dict[str, str] = {
    "sharpe": "sharpe_ratio",
    "sharpe_ratio": "sharpe_ratio",
    "pnl": "total_pnl",
    "total_pnl": "total_pnl",
    "win_rate": "win_rate",
    "profit_factor": "profit_factor",
    "annualized_return": "annualized_return",
    "drawdown": "max_drawdown",
    "max_drawdown": "max_drawdown",
    "max_loss": "max_drawdown",
}


def parse_program_rules(
    program_text: str,
    strategy_id: str,
) -> tuple[OptimizationObjective, ParameterSpace]:
    """Parse natural language program using regex rules.

    Returns (objective, parameter_space).
    """
    maximize: list[str] = []
    minimize: list[str] = []
    constraints: dict[str, list[float | None]] = {}

    # Extract maximize objectives
    for m in _MAXIMIZE_PATTERN.finditer(program_text):
        metric = _METRIC_ALIASES.get(m.group(1).lower(), m.group(1).lower())
        if metric not in maximize:
            maximize.append(metric)

    # Extract minimize objectives
    for m in _MINIMIZE_PATTERN.finditer(program_text):
        metric = _METRIC_ALIASES.get(m.group(1).lower(), m.group(1).lower())
        if metric not in minimize:
            minimize.append(metric)

    # Extract upper-bound constraints ("keep X < Y")
    for m in _CONSTRAINT_PATTERN.finditer(program_text):
        metric = _METRIC_ALIASES.get(m.group(1).lower(), m.group(1).lower())
        val = float(m.group(2))
        # Normalize: if user says "5%" they might mean 0.05
        if metric == "max_drawdown" and val > 1:
            val = val / 100.0
        if metric == "win_rate" and val > 1:
            val = val / 100.0
        existing = constraints.get(metric, [None, None])
        existing[1] = val
        constraints[metric] = existing

    # Extract lower-bound constraints ("keep X > Y")
    for m in _CONSTRAINT_MIN_PATTERN.finditer(program_text):
        metric = _METRIC_ALIASES.get(m.group(1).lower(), m.group(1).lower())
        val = float(m.group(2))
        if metric == "win_rate" and val > 1:
            val = val / 100.0
        existing = constraints.get(metric, [None, None])
        existing[0] = val
        constraints[metric] = existing

    # Defaults if nothing parsed
    if not maximize:
        maximize = ["sharpe_ratio"]
    if not minimize:
        minimize = ["max_drawdown"]

    objective = OptimizationObjective(
        maximize=maximize,
        minimize=minimize,
        constraints=constraints,
    )

    # Parse parameter ranges from program text
    default_space = _get_default_bounds(strategy_id)
    param_overrides: dict[str, tuple[float, float]] = {}
    for m in _PARAM_RANGE_PATTERN.finditer(program_text):
        param_overrides[m.group(1).lower()] = (float(m.group(2)), float(m.group(3)))

    # Apply overrides to default bounds
    for bound in default_space.bounds:
        if bound.name in param_overrides:
            lo, hi = param_overrides[bound.name]
            bound.min_val = lo
            bound.max_val = hi

    return objective, default_space


async def parse_program(
    program_text: str,
    strategy_id: str,
) -> tuple[OptimizationObjective, ParameterSpace]:
    """Parse program using rule-based parser.

    LLM-assisted parsing can be added later but rule-based is reliable enough.
    """
    return parse_program_rules(program_text, strategy_id)


# ══════════════════════════════════════════════════════════════════
# Scoring
# ══════════════════════════════════════════════════════════════════


def compute_score(
    stats: dict,
    objective: OptimizationObjective,
) -> float:
    """Multi-objective scoring with constraint penalties.

    Higher is better.
    """
    # Base weights
    weights: dict[str, float] = {
        "sharpe_ratio": 0.4,
        "total_pnl": 0.2,
        "win_rate": 0.2,
        "profit_factor": 0.2,
    }

    # Boost weights for explicitly requested objectives
    for metric in objective.maximize:
        if metric in weights:
            weights[metric] *= 1.5

    score = 0.0

    # Compute weighted contribution
    for metric, weight in weights.items():
        val = stats.get(metric, 0.0)
        if val is None:
            continue
        # Normalize by rough expected ranges
        if metric == "sharpe_ratio":
            score += weight * (val / 3.0)  # Sharpe 3 -> 1.0
        elif metric == "total_pnl":
            score += weight * (val / 100_000)  # 1L -> 1.0
        elif metric == "win_rate":
            score += weight * val  # Already 0-1
        elif metric == "profit_factor":
            score += weight * (val / 3.0)  # PF 3 -> 1.0

    # Penalize minimize objectives
    for metric in objective.minimize:
        val = stats.get(metric, 0.0)
        if val is not None and metric == "max_drawdown":
            score -= 0.3 * val  # drawdown penalty

    # Hard constraint penalties
    for metric, bounds in objective.constraints.items():
        val = stats.get(metric)
        if val is None:
            continue
        lo = bounds[0] if len(bounds) > 0 else None
        hi = bounds[1] if len(bounds) > 1 else None
        if hi is not None and val > hi:
            score -= 10.0 * abs(val - hi)
        if lo is not None and val < lo:
            score -= 10.0 * abs(lo - val)

    return round(score, 6)


# ══════════════════════════════════════════════════════════════════
# Mutation generators
# ══════════════════════════════════════════════════════════════════


def generate_random_mutations(
    base_config: dict,
    param_space: ParameterSpace,
    count: int,
) -> list[dict]:
    """Generate random parameter mutations within bounds."""
    mutations = []
    for _ in range(count):
        config = copy.deepcopy(base_config)
        for bound in param_space.bounds:
            if bound.step and bound.step >= 1:
                # Integer parameter
                val: float | int = random.randint(int(bound.min_val), int(bound.max_val))
            elif bound.step:
                # Stepped float
                steps = int((bound.max_val - bound.min_val) / bound.step)
                val = bound.min_val + random.randint(0, steps) * bound.step
                val = round(val, 6)
            else:
                val = round(random.uniform(bound.min_val, bound.max_val), 6)
            config[bound.name] = val
        mutations.append(config)
    return mutations


def generate_grid_mutations(
    base_config: dict,
    param_space: ParameterSpace,
    iteration: int,
    count: int,
) -> list[dict]:
    """Generate grid-based mutations.

    Each iteration systematically explores a different region.
    """
    mutations = []
    n_bounds = len(param_space.bounds)
    if n_bounds == 0:
        return [copy.deepcopy(base_config) for _ in range(count)]

    for i in range(count):
        config = copy.deepcopy(base_config)
        idx = iteration * count + i
        for j, bound in enumerate(param_space.bounds):
            step = bound.step or ((bound.max_val - bound.min_val) / 10)
            n_steps = max(1, int((bound.max_val - bound.min_val) / step))
            # Use modular arithmetic to walk the grid
            step_idx = (idx // (n_steps**j)) % (n_steps + 1)
            val = bound.min_val + step_idx * step
            val = min(val, bound.max_val)
            if bound.step and bound.step >= 1:
                config[bound.name] = int(val)
            else:
                config[bound.name] = round(val, 6)
        mutations.append(config)
    return mutations


async def generate_llm_mutations(
    base_config: dict,
    param_space: ParameterSpace,
    objective: OptimizationObjective,
    top_experiments: list[dict],
    count: int,
) -> list[tuple[dict, str]]:
    """Use LLM to analyze top results and suggest mutations.

    Returns list of (config_dict, reasoning_str).
    Falls back to random mutations if LLM unavailable.
    """
    try:
        from api.services.llm.router import LLMRouter, LLMRouterConfig

        settings = get_settings()
        config = LLMRouterConfig(
            anthropic_api_key=settings.anthropic_api_key,
            claude_model=settings.claude_model,
            openai_api_key=settings.openai_api_key,
            openai_model=settings.openai_model,
            gemini_api_key=settings.gemini_api_key,
            lmstudio_base_url=settings.lmstudio_base_url,
            lmstudio_model=settings.lmstudio_model,
        )
        router = LLMRouter(config)

        # Build experiment summary table
        exp_lines = []
        for exp in top_experiments[:10]:
            stats = json.loads(exp.get("stats_json", "{}"))
            cfg = json.loads(exp.get("config_json", "{}"))
            param_vals = {b.name: cfg.get(b.name, "?") for b in param_space.bounds}
            exp_lines.append(
                f"  iter={exp['iteration']}, params={param_vals}, "
                f"sharpe={stats.get('sharpe_ratio', '?')}, "
                f"drawdown={stats.get('max_drawdown', '?')}, "
                f"win_rate={stats.get('win_rate', '?')}, "
                f"pnl={stats.get('total_pnl', '?')}, "
                f"score={exp.get('score', '?')}"
            )

        bounds_desc = []
        for b in param_space.bounds:
            bounds_desc.append(f"  {b.name}: [{b.min_val}, {b.max_val}] (current={b.current})")

        system_prompt = (
            "You are a strategy optimization assistant for Indian F&O trading. "
            "Analyze experiment results and suggest parameter mutations."
        )

        user_prompt = (
            f"## Top experiments (sorted by score):\n"
            f"{chr(10).join(exp_lines)}\n\n"
            f"## Parameter bounds:\n"
            f"{chr(10).join(bounds_desc)}\n\n"
            f"## Objective:\n"
            f"Maximize: {', '.join(objective.maximize)}\n"
            f"Minimize: {', '.join(objective.minimize)}\n"
            f"Constraints: {json.dumps(objective.constraints)}\n\n"
            f"Suggest {count} new parameter combinations to try.\n"
            f"Respond ONLY with JSON (no markdown, no explanation outside JSON):\n"
            f'{{"suggestions": [{{"config": {{"param_name": value}}, "reasoning": "why"}}]}}'
        )

        # Collect LLM response
        full_text = ""
        async for chunk in router.stream(
            messages=[{"role": "user", "content": user_prompt}],
            system_prompt=system_prompt,
            user_choice="auto",
        ):
            if chunk.get("type") == "text":
                full_text += chunk["text"]

        # Extract JSON object from the response
        json_match = re.search(r"\{[\s\S]*\}", full_text)
        if json_match:
            data = json.loads(json_match.group())
            suggestions = data.get("suggestions", [])
            results: list[tuple[dict, str]] = []
            for s in suggestions[:count]:
                cfg = copy.deepcopy(base_config)
                # Only accept known keys from LLM suggestions
                allowed_keys = set(base_config.keys()) | {b.name for b in param_space.bounds}
                llm_cfg = {k: v for k, v in s.get("config", {}).items() if k in allowed_keys}
                cfg.update(llm_cfg)
                # Clamp to bounds
                for bound in param_space.bounds:
                    if bound.name in cfg:
                        val = cfg[bound.name]
                        val = max(bound.min_val, min(bound.max_val, float(val)))
                        if bound.step and bound.step >= 1:
                            cfg[bound.name] = int(val)
                        else:
                            cfg[bound.name] = val
                results.append((cfg, s.get("reasoning", "")))
            if results:
                return results

    except Exception as e:
        logger.warning("LLM mutation generation failed, falling back to random: %s", e)

    # Fallback to random
    random_configs = generate_random_mutations(base_config, param_space, count)
    return [(cfg, "LLM unavailable — random mutation") for cfg in random_configs]


# ══════════════════════════════════════════════════════════════════
# Optimizer engine
# ══════════════════════════════════════════════════════════════════


class StrategyOptimizer:
    """Autonomous strategy optimization loop."""

    def __init__(
        self,
        run_id: str,
        request: OptimizeRunRequest,
        objective: OptimizationObjective,
        param_space: ParameterSpace,
        baseline_config: dict,
        redis: Any = None,
    ):
        self.run_id = run_id
        self.request = request
        self.objective = objective
        self.param_space = param_space
        self.baseline_config = baseline_config
        self.redis = redis
        self.log = ExperimentLog(run_id)

        self._best_score: float | None = None
        self._best_experiment_id: str | None = None
        self._best_config: dict | None = None
        self._no_improvement_count = 0
        self._total_experiments = 0

    async def run(self) -> None:
        """Main optimization loop."""
        try:
            await ExperimentLog.update_run_status(self.run_id, "running")
            await self._publish_progress("Starting optimization...")

            # Iteration 0: baseline
            await self._run_single_experiment(
                iteration=0,
                config=self.baseline_config,
                mutation_source="baseline",
                reasoning="Default strategy configuration",
                parent_id=None,
            )

            # Main loop
            for iteration in range(1, self.request.max_iterations + 1):
                # Check stop signal
                if await self._should_stop():
                    logger.info("Stop signal received for run %s", self.run_id)
                    await ExperimentLog.update_run_status(
                        self.run_id,
                        "stopped",
                        best_experiment_id=self._best_experiment_id,
                        best_score=self._best_score,
                        total_experiments=self._total_experiments,
                    )
                    await self._publish_progress("Stopped by user")
                    return

                # Generate mutations
                batch_size = self.request.concurrency
                mutations = await self._generate_batch(iteration, batch_size)

                # Run backtests in parallel with semaphore
                sem = asyncio.Semaphore(self.request.concurrency)

                async def _run_with_sem(
                    cfg: dict,
                    source: str,
                    reason: str,
                    parent: str | None,
                ) -> None:
                    async with sem:
                        await self._run_single_experiment(
                            iteration=iteration,
                            config=cfg,
                            mutation_source=source,
                            reasoning=reason,
                            parent_id=parent,
                        )

                tasks = [
                    asyncio.create_task(_run_with_sem(cfg, source, reason, self._best_experiment_id))
                    for cfg, source, reason in mutations
                ]
                await asyncio.gather(*tasks, return_exceptions=True)

                # Check convergence
                if self._no_improvement_count >= CONVERGENCE_PATIENCE:
                    logger.info(
                        "Converged after %d iterations (no improvement for %d)",
                        iteration,
                        CONVERGENCE_PATIENCE,
                    )
                    await ExperimentLog.update_run_status(
                        self.run_id,
                        "converged",
                        best_experiment_id=self._best_experiment_id,
                        best_score=self._best_score,
                        total_experiments=self._total_experiments,
                    )
                    best_str = f"{self._best_score:.4f}" if self._best_score is not None else "N/A"
                    await self._publish_progress(f"Converged! Best score: {best_str}")
                    return

                best_str = f"{self._best_score:.4f}" if self._best_score is not None else "N/A"
                await self._publish_progress(
                    f"Iteration {iteration}/{self.request.max_iterations} — " f"best score: {best_str}"
                )

            # Max iterations reached
            await ExperimentLog.update_run_status(
                self.run_id,
                "converged",
                best_experiment_id=self._best_experiment_id,
                best_score=self._best_score,
                total_experiments=self._total_experiments,
            )
            await self._publish_progress("Max iterations reached")

        except Exception as e:
            logger.exception("Optimization run %s failed: %s", self.run_id, e)
            await ExperimentLog.update_run_status(
                self.run_id,
                "failed",
                error=str(e),
                total_experiments=self._total_experiments,
            )
            await self._publish_progress(f"Failed: {e}")

    async def _run_single_experiment(
        self,
        iteration: int,
        config: dict,
        mutation_source: str,
        reasoning: str,
        parent_id: str | None,
    ) -> None:
        """Run a single backtest experiment and evaluate."""
        # Create backtest request
        bt_request = BacktestRunRequest(
            strategy_id=self.request.strategy_id,
            symbol=self.request.symbol,
            from_date=self.request.from_date,
            to_date=self.request.to_date,
            config=config,
        )

        # Enqueue backtest (creates Redis tracking keys)
        job_id = await enqueue_backtest(bt_request, self.redis)

        # Log experiment
        exp_id = await self.log.create_experiment(
            iteration=iteration,
            config=config,
            mutation_source=mutation_source,
            reasoning=reasoning,
            parent_id=parent_id,
            backtest_job_id=job_id,
        )

        try:
            # Run backtest inline (not as a separate background task)
            ctx: dict[str, Any] = {"redis": self.redis}
            await run_backtest_job(ctx, job_id, bt_request)

            # Fetch result from Redis
            stats_dict = await self._get_backtest_stats(job_id)
            if not stats_dict:
                await self.log.fail_experiment(exp_id, "No backtest results")
                self._total_experiments += 1
                self._no_improvement_count += 1
                return

            # Score the result
            score = compute_score(stats_dict, self.objective)
            # Complete experiment
            await self.log.complete_experiment(exp_id, stats_dict, score)
            self._total_experiments += 1

            # Update best
            if self._best_score is None or score > self._best_score:
                self._best_score = score
                self._best_experiment_id = exp_id
                self._best_config = config
                self._no_improvement_count = 0
                await ExperimentLog.update_run_status(
                    self.run_id,
                    "running",
                    best_experiment_id=exp_id,
                    best_score=score,
                    total_experiments=self._total_experiments,
                )
            else:
                self._no_improvement_count += 1

        except Exception as e:
            logger.warning("Experiment %s failed: %s", exp_id, e)
            await self.log.fail_experiment(exp_id, str(e))
            self._total_experiments += 1
            self._no_improvement_count += 1

    async def _generate_batch(
        self,
        iteration: int,
        count: int,
    ) -> list[tuple[dict, str, str]]:
        """Generate a batch of mutations. Returns list of (config, source, reasoning)."""
        mode = self.request.mutation_mode

        if mode == MutationMode.GRID:
            configs = generate_grid_mutations(self.baseline_config, self.param_space, iteration, count)
            return [(cfg, "grid", f"Grid search iteration {iteration}") for cfg in configs]

        if mode == MutationMode.LLM:
            top_exps = await self.log.get_top_experiments(limit=10)
            if top_exps and iteration > 1:
                pairs = await generate_llm_mutations(
                    self._best_config or self.baseline_config,
                    self.param_space,
                    self.objective,
                    top_exps,
                    count,
                )
                return [(cfg, "llm", reason) for cfg, reason in pairs]
            # First iteration or no results yet: random
            configs = generate_random_mutations(self.baseline_config, self.param_space, count)
            return [(cfg, "random", "Initial exploration") for cfg in configs]

        # Default: random mode
        configs = generate_random_mutations(self.baseline_config, self.param_space, count)
        return [(cfg, "random", "Random mutation") for cfg in configs]

    async def _get_backtest_stats(self, job_id: str) -> dict | None:
        """Get backtest stats from Redis."""
        if not self.redis:
            return None
        try:
            data = await self.redis.get(f"backtest:{job_id}:result")
            if data:
                result = json.loads(data)
                return result.get("stats")
        except Exception:
            pass
        return None

    async def _should_stop(self) -> bool:
        """Check if stop was requested via Redis."""
        if not self.redis:
            return False
        try:
            val = await self.redis.get(f"optimize:stop:{self.run_id}")
            return val == "1"
        except Exception:
            return False

    async def _publish_progress(self, message: str) -> None:
        """Publish progress to Redis pubsub key."""
        if not self.redis:
            return
        try:
            progress = json.dumps(
                {
                    "run_id": self.run_id,
                    "status": "running",
                    "total_experiments": self._total_experiments,
                    "best_score": self._best_score,
                    "message": message,
                }
            )
            await self.redis.set(f"optimize:progress:{self.run_id}", progress, ex=86400)
        except Exception:
            pass
