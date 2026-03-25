"""
Pydantic models for AI/ML endpoints (Phase 6).

Covers:
- Feature engineering (FeatureRequest / FeatureResponse)
- LightGBM signal (SignalRequest / SignalResponse)
- Chronos forecast (ForecastRequest / ForecastResponse)
- FinRL position manager (RLStateRequest / RLActionResponse / RLSymbolRequest)
- RAG pipeline (RAGQueryRequest / RAGQueryResponse / RAGIngestRequest / RAGIngestResponse)
- AI chart overlay (AIOverlayRequest / AIOverlayResponse / PredictedLevel)
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ================================================================
# Feature Engineering
# ================================================================


class FeatureRequest(BaseModel):
    symbol: str
    timeframe: str = "5m"
    lookback_bars: int = Field(default=300, ge=200)


class FeatureResponse(BaseModel):
    symbol: str
    timeframe: str
    feature_count: int
    features: dict[str, float]
    timestamp: str


# ================================================================
# LightGBM Signal
# ================================================================


class FeatureImportance(BaseModel):
    name: str
    importance: float
    value: float


class SignalRequest(BaseModel):
    symbol: str
    timeframe: str = "5m"


class SignalResponse(BaseModel):
    symbol: str
    direction: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    probability: float = Field(ge=0.0, le=1.0)
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    top_features: list[FeatureImportance]
    timestamp: str
    cached: bool = False


# ================================================================
# Chronos Forecast
# ================================================================


class ForecastRequest(BaseModel):
    symbol: str
    timeframe: str = "5m"
    horizon: int = Field(default=12, ge=1, le=100)
    backend: Optional[str] = None  # "ibm_ttm" | "chronos"
    num_samples: int = Field(default=20, ge=1)


class ForecastResponse(BaseModel):
    symbol: str
    timeframe: str
    horizon: int
    backend_used: str
    mean: list[float]
    low: list[float]
    high: list[float]
    current_price: float
    timestamp: str
    cached: bool = False


# ================================================================
# FinRL Agent
# ================================================================


class RLStateRequest(BaseModel):
    delta: float
    gamma: float
    vega: float
    theta: float
    unrealised_pnl: float
    dte: float
    iv: float
    vix: float


class RLActionResponse(BaseModel):
    action: int = Field(ge=0, le=5)
    action_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    state_summary: dict[str, float]
    timestamp: str


class RLSymbolRequest(BaseModel):
    symbol: str


# ================================================================
# RAG Pipeline
# ================================================================


class RAGSource(BaseModel):
    text: str
    metadata: dict[str, str]
    score: float


class RAGQueryRequest(BaseModel):
    query: str
    top_k: int = Field(default=4, ge=1, le=20)
    collection: str = "kalamiq_knowledge"


class RAGQueryResponse(BaseModel):
    answer: str
    sources: list[RAGSource]
    query_time_ms: float


class RAGIngestRequest(BaseModel):
    directory_path: Optional[str] = None
    text: Optional[str] = None
    metadata: Optional[dict] = None
    extensions: list[str] = [".md", ".txt"]


class RAGIngestResponse(BaseModel):
    documents_indexed: int
    collection: str
    message: str


# ================================================================
# AI Chart Overlay
# ================================================================


class PredictedLevel(BaseModel):
    price: float
    label: Literal["support", "resistance", "target"]
    confidence: float = Field(ge=0.0, le=1.0)
    source: Literal["lgbm", "chronos", "ensemble"]


class AIOverlayRequest(BaseModel):
    symbol: str
    timeframe: str = "5m"


class AIOverlayResponse(BaseModel):
    signal: Optional[SignalResponse] = None
    forecast: Optional[ForecastResponse] = None
    predicted_levels: list[PredictedLevel] = []
    timestamp: str


# ================================================================
# AI Status
# ================================================================


class AIStatusResponse(BaseModel):
    lgbm_loaded: bool
    chronos_loaded: bool
    finrl_loaded: bool
    rag_initialized: bool
    models_dir_exists: bool
