"""
Market data REST endpoints.

GET /api/market/quote/{symbol} — current quote
GET /api/market/history/{symbol} — OHLCV candles
GET /api/market/broker-status — circuit breaker state
WS  /ws/market — live tick stream (subscribe/unsubscribe)
"""
import asyncio
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect

from api.core.auth import decode_token, get_current_user
from api.services.broker.openalgo import get_broker

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/quote/{symbol}")
async def get_quote(
    symbol: str,
    exchange: str = Query("NSE"),
    user: dict = Depends(get_current_user),
):
    """Get current quote for a symbol."""
    broker = get_broker()
    try:
        result = await broker.get_quotes(symbol, exchange)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Broker error: {str(e)}")

    data = result.get("data", {})
    return {
        "symbol": symbol,
        "exchange": exchange,
        "ltp": data.get("ltp", 0),
        "open": data.get("open", 0),
        "high": data.get("high", 0),
        "low": data.get("low", 0),
        "close": data.get("close", 0),
        "change": data.get("ltp", 0) - data.get("close", 0),
        "change_percent": (
            ((data.get("ltp", 0) - data.get("close", 0)) / data.get("close", 1)) * 100
            if data.get("close", 0)
            else 0
        ),
        "volume": data.get("volume", 0),
        "oi": data.get("oi", 0),
        "timestamp": data.get("timestamp", ""),
    }


@router.get("/history/{symbol}")
async def get_history(
    symbol: str,
    interval: str = Query("5m"),
    exchange: str = Query("NSE"),
    start_date: str = Query(""),
    end_date: str = Query(""),
    user: dict = Depends(get_current_user),
):
    """Get OHLCV candle history for a symbol."""
    broker = get_broker()
    try:
        result = await broker.get_history(
            symbol=symbol,
            exchange=exchange,
            interval=interval,
            start_date=start_date,
            end_date=end_date,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Broker error: {str(e)}")

    candles = result.get("data", [])
    return {
        "symbol": symbol,
        "exchange": exchange,
        "interval": interval,
        "candles": candles,
    }


@router.get("/broker-status")
async def broker_status(user: dict = Depends(get_current_user)):
    """
    Get OpenAlgo connection status.
    Frontend header shows broker indicator (green/yellow/red) based on this.
    """
    broker = get_broker()
    state = broker.circuit_state
    return {
        "circuit_state": state,
        "healthy": state == "closed",
        "degraded": state == "half_open",
    }


@router.websocket("/ws/market")
async def market_websocket(ws: WebSocket, token: str = Query(default="")):
    """
    WebSocket endpoint for live market data.
    Requires JWT token as query parameter: /ws/market?token=xxx
    Spec Section 9: "WebSocket connections require valid JWT."

    Client sends:
      {"action": "subscribe", "symbols": ["NIFTY", "BANKNIFTY"]}
      {"action": "unsubscribe", "symbols": ["NIFTY"]}

    Server sends:
      {"type": "tick", "symbol": "NIFTY", "ltp": 24850.50, ...}
      {"type": "snapshot", "symbol": "NIFTY", "ltp": 24850.50, ...}
    """
    # Authenticate before accepting (spec Section 9)
    if not token:
        await ws.close(code=4001, reason="Missing token query parameter")
        return
    try:
        decode_token(token)
    except Exception:
        await ws.close(code=4001, reason="Invalid or expired token")
        return

    await ws.accept()

    client_id = uuid.uuid4().hex
    from api.services.broker.websocket import get_market_proxy
    proxy = get_market_proxy()

    # Subscribe to Redis pub/sub for tick fan-out
    try:
        from api.core.redis import get_redis_pool
        redis = get_redis_pool()
        pubsub = redis.pubsub()
        await pubsub.subscribe(proxy.CHANNEL)
    except Exception:
        await ws.send_json({"type": "error", "message": "Redis unavailable"})
        await ws.close()
        return

    async def _reader():
        """Read subscription messages from the client."""
        try:
            while True:
                data = await ws.receive_json()
                action = data.get("action")
                symbols = data.get("symbols", [])

                if action == "subscribe":
                    proxy.add_subscription(client_id, symbols)
                    # Send cached snapshots for newly subscribed symbols
                    for sym in symbols:
                        cached = await proxy.get_cached_tick(sym)
                        if cached:
                            await ws.send_json({"type": "snapshot", **cached})

                elif action == "unsubscribe":
                    proxy.remove_subscription(client_id, symbols)

        except (WebSocketDisconnect, Exception):
            pass

    async def _writer():
        """Forward filtered ticks from Redis pub/sub to client."""
        try:
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                tick = json.loads(message["data"])
                symbol = tick.get("symbol", "")
                if proxy.is_symbol_subscribed(client_id, symbol):
                    await ws.send_json({"type": "tick", **tick})
        except (WebSocketDisconnect, Exception):
            pass

    try:
        await asyncio.gather(_reader(), _writer())
    finally:
        proxy.remove_subscription(client_id)
        await pubsub.unsubscribe(proxy.CHANNEL)
        await pubsub.aclose()
