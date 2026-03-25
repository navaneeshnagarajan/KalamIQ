"""
ATM Short Straddle with Rolling Adjustments (async).

Migrated from thetakine/straddle_v1.py to Nova async architecture.

Entry:  10:00 AM IST -- sell ATM CE + PE
Roll:   when spot moves +/-0.4% from entry reference, close losing leg + re-enter ATM
Limits: max 3 rolls/day, forced exit 3:15 PM
"""

import logging
from dataclasses import dataclass
from datetime import datetime

from api.models.strategy import StraddleConfig
from api.services.broker.openalgo import OpenAlgoBroker
from api.services.strategies.base import AsyncBaseStrategy

logger = logging.getLogger("kalamiq.strategies.straddle")


@dataclass
class _LiveState:
    """Mutable state for one live session."""

    entry_spot: float = 0.0
    atm_strike: float = 0.0
    ce_symbol: str = ""
    pe_symbol: str = ""
    is_entered: bool = False


class StraddleStrategy(AsyncBaseStrategy):
    """ATM short straddle that rolls when spot drifts from entry."""

    def __init__(
        self,
        config: StraddleConfig | None = None,
        broker: OpenAlgoBroker | None = None,
    ):
        if config is None:
            config = StraddleConfig()
        if broker is None:
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
        super().__init__(config, broker, strategy_tag="Straddle")
        self._straddle_cfg = config
        self._state = _LiveState()

    @property
    def roll_threshold(self) -> float:
        return self._straddle_cfg.roll_threshold_pct

    # ── Helpers ──────────────────────────────────────────────────────

    def _fallback_symbol(self, strike: float, opt_type: str) -> str:
        """Build fallback option symbol string."""
        return f"{self.cfg.symbol}{strike:.0f}{opt_type}"

    async def _sell_straddle(self, spot: float) -> None:
        """Sell ATM CE + PE at current spot."""
        strike = self.get_atm_strike(spot)
        ce_sym = self._fallback_symbol(strike, "CE")
        pe_sym = self._fallback_symbol(strike, "PE")
        qty = self.cfg.lot_size

        await self.place_order(ce_sym, "SELL", qty, position_size=-qty)
        await self.place_order(pe_sym, "SELL", qty, position_size=-qty)

        self._state.entry_spot = spot
        self._state.atm_strike = strike
        self._state.ce_symbol = ce_sym
        self._state.pe_symbol = pe_sym
        self._state.is_entered = True

        logger.info(
            "Sold straddle: %s + %s @ strike=%.0f spot=%.2f",
            ce_sym,
            pe_sym,
            strike,
            spot,
        )

    async def _close_leg(self, symbol: str) -> None:
        """Buy back a single short leg."""
        await self.place_order(symbol, "BUY", self.cfg.lot_size, position_size=0)
        logger.info("Closed leg: %s", symbol)

    # ── Strategy interface ───────────────────────────────────────────

    async def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        await self._sell_straddle(spot)

    async def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        if self.rolls_today >= self.cfg.max_rolls:
            return

        move_pct = (spot - self._state.entry_spot) / self._state.entry_spot

        if abs(move_pct) < self.roll_threshold:
            return

        # Roll: close both legs, re-enter fresh straddle at new ATM
        if move_pct > 0:
            logger.info("Rolling -- spot moved +%.2f%% from entry", move_pct * 100)
            await self._close_leg(self._state.ce_symbol)
            await self._close_leg(self._state.pe_symbol)
        else:
            logger.info("Rolling -- spot moved %.2f%% from entry", move_pct * 100)
            await self._close_leg(self._state.pe_symbol)
            await self._close_leg(self._state.ce_symbol)

        self.rolls_today += 1
        await self._sell_straddle(spot)
        logger.info(
            "Roll %d/%d complete at spot=%.2f",
            self.rolls_today,
            self.cfg.max_rolls,
            spot,
        )

    async def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        await self.close_all()
        self._state.is_entered = False
        logger.info("Exited all positions at spot=%.2f", spot)
