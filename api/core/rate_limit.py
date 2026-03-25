"""
Redis-based sliding window rate limiter.

Uses a sorted set per key where scores are timestamps. Each request
adds a member, prunes old entries, and checks the set cardinality.

Spec ref: Section 16 M7 — Trading rate limits:
- place_order: 10/minute (SEBI 10 OPS)
- close_all / kill_switch: 1/minute
- strategy start/stop: 5/minute
- AI tool calls: 30/minute
"""
import time
import uuid
from fastapi import Depends, HTTPException, Request, status
from functools import wraps
from typing import Callable

import redis.asyncio as aioredis


async def check_rate_limit(
    redis_client: aioredis.Redis,
    key: str,
    limit: int,
    window_seconds: int = 60,
) -> tuple[bool, int]:
    """
    Check and record a request against a sliding window rate limit.

    Returns (allowed: bool, current_count: int).
    """
    now = time.time()
    window_start = now - window_seconds
    member = f"{now}:{uuid.uuid4().hex[:8]}"

    pipe = redis_client.pipeline()
    pipe.zremrangebyscore(key, 0, window_start)
    pipe.zadd(key, {member: now})
    pipe.zcard(key)
    pipe.expire(key, window_seconds + 1)
    results = await pipe.execute()

    count = results[2]  # zcard result
    return (count <= limit, count)


def rate_limit(
    key_prefix: str,
    limit: int,
    window_seconds: int = 60,
):
    """
    FastAPI dependency factory for rate limiting.

    Usage in router:
        @router.post("/order", dependencies=[Depends(rate_limit("order", 10, 60))])

    Raises 429 Too Many Requests when limit exceeded.
    """

    async def _check(request: Request):
        from api.core.redis import get_redis_pool

        try:
            redis_client = get_redis_pool()
        except RuntimeError:
            # Redis not available — skip rate limiting (log this in production)
            return

        # Build key from prefix + user identity (from auth cookie)
        user_id = "anonymous"
        access_token = request.cookies.get("access_token")
        if access_token:
            try:
                from api.core.auth import decode_token

                payload = decode_token(access_token)
                user_id = payload.get("sub", "anonymous")
            except Exception:
                pass

        key = f"ratelimit:{key_prefix}:{user_id}"
        allowed, count = await check_rate_limit(
            redis_client, key, limit, window_seconds
        )

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded: {limit}/{window_seconds}s for {key_prefix}. Current: {count}.",
                headers={"Retry-After": str(window_seconds)},
            )

    return _check
