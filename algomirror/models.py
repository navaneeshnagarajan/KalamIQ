"""
Data models for AlgoMirror.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional
import uuid


@dataclass
class Account:
    """A broker account connected via an OpenAlgo instance."""

    name: str
    openalgo_host: str  # e.g. "http://10.10.10.1:5000"
    openalgo_api_key: str
    multiplier: float = 1.0  # lot ratio — 2.0 means double the qty
    enabled: bool = True
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Account":
        return cls(
            name=data["name"],
            openalgo_host=data["openalgo_host"].rstrip("/"),
            openalgo_api_key=data["openalgo_api_key"],
            multiplier=data.get("multiplier", 1.0),
            enabled=data.get("enabled", True),
            id=data.get("id", uuid.uuid4().hex[:8]),
        )


@dataclass
class MirrorSignal:
    """
    A trade signal to be mirrored across accounts.

    Fields align with OpenAlgo placesmartorder parameters.
    """

    symbol: str
    action: str  # BUY, SELL, SHORT, COVER
    exchange: str  # NSE, NFO, BSE, BFO, MCX, CDS
    product: str  # MIS, NRML, CNC
    quantity: int  # base quantity before multiplier
    strategy: str = "AlgoMirror"
    position_size: int = 0  # 0 = use quantity as-is
    price_type: str = "MARKET"
    price: float = 0.0
    trigger_price: float = 0.0
    disclosed_quantity: int = 0
    source_host: str = ""  # host that originated the signal (to avoid self-mirror)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "MirrorSignal":
        return cls(
            symbol=data["symbol"],
            action=data["action"].upper(),
            exchange=data.get("exchange", "NSE"),
            product=data.get("product", "MIS"),
            quantity=int(data["quantity"]),
            strategy=data.get("strategy", "AlgoMirror"),
            position_size=int(data.get("position_size", 0)),
            price_type=data.get("price_type", "MARKET"),
            price=float(data.get("price", 0.0)),
            trigger_price=float(data.get("trigger_price", 0.0)),
            disclosed_quantity=int(data.get("disclosed_quantity", 0)),
            source_host=data.get("source_host", ""),
        )


@dataclass
class MirrorResult:
    """Result of mirroring an order to a single account."""

    account_name: str
    account_id: str
    success: bool
    order_id: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)
