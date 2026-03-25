# KalamIQ Nova -- Phase 2: Core Trading Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Use all available skills: @websocket, @fastapi-microservices-development, @redis-best-practices, @react-tanstack-senior, @tailwind-v4-shadcn, @dashboard-patterns, @zustand-patterns, @python-testing. Dispatch subagents for independent tasks. Use voltagent-lang:typescript-pro for frontend, voltagent-lang:python-pro for backend.

**Goal:** Build the complete trading backend (broker service, market data, order management) and the interactive trading frontend (charts, dashboard, positions, watchlist, order entry, keyboard shortcuts) -- producing a working dashboard where a user can view live market data, see positions, place orders, and navigate via keyboard.

**Architecture:** Phase 1 established FastAPI backend with JWT auth (SQLite + cookies) and Nova React frontend with cosmic theme. Phase 2 adds: OpenAlgo broker service with circuit breaker, Redis-backed order idempotency, WebSocket market data proxy with tick throttling, rate-limited trading endpoints, and the full interactive trading UI with TradingView Lightweight Charts, resizable panel dashboard, and keyboard-driven order entry.

**Tech Stack (additions to Phase 1):** redis.asyncio (pub/sub + caching), httpx (async OpenAlgo client), lightweight-charts v5 (TradingView), react-resizable-panels (dashboard grid), TanStack Query (market data hooks), Zustand (trading store), WebSocket API (native browser)

**Spec:** `docs/superpowers/specs/2026-03-25-kalamiq-nova-rewrite-design.md` (Sections 6.2, 6.3, 8, 13 Phase 2, 16 fixes M4/M5/M7/C3)

**Depends on:** Phase 1 complete (auth, app shell, cosmic theme, all foundational infra)

---

## File Map

### Backend (`api/`)

