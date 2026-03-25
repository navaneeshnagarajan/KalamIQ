"""
Pydantic models for Backtest endpoints (Phase 5).

Matches the frontend types in apps/nova/src/lib/types.ts.
"""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class BacktestStatus(str, Enum):
    queued = "queued"
    running = "running"
    complete = "complete"
    failed = "failed"


class BacktestRunRequest(BaseModel):
    strategy_id: str
    symbol: str
    exchange: str = Field(default="NSE")
    from_date: str = Field(..., description="Start date as 'YYYY-MM-DD'")
    to_date: str = Field(..., description="End date as 'YYYY-MM-DD'")
    config: Optional[dict] = Field(default_factory=dict)
    lot_size: int = Field(default=75, ge=1)


class BacktestStats(BaseModel):
    total_pnl: float
    win_rate: float = Field(..., ge=0.0, le=1.0)
    sharpe_ratio: float
    max_drawdown: float
    total_trades: int
    profit_factor: float
    avg_trade_return: float
    annualized_return: float
    max_consecutive_wins: int
    max_consecutive_losses: int
    avg_holding_period_minutes: float


class BacktestTrade(BaseModel):
    entry_time: str
    exit_time: str
    symbol: str
    side: str = Field(..., description="'BUY' or 'SELL'")
    quantity: int
    entry_price: float
    exit_price: float
    pnl: float
    pnl_pct: float


class EquityCurvePoint(BaseModel):
    date: str
    equity: float


class BacktestResult(BaseModel):
    id: str
    strategy_id: str
    status: BacktestStatus
    symbol: str
    from_date: str
    to_date: str
    config: dict = Field(default_factory=dict)
    stats: Optional[BacktestStats] = None
    equity_curve: Optional[list[EquityCurvePoint]] = None
    trades: Optional[list[BacktestTrade]] = None
    error: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class BacktestListResponse(BaseModel):
    runs: list[BacktestResult]


class BacktestCompareRequest(BaseModel):
    run_ids: list[str] = Field(..., min_length=2, max_length=4)
