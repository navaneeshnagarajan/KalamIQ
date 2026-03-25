from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def mock_broker_and_redis():
    """Mock broker + Redis for all trading tests."""
    mock_broker = AsyncMock()
    mock_broker.place_smart_order = AsyncMock(
        return_value={
            "status": "success",
            "data": {"orderid": "ORD12345"},
        }
    )
    mock_broker.get_positions = AsyncMock(
        return_value=[
            {
                "symbol": "NIFTY28MAR2624800CE",
                "exchange": "NSE",
                "product": "MIS",
                "quantity": 75,
                "average_price": 120.5,
                "ltp": 135.0,
                "pnl": 1087.5,
            }
        ]
    )
    mock_broker.get_orders = AsyncMock(return_value=[])
    mock_broker.get_funds = AsyncMock(
        return_value={
            "availablecash": 500000.0,
            "collateral": 100000.0,
            "m2munrealized": -2500.0,
            "m2mrealized": 5000.0,
        }
    )
    mock_broker.close_position = AsyncMock(
        return_value={
            "status": "success",
            "data": {"orderid": "CLOSE123"},
        }
    )
    mock_broker.cancel_all_orders = AsyncMock(
        return_value={
            "status": "success",
        }
    )

    # redis.pipeline() is synchronous in redis.asyncio — use MagicMock
    mock_redis = MagicMock()
    mock_redis.get = AsyncMock(return_value=None)  # No cached idempotency
    mock_redis.set = AsyncMock(return_value=True)  # NX lock acquired
    mock_redis.setex = AsyncMock()
    mock_redis.delete = AsyncMock()  # Lock cleanup

    # Pipeline mock for rate limiter (returns count=1, well within limits)
    mock_pipe = AsyncMock()
    mock_pipe.execute = AsyncMock(return_value=[0, 1, 1, True])
    mock_pipe.zremrangebyscore = MagicMock(return_value=mock_pipe)
    mock_pipe.zadd = MagicMock(return_value=mock_pipe)
    mock_pipe.zcard = MagicMock(return_value=mock_pipe)
    mock_pipe.expire = MagicMock(return_value=mock_pipe)
    mock_redis.pipeline = MagicMock(return_value=mock_pipe)

    # Patch api.core.redis.get_redis_pool — this is what rate_limit._check calls
    with (
        patch("api.routers.trading.get_broker", return_value=mock_broker),
        patch("api.routers.trading.get_redis_pool", return_value=mock_redis),
        patch("api.core.redis.get_redis_pool", return_value=mock_redis),
    ):
        yield mock_broker, mock_redis


@pytest.mark.asyncio
async def test_place_order(authed_client):
    response = await authed_client.post(
        "/api/trading/order",
        json={
            "symbol": "NIFTY28MAR2624800CE",
            "exchange": "NSE",
            "side": "BUY",
            "quantity": 75,
            "order_type": "MARKET",
            "product_type": "MIS",
            "idempotency_key": "test-key-001-xxxxxxxxxxx",
        },
    )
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
    response = await authed_client.post(
        "/api/trading/close-position",
        json={
            "symbol": "NIFTY28MAR2624800CE",
            "exchange": "NSE",
            "product_type": "MIS",
            "idempotency_key": "close-key-001-xxxxxxxxxx",
        },
    )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_kill_switch_requires_confirmation(authed_client):
    response = await authed_client.post(
        "/api/trading/kill-switch",
        json={
            "confirm": False,
            "idempotency_key": "kill-key-001-xxxxxxxx",
        },
    )
    assert response.status_code == 400