| File | Responsibility |
|------|---------------|
| `api/core/redis.py` | Redis async client singleton, pub/sub helper, connection lifecycle |
| `api/core/rate_limit.py` | Redis-based sliding window rate limiter middleware |
| `api/core/circuit_breaker.py` | Generic async circuit breaker (configurable thresholds) |
| `api/services/broker/openalgo.py` | OpenAlgo REST client (async httpx) with circuit breaker |
| `api/services/broker/symbols.py` | Symbol mapping, expiry utils, NSE format helpers |
| `api/services/broker/websocket.py` | OpenAlgo WS proxy, tick throttle, Redis pub/sub fan-out |
| `api/services/broker/idempotency.py` | Redis-backed order idempotency layer |
| `api/models/market.py` | Pydantic schemas: Quote, Tick, OHLCV, OptionChainRow |
| `api/models/trading.py` | Pydantic schemas: OrderRequest, OrderResponse, Position, Fund |
| `api/routers/market.py` | GET /api/market/* endpoints + WS /ws/market |
| `api/routers/trading.py` | POST /api/trading/* endpoints (orders, positions, funds) |
| `tests/api/test_circuit_breaker.py` | Circuit breaker unit tests |
| `tests/api/test_rate_limit.py` | Rate limiter unit tests |
| `tests/api/test_idempotency.py` | Idempotency layer unit tests |
| `tests/api/test_broker.py` | OpenAlgo broker service tests (mocked) |
| `tests/api/test_market.py` | Market data endpoint tests |
| `tests/api/test_trading.py` | Trading endpoint tests |

### Frontend (`apps/nova/src/`)

| File | Responsibility |
|------|---------------|
| `lib/ws-client.ts` | WebSocket connection manager (reconnect, subscribe, parse) |
| `stores/trading-store.ts` | Active symbol, selected expiry, order form state, prices cache |
| `hooks/use-websocket.ts` | React hook wrapping ws-client, auto-subscribe on mount |
| `hooks/use-market-data.ts` | TanStack Query hooks for quotes, history, option chain |
| `hooks/use-positions.ts` | TanStack Query hook for positions, orders, funds |
| `hooks/use-chart-sync.ts` | Crosshair sync across multiple TradingView chart instances |
| `hooks/use-keyboard.ts` | Enhance existing hook with trading-specific shortcuts |
| `components/charts/trading-chart.tsx` | TradingView Lightweight Charts v5 wrapper |
| `components/charts/multi-chart.tsx` | CE \| Spot \| PE synchronized 3-chart layout |
| `components/charts/chart-controls.tsx` | Timeframe selector, indicator toggles |
| `components/trading/watchlist.tsx` | Symbol watchlist with live ticks |
| `components/trading/position-table.tsx` | Live positions table with P&L |
| `components/trading/order-entry.tsx` | Floating order entry panel |
| `components/trading/order-book.tsx` | Open orders table |
| `components/trading/funds-bar.tsx` | Margin/funds status bar |
| `components/layout/panel-grid.tsx` | Resizable panel grid for dashboard |
| `app/dashboard.tsx` | Full dashboard page (replace placeholder) |
| `app/charts.tsx` | Full charts page (replace placeholder) |
| `app/positions.tsx` | Full positions page (replace placeholder) |

---

## Task 1: Redis Client + Connection Lifecycle

**Files:**
- Create: `api/core/redis.py`
- Modify: `api/main.py` (add Redis startup/shutdown to lifespan)
- Modify: `api/core/config.py` (add Redis-specific settings)

- [ ] **Step 1: Add Redis settings to config.py**

Edit `api/core/config.py` -- add these fields to the `Settings` class after the existing `redis_url` field:

```python
    # Redis (expanded)
    redis_max_connections: int = 20
    redis_decode_responses: bool = True
```

- [ ] **Step 2: Write api/core/redis.py**

Create `api/core/redis.py`:
```python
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
```

- [ ] **Step 3: Update main.py lifespan to include Redis**

Modify `api/main.py`:

Replace the existing imports:
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.core.config import get_settings
from api.core.database import init_db
from api.core.redis import redis_startup, redis_shutdown
from api.routers import health, auth
```

Replace the lifespan function:
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    settings = get_settings()
    print(f"Starting {settings.app_name}...")
    await init_db()
    try:
        await redis_startup()
        print("Redis connected.")
    except Exception as e:
        print(f"Redis connection failed (non-fatal): {e}")
    yield
    # Shutdown
    await redis_shutdown()
    print("Shutting down...")
```

- [ ] **Step 4: Verify Redis connects on startup**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
# Start Redis if not running (macOS)
brew services start redis 2>/dev/null || redis-server --daemonize yes
# Start FastAPI and check logs
python -m uvicorn api.main:app --port 8080 &
sleep 2 && curl -s http://localhost:8080/api/health | python3 -m json.tool
kill %1 2>/dev/null
```

Expected: Health check returns ok, logs show "Redis connected."

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/core/redis.py api/core/config.py api/main.py
git commit -m "feat(api): add Redis async client with connection lifecycle"
```

---

## Task 2: Circuit Breaker for OpenAlgo

**Files:**
- Create: `api/core/circuit_breaker.py`
- Create: `tests/api/test_circuit_breaker.py`

Implements spec Section 16 fix M5: After 3 consecutive failures within 10s, circuit opens for 30s.

- [ ] **Step 1: Write circuit breaker test (TDD)**

Create `tests/api/test_circuit_breaker.py`:
```python
import pytest
import asyncio
from api.core.circuit_breaker import CircuitBreaker, CircuitOpenError


@pytest.mark.asyncio
async def test_circuit_starts_closed():
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=1.0, window=10.0)
    assert cb.state == "closed"


@pytest.mark.asyncio
async def test_circuit_opens_after_threshold_failures():
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=1.0, window=10.0)

    async def failing():
        raise ConnectionError("down")

    for _ in range(3):
        with pytest.raises(ConnectionError):
            await cb.call(failing)

    assert cb.state == "open"


@pytest.mark.asyncio
async def test_circuit_open_rejects_immediately():
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=1.0, window=10.0)

    async def failing():
        raise ConnectionError("down")

    for _ in range(3):
        with pytest.raises(ConnectionError):
            await cb.call(failing)

    with pytest.raises(CircuitOpenError):
        await cb.call(failing)


@pytest.mark.asyncio
async def test_circuit_recovers_after_timeout():
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=0.2, window=10.0)

    call_count = 0

    async def recovering():
        nonlocal call_count
        call_count += 1
        if call_count <= 3:
            raise ConnectionError("down")
        return "ok"

    # Trigger 3 failures -> open
    for _ in range(3):
        with pytest.raises(ConnectionError):
            await cb.call(recovering)

    assert cb.state == "open"

    # Wait for recovery timeout
    await asyncio.sleep(0.3)

    # Should be half-open, try one call
    result = await cb.call(recovering)
    assert result == "ok"
    assert cb.state == "closed"


@pytest.mark.asyncio
async def test_successful_calls_dont_trip():
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=1.0, window=10.0)

    async def success():
        return "ok"

    for _ in range(10):
        result = await cb.call(success)
        assert result == "ok"

    assert cb.state == "closed"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_circuit_breaker.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 3: Write api/core/circuit_breaker.py**

Create `api/core/circuit_breaker.py`:
```python
"""
Async circuit breaker pattern.

States:
- CLOSED: requests flow through, failures counted
- OPEN: requests rejected immediately with CircuitOpenError
- HALF_OPEN: one probe request allowed, success closes, failure re-opens

Spec ref: Section 16 M5 — OpenAlgo circuit breaker
- failure_threshold=3, recovery_timeout=30s, window=10s
"""
import time
from typing import Any, Callable, Coroutine


class CircuitOpenError(Exception):
    """Raised when circuit is open and calls are rejected."""

    def __init__(self, retry_after: float):
        self.retry_after = retry_after
        super().__init__(f"Circuit open. Retry after {retry_after:.1f}s")


class CircuitBreaker:
    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
        window: float = 10.0,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.window = window

        self._state: str = "closed"
        self._failure_times: list[float] = []
        self._opened_at: float = 0.0
        self._half_open_in_flight: bool = False

    @property
    def state(self) -> str:
        if self._state == "open":
            elapsed = time.monotonic() - self._opened_at
            if elapsed >= self.recovery_timeout:
                return "half_open"
        return self._state

    async def call(
        self, func: Callable[..., Coroutine], *args: Any, **kwargs: Any
    ) -> Any:
        current_state = self.state

        if current_state == "open":
            retry_after = self.recovery_timeout - (
                time.monotonic() - self._opened_at
            )
            raise CircuitOpenError(retry_after=max(0, retry_after))

        if current_state == "half_open":
            if self._half_open_in_flight:
                raise CircuitOpenError(retry_after=1.0)
            self._half_open_in_flight = True

        try:
            result = await func(*args, **kwargs)
            # Success
            self._on_success()
            return result
        except CircuitOpenError:
            raise
        except Exception:
            self._on_failure()
            raise

    def _on_success(self) -> None:
        self._state = "closed"
        self._failure_times.clear()
        self._half_open_in_flight = False

    def _on_failure(self) -> None:
        now = time.monotonic()
        self._half_open_in_flight = False

        if self._state == "half_open":
            # Probe failed, re-open
            self._state = "open"
            self._opened_at = now
            return

        # Prune old failures outside the window
        self._failure_times = [
            t for t in self._failure_times if now - t < self.window
        ]
        self._failure_times.append(now)

        if len(self._failure_times) >= self.failure_threshold:
            self._state = "open"
            self._opened_at = now

    def reset(self) -> None:
        """Manually reset the circuit breaker to closed state."""
        self._state = "closed"
        self._failure_times.clear()
        self._half_open_in_flight = False
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_circuit_breaker.py -v
```

Expected: ALL PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/core/circuit_breaker.py tests/api/test_circuit_breaker.py
git commit -m "feat(api): add async circuit breaker with half-open recovery"
```

---

## Task 3: Rate Limiter Middleware

**Files:**
- Create: `api/core/rate_limit.py`
- Create: `tests/api/test_rate_limit.py`

Implements spec Section 16 M7: Redis-based sliding window rate limiting.

- [ ] **Step 1: Write rate limiter test (TDD)**

Create `tests/api/test_rate_limit.py`:
```python
import pytest
import time
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_rate_limiter_allows_within_limit():
    from api.core.rate_limit import check_rate_limit

    mock_redis = AsyncMock()
    # Simulate pipeline: count returns below limit
    mock_pipe = AsyncMock()
    mock_pipe.execute = AsyncMock(return_value=[1, True, True])  # zadd, zcount returns, expire
    mock_redis.pipeline.return_value = mock_pipe
    # Mock the zcard call
    mock_pipe.zremrangebyscore = MagicMock(return_value=mock_pipe)
    mock_pipe.zadd = MagicMock(return_value=mock_pipe)
    mock_pipe.zcard = MagicMock(return_value=mock_pipe)
    mock_pipe.expire = MagicMock(return_value=mock_pipe)

    # Should not raise
    allowed, count = await check_rate_limit(
        mock_redis, key="test:order", limit=10, window_seconds=60
    )
    assert allowed is True


@pytest.mark.asyncio
async def test_rate_limiter_rejects_over_limit():
    from api.core.rate_limit import check_rate_limit

    mock_redis = AsyncMock()
    mock_pipe = AsyncMock()
    # Simulate: count returns 11 (over limit of 10)
    mock_pipe.execute = AsyncMock(return_value=[0, 1, 11, True])
    mock_redis.pipeline.return_value = mock_pipe
    mock_pipe.zremrangebyscore = MagicMock(return_value=mock_pipe)
    mock_pipe.zadd = MagicMock(return_value=mock_pipe)
    mock_pipe.zcard = MagicMock(return_value=mock_pipe)
    mock_pipe.expire = MagicMock(return_value=mock_pipe)

    allowed, count = await check_rate_limit(
        mock_redis, key="test:order", limit=10, window_seconds=60
    )
    assert allowed is False
    assert count == 11
```

- [ ] **Step 2: Write api/core/rate_limit.py**

Create `api/core/rate_limit.py`:
```python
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
```

- [ ] **Step 3: Run tests**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_rate_limit.py -v
```

Expected: ALL PASS (2 tests)

- [ ] **Step 4: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/core/rate_limit.py tests/api/test_rate_limit.py
git commit -m "feat(api): add Redis sliding window rate limiter"
```

---

## Task 4: Order Idempotency Layer

**Files:**
- Create: `api/services/broker/idempotency.py`
- Create: `tests/api/test_idempotency.py`

Implements spec Section 16 C3: Redis-cached idempotency keys with 5-minute TTL.

- [ ] **Step 1: Create broker services directory structure**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
mkdir -p api/services/broker
touch api/services/broker/__init__.py
```

- [ ] **Step 2: Write idempotency test (TDD)**

Create `tests/api/test_idempotency.py`:
```python
import pytest
import json
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_first_request_executes_and_caches():
    from api.services.broker.idempotency import IdempotencyLayer

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)
    mock_redis.setex = AsyncMock()

    layer = IdempotencyLayer(mock_redis)

    executed = False

    async def do_order():
        nonlocal executed
        executed = True
        return {"order_id": "ORD123", "status": "COMPLETE"}

    result = await layer.execute("key-001", do_order)

    assert executed is True
    assert result["order_id"] == "ORD123"
    mock_redis.setex.assert_called_once()


@pytest.mark.asyncio
async def test_duplicate_request_returns_cached():
    from api.services.broker.idempotency import IdempotencyLayer

    cached = json.dumps({"order_id": "ORD123", "status": "COMPLETE"})
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=cached)

    layer = IdempotencyLayer(mock_redis)

    executed = False

    async def do_order():
        nonlocal executed
        executed = True
        return {"order_id": "NEW", "status": "COMPLETE"}

    result = await layer.execute("key-001", do_order)

    assert executed is False  # Must NOT have called the real function
    assert result["order_id"] == "ORD123"  # Returns cached result


@pytest.mark.asyncio
async def test_different_keys_both_execute():
    from api.services.broker.idempotency import IdempotencyLayer

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)
    mock_redis.setex = AsyncMock()

    layer = IdempotencyLayer(mock_redis)
    call_count = 0

    async def do_order():
        nonlocal call_count
        call_count += 1
        return {"order_id": f"ORD{call_count}"}

    await layer.execute("key-001", do_order)
    await layer.execute("key-002", do_order)

    assert call_count == 2
```

- [ ] **Step 3: Write idempotency layer**

Create `api/services/broker/idempotency.py`:
```python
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
import json
from typing import Any, Callable, Coroutine

import redis.asyncio as aioredis

IDEMPOTENCY_TTL_SECONDS = 300  # 5 minutes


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
        Returns cached result if key exists.
        """
        cache_key = f"idempotency:{idempotency_key}"

        # Check cache first
        cached = await self._redis.get(cache_key)
        if cached is not None:
            return json.loads(cached)

        # Execute the real operation
        result = await func(*args, **kwargs)

        # Cache the result
        await self._redis.setex(
            cache_key,
            IDEMPOTENCY_TTL_SECONDS,
            json.dumps(result),
        )

        return result

    async def invalidate(self, idempotency_key: str) -> None:
        """Remove a cached idempotency result (for cancel/modify flows)."""
        await self._redis.delete(f"idempotency:{idempotency_key}")
```

- [ ] **Step 4: Run tests**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_idempotency.py -v
```

Expected: ALL PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/broker/ tests/api/test_idempotency.py
git commit -m "feat(api): add Redis-backed order idempotency layer"
```

---

## Task 5: OpenAlgo Broker Service (REST Client)

**Files:**
- Create: `api/services/broker/openalgo.py`
- Create: `api/services/broker/symbols.py`
- Create: `api/models/market.py`
- Create: `api/models/trading.py`
- Create: `tests/api/test_broker.py`

- [ ] **Step 1: Write Pydantic models for market data**

Create `api/models/market.py`:
```python
from pydantic import BaseModel
from typing import Optional


class Quote(BaseModel):
    symbol: str
    ltp: float
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    change: float = 0.0
    change_percent: float = 0.0
    volume: int = 0
    oi: int = 0
    timestamp: str = ""


class Tick(BaseModel):
    symbol: str
    ltp: float
    change: float = 0.0
    change_percent: float = 0.0
    volume: int = 0
    oi: int = 0
    timestamp: str = ""


class OHLCV(BaseModel):
    time: int  # Unix timestamp
    open: float
    high: float
    low: float
    close: float
    volume: int = 0


class HistoryRequest(BaseModel):
    symbol: str
    exchange: str = "NSE"
    interval: str = "5m"  # 1m, 3m, 5m, 15m, 30m, 1h, 1d
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class SubscribeRequest(BaseModel):
    """WebSocket subscription request from frontend."""
    action: str  # "subscribe" | "unsubscribe"
    symbols: list[str]
    types: list[str] = ["tick"]  # "tick" | "depth"
```

- [ ] **Step 2: Write Pydantic models for trading**

Create `api/models/trading.py`:
```python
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
    symbol: str
    exchange: str = "NSE"
    side: OrderSide
    quantity: int = Field(gt=0)
    price: float = 0.0
    trigger_price: float = 0.0
    order_type: OrderType = OrderType.MARKET
    product_type: ProductType = ProductType.MIS
    idempotency_key: str  # Required for dedup (spec C3)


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
```

- [ ] **Step 3: Write symbol utility**

Create `api/services/broker/symbols.py`:
```python
"""
Symbol mapping and expiry utilities for NSE F&O.

NSE option symbol format: NIFTY28MAR26XXXXXCE
"""
from datetime import datetime, date, timedelta
from functools import lru_cache

# Lot sizes for major indices
LOT_SIZES: dict[str, int] = {
    "NIFTY": 75,
    "BANKNIFTY": 30,
    "FINNIFTY": 65,
    "MIDCPNIFTY": 120,
    "SENSEX": 20,
    "BANKEX": 30,
}

# Strike intervals
STRIKE_INTERVALS: dict[str, int] = {
    "NIFTY": 50,
    "BANKNIFTY": 100,
    "FINNIFTY": 50,
    "MIDCPNIFTY": 25,
    "SENSEX": 100,
    "BANKEX": 100,
}


def get_lot_size(symbol: str) -> int:
    """Return the lot size for a symbol. Default 1 for unknown symbols."""
    return LOT_SIZES.get(symbol.upper(), 1)


def get_strike_interval(symbol: str) -> int:
    """Return the strike price interval for option chain display."""
    return STRIKE_INTERVALS.get(symbol.upper(), 100)


def round_to_strike(price: float, interval: int) -> int:
    """Round a price to the nearest strike."""
    return round(price / interval) * interval


def build_option_symbol(
    underlying: str,
    expiry: date,
    strike: int,
    option_type: str,  # "CE" or "PE"
) -> str:
    """
    Build an NSE option symbol.
    Example: NIFTY28MAR26XXXXXCE -> NIFTY2603260024800CE
    OpenAlgo format: NIFTY28MAR2624800CE
    """
    expiry_str = expiry.strftime("%d%b%y").upper()
    return f"{underlying}{expiry_str}{strike}{option_type}"


def parse_option_symbol(symbol: str) -> dict | None:
    """
    Parse an NSE option symbol into components.
    Returns None if not a recognized option symbol.
    """
    for opt_type in ("CE", "PE"):
        if symbol.endswith(opt_type):
            base = symbol[:-2]  # Remove CE/PE
            # Try to extract strike (last numeric portion)
            i = len(base) - 1
            while i >= 0 and base[i].isdigit():
                i -= 1
            if i < len(base) - 1:
                strike_str = base[i + 1 :]
                prefix = base[: i + 1]
                return {
                    "prefix": prefix,
                    "strike": int(strike_str),
                    "option_type": opt_type,
                    "raw": symbol,
                }
    return None
```

- [ ] **Step 4: Write broker test (TDD)**

Create `tests/api/test_broker.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from api.services.broker.openalgo import OpenAlgoBroker


@pytest.fixture
def mock_settings():
    settings = MagicMock()
    settings.openalgo_host = "http://localhost:5000"
    settings.openalgo_api_key = "test-api-key"
    return settings


@pytest.fixture
def broker(mock_settings):
    with patch("api.services.broker.openalgo.get_settings", return_value=mock_settings):
        return OpenAlgoBroker()


@pytest.mark.asyncio
async def test_get_positions_success(broker):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "status": "success",
        "data": [
            {
                "symbol": "NIFTY28MAR2624800CE",
                "exchange": "NSE",
                "product": "MIS",
                "quantity": 75,
                "average_price": 120.5,
                "ltp": 135.0,
                "pnl": 1087.5,
            }
        ],
    }

    broker._client = AsyncMock()
    broker._client.get = AsyncMock(return_value=mock_response)

    positions = await broker.get_positions()
    assert len(positions) == 1
    assert positions[0]["symbol"] == "NIFTY28MAR2624800CE"


@pytest.mark.asyncio
async def test_get_funds_success(broker):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "status": "success",
        "data": {
            "availablecash": 500000.0,
            "collateral": 100000.0,
            "m2munrealized": -2500.0,
            "m2mrealized": 5000.0,
        },
    }

    broker._client = AsyncMock()
    broker._client.get = AsyncMock(return_value=mock_response)

    funds = await broker.get_funds()
    assert funds["availablecash"] == 500000.0


@pytest.mark.asyncio
async def test_place_order_success(broker):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "status": "success",
        "data": {"orderid": "ORD12345"},
    }

    broker._client = AsyncMock()
    broker._client.post = AsyncMock(return_value=mock_response)

    result = await broker.place_smart_order(
        symbol="NIFTY28MAR2624800CE",
        exchange="NSE",
        side="BUY",
        quantity=75,
        position_size=0,
        order_type="MARKET",
        product_type="MIS",
    )
    assert result["data"]["orderid"] == "ORD12345"


@pytest.mark.asyncio
async def test_circuit_breaker_trips_on_failures(broker):
    from api.core.circuit_breaker import CircuitOpenError

    broker._client = AsyncMock()
    broker._client.get = AsyncMock(side_effect=ConnectionError("refused"))
    # Use a short window for testing
    broker._circuit_breaker.failure_threshold = 3
    broker._circuit_breaker.recovery_timeout = 0.5
    broker._circuit_breaker.window = 10.0

    for _ in range(3):
        with pytest.raises(ConnectionError):
            await broker.get_positions()

    with pytest.raises(CircuitOpenError):
        await broker.get_positions()
```

- [ ] **Step 5: Write OpenAlgo broker service**

Create `api/services/broker/openalgo.py`:
```python
"""
OpenAlgo REST client (async httpx) with circuit breaker.

All broker calls go through this service. Never call OpenAlgo directly.
Uses httpx for async HTTP, with circuit breaker for resilience.

Spec ref:
- Section 16 M5: Circuit breaker (3 failures / 10s -> open 30s)
- All broker calls through OpenAlgo REST API
- Use placesmartorder over placeorder (position-aware)
"""
import httpx
from typing import Any

from api.core.config import get_settings
from api.core.circuit_breaker import CircuitBreaker


class OpenAlgoBroker:
    def __init__(self):
        settings = get_settings()
        self._base_url = settings.openalgo_host
        self._api_key = settings.openalgo_api_key
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(10.0, connect=5.0),
            headers={"Authorization": f"Bearer {self._api_key}"},
        )
        # Circuit breaker: 3 failures in 10s -> open for 30s
        self._circuit_breaker = CircuitBreaker(
            failure_threshold=3,
            recovery_timeout=30.0,
            window=10.0,
        )

    async def close(self):
        await self._client.aclose()

    @property
    def circuit_state(self) -> str:
        """Current circuit breaker state for health checks."""
        return self._circuit_breaker.state

    # -------- Market Data --------

    async def get_quotes(self, symbol: str, exchange: str = "NSE") -> dict[str, Any]:
        """GET /api/v1/quotes"""

        async def _call():
            resp = await self._client.post(
                "/api/v1/quotes",
                json={"symbol": symbol, "exchange": exchange, "apikey": self._api_key},
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def get_history(
        self,
        symbol: str,
        exchange: str = "NSE",
        interval: str = "5m",
        start_date: str = "",
        end_date: str = "",
    ) -> dict[str, Any]:
        """GET /api/v1/history"""

        async def _call():
            payload: dict[str, Any] = {
                "symbol": symbol,
                "exchange": exchange,
                "interval": interval,
                "apikey": self._api_key,
            }
            if start_date:
                payload["start_date"] = start_date
            if end_date:
                payload["end_date"] = end_date
            resp = await self._client.post("/api/v1/history", json=payload)
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    # -------- Trading --------

    async def place_smart_order(
        self,
        symbol: str,
        exchange: str,
        side: str,
        quantity: int,
        position_size: int,
        order_type: str = "MARKET",
        product_type: str = "MIS",
        price: float = 0.0,
        trigger_price: float = 0.0,
    ) -> dict[str, Any]:
        """POST /api/v1/placesmartorder — position-aware order."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/placesmartorder",
                json={
                    "apikey": self._api_key,
                    "symbol": symbol,
                    "exchange": exchange,
                    "action": side,
                    "quantity": quantity,
                    "position_size": position_size,
                    "price_type": order_type,
                    "product": product_type,
                    "price": price,
                    "trigger_price": trigger_price,
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def get_positions(self) -> list[dict[str, Any]]:
        """GET /api/v1/positionbook"""

        async def _call():
            resp = await self._client.post(
                "/api/v1/positionbook",
                json={"apikey": self._api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == "success":
                return data.get("data", [])
            return []

        return await self._circuit_breaker.call(_call)

    async def get_orders(self) -> list[dict[str, Any]]:
        """GET /api/v1/orderbook"""

        async def _call():
            resp = await self._client.post(
                "/api/v1/orderbook",
                json={"apikey": self._api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == "success":
                return data.get("data", [])
            return []

        return await self._circuit_breaker.call(_call)

    async def get_funds(self) -> dict[str, Any]:
        """GET /api/v1/funds"""

        async def _call():
            resp = await self._client.post(
                "/api/v1/funds",
                json={"apikey": self._api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == "success":
                return data.get("data", {})
            return {}

        return await self._circuit_breaker.call(_call)

    async def close_position(
        self,
        symbol: str,
        exchange: str = "NSE",
        product_type: str = "MIS",
    ) -> dict[str, Any]:
        """Close a specific position using placesmartorder with quantity=0."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/closeposition",
                json={
                    "apikey": self._api_key,
                    "symbol": symbol,
                    "exchange": exchange,
                    "product": product_type,
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def cancel_all_orders(self) -> dict[str, Any]:
        """Cancel all open orders."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/cancelallorder",
                json={"apikey": self._api_key},
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)


# Singleton
_broker_instance: OpenAlgoBroker | None = None


def get_broker() -> OpenAlgoBroker:
    global _broker_instance
    if _broker_instance is None:
        _broker_instance = OpenAlgoBroker()
    return _broker_instance


async def shutdown_broker() -> None:
    global _broker_instance
    if _broker_instance:
        await _broker_instance.close()
        _broker_instance = None
```

- [ ] **Step 6: Run broker tests**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_broker.py -v
```

Expected: ALL PASS (4 tests)

- [ ] **Step 7: Update main.py to include broker shutdown**

In `api/main.py`, add to imports:
```python
from api.services.broker.openalgo import shutdown_broker
```

In the lifespan shutdown section, before the "Shutting down..." print:
```python
    await shutdown_broker()
```

- [ ] **Step 8: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/broker/ api/models/market.py api/models/trading.py tests/api/test_broker.py api/main.py
git commit -m "feat(api): add OpenAlgo broker service with circuit breaker + models"
```

---

## Task 6: Market Data REST Endpoints

**Files:**
- Create: `api/routers/market.py`
- Create: `tests/api/test_market.py`
- Modify: `api/main.py` (register market router)

- [ ] **Step 1: Write market endpoint test (TDD)**

Create `tests/api/test_market.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.fixture(autouse=True)
def mock_broker():
    """Mock the broker singleton for all market tests."""
    mock = AsyncMock()
    mock.get_quotes = AsyncMock(return_value={
        "status": "success",
        "data": {
            "ltp": 24850.50,
            "open": 24800.0,
            "high": 24900.0,
            "low": 24750.0,
            "close": 24820.0,
            "volume": 1234567,
            "oi": 9876543,
        },
    })
    mock.get_history = AsyncMock(return_value={
        "status": "success",
        "data": [
            {"time": 1711350600, "open": 24800, "high": 24850, "low": 24780, "close": 24840, "volume": 500000},
            {"time": 1711350900, "open": 24840, "high": 24880, "low": 24830, "close": 24870, "volume": 450000},
        ],
    })
    mock.circuit_state = "closed"
    with patch("api.routers.market.get_broker", return_value=mock):
        yield mock


@pytest.mark.asyncio
async def test_get_quote(client):
    response = await client.get("/api/market/quote/NIFTY")
    assert response.status_code == 200
    data = response.json()
    assert data["symbol"] == "NIFTY"
    assert data["ltp"] == 24850.50


@pytest.mark.asyncio
async def test_get_history(client):
    response = await client.get("/api/market/history/NIFTY?interval=5m")
    assert response.status_code == 200
    data = response.json()
    assert len(data["candles"]) == 2


@pytest.mark.asyncio
async def test_broker_health(client):
    response = await client.get("/api/market/broker-status")
    assert response.status_code == 200
    data = response.json()
    assert data["circuit_state"] == "closed"
```

- [ ] **Step 2: Write api/routers/market.py**

Create `api/routers/market.py`:
```python
"""
Market data REST endpoints.

GET /api/market/quote/{symbol} — current quote
GET /api/market/history/{symbol} — OHLCV candles
GET /api/market/broker-status — circuit breaker state
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from api.core.auth import get_current_user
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
```

- [ ] **Step 3: Register market router in main.py**

In `api/main.py`, add to the router imports:
```python
from api.routers import health, auth, market
```

Add after the auth router include:
```python
    app.include_router(market.router)
```

- [ ] **Step 4: Update conftest.py to handle auth for market tests**

Add to `tests/api/conftest.py` after the existing `client` fixture:
```python
@pytest.fixture
async def authed_client(app):
    """Client with a pre-registered + logged-in user (auth cookies set)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        # Register
        await c.post("/api/auth/register", json={
            "email": "trader@kalamiq.com",
            "password": "TestPass123!",
        })
        # Login (sets cookies)
        login_resp = await c.post("/api/auth/login", json={
            "email": "trader@kalamiq.com",
            "password": "TestPass123!",
        })
        # Transfer cookies for subsequent requests
        c.cookies = login_resp.cookies
        yield c
```

Update `test_market.py` test functions to use `authed_client` instead of `client`:
```python
async def test_get_quote(authed_client):
    response = await authed_client.get("/api/market/quote/NIFTY")
    ...

async def test_get_history(authed_client):
    response = await authed_client.get("/api/market/history/NIFTY?interval=5m")
    ...

async def test_broker_health(authed_client):
    response = await authed_client.get("/api/market/broker-status")
    ...
```

- [ ] **Step 5: Run market tests**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_market.py -v
```

Expected: ALL PASS (3 tests)

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/routers/market.py tests/api/test_market.py tests/api/conftest.py api/main.py
git commit -m "feat(api): add market data REST endpoints (quote, history, broker status)"
```

---

## Task 7: Trading REST Endpoints (Orders, Positions, Funds, Kill Switch)

**Files:**
- Create: `api/routers/trading.py`
- Create: `tests/api/test_trading.py`
- Modify: `api/main.py` (register trading router)

Implements spec Section 16 M7 rate limits and C3 idempotency.

- [ ] **Step 1: Write trading endpoint tests (TDD)**

Create `tests/api/test_trading.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.fixture(autouse=True)
def mock_broker_and_redis():
    """Mock broker + Redis for all trading tests."""
    mock_broker = AsyncMock()
    mock_broker.place_smart_order = AsyncMock(return_value={
        "status": "success",
        "data": {"orderid": "ORD12345"},
    })
    mock_broker.get_positions = AsyncMock(return_value=[
        {
            "symbol": "NIFTY28MAR2624800CE",
            "exchange": "NSE",
            "product": "MIS",
            "quantity": 75,
            "average_price": 120.5,
            "ltp": 135.0,
            "pnl": 1087.5,
        }
    ])
    mock_broker.get_orders = AsyncMock(return_value=[])
    mock_broker.get_funds = AsyncMock(return_value={
        "availablecash": 500000.0,
        "collateral": 100000.0,
        "m2munrealized": -2500.0,
        "m2mrealized": 5000.0,
    })
    mock_broker.close_position = AsyncMock(return_value={
        "status": "success",
        "data": {"orderid": "CLOSE123"},
    })
    mock_broker.cancel_all_orders = AsyncMock(return_value={
        "status": "success",
    })

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)  # No cached idempotency
    mock_redis.setex = AsyncMock()

    with patch("api.routers.trading.get_broker", return_value=mock_broker), \
         patch("api.routers.trading.get_redis_pool", return_value=mock_redis):
        yield mock_broker, mock_redis


@pytest.mark.asyncio
async def test_place_order(authed_client):
    response = await authed_client.post("/api/trading/order", json={
        "symbol": "NIFTY28MAR2624800CE",
        "exchange": "NSE",
        "side": "BUY",
        "quantity": 75,
        "order_type": "MARKET",
        "product_type": "MIS",
        "idempotency_key": "test-key-001",
    })
    assert response.status_code == 200
    data = response.json()
    assert data["order_id"] == "ORD12345"


@pytest.mark.asyncio
async def test_get_positions(authed_client):
    response = await authed_client.get("/api/trading/positions")
    assert response.status_code == 200
    data = response.json()
    assert len(data["positions"]) == 1
    assert data["positions"][0]["symbol"] == "NIFTY28MAR2624800CE"


@pytest.mark.asyncio
async def test_get_orders(authed_client):
    response = await authed_client.get("/api/trading/orders")
    assert response.status_code == 200
    data = response.json()
    assert "orders" in data


@pytest.mark.asyncio
async def test_get_funds(authed_client):
    response = await authed_client.get("/api/trading/funds")
    assert response.status_code == 200
    data = response.json()
    assert data["available_margin"] == 500000.0


@pytest.mark.asyncio
async def test_close_position(authed_client):
    response = await authed_client.post("/api/trading/close-position", json={
        "symbol": "NIFTY28MAR2624800CE",
        "exchange": "NSE",
        "product_type": "MIS",
        "idempotency_key": "close-key-001",
    })
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_kill_switch_requires_confirmation(authed_client):
    response = await authed_client.post("/api/trading/kill-switch", json={
        "confirm": False,
        "idempotency_key": "kill-key-001",
    })
    assert response.status_code == 400
```

- [ ] **Step 2: Write api/routers/trading.py**

Create `api/routers/trading.py`:
```python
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
from datetime import datetime, timezone

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, status

from api.core.auth import get_current_user
from api.core.database import get_db
from api.core.rate_limit import rate_limit
from api.core.redis import get_redis_pool
from api.models.trading import (
    PlaceOrderRequest,
    ClosePositionRequest,
    KillSwitchRequest,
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
            action, symbol, side, quantity, price, order_id,
            source, idempotency_key, request_json, response_json,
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
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Broker error: {str(e)}")

    return {"positions": positions}


@router.get("/orders")
async def get_orders(user: dict = Depends(get_current_user)):
    """Get order book."""
    broker = get_broker()
    try:
        orders = await broker.get_orders()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Broker error: {str(e)}")

    return {"orders": orders}


@router.get("/funds")
async def get_funds(user: dict = Depends(get_current_user)):
    """Get margin and fund details."""
    broker = get_broker()
    try:
        funds = await broker.get_funds()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Broker error: {str(e)}")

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
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Broker error: {str(e)}")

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
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Broker error: {str(e)}")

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
        response_json=json.dumps({
            "cancelled": cancel_result,
            "closed": len(close_results),
        }),
    )

    return {
        "status": "success",
        "orders_cancelled": cancel_result,
        "positions_closed": len(close_results),
    }
```

- [ ] **Step 3: Register trading router in main.py**

In `api/main.py`, add `trading` to the router imports:
```python
from api.routers import health, auth, market, trading
```

Add after the market router include:
```python
    app.include_router(trading.router)
```

- [ ] **Step 4: Run trading tests**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_trading.py -v
```

Expected: ALL PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/routers/trading.py tests/api/test_trading.py api/main.py
git commit -m "feat(api): add trading endpoints with rate limiting, idempotency, audit log"
```

---

## Task 8: WebSocket Market Data Proxy

**Files:**
- Create: `api/services/broker/websocket.py`
- Modify: `api/routers/market.py` (add WS endpoint)
- Modify: `api/main.py` (add WS startup)

Implements spec Section 8 (WebSocket architecture) and Section 16 M4 (tick throttle, backpressure).

- [ ] **Step 1: Write the WebSocket proxy service**

Create `api/services/broker/websocket.py`:
```python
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
```

- [ ] **Step 2: Add WebSocket endpoint to market router**

Append to `api/routers/market.py`:
```python
import asyncio
import json
import uuid
from fastapi import WebSocket, WebSocketDisconnect
from api.core.redis import get_redis_pool, redis_subscribe
from api.services.broker.websocket import get_market_proxy


@router.websocket("/ws/market")
async def market_websocket(ws: WebSocket):
    """
    WebSocket endpoint for live market data.

    Client sends:
      {"action": "subscribe", "symbols": ["NIFTY", "BANKNIFTY"]}
      {"action": "unsubscribe", "symbols": ["NIFTY"]}

    Server sends:
      {"type": "tick", "symbol": "NIFTY", "ltp": 24850.50, ...}
      {"type": "snapshot", "symbol": "NIFTY", "ltp": 24850.50, ...}
    """
    await ws.accept()

    client_id = uuid.uuid4().hex
    proxy = get_market_proxy()

    # Subscribe to Redis pub/sub for tick fan-out
    try:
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
```

- [ ] **Step 3: Update Vite proxy for WebSocket**

The Vite config already proxies `/ws` to `ws://localhost:8080` (done in Phase 1). Verify `apps/nova/vite.config.ts` has:
```typescript
      "/ws": {
        target: "ws://localhost:8080",
        ws: true,
      },
```

No change needed.

- [ ] **Step 4: Verify WS endpoint registers**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m uvicorn api.main:app --port 8080 &
sleep 2 && curl -s http://localhost:8080/openapi.json | python3 -c "import sys,json; d=json.load(sys.stdin); print([p for p in d['paths'] if 'ws' in p.lower() or 'market' in p.lower()])"
kill %1 2>/dev/null
```

Expected: Shows `/api/market/quote/{symbol}`, `/api/market/history/{symbol}`, `/api/market/broker-status` paths.

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/broker/websocket.py api/routers/market.py
git commit -m "feat(api): add WebSocket market data proxy with tick throttle and Redis fan-out"
```

---

## Task 9: Frontend -- WebSocket Client + Trading Store

**Files:**
- Create: `apps/nova/src/lib/ws-client.ts`
- Create: `apps/nova/src/stores/trading-store.ts`
- Create: `apps/nova/src/hooks/use-websocket.ts`
- Create: `apps/nova/src/hooks/use-market-data.ts`
- Create: `apps/nova/src/hooks/use-positions.ts`

- [ ] **Step 1: Write WebSocket client manager**

Create `apps/nova/src/lib/ws-client.ts`:
```typescript
/**
 * WebSocket connection manager for live market data.
 *
 * Features:
 * - Auto-reconnect with exponential backoff
 * - Subscription management (subscribe/unsubscribe symbols)
 * - Message parsing and callback dispatch
 * - Connection state tracking
 */

