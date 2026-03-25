"""
Opening Range Breakout Scalper (async).

Migrated from thetakine/orb_scalp.py to Nova async architecture.

ORB window: 9:15-9:30 AM, track high/low of first 15 minutes.
Entry:  first breakout -- spot > ORB high -> buy ATM CE; spot < ORB low -> buy ATM PE.
Target: 50% of ORB range on option premium.
SL:     option premium drops 30% from entry.
Exit:   forced at 2:30 PM (no overnight).
Only one entry per day (first breakout direction).
"""

import logging
from dataclasses import dataclass
from datetime import datetime

from api.models.strategy import ORBScalpConfig
from api.services.broker.openalgo import OpenAlgoBroker
from api.services.strategies.base import AsyncBaseStrategy

logger = logging.getLogger("kalamiq.strategies.orb_scalp")


@dataclass
class _ORBRange:
    """Captured ORB high/low for the day."""

    high: float = 0.0
    low: float = 0.0

    @property
    def range(self) -> float:
        return self.high - self.low

    @property
    def is_valid(self) -> bool:
        return self.high > 0 and self.low > 0 and self.high > self.low


@dataclass
class _LiveState:
    """Mutable state for one live session."""

    orb: _ORBRange | None = None
    direction: str = ""
    option_symbol: str = ""
    entry_premium: float = 0.0
    target_premium: float = 0.0
    sl_premium: float = 0.0
    is_entered: bool = False
    is_orb_captured: bool = False
    is_done: bool = False


class ORBScalpStrategy(AsyncBaseStrategy):
    """Opening Range Breakout -- buy ATM CE/PE on first ORB break."""

    def __init__(
        self,
        config: ORBScalpConfig | None = None,
        broker: OpenAlgoBroker | None = None,
    ):
        if config is None:
            config = ORBScalpConfig()
        if broker is None:
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
        super().__init__(config, broker, strategy_tag="ORBScalp")
        self._orb_cfg = config
        self._state = _LiveState()
        self._orb_spot_samples: list[float] = []

    # ── Helpers ──────────────────────────────────────────────────────

    def _fallback_symbol(self, strike: float, opt_type: str) -> str:
        return f"{self.cfg.symbol}{strike:.0f}{opt_type}"

    async def _get_option_premium(self, symbol: str) -> float:
        """Fetch current LTP for an option."""
        try:
            resp = await self.broker.get_quotes(symbol, self.cfg.exchange)
            return float(resp.get("ltp", 0))
        except Exception as e:
            logger.warning("Failed to get premium for %s: %s", symbol, e)
            return 0.0

    def _capture_orb_sample(self, spot: float) -> None:
        """Collect spot samples during the ORB window."""
        self._orb_spot_samples.append(spot)

    def _finalize_orb(self) -> _ORBRange:
        """Compute ORB high/low from collected samples."""
        if not self._orb_spot_samples:
            return _ORBRange()
        orb = _ORBRange(
            high=max(self._orb_spot_samples),
            low=min(self._orb_spot_samples),
        )
        logger.info(
            "ORB captured: high=%.2f, low=%.2f, range=%.2f",
            orb.high,
            orb.low,
            orb.range,
        )
        return orb

    async def _enter_breakout(self, spot: float, direction: str) -> None:
        """Enter a breakout trade -- buy ATM CE or PE."""
        atm = self.get_atm_strike(spot)
        opt_type = "CE" if direction == "LONG_CE" else "PE"
        sym = self._fallback_symbol(atm, opt_type)
        qty = self.cfg.lot_size

        await self.place_order(sym, "BUY", qty, position_size=qty)
        premium = await self._get_option_premium(sym)

        orb_range = self._state.orb.range if self._state.orb else 0
        target_points = orb_range * self._orb_cfg.target_pct

        self._state.direction = direction
        self._state.option_symbol = sym
        self._state.entry_premium = premium
        self._state.target_premium = premium + target_points
        self._state.sl_premium = premium * (1 - self._orb_cfg.stoploss_pct)
        self._state.is_entered = True

        logger.info(
            "ORB breakout %s: %s @ %.2f | target=%.2f | SL=%.2f | range=%.2f",
            direction,
            sym,
            premium,
            self._state.target_premium,
            self._state.sl_premium,
            orb_range,
        )

    # ── Strategy interface ───────────────────────────────────────────

    async def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Called at entry_time (9:15). Start collecting ORB samples."""
        self._orb_spot_samples = []
        self._state = _LiveState()
        self._capture_orb_sample(spot)

    async def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        t = dt.time()
        orb_end = self._orb_cfg.get_orb_end()

        # Phase 1: ORB collection window
        if t < orb_end:
            self._capture_orb_sample(spot)
            return

        # Phase 2: finalize ORB if not done yet
        if not self._state.is_orb_captured:
            self._state.orb = self._finalize_orb()
            self._state.is_orb_captured = True
            if not self._state.orb.is_valid:
                logger.warning("Invalid ORB range -- skipping today")
                self._state.is_done = True
                return

        if self._state.is_done:
            return

        # Phase 3: look for breakout (not yet entered)
        if not self._state.is_entered:
            if spot > self._state.orb.high:
                await self._enter_breakout(spot, "LONG_CE")
            elif spot < self._state.orb.low:
                await self._enter_breakout(spot, "LONG_PE")
            return

        # Phase 4: manage open position -- check target/SL
        current_premium = await self._get_option_premium(self._state.option_symbol)

        if current_premium >= self._state.target_premium:
            logger.info(
                "Target hit: %.2f >= %.2f -- closing %s",
                current_premium,
                self._state.target_premium,
                self._state.option_symbol,
            )
            await self.place_order(
                self._state.option_symbol,
                "SELL",
                self.cfg.lot_size,
                position_size=0,
            )
            self._state.is_entered = False
            self._state.is_done = True
            return

        if current_premium <= self._state.sl_premium:
            logger.info(
                "SL hit: %.2f <= %.2f -- closing %s",
                current_premium,
                self._state.sl_premium,
                self._state.option_symbol,
            )
            await self.place_order(
                self._state.option_symbol,
                "SELL",
                self.cfg.lot_size,
                position_size=0,
            )
            self._state.is_entered = False
            self._state.is_done = True
            return

    async def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        await self.close_all()
        self._state.is_entered = False
        self._state.is_done = True
        logger.info("Forced exit, spot=%.2f", spot)
