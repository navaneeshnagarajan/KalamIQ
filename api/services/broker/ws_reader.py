"""
OpenAlgo WebSocket reader (Phase 9C).

Connects to OpenAlgo v2 WebSocket feed, parses live ticks,
and forwards them to MarketDataProxy for fan-out to frontend clients.

Flow:
  OpenAlgo WS -> OpenAlgoWSReader -> MarketDataProxy.publish_tick()
              -> Redis pub/sub -> Frontend clients

Features:
- Auto-reconnect with exponential backoff (1s -> 2s -> 4s -> ... -> 30s max)
- Graceful shutdown via asyncio.Task cancellation
- Non-fatal: only starts if openalgo_api_key is configured
- Singleton with start_ws_reader() / stop_ws_reader() for lifespan hooks
"""

import asyncio
import json
import logging
from typing import Any

logger = logging.getLogger("kalamiq.broker.ws_reader")


class OpenAlgoWSReader:
    """Reads live market ticks from OpenAlgo WebSocket and publishes to MarketDataProxy."""

    def __init__(
        self,
        openalgo_host: str,
        api_key: str,
        symbols: list[str] | None = None,
    ) -> None:
        self.host = openalgo_host.rstrip("/")
        self.api_key = api_key
        self.symbols = symbols or ["NIFTY", "BANKNIFTY"]
        self._task: asyncio.Task | None = None
        self._stop = False

    async def start(self) -> None:
        """Start the WS reader as a background task."""
        self._stop = False
        self._task = asyncio.create_task(
            self._run(),
            name="openalgo-ws-reader",
        )
        logger.info("OpenAlgo WS reader started for symbols: %s", self.symbols)

    async def stop(self) -> None:
        """Stop the reader gracefully."""
        self._stop = True
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
        logger.info("OpenAlgo WS reader stopped")

    async def _run(self) -> None:
        """Main reconnect loop with exponential backoff."""
        backoff = 1
        max_backoff = 30

        while not self._stop:
            try:
                await self._connect_and_read()
                backoff = 1  # Reset on clean disconnect
            except asyncio.CancelledError:
                break
            except Exception as e:
                if self._stop:
                    break
                # Sanitize error to avoid leaking API key in logs
                sanitized = str(e).replace(self.api_key, "***") if self.api_key else str(e)
                logger.warning(
                    "WS reader disconnected: %s — reconnecting in %ds",
                    sanitized,
                    backoff,
                )
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, max_backoff)

    async def _connect_and_read(self) -> None:
        """Connect to OpenAlgo WS endpoint and stream ticks."""
        try:
            import websockets  # type: ignore[import-untyped]
        except ImportError:
            logger.warning(
                "websockets library not installed — OpenAlgo WS reader inactive. "
                "Install with: pip install 'websockets>=12.0'"
            )
            # Sleep so the reconnect loop doesn't spin at full speed
            await asyncio.sleep(60)
            return

        ws_url = self.host.replace("http://", "ws://").replace("https://", "wss://")
        ws_url = f"{ws_url}/ws/v1/marketdata?apikey={self.api_key}"

        async with websockets.connect(ws_url) as ws:
            logger.info("Connected to OpenAlgo WS: %s", ws_url.split("?")[0])

            # Subscribe to symbols
            subscribe_msg = json.dumps(
                {
                    "action": "subscribe",
                    "symbols": self.symbols,
                }
            )
            await ws.send(subscribe_msg)

            # Stream ticks until disconnect or stop signal
            async for message in ws:
                if self._stop:
                    break
                try:
                    tick: dict[str, Any] = json.loads(message)
                    await self._handle_tick(tick)
                except Exception as e:
                    logger.debug("Failed to parse tick: %s", e)

    async def _handle_tick(self, tick: dict[str, Any]) -> None:
        """Forward a parsed tick to MarketDataProxy."""
        try:
            from api.services.broker.websocket import get_market_proxy

            proxy = get_market_proxy()
            await proxy.publish_tick(tick)
        except Exception as e:
            logger.debug("Failed to publish tick: %s", e)


# ── Singleton ────────────────────────────────────────────────────────

_reader: OpenAlgoWSReader | None = None


async def start_ws_reader() -> None:
    """
    Start the OpenAlgo WS reader (call in FastAPI lifespan startup).

    No-op if openalgo_api_key is not configured — ensures the application
    starts cleanly even without a broker connection.
    """
    global _reader
    try:
        from api.core.config import get_settings

        settings = get_settings()
        if not settings.openalgo_api_key:
            logger.info("OpenAlgo API key not set — WS reader disabled")
            return
        _reader = OpenAlgoWSReader(
            openalgo_host=settings.openalgo_host,
            api_key=settings.openalgo_api_key,
        )
        await _reader.start()
    except Exception as e:
        logger.warning("WS reader start failed (non-fatal): %s", e)


async def stop_ws_reader() -> None:
    """Stop the WS reader (call in FastAPI lifespan shutdown)."""
    global _reader
    if _reader:
        await _reader.stop()
        _reader = None