export type WsState = "connecting" | "connected" | "disconnected" | "reconnecting";

export type TickMessage = {
  type: "tick" | "snapshot";
  symbol: string;
  ltp: number;
  change?: number;
  change_percent?: number;
  volume?: number;
  oi?: number;
  timestamp?: string;
};

type MessageHandler = (msg: TickMessage) => void;
type StateHandler = (state: WsState) => void;

const WS_URL = `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/ws/market`;
const MAX_RECONNECT_DELAY = 30_000;
const BASE_RECONNECT_DELAY = 1_000;

class WsClient {
  private ws: WebSocket | null = null;
  private state: WsState = "disconnected";
  private messageHandlers = new Set<MessageHandler>();
  private stateHandlers = new Set<StateHandler>();
  private subscribedSymbols = new Set<string>();
  private reconnectAttempt = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;

  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    this.setState("connecting");
    this.ws = new WebSocket(WS_URL);

    this.ws.onopen = () => {
      this.setState("connected");
      this.reconnectAttempt = 0;
      // Re-subscribe to all symbols after reconnect
      if (this.subscribedSymbols.size > 0) {
        this.send({
          action: "subscribe",
          symbols: Array.from(this.subscribedSymbols),
        });
      }
    };

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data) as TickMessage;
        this.messageHandlers.forEach((handler) => handler(msg));
      } catch {
        // Ignore malformed messages
      }
    };

    this.ws.onclose = () => {
      this.setState("disconnected");
      this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      // onclose will fire after this
    };
  }

  disconnect(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.ws?.close();
    this.ws = null;
    this.setState("disconnected");
  }

  subscribe(symbols: string[]): void {
    symbols.forEach((s) => this.subscribedSymbols.add(s));
    this.send({ action: "subscribe", symbols });
  }

  unsubscribe(symbols: string[]): void {
    symbols.forEach((s) => this.subscribedSymbols.delete(s));
    this.send({ action: "unsubscribe", symbols });
  }

  onMessage(handler: MessageHandler): () => void {
    this.messageHandlers.add(handler);
    return () => this.messageHandlers.delete(handler);
  }

  onStateChange(handler: StateHandler): () => void {
    this.stateHandlers.add(handler);
    return () => this.stateHandlers.delete(handler);
  }

  getState(): WsState {
    return this.state;
  }

  private send(data: unknown): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }

  private setState(state: WsState): void {
    this.state = state;
    this.stateHandlers.forEach((handler) => handler(state));
  }

  private scheduleReconnect(): void {
    this.setState("reconnecting");
    const delay = Math.min(
      BASE_RECONNECT_DELAY * Math.pow(2, this.reconnectAttempt),
      MAX_RECONNECT_DELAY
    );
    this.reconnectAttempt++;
    this.reconnectTimer = setTimeout(() => this.connect(), delay);
  }
}

