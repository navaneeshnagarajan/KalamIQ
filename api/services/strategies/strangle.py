"""
OI-Based Strike Selection Short Strangle (async).

Migrated from thetakine/strangle_oi.py to Nova async architecture.

Entry:  9:45 AM IST -- sell OTM CE + OTM PE selected by highest OI
Adjust: if either leg doubles (2x entry premium), close + re-enter further OTM
Limits: max 2 adjustments/day, forced exit 3:20 PM
"""

import logging
from dataclasses import dataclass
from datetime import datetime

from api.models.strategy import StrangleConfig
from api.services.broker.openalgo import OpenAlgoBroker
from api.services.strategies.base import AsyncBaseStrategy

logger = logging.getLogger("kalamiq.strategies.strangle")

# Fallback OTM offsets when option chain is unavailable
FALLBACK_OFFSETS = {
    "NIFTY": 200,
    "BANKNIFTY": 300,
    "FINNIFTY": 200,
    "SENSEX": 300,
}


@dataclass
class _LegState:
    """State for a single strangle leg."""

    symbol: str = ""
    strike: float = 0.0
    entry_premium: float = 0.0
    opt_type: str = ""


@dataclass
class _LiveState:
    """Mutable state for one live session."""

    entry_spot: float = 0.0
    atm_strike: float = 0.0
    ce_leg: _LegState | None = None
    pe_leg: _LegState | None = None
    adjustments_today: int = 0
    is_entered: bool = False


