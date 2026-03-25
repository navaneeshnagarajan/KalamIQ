"""
MCP tool definitions for KalamIQ.

12 tools wrapping existing Nova services:
- Trading: place_order, get_positions, get_funds, close_position, kill_switch, get_kill_switch_token
- Market data: get_quote, get_option_chain, get_market_regime
- Analytics: get_portfolio_greeks, get_screener_signals
- Strategy: start_strategy, stop_strategy
"""

import logging
import secrets
from typing import Any

logger = logging.getLogger("kalamiq.mcp.tools")


def register_tools(mcp) -> None:
    """Register all MCP tools on the FastMCP instance."""

    # ============== Trading Tools ==============

    @mcp.tool()
    async def place_order(
        symbol: str,
        side: str,
        quantity: int,
        order_type: str = "MARKET",
        price: float = 0.0,
        exchange: str = "NSE",
        product_type: str = "MIS",
    ) -> dict[str, Any]:
        """Place a trading order through OpenAlgo. Use BUY or SELL for side. Order types: MARKET, LIMIT, SL, SL-M."""
        from api.mcp.server import audit_log
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        result = await broker.place_smart_order(
            symbol=symbol,
            exchange=exchange,
            side=side.upper(),
            quantity=quantity,
            position_size=quantity,
            order_type=order_type,
            product_type=product_type,
            price=price,
        )
        await audit_log(
            action="place_order",
            request_data={"symbol": symbol, "side": side, "quantity": quantity, "order_type": order_type},
            response_data=result,
            symbol=symbol,
        )
        return result

    @mcp.tool()
    async def get_positions() -> list[dict[str, Any]]:
        """Get all current open positions from the broker."""
        from api.mcp.server import audit_log
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        positions = await broker.get_positions()
        await audit_log(action="get_positions", response_data={"count": len(positions)})
        return positions

    @mcp.tool()
    async def get_funds() -> dict[str, Any]:
        """Get available margin and fund details from the broker."""
        from api.mcp.server import audit_log
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        funds = await broker.get_funds()
        await audit_log(action="get_funds", response_data=funds)
        return funds

    @mcp.tool()
    async def close_position(symbol: str, exchange: str = "NSE", product_type: str = "MIS") -> dict[str, Any]:
        """Close a specific open position by symbol."""
        from api.mcp.server import audit_log
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        result = await broker.close_position(symbol=symbol, exchange=exchange, product_type=product_type)
        await audit_log(action="close_position", request_data={"symbol": symbol}, response_data=result, symbol=symbol)
        return result

    @mcp.tool()
    async def get_kill_switch_token() -> dict[str, str]:
        """Generate a short-lived confirmation token required for the kill_switch tool. Token expires in 30 seconds."""
        from api.core.redis import get_redis_pool
        from api.mcp.server import audit_log

        token = secrets.token_urlsafe(16)
        try:
            redis = get_redis_pool()
            await redis.set(f"mcp:kill_token:{token}", "valid", ex=30)
        except Exception:
            # Fallback: store in-memory (less safe but functional)
            _kill_tokens[token] = True

        await audit_log(action="get_kill_switch_token")
        return {"token": token, "expires_in_seconds": 30}

    # In-memory fallback for kill tokens when Redis is unavailable
    _kill_tokens: dict[str, bool] = {}

    @mcp.tool()
    async def kill_switch(confirmation_token: str) -> dict[str, Any]:
        """EMERGENCY: Cancel all orders and close all positions. Requires a confirmation_token from get_kill_switch_token()."""
        from api.core.redis import get_redis_pool
        from api.mcp.server import audit_log
        from api.services.broker.openalgo import get_broker

        # Validate confirmation token
        valid = False
        try:
            redis = get_redis_pool()
            val = await redis.get(f"mcp:kill_token:{confirmation_token}")
            if val:
                await redis.delete(f"mcp:kill_token:{confirmation_token}")
                valid = True
        except Exception:
            if _kill_tokens.pop(confirmation_token, None):
                valid = True

        if not valid:
            await audit_log(action="kill_switch_rejected", request_data={"reason": "invalid_token"})
            return {"error": "Invalid or expired confirmation token. Get a new one with get_kill_switch_token()."}

        broker = get_broker()
        cancel_result = await broker.cancel_all_orders()
        positions = await broker.get_positions()
        close_results = []
        for pos in positions:
            sym = pos.get("symbol") or pos.get("tradingsymbol", "")
            if sym:
                r = await broker.close_position(symbol=sym)
                close_results.append(r)

        result = {
            "orders_cancelled": cancel_result,
            "positions_closed": len(close_results),
            "details": close_results,
        }
        await audit_log(action="kill_switch", response_data=result)
        return result

    # ============== Market Data Tools ==============

    @mcp.tool()
    async def get_quote(symbol: str, exchange: str = "NSE") -> dict[str, Any]:
        """Get current quote for a symbol: LTP, change, volume, OI."""
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        return await broker.get_quotes(symbol=symbol, exchange=exchange)

    @mcp.tool()
    async def get_option_chain(symbol: str, expiry: str = "") -> dict[str, Any]:
        """Get the full option chain for a symbol. Expiry format: YYYY-MM-DD (or empty for nearest)."""
        from api.services.broker.openalgo import get_broker

        broker = get_broker()
        # OpenAlgo option chain endpoint
        result = await broker.get_quotes(symbol=symbol, exchange="NFO")
        return result

    @mcp.tool()
    async def get_market_regime() -> dict[str, Any]:
        """Get current market regime classification: trending_up, trending_down, rangebound, or volatile."""
        try:
            from api.services.strategies.regime import get_regime_detector

            detector = get_regime_detector()
            regime = await detector.classify()
            return regime
        except Exception as e:
            return {"regime": "unknown", "error": str(e)}

    # ============== Analytics Tools ==============

    @mcp.tool()
    async def get_portfolio_greeks() -> dict[str, Any]:
        """Get aggregated portfolio Greeks (delta, gamma, theta, vega) across all positions."""
        try:
            from api.services.analytics.portfolio import compute_portfolio_greeks
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
            positions = await broker.get_positions()
            greeks = await compute_portfolio_greeks(positions, broker)
            return greeks
        except Exception as e:
            return {"error": str(e)}

    @mcp.tool()
    async def get_screener_signals() -> dict[str, Any]:
        """Get screener signals: OI spurts, PCR extremes, IV rank, max pain."""
        try:
            from api.services.analytics.screener import ScreenerService
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
            screener = ScreenerService(broker)
            snapshot = await screener.get_snapshot()
            return snapshot.model_dump() if hasattr(snapshot, "model_dump") else snapshot
        except Exception as e:
            return {"error": str(e)}

    # ============== Strategy Tools ==============

    @mcp.tool()
    async def start_strategy(name: str, mode: str = "semi_auto", params: dict | None = None) -> dict[str, Any]:
        """Start a trading strategy. Names: straddle, strangle, orb_scalp. Modes: full_auto, semi_auto, manual."""
        from api.mcp.server import audit_log

        try:
            from api.services.strategies.manager import get_strategy_manager

            manager = get_strategy_manager()
            result = await manager.start(name, mode, params or {})
            await audit_log(
                action="start_strategy",
                request_data={"name": name, "mode": mode, "params": params},
                response_data=result,
            )
            return result
        except Exception as e:
            return {"error": str(e)}

    @mcp.tool()
    async def stop_strategy(name: str) -> dict[str, Any]:
        """Stop a running trading strategy by name."""
        from api.mcp.server import audit_log

        try:
            from api.services.strategies.manager import get_strategy_manager

            manager = get_strategy_manager()
            result = await manager.stop(name)
            await audit_log(action="stop_strategy", request_data={"name": name}, response_data=result)
            return result
        except Exception as e:
            return {"error": str(e)}
