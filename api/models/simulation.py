"""
Pydantic models for Market Simulation endpoints (Phase 8B).
"""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class AgentPersona(str, Enum):
    FII = "FII"
    DII = "DII"
    RETAIL = "RETAIL"
    ALGO = "ALGO"
    MARKET_MAKER = "MARKET_MAKER"


class SimulationStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    STOPPED = "stopped"
    FAILED = "failed"


class AgentAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    CLOSE = "CLOSE"


class SimulationConfig(BaseModel):
    agent_count: int = Field(default=50, ge=5, le=200)
    ticks_per_run: int = Field(default=100, ge=10, le=500)
    tick_interval_ms: int = Field(default=100, ge=50, le=2000)
    llm_provider: str = "lmstudio"
    report_provider: str = "claude"
    agent_distribution: dict[str, int] = Field(
        default_factory=lambda: {
            "FII": 8,
            "DII": 10,
            "RETAIL": 20,
            "ALGO": 8,
            "MARKET_MAKER": 4,
        }
    )
    initial_price: float | None = None
    volatility_multiplier: float = Field(default=1.0, ge=0.1, le=5.0)


class SimulationRunRequest(BaseModel):
    symbol: str = "NIFTY"
    market_date: str = Field(..., description="YYYY-MM-DD")
    config: SimulationConfig = Field(default_factory=SimulationConfig)
    scenario_text: str = ""

    @field_validator("market_date")
    @classmethod
    def validate_date(cls, v: str) -> str:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
            raise ValueError("Date must be YYYY-MM-DD format")
        return v


class ScenarioInjectRequest(BaseModel):
    scenario_text: str = Field(..., min_length=5, max_length=500)
    severity: float = Field(default=0.5, ge=0.0, le=1.0)


class AgentState(BaseModel):
    id: str
    persona: AgentPersona
    name: str
    position_side: str = "FLAT"
    position_size: int = 0
    pnl: float = 0.0
    confidence: float = 0.5
    accuracy_score: float = 0.5
    last_action: str = "HOLD"
    last_reasoning: str = ""


class ConsensusPrediction(BaseModel):
    direction: str = "NEUTRAL"
    confidence: float = 0.5
    price_target: float = 0.0
    price_target_low: float = 0.0
    price_target_high: float = 0.0
    bull_pct: float = 0.0
    bear_pct: float = 0.0
    neutral_pct: float = 0.0
    strongest_bull_argument: str = ""
    strongest_bear_argument: str = ""
    minority_report: str | None = None


class AgentTradeRecord(BaseModel):
    agent_id: str
    agent_name: str
    persona: AgentPersona
    tick: int
    action: AgentAction
    quantity: int
    price: float
    reasoning: str = ""
    confidence: float = 0.5


class SimulationRunResponse(BaseModel):
    id: str
    status: SimulationStatus
    symbol: str
    market_date: str
    agent_count: int
    scenario_text: str = ""
    total_ticks: int = 0
    consensus: ConsensusPrediction | None = None
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None


class SimulationListResponse(BaseModel):
    runs: list[SimulationRunResponse]


class SimulationAgentsResponse(BaseModel):
    agents: list[AgentState]


class SimulationPredictionsResponse(BaseModel):
    consensus: ConsensusPrediction
    price_path: list[dict]
    agent_trades: list[AgentTradeRecord]


class SimulationReportResponse(BaseModel):
    report_markdown: str
    consensus: ConsensusPrediction
    generated_by: str = ""
