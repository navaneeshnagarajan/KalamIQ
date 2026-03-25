from pydantic import BaseModel
from typing import Optional


class Quote(BaseModel):
    symbol: str
    ltp: float
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    change: float = 0.0
    change_percent: float = 0.0
    volume: int = 0
    oi: int = 0
    timestamp: str = ""


class Tick(BaseModel):
    symbol: str
    ltp: float
    change: float = 0.0
    change_percent: float = 0.0
    volume: int = 0
    oi: int = 0
    timestamp: str = ""


class OHLCV(BaseModel):
    time: int  # Unix timestamp
    open: float
    high: float
    low: float
    close: float
    volume: int = 0


class HistoryRequest(BaseModel):
    symbol: str
    exchange: str = "NSE"
    interval: str = "5m"  # 1m, 3m, 5m, 15m, 30m, 1h, 1d
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class SubscribeRequest(BaseModel):
    """WebSocket subscription request from frontend."""
    action: str  # "subscribe" | "unsubscribe"
    symbols: list[str]
    types: list[str] = ["tick"]  # "tick" | "depth"
