import json
from unittest.mock import AsyncMock

import pytest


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
