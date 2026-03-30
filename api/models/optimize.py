"""
Pydantic models for Strategy Optimizer endpoints (Phase 8A).

Matches the frontend types in apps/nova/src/lib/types.ts.
"""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class MutationMode(str, Enum):
    RANDOM = "random"
    GRID = "grid"
    LLM = "llm"


class OptimizeStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    CONVERGED = "converged"
    STOPPED = "stopped"
    FAILED = "failed"


class OptimizationObjective(BaseModel):
    """Parsed from natural language program."""

    maximize: list[str] = Field(default_factory=lambda: ["sharpe_ratio"])
    minimize: list[str] = Field(default_factory=lambda: ["max_drawdown"])
    constraints: dict[str, list[float | None]] = Field(default_factory=dict)
    # constraints format: {"max_drawdown": [null, 0.05], "win_rate": [0.5, null]}
    # [min_bound, max_bound] — null means unbounded


class ParameterBound(BaseModel):
    name: str
    min_val: float
    max_val: float
    step: float | None = None
    current: float


class ParameterSpace(BaseModel):
    bounds: list[ParameterBound]


class OptimizeRunRequest(BaseModel):
    program_text: str = Field(..., min_length=10, max_length=2000)
    strategy_id: str
    symbol: str = "NIFTY"
    from_date: str = Field(..., description="Start date YYYY-MM-DD")
    to_date: str = Field(..., description="End date YYYY-MM-DD")
    mutation_mode: MutationMode = MutationMode.LLM
    max_iterations: int = Field(default=50, ge=1, le=200)
    concurrency: int = Field(default=4, ge=1, le=8)
    config_overrides: dict | None = None

    @field_validator("from_date", "to_date")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
            raise ValueError("Date must be YYYY-MM-DD format")
        return v


class ExperimentResponse(BaseModel):
    id: str
    run_id: str
    iteration: int
    config: dict
    status: str
    score: float | None = None
    stats: dict | None = None  # BacktestStats as dict
    mutation_source: str | None = None
    mutation_reasoning: str | None = None
    parent_experiment_id: str | None = None
    backtest_job_id: str | None = None
    created_at: str


class OptimizeRunResponse(BaseModel):
    id: str
    status: OptimizeStatus
    strategy_id: str
    symbol: str
    from_date: str = ""
    to_date: str = ""
    program_text: str
    mutation_mode: MutationMode
    max_iterations: int
    total_experiments: int = 0
    best_score: float | None = None
    best_config: dict | None = None
    baseline_config: dict = Field(default_factory=dict)
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None


class OptimizeListResponse(BaseModel):
    runs: list[OptimizeRunResponse]


class OptimizeExperimentsResponse(BaseModel):
    experiments: list[ExperimentResponse]
    total: int
