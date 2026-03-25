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

    # -------- Phase 7: Missing OpenAlgo endpoints --------

    async def place_order(
        self,
        symbol: str,
        exchange: str,
        side: str,
        quantity: int,
        order_type: str = "MARKET",
        product_type: str = "MIS",
        price: float = 0.0,
        trigger_price: float = 0.0,
    ) -> dict[str, Any]:
        """POST /api/v1/placeorder — raw order (no position awareness)."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/placeorder",
                json={
                    "apikey": self._api_key,
                    "strategy": "Nova",
                    "symbol": symbol,
                    "action": side,
                    "exchange": exchange,
                    "pricetype": order_type,
                    "product": product_type,
                    "quantity": str(quantity),
                    "price": str(price),
                    "trigger_price": str(trigger_price),
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def basket_order(self, orders: list[dict[str, Any]]) -> dict[str, Any]:
        """POST /api/v1/basketorder — multiple orders atomically.

        Critical for straddle/strangle CE+PE leg placement.

        Args:
            orders: List of order dicts, each with:
                symbol, exchange, action, quantity, pricetype, product,
                and optionally price, trigger_price, disclosed_quantity.
        """

        async def _call():
            # Ensure numeric values are strings per OpenAlgo API contract
            processed = []
            for order in orders:
                o = {}
                for k, v in order.items():
                    o[k] = str(v) if isinstance(v, (int, float)) else v
                processed.append(o)

            resp = await self._client.post(
                "/api/v1/basketorder",
                json={
                    "apikey": self._api_key,
                    "strategy": "Nova",
                    "orders": processed,
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def split_order(
        self,
        symbol: str,
        exchange: str,
        side: str,
        quantity: int,
        split_size: int,
        order_type: str = "MARKET",
        product_type: str = "MIS",
        price: float = 0.0,
        trigger_price: float = 0.0,
    ) -> dict[str, Any]:
        """POST /api/v1/splitorder — split large orders into smaller chunks."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/splitorder",
                json={
                    "apikey": self._api_key,
                    "strategy": "Nova",
                    "symbol": symbol,
                    "action": side,
                    "exchange": exchange,
                    "quantity": str(quantity),
                    "splitsize": str(split_size),
                    "pricetype": order_type,
                    "product": product_type,
                    "price": str(price),
                    "trigger_price": str(trigger_price),
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def modify_order(
        self,
        order_id: str,
        symbol: str,
        exchange: str,
        side: str,
        quantity: int,
        price: float,
        order_type: str = "LIMIT",
        product_type: str = "MIS",
        trigger_price: float = 0.0,
        disclosed_quantity: int = 0,
    ) -> dict[str, Any]:
        """POST /api/v1/modifyorder — modify an existing order."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/modifyorder",
                json={
                    "apikey": self._api_key,
                    "orderid": order_id,
                    "strategy": "Nova",
                    "symbol": symbol,
                    "action": side,
                    "exchange": exchange,
                    "pricetype": order_type,
                    "product": product_type,
                    "quantity": str(quantity),
                    "price": str(price),
                    "disclosed_quantity": str(disclosed_quantity),
                    "trigger_price": str(trigger_price),
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def cancel_order(self, order_id: str) -> dict[str, Any]:
        """POST /api/v1/cancelorder — cancel a specific order."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/cancelorder",
                json={
                    "apikey": self._api_key,
                    "orderid": order_id,
                    "strategy": "Nova",
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def get_order_status(self, order_id: str) -> dict[str, Any]:
        """POST /api/v1/orderstatus — get status of a specific order."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/orderstatus",
                json={
                    "apikey": self._api_key,
                    "orderid": order_id,
                    "strategy": "Nova",
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def get_open_position(
        self,
        symbol: str,
        exchange: str = "NSE",
        product_type: str = "MIS",
    ) -> dict[str, Any]:
        """POST /api/v1/openposition — get position for a specific symbol."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/openposition",
                json={
                    "apikey": self._api_key,
                    "strategy": "Nova",
                    "symbol": symbol,
                    "exchange": exchange,
                    "product": product_type,
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def get_tradebook(self) -> list[dict[str, Any]]:
        """POST /api/v1/tradebook — get all executed trades."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/tradebook",
                json={"apikey": self._api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == "success":
                return data.get("data", [])
            return data

        return await self._circuit_breaker.call(_call)

    async def get_holdings(self) -> dict[str, Any]:
        """POST /api/v1/holdings — get stock holdings."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/holdings",
                json={"apikey": self._api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == "success":
                return data.get("data", {})
            return data

        return await self._circuit_breaker.call(_call)

    async def get_depth(self, symbol: str, exchange: str = "NSE") -> dict[str, Any]:
        """POST /api/v1/depth — get market depth (Level 2 order book)."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/depth",
                json={
                    "apikey": self._api_key,
                    "symbol": symbol,
                    "exchange": exchange,
                },
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def get_intervals(self) -> dict[str, Any]:
        """POST /api/v1/intervals — get supported time intervals."""

        async def _call():
            resp = await self._client.post(
                "/api/v1/intervals",
                json={"apikey": self._api_key},
            )
            resp.raise_for_status()
            return resp.json()

        return await self._circuit_breaker.call(_call)

    async def get_accounts(self) -> dict[str, Any]:
        """GET /api/v1/accounts — get connected broker accounts."""

        async def _call():
            resp = await self._client.get(
                "/api/v1/accounts",
                params={"apikey": self._api_key},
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
