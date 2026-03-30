"""
Async base strategy class for KalamIQ Nova.

Replaces the old synchronous thetakine/base.py with:
- async/await throughout
- Uses OpenAlgoBroker (async httpx) from Phase 2
- Runs as asyncio task managed by StrategyManager
- Emits status updates via callbacks

All strategies inherit from AsyncBaseStrategy and implement:
    async entry(dt, spot, chain)
    async adjust(dt, spot, chain)
    async exit(dt, spot, chain)
"""

import asyncio
import functools
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from api.models.strategy import (
    StrategyConfigBase,
    StrategyState,
    TradingMode,
)
from api.services.broker.openalgo import OpenAlgoBroker
from api.services.broker.symbols import build_option_symbol
from api.services.broker.symbols import get_atm_strike as _symbols_get_atm_strike

IST = ZoneInfo("Asia/Kolkata")

logger = logging.getLogger("kalamiq.strategies")


@functools.cache
def _nse_holidays(year: int) -> set[date]:
    """Fetch NSE trading holidays for a given year using jugaad-data.

    Falls back to an empty set if jugaad-data is unavailable.
    """
    try:
        import pandas as pd
        from jugaad_data.nse import NSELive

        nse = NSELive()
        holidays_raw = nse.holiday_list()
        cm_holidays = holidays_raw.get("CM", []) if isinstance(holidays_raw, dict) else holidays_raw
        dates: set[date] = set()
        for h in cm_holidays:
            try:
                d = pd.to_datetime(h.get("tradingDate", h.get("date", ""))).date()
                if d.year == year:
                    dates.add(d)
            except Exception:
                continue
        return dates
    except Exception as e:
        logger.warning("Could not fetch NSE holidays: %s -- assuming none", e)
        return set()


def is_trading_day(d: date) -> bool:
    """Return True if d is a weekday and not an NSE holiday."""
    if d.weekday() >= 5:
        return False
    return d not in _nse_holidays(d.year)


@dataclass
class Trade:
    """Record of a single leg entry or exit."""

    timestamp: datetime
    symbol: str
    action: str
    quantity: int
    price: float
    order_id: str = ""
    tag: str = ""


# Type alias for status update callback
StatusCallback = None  # Will be set by manager