class StrangleStrategy(AsyncBaseStrategy):
    """OTM short strangle with strike selection based on highest OI."""

    def __init__(
        self,
        config: StrangleConfig | None = None,
        broker: OpenAlgoBroker | None = None,
    ):
        if config is None:
            config = StrangleConfig()
        if broker is None:
            from api.services.broker.openalgo import get_broker

            broker = get_broker()
        super().__init__(config, broker, strategy_tag="Strangle")
        self._strangle_cfg = config
        self._state = _LiveState()

    # ── Helpers ──────────────────────────────────────────────────────

    def _get_fallback_otm_strikes(self, spot: float) -> tuple[float, float]:
        """Get OTM strikes using fixed offsets (fallback when option chain unavailable)."""
        atm = self.get_atm_strike(spot)
        offset = FALLBACK_OFFSETS.get(self.cfg.symbol, 200)
        return atm + offset, atm - offset

    async def _get_leg_premium(self, symbol: str) -> float:
        """Fetch current LTP for an option leg."""
        try:
            resp = await self.broker.get_quotes(symbol, self.cfg.exchange)
            return float(resp.get("ltp", 0))
        except Exception as e:
            logger.warning("Failed to get premium for %s: %s", symbol, e)
            return 0.0

    async def _sell_strangle(self, spot: float) -> None:
        """Sell OTM CE + PE.

        Attempts to fetch the live option chain for OI-based strike selection.
        Falls back to fixed offsets if the chain is unavailable.
        """
        # Try OI-based strike selection first
        try:
            from api.services.broker.option_chain import (
                fetch_option_chain,
                find_highest_oi_strikes,
            )

            chain = await fetch_option_chain(self.cfg.symbol)
            if chain.get("strikes"):
                from api.services.broker.symbols import STRIKE_INTERVALS

                interval = STRIKE_INTERVALS.get(self.cfg.symbol, 50)
                ce_strike, pe_strike = find_highest_oi_strikes(
                    chain,
                    spot,
                    min_otm_offset=float(interval * 2),
                )
                logger.info(
                    "OI-based strikes: CE=%.0f, PE=%.0f (spot=%.2f)",
                    ce_strike,
                    pe_strike,
                    spot,
                )
            else:
                ce_strike, pe_strike = self._get_fallback_otm_strikes(spot)
                logger.debug("Option chain empty — using fallback offsets")
        except Exception as e:
            logger.debug("OI strike selection failed, using fallback: %s", e)
            ce_strike, pe_strike = self._get_fallback_otm_strikes(spot)

        ce_sym = self.build_symbol(ce_strike, "CE")
        pe_sym = self.build_symbol(pe_strike, "PE")
        qty = self.cfg.lot_size

        await self.place_order(ce_sym, "SELL", qty, position_size=-qty)
        await self.place_order(pe_sym, "SELL", qty, position_size=-qty)

        ce_premium = await self._get_leg_premium(ce_sym)
        pe_premium = await self._get_leg_premium(pe_sym)

        self._state.entry_spot = spot
        self._state.atm_strike = self.get_atm_strike(spot)
        self._state.ce_leg = _LegState(
            symbol=ce_sym,
            strike=ce_strike,
            entry_premium=ce_premium,
            opt_type="CE",
        )
        self._state.pe_leg = _LegState(
            symbol=pe_sym,
            strike=pe_strike,
            entry_premium=pe_premium,
            opt_type="PE",
        )
        self._state.is_entered = True

        logger.info(
            "Sold strangle: %s (%.0f @ %.2f) + %s (%.0f @ %.2f) | spot=%.2f",
            ce_sym,
            ce_strike,
            ce_premium,
            pe_sym,
            pe_strike,
            pe_premium,
            spot,
        )

    async def _close_leg(self, leg: _LegState) -> None:
        """Buy back a single short leg."""
        await self.place_order(leg.symbol, "BUY", self.cfg.lot_size, position_size=0)
        logger.info("Closed leg: %s (strike=%.0f)", leg.symbol, leg.strike)

    async def _reenter_leg_further_otm(self, leg: _LegState, spot: float) -> _LegState:
        """Re-enter a leg further OTM after adjustment.

        Moves one strike interval further away from spot.
        """
        from api.services.broker.symbols import get_strike_interval

        interval = get_strike_interval(self.cfg.symbol)
        if leg.opt_type == "CE":
            new_strike = leg.strike + interval
        else:
            new_strike = leg.strike - interval

        new_sym = self.build_symbol(new_strike, leg.opt_type)
        qty = self.cfg.lot_size

        await self.place_order(new_sym, "SELL", qty, position_size=-qty)
        new_premium = await self._get_leg_premium(new_sym)

        logger.info(
            "Re-entered %s further OTM: %s -> %s (%.0f -> %.0f, %.2f)",
            leg.opt_type,
            leg.symbol,
            new_sym,
            leg.strike,
            new_strike,
            new_premium,
        )

        return _LegState(
            symbol=new_sym,
            strike=new_strike,
            entry_premium=new_premium,
            opt_type=leg.opt_type,
        )

    # ── Strategy interface ───────────────────────────────────────────

    async def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        await self._sell_strangle(spot)

    async def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        if self._state.adjustments_today >= self._strangle_cfg.max_adjustments:
            return

        factor = self._strangle_cfg.premium_double_factor

        # Check CE leg: has premium doubled?
        if self._state.ce_leg:
            ce_now = await self._get_leg_premium(self._state.ce_leg.symbol)
            if self._state.ce_leg.entry_premium > 0 and ce_now >= self._state.ce_leg.entry_premium * factor:
                logger.info(
                    "CE leg premium exceeded %.1fx: %.2f -> %.2f",
                    factor,
                    self._state.ce_leg.entry_premium,
                    ce_now,
                )
                await self._close_leg(self._state.ce_leg)
                self._state.ce_leg = await self._reenter_leg_further_otm(
                    self._state.ce_leg,
                    spot,
                )
                self._state.adjustments_today += 1
                if self._state.adjustments_today >= self._strangle_cfg.max_adjustments:
                    return

        # Check PE leg: has premium doubled?
        if self._state.pe_leg:
            pe_now = await self._get_leg_premium(self._state.pe_leg.symbol)
            if self._state.pe_leg.entry_premium > 0 and pe_now >= self._state.pe_leg.entry_premium * factor:
                logger.info(
                    "PE leg premium exceeded %.1fx: %.2f -> %.2f",
                    factor,
                    self._state.pe_leg.entry_premium,
                    pe_now,
                )
                await self._close_leg(self._state.pe_leg)
                self._state.pe_leg = await self._reenter_leg_further_otm(
                    self._state.pe_leg,
                    spot,
                )
                self._state.adjustments_today += 1

    async def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        await self.close_all()
        self._state.is_entered = False
        self._state.ce_leg = None
        self._state.pe_leg = None
        logger.info("Exited all positions at spot=%.2f", spot)
