"""
Pydantic models for Analytics endpoints (Phase 5).

Covers: Greeks, IV Surface, Screener, Payoff, Portfolio Risk.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Greeks
# ---------------------------------------------------------------------------


class GreeksRequest(BaseModel):
    spot: float = Field(..., description="Current underlying/futures price")
    strike: float = Field(..., description="Option strike price")
    expiry_date: str = Field(..., description="Expiry as 'YYYY-MM-DD' or 'DDMMMYY' (e.g. '28MAR26')")
    option_type: str = Field(..., description="'CE' or 'PE'")
    iv: float = Field(..., ge=0.0, description="Implied volatility as decimal (e.g. 0.15 for 15%)")
    risk_free_rate: float = Field(default=0.065, description="Annualised risk-free rate")


class GreeksResponse(BaseModel):
    delta: float
    gamma: float
    theta: float
    vega: float
    rho: float
    iv: float
    price: float
    t_years: float


class IVRequest(BaseModel):
    spot: float
    strike: float
    expiry_date: str
    option_type: str
    market_price: float = Field(..., gt=0.0)
    risk_free_rate: float = Field(default=0.065)


class PositionLeg(BaseModel):
    strike: float
    expiry_date: str
    option_type: str
    iv: float = Field(..., ge=0.0)
    lots: int = Field(default=1, description="Positive = long, negative = short")
    lot_size: int = Field(default=75)
    risk_free_rate: Optional[float] = None


class PortfolioGreeksRequest(BaseModel):
    positions: list[PositionLeg]
    spot: float


class GreeksBreakdown(BaseModel):
    strike: float
    option_type: str
    expiry_date: str
    lots: int
    qty: int
    delta: float
    gamma: float
    theta: float
    vega: float


class PortfolioGreeksTotals(BaseModel):
    delta: float
    gamma: float
    theta: float
    vega: float


class PortfolioGreeksResponse(BaseModel):
    total: PortfolioGreeksTotals
    positions: list[GreeksBreakdown]


# ---------------------------------------------------------------------------
# IV Surface
# ---------------------------------------------------------------------------


class IVSurfaceRequest(BaseModel):
    underlying: str = Field(..., description="e.g. 'NIFTY'")
    expiry_dates: list[str] = Field(..., description="List of expiry dates")
    strike_count: int = Field(default=20, ge=1, le=100)


class IVSurfacePoint(BaseModel):
    strike: float
    expiry_date: str
    dte: float = Field(..., description="Days to expiry")
    ce_iv: float
    pe_iv: float


class IVSurfaceResponse(BaseModel):
    underlying: str
    points: list[IVSurfacePoint]
    strikes: list[float]
    expiries: list[str]


class IVSmileRequest(BaseModel):
    underlying: str
    expiry_date: str
    strike_count: int = Field(default=20, ge=1, le=100)


class IVSmileResponse(BaseModel):
    underlying: str
    expiry_date: str
    dte: float
    strikes: list[float]
    ce_ivs: list[float]
    pe_ivs: list[float]


# ---------------------------------------------------------------------------
# Screener
# ---------------------------------------------------------------------------


class OISpurtRow(BaseModel):
    strike: float
    ce_oi: int
    pe_oi: int
    total_oi: int
    oi_pct_of_max: float


class OISpurtsResponse(BaseModel):
    rows: list[OISpurtRow]


class PCRResponse(BaseModel):
    pcr: float
    total_ce_oi: int
    total_pe_oi: int


class IVRankResponse(BaseModel):
    iv_rank: float = Field(..., ge=0.0, le=100.0)
    current_iv: float
    historical_low: float
    historical_high: float


class MaxPainResponse(BaseModel):
    max_pain_strike: float
    underlying: str
    expiry: str


class ScreenerSnapshotResponse(BaseModel):
    oi_spurts: OISpurtsResponse
    pcr: PCRResponse
    iv_rank: IVRankResponse
    max_pain: MaxPainResponse
    regime: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Payoff
# ---------------------------------------------------------------------------


class PayoffLeg(BaseModel):
    strike: float
    type: str = Field(..., description="'CE' or 'PE'")
    action: str = Field(..., description="'BUY' or 'SELL'")
    premium: float = Field(..., ge=0.0)
    lots: int = Field(default=1, ge=1)


class PayoffRequest(BaseModel):
    legs: list[PayoffLeg]
    lot_size: int = Field(default=75, ge=1)
    spot_range: Optional[tuple[float, float]] = None
    underlying_price: Optional[float] = None


class PayoffResponse(BaseModel):
    spots: list[float]
    payoffs: list[float]
    breakeven_points: list[float]
    max_profit: float
    max_loss: float
    max_profit_note: Optional[str] = None
    max_loss_note: Optional[str] = None


# ---------------------------------------------------------------------------
# Portfolio Risk
# ---------------------------------------------------------------------------


class VaRRequest(BaseModel):
    confidence: float = Field(default=0.95, ge=0.5, le=0.9999)


class VaRResponse(BaseModel):
    confidence: float
    daily_vol_assumed: float
    z_score: float
    spot_move_1sd: float
    net_delta: float
    net_gamma: float
    var_1day_inr: float
    var_5day_inr: float


class ScenarioRequest(BaseModel):
    spot_moves: Optional[list[float]] = None   # e.g. [-0.05, -0.03, 0, 0.03, 0.05, 0.07, 0.10]
    iv_changes: Optional[list[float]] = None   # e.g. [-0.05, -0.02, 0, 0.02, 0.05]


class ScenarioPoint(BaseModel):
    spot_move_pct: float
    iv_change: float
    new_spot: float
    portfolio_value: float
    pnl: float


class ScenarioResponse(BaseModel):
    scenarios: list[ScenarioPoint]


class ThetaDecayPoint(BaseModel):
    day: int
    date: str
    theta: float
    cumulative_theta: float
    portfolio_value: float


class ThetaDecayResponse(BaseModel):
    projections: list[ThetaDecayPoint]


class RiskSummaryResponse(BaseModel):
    spot: float
    position_count: int
    unrealised_pnl_inr: float
    greeks: PortfolioGreeksResponse
    var: VaRResponse
    max_loss: float
    theta_projection: list  # flat list of ThetaDecayPoint dicts
    scenarios: list  # flat list of ScenarioPoint dicts
    margin: Optional[float] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
