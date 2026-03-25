"""
Pydantic models for strategy configuration, status, and signals.

Used by:
- api/routers/strategies.py (request/response schemas)
- api/services/strategies/manager.py (internal state)
- api/services/strategies/base.py (config passed to strategies)
"""

from datetime import time as dt_time
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class StrategyId(str, Enum):
    """Available strategy identifiers."""
    STRADDLE = "straddle"
    STRANGLE = "strangle"
    ORB_SCALP = "orb_scalp"


class TradingMode(str, Enum):
    """Strategy execution mode."""
    FULL_AUTO = "full_auto"
    SEMI_AUTO = "semi_auto"
    MANUAL = "manual"


class StrategyState(str, Enum):
    """Strategy lifecycle states."""
    IDLE = "idle"
    RUNNING = "running"
    ARMED = "armed"       # Semi-auto: waiting for signal
    PAUSED = "paused"     # Circuit breaker or manual pause
    ERROR = "error"


class RegimeType(str, Enum):
    """Market regime classifications."""
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    RANGEBOUND = "rangebound"
    VOLATILE = "volatile"


class SignalAction(str, Enum):
    """Strategy signal action types."""
    ENTRY = "ENTRY"
    EXIT = "EXIT"
    ADJUST = "ADJUST"
    HOLD = "HOLD"


# ── Risk Parameters ──────────────────────────────────────────────────

class RiskParams(BaseModel):
    """Per-strategy risk limits."""
    max_loss_per_day: float = Field(default=10_000.0, description="Max daily loss in INR")
    max_loss_per_trade: float = Field(default=5_000.0, description="Max loss per trade in INR")
    max_position_value: float = Field(default=500_000.0, description="Max position value in INR")
    trailing_sl_points: float = Field(default=0.0, description="Trailing stop-loss points")


# ── Strategy Configurations ──────────────────────────────────────────

class StrategyConfigBase(BaseModel):
    """Common configuration shared by all strategies."""
    symbol: str = Field(default="NIFTY", description="Underlying symbol")
    exchange: str = Field(default="NFO", description="Exchange")
    product_type: str = Field(default="MIS", description="Product type (MIS/NRML)")
    lot_size: int = Field(default=75, gt=0, description="Lot size")
    max_rolls: int = Field(default=3, ge=0, description="Max rolls/adjustments per day")
    entry_time: str = Field(default="10:00", description="Entry time HH:MM IST")
    exit_time: str = Field(default="15:15", description="Exit time HH:MM IST")
    risk: RiskParams = Field(default_factory=RiskParams)

    def get_entry_time(self) -> dt_time:
        parts = self.entry_time.split(":")
        return dt_time(int(parts[0]), int(parts[1]))

    def get_exit_time(self) -> dt_time:
        parts = self.exit_time.split(":")
        return dt_time(int(parts[0]), int(parts[1]))


class StraddleConfig(StrategyConfigBase):
    """ATM short straddle configuration."""
    roll_threshold_pct: float = Field(
        default=0.004, ge=0.001, le=0.05,
        description="Spot move % to trigger roll (0.4% = 0.004)"
    )


class StrangleConfig(StrategyConfigBase):
    """OI-based strangle configuration."""
    premium_double_factor: float = Field(
        default=2.0, ge=1.2, le=5.0,
        description="Premium multiplier to trigger adjustment"
    )
    max_adjustments: int = Field(default=2, ge=0, le=10)
    entry_time: str = "09:45"
    exit_time: str = "15:20"


class ORBScalpConfig(StrategyConfigBase):
    """Opening range breakout configuration."""
    orb_start: str = Field(default="09:15", description="ORB window start HH:MM")
    orb_end: str = Field(default="09:30", description="ORB window end HH:MM")
    target_pct: float = Field(
        default=0.50, ge=0.1, le=2.0,
        description="Target as fraction of ORB range"
    )
    stoploss_pct: float = Field(
        default=0.30, ge=0.05, le=0.80,
        description="Stop-loss as fraction of entry premium"
    )
    max_rolls: int = 0
    entry_time: str = "09:15"
    exit_time: str = "14:30"

    def get_orb_start(self) -> dt_time:
        parts = self.orb_start.split(":")
        return dt_time(int(parts[0]), int(parts[1]))

    def get_orb_end(self) -> dt_time:
        parts = self.orb_end.split(":")
        return dt_time(int(parts[0]), int(parts[1]))


# ── Config type mapping ──────────────────────────────────────────────

STRATEGY_CONFIG_MAP: dict[StrategyId, type[StrategyConfigBase]] = {
    StrategyId.STRADDLE: StraddleConfig,
    StrategyId.STRANGLE: StrangleConfig,
    StrategyId.ORB_SCALP: ORBScalpConfig,
}

STRATEGY_DISPLAY_NAMES: dict[StrategyId, str] = {
    StrategyId.STRADDLE: "ATM Short Straddle",
    StrategyId.STRANGLE: "OI-Based Strangle",
    StrategyId.ORB_SCALP: "ORB Scalper",
}


# ── API Request/Response Models ──────────────────────────────────────

class StartStrategyRequest(BaseModel):
    """Request to start a strategy."""
    mode: TradingMode = TradingMode.SEMI_AUTO
    config: dict[str, Any] | None = Field(
        default=None,
        description="Optional config overrides (merged with saved config)"
    )


class UpdateStrategyConfigRequest(BaseModel):
    """Request to update strategy configuration."""
    config: dict[str, Any] = Field(..., description="Strategy config fields to update")


class StrategyStatusResponse(BaseModel):
    """Strategy status as returned by the API."""
    id: str
    name: str
    display_name: str
    state: StrategyState
    mode: TradingMode
    pnl: float = 0.0
    trades: int = 0
    max_loss: float | None = None
    max_profit: float | None = None
    started_at: str | None = None
    stopped_at: str | None = None
    last_signal: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None


class StrategySignalResponse(BaseModel):
    """A signal generated by a strategy in semi-auto mode."""
    id: str
    strategy_id: str
    action: SignalAction
    symbol: str
    side: str
    quantity: int
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = ""
    timestamp: str
    approved: bool | None = None  # None = pending


class RegimeResponse(BaseModel):
    """Current market regime."""
    regime: RegimeType
    vix: float
    adx: float
    pcr: float
    confidence: float = Field(ge=0.0, le=1.0)
    suggested_strategies: list[str] = Field(default_factory=list)
    timestamp: str


class StrategyListResponse(BaseModel):
    """List of all strategies."""
    strategies: list[StrategyStatusResponse]
    regime: RegimeResponse | None = None
