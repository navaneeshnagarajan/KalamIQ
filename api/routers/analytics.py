"""
Analytics REST endpoints (Phase 5).

All endpoints are auth-protected.

POST /api/analytics/greeks               — compute Black-76 Greeks
POST /api/analytics/iv                   — compute implied volatility
POST /api/analytics/portfolio-greeks     — portfolio aggregated Greeks
GET  /api/analytics/iv-surface           — 3D IV surface data
GET  /api/analytics/iv-smile             — 2D IV smile
GET  /api/analytics/screener             — combined screener snapshot
GET  /api/analytics/oi-spurts            — OI spurts
GET  /api/analytics/pcr                  — put-call ratio
GET  /api/analytics/iv-rank              — IV rank
GET  /api/analytics/max-pain             — max pain strike
POST /api/analytics/payoff               — multi-leg payoff computation
GET  /api/analytics/risk-summary         — full portfolio risk report
POST /api/analytics/var                  — VaR estimate
POST /api/analytics/scenarios            — scenario P&L matrix
GET  /api/analytics/theta-decay          — theta decay projection
"""

from fastapi import APIRouter, Depends, Query

from api.core.auth import get_current_user
from api.models.analytics import (
    GreeksRequest,
    GreeksResponse,
    IVRankResponse,
    IVRequest,
    IVSmileResponse,
    IVSurfaceResponse,
    MaxPainResponse,
    OISpurtsResponse,
    PayoffRequest,
    PayoffResponse,
    PCRResponse,
    PortfolioGreeksRequest,
    PortfolioGreeksResponse,
    RiskSummaryResponse,
    ScenarioRequest,
    ScenarioResponse,
    ScreenerSnapshotResponse,
    ThetaDecayResponse,
    VaRRequest,
    VaRResponse,
)
from api.services.analytics.greeks import compute_greeks, compute_iv, portfolio_greeks
from api.services.analytics.iv_surface import iv_smile_data, iv_surface_data
from api.services.analytics.payoff import compute_payoff
from api.services.analytics.portfolio import (
    risk_summary,
    scenario_pnl,
    theta_decay_curve,
    var_estimate,
)
from api.services.analytics.screener import (
    iv_rank,
    max_pain,
    oi_spurts,
    pcr,
    screener_snapshot,
)
from api.services.broker.openalgo import get_broker

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


# ---------------------------------------------------------------------------
# Greeks (sync computation)
# ---------------------------------------------------------------------------


@router.post("/greeks", response_model=GreeksResponse)
async def post_greeks(
    req: GreeksRequest,
    user: dict = Depends(get_current_user),
) -> GreeksResponse:
    """Compute Black-76 Greeks for a single option."""
    return compute_greeks(
        spot=req.spot,
        strike=req.strike,
        expiry_date=req.expiry_date,
        option_type=req.option_type,
        iv=req.iv,
        risk_free_rate=req.risk_free_rate,
    )


@router.post("/iv")
async def post_iv(
    req: IVRequest,
    user: dict = Depends(get_current_user),
) -> float:
    """Compute implied volatility from market price (Black-76)."""
    return compute_iv(
        spot=req.spot,
        strike=req.strike,
        expiry_date=req.expiry_date,
        option_type=req.option_type,
        market_price=req.market_price,
        risk_free_rate=req.risk_free_rate,
    )


@router.post("/portfolio-greeks", response_model=PortfolioGreeksResponse)
async def post_portfolio_greeks(
    req: PortfolioGreeksRequest,
    user: dict = Depends(get_current_user),
) -> PortfolioGreeksResponse:
    """Aggregate Greeks across a list of option positions."""
    positions = [
        {
            "strike": leg.strike,
            "expiry_date": leg.expiry_date,
            "option_type": leg.option_type,
            "iv": leg.iv,
            "lots": leg.lots,
            "lot_size": leg.lot_size,
            "risk_free_rate": leg.risk_free_rate,
        }
        for leg in req.positions
    ]
    return portfolio_greeks(positions, req.spot)


# ---------------------------------------------------------------------------
# IV Surface (async, broker calls, cached)
# ---------------------------------------------------------------------------


@router.get("/iv-surface", response_model=IVSurfaceResponse)
async def get_iv_surface(
    underlying: str = Query(..., description="e.g. NIFTY"),
    expiries: str = Query(..., description="Comma-separated expiry dates e.g. 28MAR26,03APR26"),
    strike_count: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(get_current_user),
) -> IVSurfaceResponse:
    """3D IV surface data across multiple expiries."""
    broker = get_broker()
    expiry_list = [e.strip() for e in expiries.split(",") if e.strip()]
    return await iv_surface_data(underlying, expiry_list, broker, strike_count)


@router.get("/iv-smile", response_model=IVSmileResponse)
async def get_iv_smile(
    underlying: str = Query(...),
    expiry: str = Query(..., description="Single expiry date"),
    strike_count: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(get_current_user),
) -> IVSmileResponse:
    """2D IV smile for a single expiry."""
    broker = get_broker()
    return await iv_smile_data(underlying, expiry, broker, strike_count)


# ---------------------------------------------------------------------------
# Screener (async, broker calls, cached)
# ---------------------------------------------------------------------------