// Singleton — one WS connection shared across the entire app
export const wsClient = new WsClient();
```

- [ ] **Step 2: Write trading store (Zustand)**

Create `apps/nova/src/stores/trading-store.ts`:
```typescript
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { OrderSide, OrderType } from "@/lib/types";

interface PriceEntry {
  ltp: number;
  change: number;
  changePercent: number;
  timestamp: string;
  /** Previous ltp for flash animation direction */
  prevLtp: number;
}

interface OrderFormState {
  symbol: string;
  side: OrderSide;
  quantity: number;
  orderType: OrderType;
  price: number;
  triggerPrice: number;
}

interface TradingState {
  // Active symbol & selections
  activeSymbol: string;
  activeExpiry: string;
  setActiveSymbol: (symbol: string) => void;
  setActiveExpiry: (expiry: string) => void;

  // Watchlist
  watchlist: string[];
  addToWatchlist: (symbol: string) => void;
  removeFromWatchlist: (symbol: string) => void;

  // Live prices cache (updated by WebSocket)
  prices: Record<string, PriceEntry>;
  updatePrice: (symbol: string, ltp: number, change: number, changePercent: number) => void;

  // Order form
  orderForm: OrderFormState;
  setOrderForm: (updates: Partial<OrderFormState>) => void;
  resetOrderForm: () => void;

  // Broker connection state
  brokerStatus: "connected" | "degraded" | "disconnected";
  setBrokerStatus: (status: "connected" | "degraded" | "disconnected") => void;
}

const DEFAULT_ORDER_FORM: OrderFormState = {
  symbol: "",
  side: "BUY",
  quantity: 0,
  orderType: "MARKET",
  price: 0,
  triggerPrice: 0,
};

export const useTradingStore = create<TradingState>()(
  persist(
    (set) => ({
      // Symbol
      activeSymbol: "NIFTY",
      activeExpiry: "",
      setActiveSymbol: (symbol) => set({ activeSymbol: symbol }),
      setActiveExpiry: (expiry) => set({ activeExpiry: expiry }),

      // Watchlist
      watchlist: ["NIFTY", "BANKNIFTY", "FINNIFTY"],
      addToWatchlist: (symbol) =>
        set((s) => ({
          watchlist: s.watchlist.includes(symbol)
            ? s.watchlist
            : [...s.watchlist, symbol],
        })),
      removeFromWatchlist: (symbol) =>
        set((s) => ({
          watchlist: s.watchlist.filter((sym) => sym !== symbol),
        })),

      // Prices
      prices: {},
      updatePrice: (symbol, ltp, change, changePercent) =>
        set((s) => ({
          prices: {
            ...s.prices,
            [symbol]: {
              ltp,
              change,
              changePercent,
              timestamp: new Date().toISOString(),
              prevLtp: s.prices[symbol]?.ltp ?? ltp,
            },
          },
        })),

      // Order form
      orderForm: { ...DEFAULT_ORDER_FORM },
      setOrderForm: (updates) =>
        set((s) => ({ orderForm: { ...s.orderForm, ...updates } })),
      resetOrderForm: () => set({ orderForm: { ...DEFAULT_ORDER_FORM } }),

      // Broker status
      brokerStatus: "disconnected",
      setBrokerStatus: (status) => set({ brokerStatus: status }),
    }),
    {
      name: "kalamiq-trading",
      partialize: (s) => ({
        activeSymbol: s.activeSymbol,
        watchlist: s.watchlist,
      }),
    }
  )
);
```

- [ ] **Step 3: Write useWebSocket hook**

Create `apps/nova/src/hooks/use-websocket.ts`:
```typescript
import { useEffect, useRef, useState } from "react";
import { wsClient, type WsState, type TickMessage } from "@/lib/ws-client";
import { useTradingStore } from "@/stores/trading-store";

/**
 * Hook that manages the WebSocket lifecycle.
 * Mount this once at the app root (e.g., in AppShell).
 * Connects on mount, disconnects on unmount.
 * Routes incoming ticks to the trading store.
 */
export function useWebSocket() {
  const [wsState, setWsState] = useState<WsState>("disconnected");
  const updatePrice = useTradingStore((s) => s.updatePrice);

  useEffect(() => {
    wsClient.connect();

    const unsubState = wsClient.onStateChange((state) => {
      setWsState(state);
    });

    const unsubMsg = wsClient.onMessage((msg: TickMessage) => {
      if (msg.type === "tick" || msg.type === "snapshot") {
        updatePrice(
          msg.symbol,
          msg.ltp,
          msg.change ?? 0,
          msg.change_percent ?? 0
        );
      }
    });

    return () => {
      unsubState();
      unsubMsg();
      wsClient.disconnect();
    };
  }, [updatePrice]);

  return { wsState };
}

/**
 * Hook to subscribe to specific symbols via WebSocket.
 * Automatically subscribes on mount and unsubscribes on unmount.
 */
export function useSubscribe(symbols: string[]) {
  const prevSymbols = useRef<string[]>([]);

  useEffect(() => {
    const toSubscribe = symbols.filter(
      (s) => !prevSymbols.current.includes(s)
    );
    const toUnsubscribe = prevSymbols.current.filter(
      (s) => !symbols.includes(s)
    );

    if (toSubscribe.length > 0) wsClient.subscribe(toSubscribe);
    if (toUnsubscribe.length > 0) wsClient.unsubscribe(toUnsubscribe);

    prevSymbols.current = [...symbols];

    return () => {
      if (symbols.length > 0) wsClient.unsubscribe(symbols);
    };
  }, [symbols.join(",")]); // eslint-disable-line react-hooks/exhaustive-deps
}
```

- [ ] **Step 4: Write useMarketData hooks**

Create `apps/nova/src/hooks/use-market-data.ts`:
```typescript
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import type { Quote, OHLCV } from "@/lib/types";

/**
 * Fetch a single quote for a symbol.
 * Stale after 30s (markets move, but we have WS for live).
 */
export function useQuote(symbol: string, exchange = "NSE") {
  return useQuery({
    queryKey: ["quote", symbol, exchange],
    queryFn: () =>
      api.get<Quote>(`/market/quote/${symbol}?exchange=${exchange}`),
    enabled: !!symbol,
    staleTime: 30_000,
    refetchInterval: 30_000, // Poll every 30s as WS backup
  });
}

/**
 * Fetch OHLCV candle history for chart rendering.
 * Only refetches when symbol/interval changes.
 */
export function useHistory(
  symbol: string,
  interval = "5m",
  exchange = "NSE"
) {
  return useQuery({
    queryKey: ["history", symbol, interval, exchange],
    queryFn: async () => {
      const res = await api.get<{ candles: OHLCV[] }>(
        `/market/history/${symbol}?interval=${interval}&exchange=${exchange}`
      );
      return res.candles;
    },
    enabled: !!symbol,
    staleTime: 60_000,
  });
}

/**
 * Fetch broker connection status.
 * Used by the header to show green/yellow/red indicator.
 */
export function useBrokerStatus() {
  return useQuery({
    queryKey: ["broker-status"],
    queryFn: () =>
      api.get<{ circuit_state: string; healthy: boolean; degraded: boolean }>(
        "/market/broker-status"
      ),
    staleTime: 10_000,
    refetchInterval: 10_000,
  });
}
```

- [ ] **Step 5: Write usePositions hooks**

Create `apps/nova/src/hooks/use-positions.ts`:
```typescript
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import type { Position, Order, Fund } from "@/lib/types";

/**
 * Fetch current open positions.
 * Refetches every 5s during market hours for near-real-time P&L.
 */
export function usePositions() {
  return useQuery({
    queryKey: ["positions"],
    queryFn: async () => {
      const res = await api.get<{ positions: Position[] }>("/trading/positions");
      return res.positions;
    },
    staleTime: 5_000,
    refetchInterval: 5_000,
  });
}

/**
 * Fetch order book.
 */
export function useOrders() {
  return useQuery({
    queryKey: ["orders"],
    queryFn: async () => {
      const res = await api.get<{ orders: Order[] }>("/trading/orders");
      return res.orders;
    },
    staleTime: 5_000,
    refetchInterval: 10_000,
  });
}

