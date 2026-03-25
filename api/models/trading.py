from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    SL = "SL"
    SL_M = "SL-M"


class ProductType(str, Enum):
    MIS = "MIS"       # Intraday
    NRML = "NRML"     # Carry forward
    CNC = "CNC"       # Delivery


class PlaceOrderRequest(BaseModel):
    """Order placement request from frontend/AI/MCP."""
    symbol: str = Field(..., min_length=1, max_length=50, pattern=r"^[A-Z0-9&\-]+$")  # Security audit M2
    exchange: str = Field(default="NSE", pattern=r"^(NSE|NFO|BSE|BFO|MCX|CDS)$")  # Security audit M2
    side: OrderSide
    quantity: int = Field(gt=0, le=5000)  # Security audit H6 — fat-finger safety
    price: float = 0.0
    trigger_price: float = 0.0
    order_type: OrderType = OrderType.MARKET
    product_type: ProductType = ProductType.MIS
    idempotency_key: str = Field(..., min_length=16, max_length=128, pattern=r"^[a-zA-Z0-9_\-]+$")  # Security audit M3


class OrderResponse(BaseModel):
    order_id: str
    symbol: str
    side: str
    quantity: int
    price: float
    order_type: str
    status: str
    message: str = ""
    timestamp: str = ""


class Position(BaseModel):
    symbol: str
    exchange: str = "NSE"
    product_type: str = "MIS"
    side: str  # "BUY" or "SELL" (net)
    quantity: int
    avg_price: float
    ltp: float = 0.0
    pnl: float = 0.0
    pnl_percent: float = 0.0
    day_pnl: float = 0.0
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0


class Fund(BaseModel):
    available_margin: float
    used_margin: float
    total_margin: float
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0


class ClosePositionRequest(BaseModel):
    symbol: str
    exchange: str = "NSE"
    product_type: str = "MIS"
    idempotency_key: str


class KillSwitchRequest(BaseModel):
    confirm: bool = False
    idempotency_key: str


class BasketOrderLeg(BaseModel):
    """Single leg of a basket order."""
    symbol: str = Field(..., min_length=1, max_length=50)
    exchange: str = Field(default="NFO", pattern=r"^(NSE|NFO|BSE|BFO|MCX|CDS)$")
    action: OrderSide
    quantity: int = Field(gt=0, le=5000)
    pricetype: OrderType = OrderType.MARKET
    product: ProductType = ProductType.MIS
    price: float = 0.0
    trigger_price: float = 0.0
    disclosed_quantity: int = 0


class BasketOrderRequest(BaseModel):
    """Basket order — multiple legs atomically (critical for straddle/strangle CE+PE)."""
    orders: list[BasketOrderLeg] = Field(..., min_length=1, max_length=20)
    idempotency_key: str = Field(..., min_length=16, max_length=128, pattern=r"^[a-zA-Z0-9_\-]+$")


class ModifyOrderRequest(BaseModel):
    """Modify an existing order."""
    order_id: str = Field(..., min_length=1)
    symbol: str = Field(..., min_length=1, max_length=50)
    exchange: str = Field(default="NSE", pattern=r"^(NSE|NFO|BSE|BFO|MCX|CDS)$")
    side: OrderSide
    quantity: int = Field(gt=0, le=5000)
    price: float
    order_type: OrderType = OrderType.LIMIT
    product_type: ProductType = ProductType.MIS
    trigger_price: float = 0.0
    disclosed_quantity: int = 0
    idempotency_key: str = Field(..., min_length=16, max_length=128, pattern=r"^[a-zA-Z0-9_\-]+$")


class CancelOrderRequest(BaseModel):
    """Cancel a specific order."""
    order_id: str = Field(..., min_length=1)
    idempotency_key: str = Field(..., min_length=16, max_length=128, pattern=r"^[a-zA-Z0-9_\-]+$")


class SplitOrderRequest(BaseModel):
    """Split a large order into smaller chunks."""
    symbol: str = Field(..., min_length=1, max_length=50, pattern=r"^[A-Z0-9&\-]+$")
    exchange: str = Field(default="NSE", pattern=r"^(NSE|NFO|BSE|BFO|MCX|CDS)$")
    side: OrderSide
    quantity: int = Field(gt=0, le=50000)
    split_size: int = Field(gt=0, le=5000)
    order_type: OrderType = OrderType.MARKET
    product_type: ProductType = ProductType.MIS
    price: float = 0.0
    trigger_price: float = 0.0
    idempotency_key: str = Field(..., min_length=16, max_length=128, pattern=r"^[a-zA-Z0-9_\-]+$")
