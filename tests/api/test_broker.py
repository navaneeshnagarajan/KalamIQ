from unittest.mock import AsyncMock, MagicMock, patch

import pytest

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
    broker._client.post = AsyncMock(return_value=mock_response)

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
    broker._client.post = AsyncMock(return_value=mock_response)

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
    broker._client.post = AsyncMock(side_effect=ConnectionError("refused"))
    # Use a short window for testing
    broker._circuit_breaker.failure_threshold = 3
    broker._circuit_breaker.recovery_timeout = 0.5
    broker._circuit_breaker.window = 10.0

    for _ in range(3):
        with pytest.raises(ConnectionError):
            await broker.get_positions()

    with pytest.raises(CircuitOpenError):
        await broker.get_positions()
