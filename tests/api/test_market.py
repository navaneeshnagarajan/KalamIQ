from unittest.mock import AsyncMock, patch

import pytest


@pytest.fixture(autouse=True)
def mock_broker():
    """Mock the broker singleton for all market tests."""
    mock = AsyncMock()
    mock.get_quotes = AsyncMock(
        return_value={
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
        }
    )
    mock.get_history = AsyncMock(
        return_value={
            "status": "success",
            "data": [
                {"time": 1711350600, "open": 24800, "high": 24850, "low": 24780, "close": 24840, "volume": 500000},
                {"time": 1711350900, "open": 24840, "high": 24880, "low": 24830, "close": 24870, "volume": 450000},
            ],
        }
    )
    mock.circuit_state = "closed"
    with patch("api.routers.market.get_broker", return_value=mock):
        yield mock


@pytest.mark.asyncio
async def test_get_quote(authed_client):
    response = await authed_client.get("/api/market/quote/NIFTY")
    assert response.status_code == 200
    data = response.json()
    assert data["symbol"] == "NIFTY"
    assert data["ltp"] == 24850.50


@pytest.mark.asyncio
async def test_get_history(authed_client):
    response = await authed_client.get("/api/market/history/NIFTY?interval=5m")
    assert response.status_code == 200
    data = response.json()
    assert len(data["candles"]) == 2


@pytest.mark.asyncio
async def test_broker_health(authed_client):
    response = await authed_client.get("/api/market/broker-status")
    assert response.status_code == 200
    data = response.json()
    assert data["circuit_state"] == "closed"
