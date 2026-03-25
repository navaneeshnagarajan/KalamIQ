"""
Async Telegram alert service for semi-auto strategy approvals.

Sends strategy signals to Telegram with approve/reject options.
Used by StrategyManager when running in semi-auto mode.

Requires TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in settings.
"""

import logging
from datetime import datetime

import httpx

from api.core.config import get_settings
from api.services.strategies.base import IST

logger = logging.getLogger("kalamiq.alerts.telegram")


class TelegramAlertService:
    """Send trading alerts and signals via Telegram Bot API."""

    def __init__(self):
        settings = get_settings()
        self._bot_token = settings.telegram_bot_token
        self._chat_id = settings.telegram_chat_id
        self._enabled = bool(self._bot_token and self._chat_id)
        self._client = httpx.AsyncClient(timeout=10.0)

        if not self._enabled:
            logger.info("Telegram alerts disabled (no bot token or chat ID)")

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def close(self) -> None:
        await self._client.aclose()

    async def _send_message(
        self,
        text: str,
        parse_mode: str = "HTML",
        reply_markup: dict | None = None,
    ) -> dict | None:
        """Send a message via Telegram Bot API."""
        if not self._enabled:
            logger.debug("Telegram disabled, skipping message")
            return None

        url = f"https://api.telegram.org/bot{self._bot_token}/sendMessage"
        payload: dict = {
            "chat_id": self._chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup

        try:
            resp = await self._client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                logger.warning("Telegram API error: %s", data)
            return data
        except Exception as e:
            logger.error("Failed to send Telegram message: %s", e)
            return None

    # ── Strategy Alerts ──────────────────────────────────────────────

    async def send_signal_alert(
        self,
        strategy_name: str,
        action: str,
        symbol: str,
        side: str,
        quantity: int,
        confidence: float,
        reasoning: str,
    ) -> dict | None:
        """Send a semi-auto strategy signal for approval."""
        now = datetime.now(IST).strftime("%H:%M:%S")
        emoji = {"ENTRY": "🟢", "EXIT": "🔴", "ADJUST": "🟡", "HOLD": "⚪"}.get(action, "📊")

        text = (
            f"{emoji} <b>Strategy Signal</b>\n\n"
            f"<b>Strategy:</b> {strategy_name}\n"
            f"<b>Action:</b> {action}\n"
            f"<b>Symbol:</b> {symbol}\n"
            f"<b>Side:</b> {side} x {quantity}\n"
            f"<b>Confidence:</b> {confidence:.0%}\n"
            f"<b>Reasoning:</b> {reasoning}\n"
            f"<b>Time:</b> {now} IST\n\n"
            f"<i>Reply with /approve or /reject</i>"
        )

        return await self._send_message(text)

    async def send_strategy_started(self, strategy_name: str, mode: str) -> dict | None:
        """Notify that a strategy has started."""
        now = datetime.now(IST).strftime("%H:%M:%S")
        text = (
            f"🚀 <b>Strategy Started</b>\n\n"
            f"<b>{strategy_name}</b> in <b>{mode}</b> mode\n"
            f"<b>Time:</b> {now} IST"
        )
        return await self._send_message(text)

    async def send_strategy_stopped(self, strategy_name: str, pnl: float, trades: int) -> dict | None:
        """Notify that a strategy has stopped."""
        now = datetime.now(IST).strftime("%H:%M:%S")
        pnl_emoji = "📈" if pnl >= 0 else "📉"
        text = (
            f"🛑 <b>Strategy Stopped</b>\n\n"
            f"<b>{strategy_name}</b>\n"
            f"{pnl_emoji} <b>P&L:</b> ₹{pnl:,.2f}\n"
            f"<b>Trades:</b> {trades}\n"
            f"<b>Time:</b> {now} IST"
        )
        return await self._send_message(text)

    async def send_error_alert(self, strategy_name: str, error: str) -> dict | None:
        """Notify of a strategy error."""
        now = datetime.now(IST).strftime("%H:%M:%S")
        text = (
            f"⚠️ <b>Strategy Error</b>\n\n"
            f"<b>{strategy_name}</b>\n"
            f"<b>Error:</b> {error}\n"
            f"<b>Time:</b> {now} IST"
        )
        return await self._send_message(text)

    async def send_daily_summary(
        self,
        strategies: list[dict],
    ) -> dict | None:
        """Send end-of-day summary."""
        now = datetime.now(IST).strftime("%Y-%m-%d")
        total_pnl = sum(s.get("pnl", 0) for s in strategies)
        total_trades = sum(s.get("trades", 0) for s in strategies)

        lines = [f"📊 <b>Daily Summary — {now}</b>\n"]
        for s in strategies:
            pnl = s.get("pnl", 0)
            emoji = "✅" if pnl >= 0 else "❌"
            lines.append(f"{emoji} {s['name']}: ₹{pnl:,.2f} ({s.get('trades', 0)} trades)")

        pnl_emoji = "📈" if total_pnl >= 0 else "📉"
        lines.append(f"\n{pnl_emoji} <b>Total: ₹{total_pnl:,.2f} | {total_trades} trades</b>")

        return await self._send_message("\n".join(lines))


# ── Singleton ────────────────────────────────────────────────────────

_telegram_instance: TelegramAlertService | None = None


def get_telegram_service() -> TelegramAlertService:
    global _telegram_instance
    if _telegram_instance is None:
        _telegram_instance = TelegramAlertService()
    return _telegram_instance


async def shutdown_telegram() -> None:
    global _telegram_instance
    if _telegram_instance:
        await _telegram_instance.close()
        _telegram_instance = None
