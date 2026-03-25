"""
WebSocket market data proxy.

Flow: OpenAlgo WS -> FastAPI WS Proxy -> Redis pub/sub -> Frontend clients

Features (Spec Section 8 + Section 16 M4):
- Forward raw ticks immediately
- Tick throttle: max 4 ticks/second per symbol (charts don't need sub-250ms)
- Redis pub/sub for fan-out across multiple uvicorn workers
- Cache latest tick in Redis for snapshot queries
"""
import asyncio
import json
import time
from typing import Any

import redis.asyncio as aioredis

from api.core.config import get_settings
from api.core.redis import get_redis_pool, redis_publish

# Tick throttle: minimum interval between ticks per symbol (ms)
TICK_THROTTLE_MS = 250  # = 4 ticks/second


class TickThrottler:
    """Per-symbol throttle to limit tick frequency to clients."""

    def __init__(self, min_interval_ms: int = TICK_THROTTLE_MS):
        self._min_interval = min_interval_ms / 1000.0
        self._last_sent: dict[str, float] = {}

    def should_send(self, symbol: str) -> bool:
        now = time.monotonic()
        last = self._last_sent.get(symbol, 0)
        if now - last >= self._min_interval:
            self._last_sent[symbol] = now
            return True
        return False

    def reset(self, symbol: str) -> None:
        self._last_sent.pop(symbol, None)


class MarketDataProxy:
    """
    Manages WebSocket connections from frontend clients.
    Receives ticks from OpenAlgo WS (or mock) and fans out via Redis pub/sub.
    """

    CHANNEL = "market:ticks"

    def __init__(self):
        self._throttler = TickThrottler()
        self._subscriptions: dict[str, set[str]] = {}  # client_id -> set of symbols
        self._running = False

    async def publish_tick(self, tick: dict[str, Any]) -> None:
        """
        Publish a tick through the throttle -> Redis pub/sub pipeline.
        Called by the OpenAlgo WS reader or mock data source.
        """
        symbol = tick.get("symbol", "")
        if not self._throttler.should_send(symbol):
            return

        # Cache latest tick in Redis
        try:
            redis = get_redis_pool()
            await redis.setex(
                f"tick:{symbol}",
                60,  # 60s TTL
                json.dumps(tick),
            )
            # Publish to fan-out channel
            await redis_publish(self.CHANNEL, json.dumps(tick))
        except Exception:
            pass  # Redis down — degrade gracefully

    async def get_cached_tick(self, symbol: str) -> dict | None:
        """Get the latest cached tick for a symbol (for snapshot on connect)."""
        try:
            redis = get_redis_pool()
            cached = await redis.get(f"tick:{symbol}")
            if cached:
                return json.loads(cached)
        except Exception:
            pass
        return None

    def add_subscription(self, client_id: str, symbols: list[str]) -> None:
        if client_id not in self._subscriptions:
            self._subscriptions[client_id] = set()
        self._subscriptions[client_id].update(symbols)

    def remove_subscription(self, client_id: str, symbols: list[str] | None = None) -> None:
        if client_id not in self._subscriptions:
            return
        if symbols is None:
            del self._subscriptions[client_id]
        else:
            self._subscriptions[client_id] -= set(symbols)

    def get_subscribed_symbols(self, client_id: str) -> set[str]:
        return self._subscriptions.get(client_id, set())

    def is_symbol_subscribed(self, client_id: str, symbol: str) -> bool:
        return symbol in self._subscriptions.get(client_id, set())


# Singleton
_proxy: MarketDataProxy | None = None


def get_market_proxy() -> MarketDataProxy:
    global _proxy
    if _proxy is None:
        _proxy = MarketDataProxy()
    return _proxy
