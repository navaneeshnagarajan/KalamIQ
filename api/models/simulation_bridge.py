"""
Pydantic models for Simulation → Execution bridge (Phase 8C).
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class SimulationSignalResponse(BaseModel):
    """Trading signal derived from simulation consensus."""

    symbol: str
    direction: str  # BULLISH, BEARISH, NEUTRAL
    confidence: float = Field(ge=0.0, le=1.0)
    entry_bias: str  # BUY, SELL, HOLD
    price_target: float
    price_target_low: float
    price_target_high: float
    reasoning: str
    simulation_run_id: str
    timestamp: str


class MonteCarloPathResponse(BaseModel):
    """A single percentile path for the fan chart."""

    percentile: int
    prices: list[float]


class MonteCarloFanResponse(BaseModel):
    """Monte Carlo probability fan for chart overlay."""

    symbol: str
    current_price: float
    steps: int
    paths: list[MonteCarloPathResponse]
    timestamp: str


class SimulationBridgeResponse(BaseModel):
    """Combined simulation bridge data for a symbol."""

    signal: SimulationSignalResponse | None = None
    monte_carlo: MonteCarloFanResponse | None = None
    has_simulation: bool = False
