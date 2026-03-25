import pytest
import time
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_rate_limiter_allows_within_limit():
    from api.core.rate_limit import check_rate_limit

    # pipeline() is synchronous in redis.asyncio — use MagicMock for redis
    mock_redis = MagicMock()
    mock_pipe = AsyncMock()
    # execute() returns: [zremrangebyscore, zadd, zcard, expire] -> count=1
    mock_pipe.execute = AsyncMock(return_value=[0, 1, 1, True])
    mock_redis.pipeline.return_value = mock_pipe
    mock_pipe.zremrangebyscore = MagicMock(return_value=mock_pipe)
    mock_pipe.zadd = MagicMock(return_value=mock_pipe)
    mock_pipe.zcard = MagicMock(return_value=mock_pipe)
    mock_pipe.expire = MagicMock(return_value=mock_pipe)

    # Should not raise — count=1 <= limit=10
    allowed, count = await check_rate_limit(
        mock_redis, key="test:order", limit=10, window_seconds=60
    )
    assert allowed is True


@pytest.mark.asyncio
async def test_rate_limiter_rejects_over_limit():
    from api.core.rate_limit import check_rate_limit

    mock_redis = MagicMock()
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