class AsyncBaseStrategy(ABC):
    """Abstract base for all Nova async strategies.

    Subclasses must implement:
        async entry(dt, spot, chain)
        async adjust(dt, spot, chain)
        async exit(dt, spot, chain)
    """

    def __init__(
        self,
        config: StrategyConfigBase,
        broker: OpenAlgoBroker,
        strategy_tag: str = "Nova",
    ):
        self.cfg = config
        self.broker = broker
        self.strategy_tag = strategy_tag
        self.trades: list[Trade] = []
        self.rolls_today: int = 0
        self.pnl: float = 0.0
        self.state: StrategyState = StrategyState.IDLE
        self.mode: TradingMode = TradingMode.SEMI_AUTO
        self.error_message: str | None = None
        self._cancel_event = asyncio.Event()
        self._on_status_change: list = []

    # ── Status notification ──────────────────────────────────────────

    def add_status_listener(self, callback) -> None:
        """Register a callback for status changes."""
        self._on_status_change.append(callback)

    async def _notify_status(self) -> None:
        """Notify all listeners of a status change."""
        for cb in self._on_status_change:
            try:
                if asyncio.iscoroutinefunction(cb):
                    await cb(self)
                else:
                    cb(self)
            except Exception as e:
                logger.warning("Status callback error: %s", e)

    async def _set_state(self, state: StrategyState, error: str | None = None) -> None:
        self.state = state
        self.error_message = error
        await self._notify_status()

    # ── Broker helpers ───────────────────────────────────────────────

    async def place_order(
        self,
        symbol: str,
        action: str,
        quantity: int,
        position_size: int,
    ) -> dict:
        """Place a smart order via OpenAlgoBroker and record the trade."""
        resp = await self.broker.place_smart_order(
            symbol=symbol,
            exchange=self.cfg.exchange,
            side=action,
            quantity=quantity,
            position_size=position_size,
            product_type=self.cfg.product_type,
        )
        logger.info(
            "Order %s %s %d x %s -> %s",
            action,
            symbol,
            quantity,
            self.strategy_tag,
            resp,
        )
        self.trades.append(
            Trade(
                timestamp=datetime.now(IST),
                symbol=symbol,
                action=action,
                quantity=quantity,
                price=0.0,
                order_id=str(resp.get("data", {}).get("orderid", "")),
                tag=self.strategy_tag,
            )
        )
        return resp

    async def close_all(self) -> None:
        """Close only positions opened by THIS strategy (not other strategies' positions)."""
        try:
            # Track symbols this strategy traded
            traded_symbols = {t.symbol for t in self.trades}
            if not traded_symbols:
                return
            positions = await self.broker.get_positions()
            for pos in positions:
                if pos.get("quantity", 0) != 0 and pos.get("symbol") in traded_symbols:
                    await self.broker.close_position(
                        symbol=pos["symbol"],
                        exchange=pos.get("exchange", "NSE"),
                        product_type=pos.get("product", self.cfg.product_type),
                    )
            logger.info("Closed strategy positions for %s: %s", self.strategy_tag, traded_symbols)
        except Exception as e:
            logger.error("Failed to close positions: %s", e)

    async def get_spot_price(self) -> float:
        """Fetch current spot LTP for the underlying index."""
        exchange = "NSE_INDEX" if self.cfg.symbol in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX") else "NSE"
        resp = await self.broker.get_quotes(self.cfg.symbol, exchange)
        return float(resp.get("ltp", 0))

    def get_atm_strike(self, spot: float) -> float:
        """Round spot to nearest strike interval based on the configured symbol.

        Delegates to the symbols utility which handles all NSE intervals
        (NIFTY=50, BANKNIFTY=100, FINNIFTY=50, SENSEX=100, MIDCPNIFTY=25, etc.).
        """
        return _symbols_get_atm_strike(spot, self.cfg.symbol)

    def build_symbol(
        self,
        strike: float,
        opt_type: str,
        weekly: bool = True,
    ) -> str:
        """Build a valid NSE option symbol for the strategy's underlying.

        Format: {SYMBOL}{DDMMMYY}{STRIKE}{CE/PE}
        Example: NIFTY28MAR2624800CE

        Args:
            strike: Strike price (will be converted to int).
            opt_type: "CE" or "PE".
            weekly: If True, use the nearest weekly expiry (default).
                    Pass False to use monthly expiry.

        Returns:
            Valid NSE option symbol string.
        """
        return build_option_symbol(
            underlying=self.cfg.symbol,
            strike=strike,
            option_type=opt_type,
            expiry=None,
            weekly=weekly,
        )

    @staticmethod
    def now_ist() -> datetime:
        return datetime.now(IST)

    # ── Abstract interface ───────────────────────────────────────────

    @abstractmethod
    async def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Open initial positions. Called once at entry_time."""
        ...

    @abstractmethod
    async def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Mid-session adjustment. Called every poll interval."""
        ...

    @abstractmethod
    async def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Close all positions. Called at exit_time or on risk breach."""
        ...

    # ── Main execution loop ──────────────────────────────────────────

    def request_stop(self) -> None:
        """Signal the strategy to stop at next check."""
        self._cancel_event.set()

    async def run_session(self, poll_interval_sec: float = 5.0) -> None:
        """Main async trading loop for one session.

        Replaces the old synchronous run_live().
        """
        today = self.now_ist().date()

        if not is_trading_day(today):
            logger.info("Not a trading day (%s) -- skipping.", today)
            return

        logger.info(
            "=== %s session starting for %s ===",
            type(self).__name__,
            today,
        )
        self.rolls_today = 0
        self.trades = []
        entered = False
        self._cancel_event.clear()
        await self._set_state(StrategyState.RUNNING)

        entry_time = self.cfg.get_entry_time()
        exit_time = self.cfg.get_exit_time()

        try:
            while not self._cancel_event.is_set():
                now = self.now_ist()
                t = now.time()

                # Past exit time -- force close
                if t >= exit_time:
                    if entered:
                        spot = await self.get_spot_price()
                        await self.exit(now, spot, None)
                        logger.info("Exit time reached. Session complete.")
                    break

                # Entry window
                if not entered and t >= entry_time:
                    spot = await self.get_spot_price()
                    await self.entry(now, spot, None)
                    entered = True
                    logger.info("Entry complete at spot=%.2f", spot)

                # Adjustment ticks
                if entered:
                    spot = await self.get_spot_price()
                    await self.adjust(now, spot, None)

                # Async sleep with cancel check
                try:
                    await asyncio.wait_for(
                        self._cancel_event.wait(),
                        timeout=poll_interval_sec,
                    )
                    # If we get here, cancel was requested
                    break
                except TimeoutError:
                    # Normal: timeout means keep looping
                    pass

            # If cancelled mid-session, close positions
            if self._cancel_event.is_set() and entered:
                logger.warning("Strategy cancelled -- closing positions.")
                await self.close_all()

            await self._set_state(StrategyState.IDLE)

        except Exception as e:
            logger.exception("Unhandled error in %s", type(self).__name__)
            try:
                await self.close_all()
            except Exception:
                pass
            await self._set_state(StrategyState.ERROR, str(e))
            raise