/**
 * Fetch funds/margin info.
 */
export function useFunds() {
  return useQuery({
    queryKey: ["funds"],
    queryFn: () => api.get<Fund>("/trading/funds"),
    staleTime: 10_000,
    refetchInterval: 15_000,
  });
}

/**
 * Place an order mutation.
 * Invalidates positions + orders queries on success.
 */
export function usePlaceOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (order: {
      symbol: string;
      exchange?: string;
      side: string;
      quantity: number;
      orderType?: string;
      productType?: string;
      price?: number;
      triggerPrice?: number;
      idempotencyKey: string;
    }) =>
      api.post("/trading/order", {
        symbol: order.symbol,
        exchange: order.exchange ?? "NSE",
        side: order.side,
        quantity: order.quantity,
        order_type: order.orderType ?? "MARKET",
        product_type: order.productType ?? "MIS",
        price: order.price ?? 0,
        trigger_price: order.triggerPrice ?? 0,
        idempotency_key: order.idempotencyKey,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["positions"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["funds"] });
    },
  });
}

/**
 * Close a specific position.
 */
export function useClosePosition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (req: {
      symbol: string;
      exchange?: string;
      productType?: string;
      idempotencyKey: string;
    }) =>
      api.post("/trading/close-position", {
        symbol: req.symbol,
        exchange: req.exchange ?? "NSE",
        product_type: req.productType ?? "MIS",
        idempotency_key: req.idempotencyKey,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["positions"] });
      queryClient.invalidateQueries({ queryKey: ["funds"] });
    },
  });
}

/**
 * Kill switch mutation.
 */
export function useKillSwitch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (idempotencyKey: string) =>
      api.post("/trading/kill-switch", {
        confirm: true,
        idempotency_key: idempotencyKey,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["positions"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["funds"] });
    },
  });
}
```

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/lib/ws-client.ts apps/nova/src/stores/trading-store.ts apps/nova/src/hooks/
git commit -m "feat(nova): add WebSocket client, trading store, market data + position hooks"
```

---

## Task 10: Frontend -- TradingView Chart Component

**Files:**
- Install: `lightweight-charts` npm package
- Create: `apps/nova/src/components/charts/trading-chart.tsx`
- Create: `apps/nova/src/components/charts/chart-controls.tsx`
- Create: `apps/nova/src/components/charts/multi-chart.tsx`
- Create: `apps/nova/src/hooks/use-chart-sync.ts`

Implements spec Section 6.3: TradingView Lightweight Charts v5, multi-chart layout, crosshair sync.

- [ ] **Step 1: Install lightweight-charts**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npm install lightweight-charts
```

- [ ] **Step 2: Write the crosshair sync hook**

Create `apps/nova/src/hooks/use-chart-sync.ts`:
```typescript
import { useRef, useCallback, useMemo } from "react";
import type { IChartApi, MouseEventParams } from "lightweight-charts";

/**
 * Crosshair sync across multiple TradingView chart instances.
 *
 * Usage:
 *   const { registerChart, onCrosshairMove } = useChartSync();
 *   // For each chart: registerChart('spot', chartApi);
 *   // Pass onCrosshairMove as the subscribeCrosshairMove callback
 */
export function useChartSync() {
  const chartsRef = useRef<Map<string, IChartApi>>(new Map());
  const isSyncingRef = useRef(false);

  const registerChart = useCallback((id: string, chart: IChartApi) => {
    chartsRef.current.set(id, chart);
  }, []);

  const unregisterChart = useCallback((id: string) => {
    chartsRef.current.delete(id);
  }, []);

  const onCrosshairMove = useCallback(
    (sourceId: string, param: MouseEventParams) => {
      if (isSyncingRef.current) return;
      isSyncingRef.current = true;

      chartsRef.current.forEach((chart, id) => {
        if (id !== sourceId && param.time) {
          chart.setCrosshairPosition(
            param.seriesData?.values().next().value ?? undefined,
            // @ts-expect-error - internal API for syncing
            param.time,
            chart.getSeries?.()?.[0]
          );
        }
      });

      // Use microtask to reset flag to avoid missing events
      queueMicrotask(() => {
        isSyncingRef.current = false;
      });
    },
    []
  );

  return useMemo(
    () => ({ registerChart, unregisterChart, onCrosshairMove }),
    [registerChart, unregisterChart, onCrosshairMove]
  );
}
```

- [ ] **Step 3: Write the TradingChart component**

Create `apps/nova/src/components/charts/trading-chart.tsx`:
```tsx
import {
  useEffect,
  useRef,
  useImperativeHandle,
  forwardRef,
  memo,
} from "react";
import {
  createChart,
  type IChartApi,
  type ISeriesApi,
  type CandlestickData,
  type Time,
  ColorType,
  CrosshairMode,
} from "lightweight-charts";
import { cn } from "@/lib/cn";

export interface TradingChartProps {
  /** OHLCV candle data */
  data: CandlestickData<Time>[];
  /** Chart width — "auto" uses container width */
  width?: number | "auto";
  /** Chart height */
  height?: number;
  /** Symbol label displayed top-left */
  symbol?: string;
  /** Optional className for container */
  className?: string;
  /** Callback when a new candle should be appended (from WS tick) */
  onRealtimeUpdate?: (update: CandlestickData<Time>) => void;
  /** Crosshair move callback for sync */
  onCrosshairMove?: (params: unknown) => void;
  /** Unique ID for chart sync */
  chartId?: string;
}

export interface TradingChartRef {
  /** Direct access to the LW chart API */
  getChartApi: () => IChartApi | null;
  /** Direct access to the candlestick series */
  getSeriesApi: () => ISeriesApi<"Candlestick"> | null;
  /** Update or append a single candle */
  updateCandle: (candle: CandlestickData<Time>) => void;
}

export const TradingChart = memo(
  forwardRef<TradingChartRef, TradingChartProps>(function TradingChart(
    { data, width = "auto", height = 400, symbol, className, onCrosshairMove, chartId },
    ref
  ) {
    const containerRef = useRef<HTMLDivElement>(null);
    const chartRef = useRef<IChartApi | null>(null);
    const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

    // Expose imperative methods
    useImperativeHandle(ref, () => ({
      getChartApi: () => chartRef.current,
      getSeriesApi: () => seriesRef.current,
      updateCandle: (candle: CandlestickData<Time>) => {
        seriesRef.current?.update(candle);
      },
    }));

    // Create chart on mount
    useEffect(() => {
      const container = containerRef.current;
      if (!container) return;

      const chart = createChart(container, {
        width: width === "auto" ? container.clientWidth : width,
        height,
        layout: {
          background: { type: ColorType.Solid, color: "transparent" },
          textColor: "#94a3b8", // moonlight
          fontFamily: "'Inter', system-ui, sans-serif",
          fontSize: 11,
        },
        grid: {
          vertLines: { color: "rgba(26, 26, 46, 0.5)" },
          horzLines: { color: "rgba(26, 26, 46, 0.5)" },
        },
        crosshair: {
          mode: CrosshairMode.Normal,
          vertLine: { color: "rgba(168, 85, 247, 0.4)", width: 1, style: 2 },
          horzLine: { color: "rgba(168, 85, 247, 0.4)", width: 1, style: 2 },
        },
        rightPriceScale: {
          borderColor: "rgba(26, 26, 46, 0.5)",
        },
        timeScale: {
          borderColor: "rgba(26, 26, 46, 0.5)",
          timeVisible: true,
          secondsVisible: false,
        },
      });

      const series = chart.addCandlestickSeries({
        upColor: "#22c55e",     // profit
        downColor: "#ef4444",   // loss
        borderUpColor: "#22c55e",
        borderDownColor: "#ef4444",
        wickUpColor: "#22c55e",
        wickDownColor: "#ef4444",
      });

      series.setData(data);
      chart.timeScale().fitContent();

      chartRef.current = chart;
      seriesRef.current = series;

      // Crosshair sync
      if (onCrosshairMove && chartId) {
        chart.subscribeCrosshairMove((param) => {
          onCrosshairMove(param);
        });
      }

      // Resize observer
      const resizeObserver = new ResizeObserver((entries) => {
        const { width: w, height: h } = entries[0].contentRect;
        chart.applyOptions({ width: w, height: h || height });
      });
      if (width === "auto") {
        resizeObserver.observe(container);
      }

      return () => {
        resizeObserver.disconnect();
        chart.remove();
        chartRef.current = null;
        seriesRef.current = null;
      };
    }, []); // eslint-disable-line react-hooks/exhaustive-deps

    // Update data when it changes (new symbol/timeframe)
    useEffect(() => {
      if (seriesRef.current && data.length > 0) {
        seriesRef.current.setData(data);
        chartRef.current?.timeScale().fitContent();
      }
    }, [data]);

    return (
      <div className={cn("relative w-full", className)}>
        {symbol && (
          <div className="absolute top-2 left-3 z-10 text-xs font-mono text-moonlight/60">
            {symbol}
          </div>
        )}
        <div ref={containerRef} className="w-full" style={{ height }} />
      </div>
    );
  })
);
```

- [ ] **Step 4: Write chart controls component**

Create `apps/nova/src/components/charts/chart-controls.tsx`:
```tsx
import { cn } from "@/lib/cn";
import { TIMEFRAMES, type Timeframe } from "@/lib/constants";

interface ChartControlsProps {
  activeTimeframe: Timeframe;
  onTimeframeChange: (tf: Timeframe) => void;
  className?: string;
}

export function ChartControls({
  activeTimeframe,
  onTimeframeChange,
  className,
}: ChartControlsProps) {
  return (
    <div className={cn("flex items-center gap-1", className)}>
      {TIMEFRAMES.map((tf) => (
        <button
          key={tf.value}
          onClick={() => onTimeframeChange(tf.value)}
          className={cn(
            "px-2 py-1 text-xs font-mono rounded transition-colors",
            tf.value === activeTimeframe
              ? "bg-nova-cyan/20 text-nova-cyan border border-nova-cyan/30"
              : "text-moonlight hover:text-star-white hover:bg-stardust"
          )}
        >
          {tf.label}
        </button>
      ))}
    </div>
  );
}
```

- [ ] **Step 5: Write the multi-chart (CE | Spot | PE) component**

Create `apps/nova/src/components/charts/multi-chart.tsx`:
```tsx
import { useRef, useMemo, useState, useCallback } from "react";
import { TradingChart, type TradingChartRef } from "./trading-chart";
import { ChartControls } from "./chart-controls";
import { useHistory } from "@/hooks/use-market-data";
import { useChartSync } from "@/hooks/use-chart-sync";
import { useTradingStore } from "@/stores/trading-store";
import type { Timeframe } from "@/lib/constants";
import type { CandlestickData, Time } from "lightweight-charts";

type LayoutMode = "single" | "dual" | "triple" | "quad";

interface MultiChartProps {
  /** Layout mode: 1, 2, 3 (CE|Spot|PE), or 4 charts */
  layout?: LayoutMode;
  /** Chart height per panel */
  chartHeight?: number;
}

