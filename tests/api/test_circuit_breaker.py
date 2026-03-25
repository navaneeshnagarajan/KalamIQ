import asyncio

import pytest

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
