"""
Order idempotency layer.

Every order request requires a client_idempotency_key (UUID).
- AI tool calls: key = {chat_message_id}_{tool_call_index}
- UI orders:     key = {session_id}_{timestamp_ms}
- MCP orders:    key = {agent_id}_{request_id}

Redis caches idempotency:{key} -> order_result with 5-minute TTL.
Broker service checks Redis before forwarding to OpenAlgo.

Spec ref: Section 16 C3.
"""

import asyncio
import json
from collections.abc import Callable, Coroutine
from typing import Any

import redis.asyncio as aioredis

IDEMPOTENCY_TTL_SECONDS = 300  # 5 minutes
LOCK_TTL_SECONDS = 30


class IdempotencyLayer:
    def __init__(self, redis_client: aioredis.Redis):
        self._redis = redis_client

    async def execute(
        self,
        idempotency_key: str,
        func: Callable[..., Coroutine[Any, Any, dict]],
        *args: Any,
        **kwargs: Any,
    ) -> dict:
        """
        Execute func only if idempotency_key has not been seen.
        Uses SET NX lock to prevent TOCTOU race conditions (spec Section 16 C3).
        """
        cache_key = f"idempotency:{idempotency_key}"
        lock_key = f"idempotency_lock:{idempotency_key}"

        # Check cache first
        cached = await self._redis.get(cache_key)
        if cached is not None:
            return json.loads(cached)

        # Acquire lock atomically (SET NX) to prevent double execution
        acquired = await self._redis.set(lock_key, "1", nx=True, ex=LOCK_TTL_SECONDS)
        if not acquired:
            # Another request is processing — wait for cached result
            for _ in range(10):
                await asyncio.sleep(0.1)
                cached = await self._redis.get(cache_key)
                if cached is not None:
                    return json.loads(cached)
            raise RuntimeError(f"Idempotency lock timeout for key: {idempotency_key}")

        try:
            result = await func(*args, **kwargs)
            await self._redis.setex(
                cache_key,
                IDEMPOTENCY_TTL_SECONDS,
                json.dumps(result),
            )
            return result
        finally:
            await self._redis.delete(lock_key)

    async def invalidate(self, idempotency_key: str) -> None:
        """Remove a cached idempotency result (for cancel/modify flows)."""
        await self._redis.delete(f"idempotency:{idempotency_key}")