@router.get("/screener", response_model=ScreenerSnapshotResponse)
async def get_screener(
    underlying: str = Query(...),
    user: dict = Depends(get_current_user),
) -> ScreenerSnapshotResponse:
    """Combined screener snapshot (OI, PCR, IV rank, max pain). Cached 30s."""
    broker = get_broker()
    return await screener_snapshot(underlying, broker)


@router.get("/oi-spurts", response_model=OISpurtsResponse)
async def get_oi_spurts(
    underlying: str = Query(...),
    threshold: float = Query(default=10.0, ge=0, le=100),
    strike_count: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(get_current_user),
) -> OISpurtsResponse:
    """OI spurts — strikes with highest OI concentration."""
    broker = get_broker()
    return await oi_spurts(underlying, broker, threshold_pct=threshold, strike_count=strike_count)


@router.get("/pcr", response_model=PCRResponse)
async def get_pcr(
    underlying: str = Query(...),
    strike_count: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(get_current_user),
) -> PCRResponse:
    """Put-call ratio from open interest."""
    broker = get_broker()
    return await pcr(underlying, broker, strike_count=strike_count)


@router.get("/iv-rank", response_model=IVRankResponse)
async def get_iv_rank(
    underlying: str = Query(...),
    lookback: int = Query(default=252, ge=10, le=1000),
    user: dict = Depends(get_current_user),
) -> IVRankResponse:
    """IV rank — percentile of current IV within historical range."""
    broker = get_broker()
    return await iv_rank(underlying, broker, lookback_days=lookback)


@router.get("/max-pain", response_model=MaxPainResponse)
async def get_max_pain(
    underlying: str = Query(...),
    strike_count: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(get_current_user),
) -> MaxPainResponse:
    """Max pain strike computation."""
    broker = get_broker()
    return await max_pain(underlying, broker, strike_count=strike_count)


# ---------------------------------------------------------------------------
# Payoff (sync, fast)
# ---------------------------------------------------------------------------


@router.post("/payoff", response_model=PayoffResponse)
async def post_payoff(
    req: PayoffRequest,
    user: dict = Depends(get_current_user),
) -> PayoffResponse:
    """Multi-leg option strategy payoff computation."""
    return compute_payoff(req)


# ---------------------------------------------------------------------------
# Portfolio Risk (async, uses live positions)
# ---------------------------------------------------------------------------


@router.get("/risk-summary", response_model=RiskSummaryResponse)
async def get_risk_summary(
    user: dict = Depends(get_current_user),
) -> RiskSummaryResponse:
    """Full portfolio risk report — Greeks, VaR, scenarios, theta decay."""
    broker = get_broker()
    try:
        positions_resp = await broker.get_positions()
        raw_positions = positions_resp.get("data", []) if positions_resp else []
    except Exception:
        raw_positions = []

    # Get spot for NIFTY as a fallback (live positions determine the underlying)
    spot = 24000.0
    try:
        quote = await broker.get_quotes("NIFTY", "NSE")
        spot = float((quote.get("data") or {}).get("ltp", 24000.0))
    except Exception:
        pass

    return await risk_summary(raw_positions, spot, broker)


@router.post("/var", response_model=VaRResponse)
async def post_var(
    req: VaRRequest,
    user: dict = Depends(get_current_user),
) -> VaRResponse:
    """Parametric VaR estimate for current live positions."""
    broker = get_broker()
    try:
        positions_resp = await broker.get_positions()
        raw_positions = positions_resp.get("data", []) if positions_resp else []
    except Exception:
        raw_positions = []

    spot = 24000.0
    try:
        quote = await broker.get_quotes("NIFTY", "NSE")
        spot = float((quote.get("data") or {}).get("ltp", 24000.0))
    except Exception:
        pass

    from api.services.analytics.portfolio import compute_portfolio_greeks as _pg

    greeks = await _pg(raw_positions, spot, broker)
    return var_estimate(greeks.total.delta, greeks.total.gamma, spot, req.confidence)


@router.post("/scenarios", response_model=ScenarioResponse)
async def post_scenarios(
    req: ScenarioRequest,
    user: dict = Depends(get_current_user),
) -> ScenarioResponse:
    """Scenario P&L matrix for current positions."""
    broker = get_broker()
    try:
        positions_resp = await broker.get_positions()
        raw_positions = positions_resp.get("data", []) if positions_resp else []
    except Exception:
        raw_positions = []

    spot = 24000.0
    try:
        quote = await broker.get_quotes("NIFTY", "NSE")
        spot = float((quote.get("data") or {}).get("ltp", 24000.0))
    except Exception:
        pass

    scenarios = scenario_pnl(raw_positions, spot, req.spot_moves, req.iv_changes)
    return ScenarioResponse(scenarios=scenarios)


@router.get("/theta-decay", response_model=ThetaDecayResponse)
async def get_theta_decay(
    days: int = Query(default=5, ge=1, le=30),
    user: dict = Depends(get_current_user),
) -> ThetaDecayResponse:
    """Theta decay projection for current positions."""
    broker = get_broker()
    try:
        positions_resp = await broker.get_positions()
        raw_positions = positions_resp.get("data", []) if positions_resp else []
    except Exception:
        raw_positions = []

    spot = 24000.0
    try:
        quote = await broker.get_quotes("NIFTY", "NSE")
        spot = float((quote.get("data") or {}).get("ltp", 24000.0))
    except Exception:
        pass

    projections = theta_decay_curve(raw_positions, spot, days)
    return ThetaDecayResponse(projections=projections)
