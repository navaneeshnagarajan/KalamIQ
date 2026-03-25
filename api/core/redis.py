"""
Redis async client singleton.

Provides:
- get_redis() -> async dependency for FastAPI routes
- redis_startup() / redis_shutdown() -> lifespan hooks
- redis_publish() / redis_subscribe() -> pub/sub helpers for WS fan-out
"""

import redis.asyncio as aioredis

from api.core.config import get_settings

_redis_pool: aioredis.Redis | None = None


async def redis_startup() -> None:
    """Initialize Redis connection pool. Call in FastAPI lifespan startup."""
    global _redis_pool
    settings = get_settings()
    _redis_pool = aioredis.from_url(
        settings.redis_url,
        max_connections=settings.redis_max_connections,
        decode_responses=settings.redis_decode_responses,
    )
    # Verify connectivity
    await _redis_pool.ping()


async def redis_shutdown() -> None:
    """Close Redis connection pool. Call in FastAPI lifespan shutdown."""
    global _redis_pool
    if _redis_pool:
        await _redis_pool.aclose()
        _redis_pool = None


def get_redis_pool() -> aioredis.Redis:
    """Get the Redis pool directly (for non-DI usage like services)."""
    if _redis_pool is None:
        raise RuntimeError("Redis not initialized. Call redis_startup() first.")
    return _redis_pool


async def get_redis() -> aioredis.Redis:
    """FastAPI dependency that yields the Redis client."""
    return get_redis_pool()


async def redis_publish(channel: str, message: str) -> int:
    """Publish a message to a Redis pub/sub channel."""
    pool = get_redis_pool()
    return await pool.publish(channel, message)


async def redis_subscribe(channel: str):
    """Create a pub/sub subscription. Returns an async iterator of messages."""
    pool = get_redis_pool()
    pubsub = pool.pubsub()
    await pubsub.subscribe(channel)
    return pubsub
