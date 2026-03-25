"""
OpenAlgo REST client (async httpx) with circuit breaker.

All broker calls go through this service. Never call OpenAlgo directly.
Uses httpx for async HTTP, with circuit breaker for resilience.

Spec ref:
- Section 16 M5: Circuit breaker (3 failures / 10s -> open 30s)
- All broker calls through OpenAlgo REST API
- Use placesmartorder over placeorder (position-aware)
"""

from typing import Any

import httpx

from api.core.circuit_breaker import CircuitBreaker
from api.core.config import get_settings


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
