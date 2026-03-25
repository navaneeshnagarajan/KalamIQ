"""
MCP resource definitions for KalamIQ.

4 read-only resources providing live state:
- market://positions -- Current open positions
- market://funds -- Available margin
- market://regime -- Market regime classification
- market://watchlist -- Tracked symbols list

Resources are cached in Redis with 5s TTL.
"""

import json
import logging
from typing import Any

logger = logging.getLogger("kalamiq.mcp.resources")

_DEFAULT_WATCHLIST = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"]


async def _cached_fetch(cache_key: str, ttl: int, fetch_fn) -> Any:
    """Fetch with Redis cache. Falls back to direct fetch if Redis unavailable."""
    try:
        from api.core.redis import get_redis_pool

        redis = get_redis_pool()
        cached = await redis.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass

    result = await fetch_fn()

    try:
        from api.core.redis import get_redis_pool

        redis = get_redis_pool()
        await redis.set(cache_key, json.dumps(result), ex=ttl)
    except Exception:
        pass

    return result


def register_resources(mcp) -> None:
    """Register all MCP resources on the FastMCP instance."""

    @mcp.resource("market://positions")
    async def positions_resource() -> str:
        """Current open positions from broker."""

        async def _fetch():
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
            positions = await broker.get_positions()
            return positions

        result = await _cached_fetch("mcp:res:positions", 5, _fetch)
        return json.dumps(result, default=str)

    @mcp.resource("market://funds")
    async def funds_resource() -> str:
        """Available margin and fund details."""

        async def _fetch():
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
            funds = await broker.get_funds()
            return funds

        result = await _cached_fetch("mcp:res:funds", 5, _fetch)
        return json.dumps(result, default=str)

    @mcp.resource("market://regime")
    async def regime_resource() -> str:
        """Current market regime classification."""

        async def _fetch():
            try:
                from api.services.strategies.regime import get_regime_detector

                detector = get_regime_detector()
                regime = await detector.classify()
                return regime
            except Exception as e:
                return {"regime": "unknown", "error": str(e)}

        result = await _cached_fetch("mcp:res:regime", 5, _fetch)
        return json.dumps(result, default=str)

    @mcp.resource("market://watchlist")
    async def watchlist_resource() -> str:
        """List of tracked symbols."""
        return json.dumps(_DEFAULT_WATCHLIST)