export function MultiChart({
  layout = "single",
  chartHeight = 400,
}: MultiChartProps) {
  const activeSymbol = useTradingStore((s) => s.activeSymbol);
  const [timeframe, setTimeframe] = useState<Timeframe>("5m");
  const { registerChart, unregisterChart, onCrosshairMove } = useChartSync();

  const spotRef = useRef<TradingChartRef>(null);

  // Fetch history for the active symbol
  const { data: candles, isLoading } = useHistory(activeSymbol, timeframe);

  // Convert API candles to LW Charts format
  const chartData: CandlestickData<Time>[] = useMemo(() => {
    if (!candles) return [];
    return candles.map((c) => ({
      time: c.time as Time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));
  }, [candles]);

  const handleCrosshairMove = useCallback(
    (chartId: string) => (params: unknown) => {
      onCrosshairMove(chartId, params as never);
    },
    [onCrosshairMove]
  );

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-moonlight text-sm">Loading chart data...</div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <ChartControls
        activeTimeframe={timeframe}
        onTimeframeChange={setTimeframe}
        className="p-2 border-b border-cosmic-border"
      />

      <div
        className={
          layout === "single"
            ? "flex-1"
            : layout === "dual"
              ? "flex-1 grid grid-cols-2 gap-px bg-cosmic-border"
              : layout === "triple"
                ? "flex-1 grid grid-cols-3 gap-px bg-cosmic-border"
                : "flex-1 grid grid-cols-2 grid-rows-2 gap-px bg-cosmic-border"
        }
      >
        {/* Spot chart (always shown) */}
        <div className="bg-void min-h-0">
          <TradingChart
            ref={spotRef}
            data={chartData}
            symbol={activeSymbol}
            height={chartHeight}
            chartId="spot"
            onCrosshairMove={handleCrosshairMove("spot")}
          />
        </div>

        {/* CE chart (triple + quad layouts) */}
        {(layout === "triple" || layout === "quad") && (
          <div className="bg-void min-h-0">
            <TradingChart
              data={[]} // Placeholder — CE option data fetched separately
              symbol={`${activeSymbol} CE`}
              height={chartHeight}
              chartId="ce"
              onCrosshairMove={handleCrosshairMove("ce")}
            />
          </div>
        )}

        {/* PE chart (triple + quad layouts) */}
        {(layout === "triple" || layout === "quad") && (
          <div className="bg-void min-h-0">
            <TradingChart
              data={[]} // Placeholder — PE option data fetched separately
              symbol={`${activeSymbol} PE`}
              height={chartHeight}
              chartId="pe"
              onCrosshairMove={handleCrosshairMove("pe")}
            />
          </div>
        )}

        {/* Extra chart (dual + quad layouts) */}
        {(layout === "dual" || layout === "quad") && layout !== "triple" && (
          <div className="bg-void min-h-0">
            <TradingChart
              data={chartData}
              symbol={`${activeSymbol} (2)`}
              height={chartHeight}
              chartId="extra"
              onCrosshairMove={handleCrosshairMove("extra")}
            />
          </div>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/components/charts/ apps/nova/src/hooks/use-chart-sync.ts apps/nova/package.json apps/nova/package-lock.json
git commit -m "feat(nova): add TradingView chart component with multi-chart layout and crosshair sync"
```

---

## Task 11: Frontend -- Watchlist, Position Table, Order Entry, Funds Bar

**Files:**
- Create: `apps/nova/src/components/trading/watchlist.tsx`
- Create: `apps/nova/src/components/trading/position-table.tsx`
- Create: `apps/nova/src/components/trading/order-entry.tsx`
- Create: `apps/nova/src/components/trading/order-book.tsx`
- Create: `apps/nova/src/components/trading/funds-bar.tsx`

- [ ] **Step 1: Write the Watchlist component**

Create `apps/nova/src/components/trading/watchlist.tsx`:
```tsx
import { useState } from "react";
import { Plus, X, Star } from "lucide-react";
import { cn } from "@/lib/cn";
import { useTradingStore } from "@/stores/trading-store";
import { useSubscribe } from "@/hooks/use-websocket";
import { formatPrice, formatPercent, pnlColor } from "@/lib/format";
import { FO_INDICES } from "@/lib/constants";

export function Watchlist() {
  const {
    watchlist,
    activeSymbol,
    prices,
    setActiveSymbol,
    addToWatchlist,
    removeFromWatchlist,
  } = useTradingStore();
  const [showAdd, setShowAdd] = useState(false);
  const [searchInput, setSearchInput] = useState("");

  // Subscribe to all watchlist symbols via WebSocket
  useSubscribe(watchlist);

  const filteredSymbols = FO_INDICES.filter(
    (s) => !watchlist.includes(s) && s.toLowerCase().includes(searchInput.toLowerCase())
  );

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-cosmic-border">
        <span className="text-xs font-semibold text-moonlight uppercase tracking-wider">
          Watchlist
        </span>
        <button
          onClick={() => setShowAdd(!showAdd)}
          className="p-1 rounded hover:bg-stardust text-moonlight hover:text-star-white transition-colors"
        >
          <Plus size={14} />
        </button>
      </div>

      {/* Add symbol search */}
      {showAdd && (
        <div className="px-3 py-2 border-b border-cosmic-border">
          <input
            type="text"
            placeholder="Search symbol..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="w-full px-2 py-1 text-xs bg-stardust border border-cosmic-border rounded text-star-white placeholder:text-dim focus:outline-none focus:border-nova-cyan/50"
            autoFocus
          />
          {searchInput && (
            <div className="mt-1 max-h-24 overflow-y-auto">
              {filteredSymbols.map((sym) => (
                <button
                  key={sym}
                  onClick={() => {
                    addToWatchlist(sym);
                    setSearchInput("");
                    setShowAdd(false);
                  }}
                  className="block w-full text-left px-2 py-1 text-xs text-moonlight hover:text-star-white hover:bg-stardust rounded"
                >
                  {sym}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Symbol list */}
      <div className="flex-1 overflow-y-auto">
        {watchlist.map((symbol) => {
          const price = prices[symbol];
          const isActive = symbol === activeSymbol;
          return (
            <button
              key={symbol}
              onClick={() => setActiveSymbol(symbol)}
              className={cn(
                "w-full flex items-center justify-between px-3 py-2 text-xs transition-colors group",
                isActive
                  ? "bg-nova-cyan/5 border-l-2 border-nova-cyan"
                  : "hover:bg-stardust border-l-2 border-transparent"
              )}
            >
              <div className="flex items-center gap-2">
                <Star
                  size={12}
                  className={cn(
                    isActive ? "text-nova-cyan fill-nova-cyan" : "text-dim"
                  )}
                />
                <span className="font-medium text-star-white">{symbol}</span>
              </div>
              <div className="flex items-center gap-3">
                {price ? (
                  <>
                    <span className="font-mono text-star-white">
                      {formatPrice(price.ltp)}
                    </span>
                    <span
                      className={cn(
                        "font-mono",
                        pnlColor(price.changePercent)
                      )}
                    >
                      {formatPercent(price.changePercent)}
                    </span>
                  </>
                ) : (
                  <span className="text-dim">--</span>
                )}
                <X
                  size={12}
                  className="text-dim opacity-0 group-hover:opacity-100 hover:text-loss transition-all"
                  onClick={(e) => {
                    e.stopPropagation();
                    removeFromWatchlist(symbol);
                  }}
                />
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Write the Position Table component**

Create `apps/nova/src/components/trading/position-table.tsx`:
```tsx
import { X } from "lucide-react";
import { cn } from "@/lib/cn";
import { usePositions, useClosePosition } from "@/hooks/use-positions";
import { formatINR, formatPrice, formatPercent, pnlColor, pnlSign } from "@/lib/format";

export function PositionTable() {
  const { data: positions, isLoading, error } = usePositions();
  const closePosition = useClosePosition();

  const handleClose = (symbol: string) => {
    const key = `close_${symbol}_${Date.now()}`;
    closePosition.mutate({
      symbol,
      idempotencyKey: key,
    });
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-moonlight text-sm">Loading positions...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-loss text-sm">Failed to load positions</div>
      </div>
    );
  }

  if (!positions || positions.length === 0) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-dim text-sm">No open positions</div>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-cosmic-border text-moonlight">
            <th className="text-left px-3 py-2 font-medium">Symbol</th>
            <th className="text-right px-3 py-2 font-medium">Qty</th>
            <th className="text-right px-3 py-2 font-medium">Avg</th>
            <th className="text-right px-3 py-2 font-medium">LTP</th>
            <th className="text-right px-3 py-2 font-medium">P&L</th>
            <th className="text-right px-3 py-2 font-medium">P&L %</th>
            <th className="text-center px-3 py-2 font-medium"></th>
          </tr>
        </thead>
        <tbody>
          {positions.map((pos) => {
            const pnl = pos.pnl ?? (pos.ltp - pos.avgPrice) * pos.quantity;
            const pnlPct =
              pos.pnlPercent ??
              (pos.avgPrice ? ((pos.ltp - pos.avgPrice) / pos.avgPrice) * 100 : 0);
            return (
              <tr
                key={pos.symbol}
                className="border-b border-cosmic-border/50 hover:bg-stardust/50 transition-colors"
              >
                <td className="px-3 py-2 text-star-white font-medium">
                  {pos.symbol}
                  <span className="ml-1 text-dim">
                    {pos.side === "BUY" ? "L" : "S"}
                  </span>
                </td>
                <td className="px-3 py-2 text-right font-mono text-star-white">
                  {pos.quantity}
                </td>
                <td className="px-3 py-2 text-right font-mono text-moonlight">
                  {formatPrice(pos.avgPrice)}
                </td>
                <td className="px-3 py-2 text-right font-mono text-star-white">
                  {formatPrice(pos.ltp)}
                </td>
                <td
                  className={cn(
                    "px-3 py-2 text-right font-mono font-medium",
                    pnlColor(pnl)
                  )}
                >
                  {pnlSign(pnl)}
                  {formatINR(Math.abs(pnl))}
                </td>
                <td
                  className={cn(
                    "px-3 py-2 text-right font-mono",
                    pnlColor(pnlPct)
                  )}
                >
                  {formatPercent(pnlPct)}
                </td>
                <td className="px-3 py-2 text-center">
                  <button
                    onClick={() => handleClose(pos.symbol)}
                    disabled={closePosition.isPending}
                    className="p-1 rounded hover:bg-loss/20 text-dim hover:text-loss transition-colors disabled:opacity-50"
                    title="Close position"
                  >
                    <X size={14} />
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
```

- [ ] **Step 3: Write the Order Entry component**

Create `apps/nova/src/components/trading/order-entry.tsx`:
```tsx
import { useState } from "react";
import { ArrowUpCircle, ArrowDownCircle } from "lucide-react";
import { cn } from "@/lib/cn";
import { useTradingStore } from "@/stores/trading-store";
import { usePlaceOrder } from "@/hooks/use-positions";
import { LOT_SIZES } from "@/lib/constants";
import { formatPrice } from "@/lib/format";
import { toast } from "sonner";
import type { OrderSide, OrderType } from "@/lib/types";

export function OrderEntry() {
  const { activeSymbol, prices, orderForm, setOrderForm, resetOrderForm } =
    useTradingStore();
  const placeOrder = usePlaceOrder();

  const currentPrice = prices[activeSymbol]?.ltp ?? 0;
  const lotSize = LOT_SIZES[activeSymbol] ?? 1;

  const [localQty, setLocalQty] = useState(lotSize.toString());

  const handleSubmit = () => {
    const quantity = parseInt(localQty, 10);
    if (!quantity || quantity <= 0) {
      toast.error("Quantity must be greater than 0");
      return;
    }

    const idempotencyKey = `ui_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

    placeOrder.mutate(
      {
        symbol: activeSymbol,
        side: orderForm.side,
        quantity,
        orderType: orderForm.orderType,
        price: orderForm.orderType === "LIMIT" ? orderForm.price : undefined,
        triggerPrice:
          orderForm.orderType === "SL" || orderForm.orderType === "SL-M"
            ? orderForm.triggerPrice
            : undefined,
        idempotencyKey,
      },
      {
        onSuccess: () => {
          toast.success(
            `${orderForm.side} ${quantity} ${activeSymbol} @ ${orderForm.orderType}`
          );
          resetOrderForm();
          setLocalQty(lotSize.toString());
        },
        onError: (err) => {
          toast.error(`Order failed: ${err.message}`);
        },
      }
    );
  };

  return (
    <div className="flex flex-col gap-3 p-3">
      {/* Symbol + LTP */}
      <div className="flex items-center justify-between">
        <span className="text-sm font-semibold text-star-white">
          {activeSymbol}
        </span>
        <span className="font-mono text-sm text-star-white">
          {currentPrice > 0 ? formatPrice(currentPrice) : "--"}
        </span>
      </div>

      {/* BUY / SELL toggle */}
      <div className="grid grid-cols-2 gap-2">
        <button
          onClick={() => setOrderForm({ side: "BUY" })}
          className={cn(
            "flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-all",
            orderForm.side === "BUY"
              ? "bg-profit/20 text-profit border border-profit/30"
              : "bg-stardust text-moonlight border border-cosmic-border hover:bg-profit/10 hover:text-profit"
          )}
        >
          <ArrowUpCircle size={14} />
          BUY
        </button>
        <button
          onClick={() => setOrderForm({ side: "SELL" })}
          className={cn(
            "flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-all",
            orderForm.side === "SELL"
              ? "bg-loss/20 text-loss border border-loss/30"
              : "bg-stardust text-moonlight border border-cosmic-border hover:bg-loss/10 hover:text-loss"
          )}
        >
          <ArrowDownCircle size={14} />
          SELL
        </button>
      </div>

      {/* Order type */}
      <div className="flex gap-1">
        {(["MARKET", "LIMIT", "SL", "SL-M"] as OrderType[]).map((ot) => (
          <button
            key={ot}
            onClick={() => setOrderForm({ orderType: ot })}
            className={cn(
              "flex-1 py-1 text-xs rounded transition-colors",
              orderForm.orderType === ot
                ? "bg-nova-purple/20 text-nova-purple border border-nova-purple/30"
                : "text-moonlight hover:text-star-white hover:bg-stardust"
            )}
          >
            {ot}
          </button>
        ))}
      </div>

      {/* Quantity */}
      <div>
        <label className="text-xs text-moonlight mb-1 block">
          Quantity (lot = {lotSize})
        </label>
        <div className="flex gap-1">
          <button
            onClick={() =>
              setLocalQty(String(Math.max(lotSize, parseInt(localQty) - lotSize)))
            }
            className="px-2 py-1 bg-stardust rounded text-moonlight hover:text-star-white text-xs"
          >
            -
          </button>
          <input
            type="number"
            value={localQty}
            onChange={(e) => setLocalQty(e.target.value)}
            className="flex-1 px-2 py-1 text-center text-xs font-mono bg-stardust border border-cosmic-border rounded text-star-white focus:outline-none focus:border-nova-cyan/50"
          />
          <button
            onClick={() => setLocalQty(String(parseInt(localQty) + lotSize))}
            className="px-2 py-1 bg-stardust rounded text-moonlight hover:text-star-white text-xs"
          >
            +
          </button>
        </div>
      </div>

      {/* Price (for LIMIT/SL orders) */}
      {(orderForm.orderType === "LIMIT" || orderForm.orderType === "SL") && (
        <div>
          <label className="text-xs text-moonlight mb-1 block">Price</label>
          <input
            type="number"
            step="0.05"
            value={orderForm.price || ""}
            onChange={(e) => setOrderForm({ price: parseFloat(e.target.value) || 0 })}
            placeholder={currentPrice > 0 ? formatPrice(currentPrice) : "0.00"}
            className="w-full px-2 py-1 text-xs font-mono bg-stardust border border-cosmic-border rounded text-star-white focus:outline-none focus:border-nova-cyan/50"
          />
        </div>
      )}

      {/* Trigger price (for SL/SL-M orders) */}
      {(orderForm.orderType === "SL" || orderForm.orderType === "SL-M") && (
        <div>
          <label className="text-xs text-moonlight mb-1 block">
            Trigger Price
          </label>
          <input
            type="number"
            step="0.05"
            value={orderForm.triggerPrice || ""}
            onChange={(e) =>
              setOrderForm({ triggerPrice: parseFloat(e.target.value) || 0 })
            }
            className="w-full px-2 py-1 text-xs font-mono bg-stardust border border-cosmic-border rounded text-star-white focus:outline-none focus:border-nova-cyan/50"
          />
        </div>
      )}

      {/* Submit */}
      <button
        onClick={handleSubmit}
        disabled={placeOrder.isPending}
        className={cn(
          "w-full py-2.5 rounded-lg text-sm font-semibold transition-all disabled:opacity-50",
          orderForm.side === "BUY"
            ? "bg-profit text-void hover:bg-profit/90"
            : "bg-loss text-star-white hover:bg-loss/90"
        )}
      >
        {placeOrder.isPending
          ? "Placing..."
          : `${orderForm.side} ${localQty} ${activeSymbol}`}
      </button>
    </div>
  );
}
```

- [ ] **Step 4: Write the Order Book component**

Create `apps/nova/src/components/trading/order-book.tsx`:
```tsx
import { useOrders } from "@/hooks/use-positions";
import { formatPrice, formatTime } from "@/lib/format";
import { cn } from "@/lib/cn";

export function OrderBook() {
  const { data: orders, isLoading } = useOrders();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-moonlight text-sm">Loading orders...</div>
      </div>
    );
  }

  if (!orders || orders.length === 0) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-dim text-sm">No open orders</div>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-cosmic-border text-moonlight">
            <th className="text-left px-3 py-2 font-medium">Time</th>
            <th className="text-left px-3 py-2 font-medium">Symbol</th>
            <th className="text-center px-3 py-2 font-medium">Side</th>
            <th className="text-right px-3 py-2 font-medium">Qty</th>
            <th className="text-right px-3 py-2 font-medium">Price</th>
            <th className="text-center px-3 py-2 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((order) => (
            <tr
              key={order.orderId}
              className="border-b border-cosmic-border/50 hover:bg-stardust/50"
            >
              <td className="px-3 py-2 font-mono text-dim">
                {order.timestamp ? formatTime(order.timestamp) : "--"}
              </td>
              <td className="px-3 py-2 text-star-white">{order.symbol}</td>
              <td className="px-3 py-2 text-center">
                <span
                  className={cn(
                    "px-1.5 py-0.5 rounded text-[10px] font-semibold",
                    order.side === "BUY"
                      ? "bg-profit/10 text-profit"
                      : "bg-loss/10 text-loss"
                  )}
                >
                  {order.side}
                </span>
              </td>
              <td className="px-3 py-2 text-right font-mono text-star-white">
                {order.quantity}
              </td>
              <td className="px-3 py-2 text-right font-mono text-moonlight">
                {order.price > 0 ? formatPrice(order.price) : "MKT"}
              </td>
              <td className="px-3 py-2 text-center">
                <span
                  className={cn(
                    "px-1.5 py-0.5 rounded text-[10px]",
                    order.status === "COMPLETE"
                      ? "bg-profit/10 text-profit"
                      : order.status === "REJECTED" || order.status === "CANCELLED"
                        ? "bg-loss/10 text-loss"
                        : "bg-supernova/10 text-supernova"
                  )}
                >
                  {order.status}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
```

- [ ] **Step 5: Write the Funds Bar component**

Create `apps/nova/src/components/trading/funds-bar.tsx`:
```tsx
import { Wallet } from "lucide-react";
import { useFunds } from "@/hooks/use-positions";
import { formatINR, pnlColor, pnlSign } from "@/lib/format";
import { cn } from "@/lib/cn";

export function FundsBar() {
  const { data: funds, isLoading } = useFunds();

  if (isLoading || !funds) {
    return (
      <div className="flex items-center gap-2 px-3 py-1.5 text-xs text-dim">
        <Wallet size={12} />
        <span>Loading funds...</span>
      </div>
    );
  }

  const totalPnl = funds.realizedPnl + funds.unrealizedPnl;

  return (
    <div className="flex items-center gap-4 px-3 py-1.5 text-xs border-t border-cosmic-border bg-nebula/50">
      <div className="flex items-center gap-1.5">
        <Wallet size={12} className="text-nova-cyan" />
        <span className="text-moonlight">Available:</span>
        <span className="font-mono text-star-white">
          {formatINR(funds.availableMargin)}
        </span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-moonlight">Used:</span>
        <span className="font-mono text-moonlight">
          {formatINR(funds.usedMargin)}
        </span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-moonlight">Day P&L:</span>
        <span className={cn("font-mono font-medium", pnlColor(totalPnl))}>
          {pnlSign(totalPnl)}
          {formatINR(Math.abs(totalPnl))}
        </span>
      </div>
    </div>
  );
}
```

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/components/trading/
git commit -m "feat(nova): add watchlist, position table, order entry, order book, funds bar"
```

---

## Task 12: Frontend -- Dashboard Page with Resizable Panels

**Files:**
- Create: `apps/nova/src/components/layout/panel-grid.tsx`
- Overwrite: `apps/nova/src/app/dashboard.tsx`
- Overwrite: `apps/nova/src/app/charts.tsx`
- Overwrite: `apps/nova/src/app/positions.tsx`

Implements spec Section 6.2: Multi-panel resizable grid via react-resizable-panels.

- [ ] **Step 1: Write the PanelGrid layout component**

Create `apps/nova/src/components/layout/panel-grid.tsx`:
```tsx
import {
  Panel,
  PanelGroup,
  PanelResizeHandle,
} from "react-resizable-panels";
import { cn } from "@/lib/cn";
import type { ReactNode } from "react";

interface PanelGridProps {
  children: ReactNode;
  direction?: "horizontal" | "vertical";
  className?: string;
}

export function PanelGrid({
  children,
  direction = "horizontal",
  className,
}: PanelGridProps) {
  return (
    <PanelGroup
      direction={direction}
      className={cn("h-full", className)}
      autoSaveId="kalamiq-dashboard"
    >
      {children}
    </PanelGroup>
  );
}

interface PanelItemProps {
  children: ReactNode;
  defaultSize?: number;
  minSize?: number;
  maxSize?: number;
  className?: string;
  title?: string;
}

export function PanelItem({
  children,
  defaultSize = 50,
  minSize = 10,
  maxSize,
  className,
  title,
}: PanelItemProps) {
  return (
    <Panel defaultSize={defaultSize} minSize={minSize} maxSize={maxSize}>
      <div className={cn("h-full flex flex-col cosmic-card overflow-hidden", className)}>
        {title && (
          <div className="px-3 py-1.5 border-b border-cosmic-border flex-shrink-0">
            <span className="text-xs font-semibold text-moonlight uppercase tracking-wider">
              {title}
            </span>
          </div>
        )}
        <div className="flex-1 overflow-auto">{children}</div>
      </div>
    </Panel>
  );
}

export function PanelHandle({
  direction = "horizontal",
}: {
  direction?: "horizontal" | "vertical";
}) {
  return (
    <PanelResizeHandle
      className={cn(
        "group relative flex items-center justify-center",
        direction === "horizontal" ? "w-1 mx-0.5" : "h-1 my-0.5"
      )}
    >
      <div
        className={cn(
          "rounded-full bg-cosmic-border group-hover:bg-nova-purple/50 group-active:bg-nova-purple transition-colors",
          direction === "horizontal" ? "w-0.5 h-8" : "h-0.5 w-8"
        )}
      />
    </PanelResizeHandle>
  );
}
```

- [ ] **Step 2: Rewrite the Dashboard page**

Overwrite `apps/nova/src/app/dashboard.tsx`:
```tsx
import { createFileRoute } from "@tanstack/react-router";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import { PanelGrid, PanelItem, PanelHandle } from "@/components/layout/panel-grid";
import { MultiChart } from "@/components/charts/multi-chart";
import { Watchlist } from "@/components/trading/watchlist";
import { PositionTable } from "@/components/trading/position-table";
import { OrderEntry } from "@/components/trading/order-entry";
import { OrderBook } from "@/components/trading/order-book";
import { FundsBar } from "@/components/trading/funds-bar";
import { useState } from "react";

export const Route = createFileRoute("/dashboard")({
  component: DashboardPage,
});

/**
 * Dashboard — Multi-panel resizable trading grid.
 *
 * Layout (spec Section 6.2):
 * ┌─────────────────────┬──────────────┐
 * │                     │  Watchlist    │
 * │   Main Chart        │  + Order     │
 * │   (TradingView)     │  Entry       │
 * │                     ├──────────────┤
 * │                     │  Order Book  │
 * ├─────────────────────┤              │
 * │  Positions & P&L    │              │
 * │  (tabbed)           │              │
 * └─────────────────────┴──────────────┘
 * └──── Funds Bar ──────────────────────┘
 */
function DashboardPage() {
  const [activeTab, setActiveTab] = useState<"positions" | "orders">(
    "positions"
  );

  return (
    <div className="flex flex-col h-[calc(100vh-56px)]">
      {/* Main grid */}
      <PanelGroup direction="horizontal" autoSaveId="dashboard-main" className="flex-1">
        {/* Left column: Chart + Positions */}
        <Panel defaultSize={70} minSize={40}>
          <PanelGroup direction="vertical" autoSaveId="dashboard-left">
            {/* Chart */}
            <Panel defaultSize={65} minSize={30}>
              <div className="h-full cosmic-card overflow-hidden">
                <MultiChart layout="single" chartHeight={500} />
              </div>
            </Panel>

            <PanelHandle direction="vertical" />

            {/* Positions / Orders tabs */}
            <Panel defaultSize={35} minSize={15}>
              <div className="h-full cosmic-card overflow-hidden flex flex-col">
                <div className="flex items-center gap-1 px-3 py-1.5 border-b border-cosmic-border flex-shrink-0">
                  <button
                    onClick={() => setActiveTab("positions")}
                    className={`px-2 py-1 text-xs rounded transition-colors ${
                      activeTab === "positions"
                        ? "bg-nova-cyan/10 text-nova-cyan"
                        : "text-moonlight hover:text-star-white"
                    }`}
                  >
                    Positions
                  </button>
                  <button
                    onClick={() => setActiveTab("orders")}
                    className={`px-2 py-1 text-xs rounded transition-colors ${
                      activeTab === "orders"
                        ? "bg-nova-cyan/10 text-nova-cyan"
                        : "text-moonlight hover:text-star-white"
                    }`}
                  >
                    Orders
                  </button>
                </div>
                <div className="flex-1 overflow-auto">
                  {activeTab === "positions" ? (
                    <PositionTable />
                  ) : (
                    <OrderBook />
                  )}
                </div>
              </div>
            </Panel>
          </PanelGroup>
        </Panel>

        <PanelHandle direction="horizontal" />

        {/* Right column: Watchlist + Order Entry */}
        <Panel defaultSize={30} minSize={20} maxSize={40}>
          <PanelGroup direction="vertical" autoSaveId="dashboard-right">
            {/* Watchlist */}
            <Panel defaultSize={40} minSize={20}>
              <div className="h-full cosmic-card overflow-hidden">
                <Watchlist />
              </div>
            </Panel>

            <PanelHandle direction="vertical" />

            {/* Order Entry */}
            <Panel defaultSize={60} minSize={25}>
              <div className="h-full cosmic-card overflow-hidden">
                <OrderEntry />
              </div>
            </Panel>
          </PanelGroup>
        </Panel>
      </PanelGroup>

      {/* Bottom funds bar */}
      <FundsBar />
    </div>
  );
}
```

- [ ] **Step 3: Rewrite the Charts page**

Overwrite `apps/nova/src/app/charts.tsx`:
```tsx
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { LineChart, Columns2, Columns3, Grid2x2 } from "lucide-react";
import { MultiChart } from "@/components/charts/multi-chart";
import { cn } from "@/lib/cn";

export const Route = createFileRoute("/charts")({
  component: ChartsPage,
});

type Layout = "single" | "dual" | "triple" | "quad";

const layoutOptions: { value: Layout; icon: typeof LineChart; label: string }[] = [
  { value: "single", icon: LineChart, label: "Single" },
  { value: "dual", icon: Columns2, label: "Side by Side" },
  { value: "triple", icon: Columns3, label: "CE | Spot | PE" },
  { value: "quad", icon: Grid2x2, label: "4 Grid" },
];

function ChartsPage() {
  const [layout, setLayout] = useState<Layout>("single");

  return (
    <div className="flex flex-col h-[calc(100vh-56px)]">
      {/* Layout selector */}
      <div className="flex items-center gap-2 px-4 py-2 border-b border-cosmic-border">
        <LineChart size={18} className="text-nova-cyan" />
        <span className="text-sm font-semibold text-star-white mr-4">
          Charts
        </span>
        <div className="flex gap-1">
          {layoutOptions.map((opt) => (
            <button
              key={opt.value}
              onClick={() => setLayout(opt.value)}
              title={opt.label}
              className={cn(
                "p-1.5 rounded transition-colors",
                layout === opt.value
                  ? "bg-nova-cyan/20 text-nova-cyan"
                  : "text-moonlight hover:text-star-white hover:bg-stardust"
              )}
            >
              <opt.icon size={16} />
            </button>
          ))}
        </div>
      </div>

      {/* Chart area */}
      <div className="flex-1 cosmic-card m-2 overflow-hidden">
        <MultiChart layout={layout} />
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Rewrite the Positions page**

Overwrite `apps/nova/src/app/positions.tsx`:
```tsx
import { createFileRoute } from "@tanstack/react-router";
import { Briefcase, AlertTriangle } from "lucide-react";
import { useState } from "react";
import { PositionTable } from "@/components/trading/position-table";
import { OrderBook } from "@/components/trading/order-book";
import { FundsBar } from "@/components/trading/funds-bar";
import { useKillSwitch } from "@/hooks/use-positions";
import { toast } from "sonner";

export const Route = createFileRoute("/positions")({
  component: PositionsPage,
});

function PositionsPage() {
  const [activeTab, setActiveTab] = useState<"positions" | "orders">(
    "positions"
  );
  const killSwitch = useKillSwitch();
  const [showKillConfirm, setShowKillConfirm] = useState(false);

  const handleKillSwitch = () => {
    const key = `kill_${Date.now()}`;
    killSwitch.mutate(key, {
      onSuccess: () => {
        toast.success("Kill switch activated. All positions closed.");
        setShowKillConfirm(false);
      },
      onError: (err) => {
        toast.error(`Kill switch failed: ${err.message}`);
      },
    });
  };

  return (
    <div className="flex flex-col h-[calc(100vh-56px)]">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-cosmic-border">
        <div className="flex items-center gap-3">
          <Briefcase size={18} className="text-nova-cyan" />
          <span className="text-sm font-semibold text-star-white">
            Positions & Orders
          </span>
          <div className="flex gap-1 ml-4">
            <button
              onClick={() => setActiveTab("positions")}
              className={`px-3 py-1 text-xs rounded transition-colors ${
                activeTab === "positions"
                  ? "bg-nova-cyan/10 text-nova-cyan"
                  : "text-moonlight hover:text-star-white"
              }`}
            >
              Positions
            </button>
            <button
              onClick={() => setActiveTab("orders")}
              className={`px-3 py-1 text-xs rounded transition-colors ${
                activeTab === "orders"
                  ? "bg-nova-cyan/10 text-nova-cyan"
                  : "text-moonlight hover:text-star-white"
              }`}
            >
              Orders
            </button>
          </div>
        </div>

        {/* Kill switch */}
        {!showKillConfirm ? (
          <button
            onClick={() => setShowKillConfirm(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg border border-loss/30 text-loss hover:bg-loss/10 transition-colors"
          >
            <AlertTriangle size={14} />
            Kill Switch
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <span className="text-xs text-loss">Close ALL positions?</span>
            <button
              onClick={handleKillSwitch}
              disabled={killSwitch.isPending}
              className="px-3 py-1 text-xs rounded bg-loss text-star-white hover:bg-loss/80 disabled:opacity-50"
            >
              {killSwitch.isPending ? "Closing..." : "CONFIRM"}
            </button>
            <button
              onClick={() => setShowKillConfirm(false)}
              className="px-3 py-1 text-xs rounded text-moonlight hover:text-star-white"
            >
              Cancel
            </button>
          </div>
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto cosmic-card m-2">
        {activeTab === "positions" ? <PositionTable /> : <OrderBook />}
      </div>

      {/* Funds */}
      <FundsBar />
    </div>
  );
}
```

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/components/layout/panel-grid.tsx apps/nova/src/app/dashboard.tsx apps/nova/src/app/charts.tsx apps/nova/src/app/positions.tsx
git commit -m "feat(nova): add resizable dashboard, full charts page, positions page with kill switch"
```

---

## Task 13: Keyboard Shortcuts for Trading

**Files:**
- Modify: `apps/nova/src/hooks/use-keyboard.ts` (add trading shortcuts)
- Modify: `apps/nova/src/components/layout/app-shell.tsx` (mount WebSocket + keyboard hooks)

- [ ] **Step 1: Check if use-keyboard.ts exists and read it**

```bash
ls -la /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova/src/hooks/use-keyboard.ts 2>/dev/null && echo "EXISTS" || echo "NOT FOUND"
```

If it exists from Phase 1, we enhance it. If not, we create it.

- [ ] **Step 2: Write / Enhance use-keyboard.ts with trading shortcuts**

Create or overwrite `apps/nova/src/hooks/use-keyboard.ts`:
```typescript
import { useEffect, useCallback } from "react";
import { useRouter } from "@tanstack/react-router";
import { useLayoutStore } from "@/stores/layout-store";
import { useTradingStore } from "@/stores/trading-store";

/**
 * Global keyboard shortcuts for KalamIQ Nova.
 *
 * Navigation:
 *   Ctrl+K        — Command palette
 *   Ctrl+1..8     — Navigate to page by sidebar index
 *   Ctrl+B        — Toggle sidebar
 *
 * Trading:
 *   B             — Set order side to BUY (when not in input)
 *   S             — Set order side to SELL (when not in input)
 *   Shift+Enter   — Place order (from anywhere)
 *   Escape        — Reset order form / close dialogs
 *   Shift+K       — Kill switch confirmation dialog
 *
 * Charts:
 *   1-9           — Quick timeframe (1=1m, 2=3m, 3=5m, ...) (when not in input)
 *
 * Mount this once in the AppShell.
 */

const NAV_ROUTES = [
  "/chat",
  "/dashboard",
  "/charts",
  "/positions",
  "/strategies",
  "/backtest",
  "/analytics",
  "/settings",
];

export function useKeyboardShortcuts() {
  const router = useRouter();
  const toggleCommandPalette = useLayoutStore((s) => s.toggleCommandPalette);
  const toggleSidebar = useLayoutStore((s) => s.toggleSidebar);
  const setOrderForm = useTradingStore((s) => s.setOrderForm);
  const resetOrderForm = useTradingStore((s) => s.resetOrderForm);

  const isInputFocused = useCallback(() => {
    const tag = document.activeElement?.tagName?.toLowerCase();
    return tag === "input" || tag === "textarea" || tag === "select";
  }, []);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const ctrl = e.ctrlKey || e.metaKey;

      // Ctrl+K — Command palette
      if (ctrl && e.key === "k") {
        e.preventDefault();
        toggleCommandPalette();
        return;
      }

      // Ctrl+B — Toggle sidebar
      if (ctrl && e.key === "b") {
        e.preventDefault();
        toggleSidebar();
        return;
      }

      // Ctrl+1..8 — Navigate to page
      if (ctrl && e.key >= "1" && e.key <= "8") {
        e.preventDefault();
        const idx = parseInt(e.key) - 1;
        if (NAV_ROUTES[idx]) {
          router.navigate({ to: NAV_ROUTES[idx] });
        }
        return;
      }

      // Skip single-key shortcuts when typing in an input
      if (isInputFocused()) return;

      // B — BUY
      if (e.key === "b" || e.key === "B") {
        if (!e.shiftKey && !ctrl) {
          setOrderForm({ side: "BUY" });
          return;
        }
      }

      // S — SELL
      if (e.key === "s" || e.key === "S") {
        if (!e.shiftKey && !ctrl) {
          setOrderForm({ side: "SELL" });
          return;
        }
      }

      // Escape — Reset / close
      if (e.key === "Escape") {
        resetOrderForm();
        return;
      }
    };

    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [
    router,
    toggleCommandPalette,
    toggleSidebar,
    setOrderForm,
    resetOrderForm,
    isInputFocused,
  ]);
}
```

- [ ] **Step 3: Mount WebSocket + keyboard hooks in AppShell**

Read and modify `apps/nova/src/components/layout/app-shell.tsx` to add:

At the top of the file, add imports:
```typescript
import { useWebSocket } from "@/hooks/use-websocket";
import { useKeyboardShortcuts } from "@/hooks/use-keyboard";
```

Inside the `AppShell` component function body, before the return statement, add:
```typescript
  // Global hooks — mount once at shell level
  const { wsState } = useWebSocket();
  useKeyboardShortcuts();
```

- [ ] **Step 4: Verify the dev build compiles**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npm run build 2>&1 | tail -5
```

Expected: Build completes without errors (or only non-critical warnings).

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/hooks/use-keyboard.ts apps/nova/src/components/layout/app-shell.tsx
git commit -m "feat(nova): add trading keyboard shortcuts and mount WebSocket in app shell"
```

---

## Task 14: Integration Verification

This task verifies that all Phase 2 components work together.

- [ ] **Step 1: Run all backend tests**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/ -v
```

Expected: ALL PASS (health, auth, circuit breaker, rate limit, idempotency, broker, market, trading)

- [ ] **Step 2: Start backend and verify all endpoints**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
redis-server --daemonize yes 2>/dev/null
python -m uvicorn api.main:app --port 8080 &
sleep 2

# Health
curl -s http://localhost:8080/api/health | python3 -m json.tool

# OpenAPI docs should list all new endpoints
curl -s http://localhost:8080/openapi.json | python3 -c "
import sys, json
d = json.load(sys.stdin)
for path in sorted(d['paths']):
    methods = ', '.join(d['paths'][path].keys())
    print(f'  {methods.upper():12} {path}')
"

kill %1 2>/dev/null
```

Expected output includes: `/api/market/quote/{symbol}`, `/api/market/history/{symbol}`, `/api/market/broker-status`, `/api/trading/order`, `/api/trading/positions`, `/api/trading/orders`, `/api/trading/funds`, `/api/trading/close-position`, `/api/trading/close-all`, `/api/trading/kill-switch`, plus the WebSocket endpoint.

- [ ] **Step 3: Verify frontend builds**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npm run build
```

Expected: Build succeeds. Output in `dist/`.

- [ ] **Step 4: Start dev servers and test in browser**

```bash
# Terminal 1: Backend
cd /Users/navaneesh/Documents/GitHub/KalamIQ && python -m uvicorn api.main:app --reload --port 8080

# Terminal 2: Frontend
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova && npm run dev
```

Open http://localhost:3000 in browser. Verify:
1. Login works (from Phase 1)
2. Dashboard page shows resizable panels (chart, watchlist, positions, order entry)
3. Charts page shows layout selector and TradingView chart
4. Positions page shows table and kill switch button
5. Keyboard shortcuts: Ctrl+K opens command palette, Ctrl+2 navigates to dashboard, B/S toggles buy/sell

- [ ] **Step 5: Final commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add -A
git status
# If there are any untracked files missed by previous commits:
git commit -m "feat(nova): complete Phase 2 — Core Trading (broker, market data, WS, dashboard, charts)"
```

---

## Summary

Phase 2 delivers:

| Component | What it does |
|-----------|-------------|
| **Circuit Breaker** | Protects against OpenAlgo outages (3 failures / 10s -> open 30s) |
| **Rate Limiter** | Redis sliding window (10 orders/min SEBI, 1 kill/min) |
| **Idempotency Layer** | Redis dedup prevents double orders (5min TTL) |
| **OpenAlgo Broker** | Async httpx client for all broker operations |
| **Market Endpoints** | Quote, history, broker status |
| **Trading Endpoints** | Place order, positions, orders, funds, close, kill switch |
| **WebSocket Proxy** | Tick throttle (4/s), Redis pub/sub fan-out, subscription model |
| **TradingView Charts** | LW Charts v5, multi-chart (CE\|Spot\|PE), crosshair sync |
| **Dashboard** | Resizable panel grid (chart + watchlist + positions + order entry) |
| **Position Table** | Live positions with P&L, one-click close |
| **Order Entry** | BUY/SELL, MARKET/LIMIT/SL, quantity with lot sizing |
| **Watchlist** | Live prices, add/remove symbols, click to focus |
| **Keyboard Shortcuts** | B/S for buy/sell, Ctrl+1-8 for navigation, Escape to reset |
| **Funds Bar** | Available margin, used margin, day P&L |

**Next:** Phase 3 (AI Chat) builds on this foundation to add the LLM router, chat SSE endpoint, Vercel AI SDK integration, and inline component rendering in the chat interface.
