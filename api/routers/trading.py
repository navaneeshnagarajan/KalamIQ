"""
Trading endpoints with rate limiting and idempotency.

POST /api/trading/order — place order (10/min, SEBI)
GET  /api/trading/positions — current positions
GET  /api/trading/orders — order book
GET  /api/trading/funds — margin/funds
POST /api/trading/close-position — close specific position
POST /api/trading/close-all — close all positions (1/min)
POST /api/trading/kill-switch — emergency stop (1/min)

Spec ref: Section 16 M7 (rate limits), C3 (idempotency)
"""

import json

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException

from api.core.auth import get_current_user
from api.core.database import get_db
from api.core.rate_limit import rate_limit
from api.core.redis import get_redis_pool
from api.models.trading import (
    BasketOrderRequest,
    CancelOrderRequest,
    ClosePositionRequest,
    KillSwitchRequest,
    ModifyOrderRequest,
    PlaceOrderRequest,
    SplitOrderRequest,
)
from api.services.broker.idempotency import IdempotencyLayer
from api.services.broker.openalgo import get_broker

router = APIRouter(prefix="/api/trading", tags=["trading"])


async def _audit_log(
    db: aiosqlite.Connection,
    action: str,
    symbol: str,
    side: str,
    quantity: int,
    price: float,
    order_id: str,
    source: str,
    idempotency_key: str,
    request_json: str,
    response_json: str,
):
    """Write to trade_audit_log table (SEBI compliance)."""
    await db.execute(
        """INSERT INTO trade_audit_log
           (action, symbol, side, quantity, price, order_id, source,
            idempotency_key, request_json, response_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            action,
            symbol,
            side,
            quantity,
            price,
            order_id,
            source,
            idempotency_key,
            request_json,
            response_json,
        ),
    )
    await db.commit()


@router.post(
    "/order",
    dependencies=[Depends(rate_limit("place_order", limit=10, window_seconds=60))],
)
async def place_order(
    req: PlaceOrderRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Place an order via OpenAlgo with idempotency."""
    broker = get_broker()
    redis = get_redis_pool()
    idempotency = IdempotencyLayer(redis)

    async def _do_order():
        result = await broker.place_smart_order(
            symbol=req.symbol,
            exchange=req.exchange,
            side=req.side.value,
            quantity=req.quantity,
            position_size=0,
            order_type=req.order_type.value,
            product_type=req.product_type.value,
            price=req.price,
            trigger_price=req.trigger_price,
        )
        return result

    result = await idempotency.execute(req.idempotency_key, _do_order)

    order_id = result.get("data", {}).get("orderid", "")

    # Audit log
    await _audit_log(
        db=db,
        action="PLACE_ORDER",
        symbol=req.symbol,
        side=req.side.value,
        quantity=req.quantity,
        price=req.price,
        order_id=order_id,
        source="UI",
        idempotency_key=req.idempotency_key,
        request_json=req.model_dump_json(),
        response_json=json.dumps(result),
    )

    return {
        "order_id": order_id,
        "status": result.get("status", "unknown"),
        "message": result.get("message", ""),
        "symbol": req.symbol,
        "side": req.side.value,
        "quantity": req.quantity,
    }


@router.get("/positions")
async def get_positions(user: dict = Depends(get_current_user)):
    """Get current open positions."""
    broker = get_broker()
    try:
        positions = await broker.get_positions()
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")

    return {"positions": positions}


@router.get("/orders")
async def get_orders(user: dict = Depends(get_current_user)):
    """Get order book."""
    broker = get_broker()
    try:
        orders = await broker.get_orders()
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")

    return {"orders": orders}


@router.get("/funds")
async def get_funds(user: dict = Depends(get_current_user)):
    """Get margin and fund details."""
    broker = get_broker()
    try:
        funds = await broker.get_funds()
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")

    return {
        "available_margin": funds.get("availablecash", 0),
        "used_margin": funds.get("collateral", 0),
        "total_margin": funds.get("availablecash", 0) + funds.get("collateral", 0),
        "realized_pnl": funds.get("m2mrealized", 0),
        "unrealized_pnl": funds.get("m2munrealized", 0),
    }


@router.post(
    "/close-position",
    dependencies=[Depends(rate_limit("close_position", limit=10, window_seconds=60))],
)
async def close_position(
    req: ClosePositionRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Close a specific position."""
    broker = get_broker()
    redis = get_redis_pool()
    idempotency = IdempotencyLayer(redis)

    async def _do_close():
        return await broker.close_position(
            symbol=req.symbol,
            exchange=req.exchange,
            product_type=req.product_type,
        )

    result = await idempotency.execute(req.idempotency_key, _do_close)

    await _audit_log(
        db=db,
        action="CLOSE_POSITION",
        symbol=req.symbol,
        side="",
        quantity=0,
        price=0,
        order_id=result.get("data", {}).get("orderid", ""),
        source="UI",
        idempotency_key=req.idempotency_key,
        request_json=req.model_dump_json(),
        response_json=json.dumps(result),
    )

    return {"status": "success", "result": result}


@router.post(
    "/close-all",
    dependencies=[Depends(rate_limit("close_all", limit=1, window_seconds=60))],
)
async def close_all_positions(
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Close all open positions. Rate limited to 1/min."""
    broker = get_broker()
    try:
        positions = await broker.get_positions()
        results = []
        for pos in positions:
            if pos.get("quantity", 0) != 0:
                r = await broker.close_position(
                    symbol=pos["symbol"],
                    exchange=pos.get("exchange", "NSE"),
                    product_type=pos.get("product", "MIS"),
                )
                results.append(r)
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")

    await _audit_log(
        db=db,
        action="CLOSE_ALL",
        symbol="ALL",
        side="",
        quantity=0,
        price=0,
        order_id="",
        source="UI",
        idempotency_key="",
        request_json="{}",
        response_json=json.dumps(results),
    )

    return {"status": "success", "closed": len(results)}


@router.post(
    "/kill-switch",
    dependencies=[Depends(rate_limit("kill_switch", limit=1, window_seconds=60))],
)
async def kill_switch(
    req: KillSwitchRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """
    Emergency kill switch: cancel all orders + close all positions.
    Requires explicit confirm=true.
    """
    if not req.confirm:
        raise HTTPException(
            status_code=400,
            detail="Kill switch requires confirm=true. This will cancel ALL orders and close ALL positions.",
        )

    broker = get_broker()
    try:
        cancel_result = await broker.cancel_all_orders()
        positions = await broker.get_positions()
        close_results = []
        for pos in positions:
            if pos.get("quantity", 0) != 0:
                r = await broker.close_position(
                    symbol=pos["symbol"],
                    exchange=pos.get("exchange", "NSE"),
                    product_type=pos.get("product", "MIS"),
                )
                close_results.append(r)
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")

    await _audit_log(
        db=db,
        action="KILL_SWITCH",
        symbol="ALL",
        side="",
        quantity=0,
        price=0,
        order_id="",
        source="UI",
        idempotency_key=req.idempotency_key,
        request_json=req.model_dump_json(),
        response_json=json.dumps(
            {
                "cancelled": cancel_result,
                "closed": len(close_results),
            }
        ),
    )

    return {
        "status": "success",
        "orders_cancelled": cancel_result,
        "positions_closed": len(close_results),
    }


# -------- Phase 7: New OpenAlgo endpoints --------


@router.post(
    "/basket-order",
    dependencies=[Depends(rate_limit("basket_order", limit=5, window_seconds=60))],
)
async def basket_order(
    req: BasketOrderRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Place a basket order — multiple legs atomically (straddle/strangle CE+PE)."""
    broker = get_broker()
    redis = get_redis_pool()
    idempotency = IdempotencyLayer(redis)

    orders_payload = [
        {
            "symbol": leg.symbol,
            "exchange": leg.exchange,
            "action": leg.action.value,
            "quantity": leg.quantity,
            "pricetype": leg.pricetype.value,
            "product": leg.product.value,
            "price": leg.price,
            "trigger_price": leg.trigger_price,
            "disclosed_quantity": leg.disclosed_quantity,
        }
        for leg in req.orders
    ]

    async def _do_basket():
        return await broker.basket_order(orders_payload)

    result = await idempotency.execute(req.idempotency_key, _do_basket)

    await _audit_log(
        db=db,
        action="BASKET_ORDER",
        symbol=",".join(leg.symbol for leg in req.orders),
        side=",".join(leg.action.value for leg in req.orders),
        quantity=sum(leg.quantity for leg in req.orders),
        price=0,
        order_id=str(result.get("data", {}).get("orderid", "")),
        source="UI",
        idempotency_key=req.idempotency_key,
        request_json=req.model_dump_json(),
        response_json=json.dumps(result),
    )

    return {"status": result.get("status", "unknown"), "result": result}


@router.post(
    "/modify-order",
    dependencies=[Depends(rate_limit("modify_order", limit=10, window_seconds=60))],
)
async def modify_order(
    req: ModifyOrderRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Modify an existing order."""
    broker = get_broker()
    redis = get_redis_pool()
    idempotency = IdempotencyLayer(redis)

    async def _do_modify():
        return await broker.modify_order(
            order_id=req.order_id,
            symbol=req.symbol,
            exchange=req.exchange,
            side=req.side.value,
            quantity=req.quantity,
            price=req.price,
            order_type=req.order_type.value,
            product_type=req.product_type.value,
            trigger_price=req.trigger_price,
            disclosed_quantity=req.disclosed_quantity,
        )

    result = await idempotency.execute(req.idempotency_key, _do_modify)

    await _audit_log(
        db=db,
        action="MODIFY_ORDER",
        symbol=req.symbol,
        side=req.side.value,
        quantity=req.quantity,
        price=req.price,
        order_id=req.order_id,
        source="UI",
        idempotency_key=req.idempotency_key,
        request_json=req.model_dump_json(),
        response_json=json.dumps(result),
    )

    return {"status": result.get("status", "unknown"), "result": result}


@router.post(
    "/cancel-order",
    dependencies=[Depends(rate_limit("cancel_order", limit=10, window_seconds=60))],
)
async def cancel_order(
    req: CancelOrderRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Cancel a specific order."""
    broker = get_broker()
    redis = get_redis_pool()
    idempotency = IdempotencyLayer(redis)

    async def _do_cancel():
        return await broker.cancel_order(req.order_id)

    result = await idempotency.execute(req.idempotency_key, _do_cancel)

    await _audit_log(
        db=db,
        action="CANCEL_ORDER",
        symbol="",
        side="",
        quantity=0,
        price=0,
        order_id=req.order_id,
        source="UI",
        idempotency_key=req.idempotency_key,
        request_json=req.model_dump_json(),
        response_json=json.dumps(result),
    )

    return {"status": result.get("status", "unknown"), "result": result}


@router.get("/order-status/{order_id}")
async def get_order_status(
    order_id: str,
    user: dict = Depends(get_current_user),
):
    """Get status of a specific order."""
    broker = get_broker()
    try:
        result = await broker.get_order_status(order_id)
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")
    return result


@router.get("/tradebook")
async def get_tradebook(user: dict = Depends(get_current_user)):
    """Get all executed trades for the day."""
    broker = get_broker()
    try:
        trades = await broker.get_tradebook()
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")
    return {"trades": trades}


@router.get("/holdings")
async def get_holdings(user: dict = Depends(get_current_user)):
    """Get stock holdings."""
    broker = get_broker()
    try:
        holdings = await broker.get_holdings()
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")
    return {"holdings": holdings}


@router.get("/depth/{symbol}")
async def get_depth(
    symbol: str,
    exchange: str = "NSE",
    user: dict = Depends(get_current_user),
):
    """Get market depth (Level 2 order book) for a symbol."""
    broker = get_broker()
    try:
        depth = await broker.get_depth(symbol=symbol, exchange=exchange)
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")
    return depth


@router.get("/intervals")
async def get_intervals(user: dict = Depends(get_current_user)):
    """Get supported time intervals for historical data."""
    broker = get_broker()
    try:
        intervals = await broker.get_intervals()
    except Exception:
        raise HTTPException(status_code=502, detail="Broker service temporarily unavailable")
    return intervals
