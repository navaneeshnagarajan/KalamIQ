"""
thetakine.strangle_oi — OI-Based Strike Selection Short Strangle.

Entry:  9:45 AM IST — sell OTM CE + OTM PE selected by highest OI
Adjust: if either leg doubles (2× entry premium), close + re-enter further OTM
Limits: max 2 adjustments/day, forced exit 3:20 PM
Modes:  live (OpenAlgo API) or backtest (Dhan Parquet DataFrame)
"""

import logging
import math
from dataclasses import dataclass
from datetime import datetime
from datetime import time as dt_time
from datetime import timedelta

import numpy as np
import pandas as pd

from thetakine.base import (
    IST,
    BacktestResult,
    BaseStrategy,
    StrategyConfig,
    Trade,
    is_trading_day,
)

logger = logging.getLogger("thetakine.strangle_oi")

MAX_ADJUSTMENTS = 2
PREMIUM_DOUBLE_FACTOR = 2.0
ANNUALISE_FACTOR = math.sqrt(252)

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
    opt_type: str = ""  # "CE" or "PE"


@dataclass
class _LiveState:
    """Mutable state for one live session."""
    entry_spot: float = 0.0
    atm_strike: float = 0.0
    ce_leg: _LegState | None = None
    pe_leg: _LegState | None = None
    adjustments_today: int = 0
    is_entered: bool = False


class StrangleOI(BaseStrategy):
    """OTM short strangle with strike selection based on highest OI."""

    def __init__(self, config: StrategyConfig | None = None):
        if config is None:
            config = StrategyConfig(
                symbol="NIFTY",
                exchange="NFO",
                product_type="MIS",
                lot_size=75,
                max_rolls=2,
                entry_time=dt_time(9, 45),
                exit_time=dt_time(15, 20),
            )
        super().__init__(config)
        self._state = _LiveState()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _get_otm_strikes_by_oi(self, spot: float) -> tuple[float, float]:
        """Find OTM CE and PE strikes with highest OI from option chain.

        Returns (ce_strike, pe_strike). Falls back to fixed offsets if
        the option chain API is unavailable.
        """
        atm = self.get_atm_strike(spot)

        try:
            resp = self.client.optionchain(
                underlying=self.cfg.symbol,
                exchange="NSE_INDEX",
                strike_count=20,
            )
            if resp.get("status") == "success":
                chain = resp.get("chain", [])

                # Find OTM CE strike (above ATM) with highest OI
                best_ce_strike = None
                best_ce_oi = -1
                for row in chain:
                    strike = row.get("strike", 0)
                    ce_data = row.get("ce")
                    if strike > atm and ce_data:
                        oi = ce_data.get("oi", 0) or 0
                        if oi > best_ce_oi:
                            best_ce_oi = oi
                            best_ce_strike = strike

                # Find OTM PE strike (below ATM) with highest OI
                best_pe_strike = None
                best_pe_oi = -1
                for row in chain:
                    strike = row.get("strike", 0)
                    pe_data = row.get("pe")
                    if strike < atm and pe_data:
                        oi = pe_data.get("oi", 0) or 0
                        if oi > best_pe_oi:
                            best_pe_oi = oi
                            best_pe_strike = strike

                if best_ce_strike is not None and best_pe_strike is not None:
                    logger.info(
                        "OI-selected strikes: CE=%s (OI=%d), PE=%s (OI=%d)",
                        best_ce_strike, best_ce_oi, best_pe_strike, best_pe_oi,
                    )
                    return best_ce_strike, best_pe_strike

        except Exception as e:
            logger.warning("Option chain lookup failed: %s — using fallback offsets", e)

        # Fallback: fixed OTM offset
        offset = FALLBACK_OFFSETS.get(self.cfg.symbol, 200)
        ce_strike = atm + offset
        pe_strike = atm - offset
        logger.info("Using fallback OTM strikes: CE=%s, PE=%s (offset=%d)", ce_strike, pe_strike, offset)
        return ce_strike, pe_strike

    def _option_symbol(self, strike: float, opt_type: str) -> str:
        """Build NSE option symbol using OpenAlgo optionchain endpoint.

        Falls back to a format string if the API call fails.
        """
        try:
            resp = self.client.optionchain(
                underlying=self.cfg.symbol,
                exchange="NSE_INDEX",
                strike_count=20,
            )
            if resp.get("status") == "success":
                for row in resp.get("chain", []):
                    if row["strike"] == strike:
                        key = "ce" if opt_type == "CE" else "pe"
                        if row.get(key):
                            return row[key]["symbol"]
        except Exception as e:
            logger.warning("optionchain symbol lookup failed: %s — using fallback", e)

        return f"{self.cfg.symbol}{strike:.0f}{opt_type}"

    def _get_leg_premium(self, symbol: str) -> float:
        """Fetch current LTP for an option leg."""
        try:
            resp = self.client.quotes(symbol=symbol, exchange=self.cfg.exchange)
            return float(resp.get("ltp", 0))
        except Exception as e:
            logger.warning("Failed to get premium for %s: %s", symbol, e)
            return 0.0

    def _sell_strangle(self, spot: float) -> None:
        """Sell OTM CE + PE selected by highest OI."""
        ce_strike, pe_strike = self._get_otm_strikes_by_oi(spot)

        ce_sym = self._option_symbol(ce_strike, "CE")
        pe_sym = self._option_symbol(pe_strike, "PE")
        qty = self.cfg.lot_size

        self.place_order(ce_sym, "SELL", qty, position_size=-qty)
        self.place_order(pe_sym, "SELL", qty, position_size=-qty)

        ce_premium = self._get_leg_premium(ce_sym)
        pe_premium = self._get_leg_premium(pe_sym)

        self._state.entry_spot = spot
        self._state.atm_strike = self.get_atm_strike(spot)
        self._state.ce_leg = _LegState(
            symbol=ce_sym, strike=ce_strike,
            entry_premium=ce_premium, opt_type="CE",
        )
        self._state.pe_leg = _LegState(
            symbol=pe_sym, strike=pe_strike,
            entry_premium=pe_premium, opt_type="PE",
        )
        self._state.is_entered = True

        logger.info(
            "Sold strangle: %s (%.0f @ ₹%.2f) + %s (%.0f @ ₹%.2f) | spot=%.2f",
            ce_sym, ce_strike, ce_premium, pe_sym, pe_strike, pe_premium, spot,
        )

    def _close_leg(self, leg: _LegState) -> None:
        """Buy back a single short leg."""
        self.place_order(leg.symbol, "BUY", self.cfg.lot_size, position_size=0)
        logger.info("Closed leg: %s (strike=%.0f)", leg.symbol, leg.strike)

    def _reenter_leg_further_otm(self, leg: _LegState, spot: float) -> _LegState:
        """Re-enter a leg further OTM after adjustment.

        Moves the strike further away from ATM by one strike interval.
        """
        interval = 100 if self.cfg.symbol == "BANKNIFTY" else 50
        if leg.opt_type == "CE":
            new_strike = leg.strike + interval
        else:
            new_strike = leg.strike - interval

        new_sym = self._option_symbol(new_strike, leg.opt_type)
        qty = self.cfg.lot_size

        self.place_order(new_sym, "SELL", qty, position_size=-qty)
        new_premium = self._get_leg_premium(new_sym)

        logger.info(
            "Re-entered %s leg further OTM: %s → %s (strike %.0f → %.0f, premium ₹%.2f)",
            leg.opt_type, leg.symbol, new_sym, leg.strike, new_strike, new_premium,
        )

        return _LegState(
            symbol=new_sym, strike=new_strike,
            entry_premium=new_premium, opt_type=leg.opt_type,
        )

    # ── BaseStrategy interface ───────────────────────────────────────────

    def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        self._sell_strangle(spot)

    def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        if self._state.adjustments_today >= MAX_ADJUSTMENTS:
            return

        # Check CE leg: has premium doubled?
        if self._state.ce_leg:
            ce_now = self._get_leg_premium(self._state.ce_leg.symbol)
            if (self._state.ce_leg.entry_premium > 0
                    and ce_now >= self._state.ce_leg.entry_premium * PREMIUM_DOUBLE_FACTOR):
                logger.info(
                    "CE leg %s premium doubled: ₹%.2f → ₹%.2f — adjusting",
                    self._state.ce_leg.symbol, self._state.ce_leg.entry_premium, ce_now,
                )
                self._close_leg(self._state.ce_leg)
                self._state.ce_leg = self._reenter_leg_further_otm(self._state.ce_leg, spot)
                self._state.adjustments_today += 1
                if self._state.adjustments_today >= MAX_ADJUSTMENTS:
                    return

        # Check PE leg: has premium doubled?
        if self._state.pe_leg:
            pe_now = self._get_leg_premium(self._state.pe_leg.symbol)
            if (self._state.pe_leg.entry_premium > 0
                    and pe_now >= self._state.pe_leg.entry_premium * PREMIUM_DOUBLE_FACTOR):
                logger.info(
                    "PE leg %s premium doubled: ₹%.2f → ₹%.2f — adjusting",
                    self._state.pe_leg.symbol, self._state.pe_leg.entry_premium, pe_now,
                )
                self._close_leg(self._state.pe_leg)
                self._state.pe_leg = self._reenter_leg_further_otm(self._state.pe_leg, spot)
                self._state.adjustments_today += 1

    def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        self.close_all()
        self._state.is_entered = False
        self._state.ce_leg = None
        self._state.pe_leg = None
        logger.info("Exited all positions at spot=%.2f", spot)

    # ── Backtest ─────────────────────────────────────────────────────────

    def backtest(self, df: pd.DataFrame) -> BacktestResult:
        """Simulate OI-based OTM short strangle on historical options data.

        Parameters
        ----------
        df : pd.DataFrame
            Must contain: timestamp, open, high, low, close, spot, strike, symbol.
            Optionally: oi (for OI-based strike selection in backtest).
            Both CE and PE rows for each timestamp.

        Returns
        -------
        BacktestResult
        """
        df = df.copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)

        if "option_type" not in df.columns:
            df["option_type"] = df["symbol"].str.extract(r"(CE|PE)$", expand=False)

        df["date"] = df["timestamp"].dt.date
        df["time"] = df["timestamp"].dt.time

        entry_t = self.cfg.entry_time
        exit_t = self.cfg.exit_time
        has_oi = "oi" in df.columns

        daily_pnls: list[tuple] = []
        all_trades: list[float] = []

        for day, day_df in df.groupby("date"):
            if not is_trading_day(day):
                continue

            session = day_df[(day_df["time"] >= entry_t) & (day_df["time"] <= exit_t)]
            if session.empty:
                continue

            entry_bars = session[session["time"] >= entry_t].head(1)
            if entry_bars.empty:
                continue
            spot_at_entry = entry_bars.iloc[0]["spot"]
            if pd.isna(spot_at_entry) or spot_at_entry <= 0:
                continue

            atm = self.get_atm_strike(spot_at_entry)
            offset = FALLBACK_OFFSETS.get(self.cfg.symbol, 200)

            # OI-based strike selection in backtest
            if has_oi:
                entry_time_bars = session[session["time"] == entry_t]
                if not entry_time_bars.empty:
                    ce_candidates = entry_time_bars[
                        (entry_time_bars["option_type"] == "CE") & (entry_time_bars["strike"] > atm)
                    ]
                    pe_candidates = entry_time_bars[
                        (entry_time_bars["option_type"] == "PE") & (entry_time_bars["strike"] < atm)
                    ]
                    if not ce_candidates.empty and "oi" in ce_candidates.columns:
                        best_ce_idx = ce_candidates["oi"].fillna(0).idxmax()
                        ce_strike = ce_candidates.loc[best_ce_idx, "strike"]
                    else:
                        ce_strike = atm + offset
                    if not pe_candidates.empty and "oi" in pe_candidates.columns:
                        best_pe_idx = pe_candidates["oi"].fillna(0).idxmax()
                        pe_strike = pe_candidates.loc[best_pe_idx, "strike"]
                    else:
                        pe_strike = atm - offset
                else:
                    ce_strike = atm + offset
                    pe_strike = atm - offset
            else:
                ce_strike = atm + offset
                pe_strike = atm - offset

            # Get bars for selected strikes
            ce_bars = session[
                (session["strike"] == ce_strike) & (session["option_type"] == "CE")
            ].copy()
            pe_bars = session[
                (session["strike"] == pe_strike) & (session["option_type"] == "PE")
            ].copy()

            if ce_bars.empty or pe_bars.empty:
                continue

            ce_entry_price = ce_bars.iloc[0]["close"]
            pe_entry_price = pe_bars.iloc[0]["close"]

            if pd.isna(ce_entry_price) or pd.isna(pe_entry_price):
                continue

            adjustments = 0
            day_pnl = 0.0

            # Walk through minute bars
            spot_series = session.drop_duplicates("timestamp").set_index("timestamp")["spot"].dropna()

            for ts, spot in spot_series.items():
                t_now = ts.time() if hasattr(ts, "time") else ts

                if t_now >= exit_t:
                    break

                if adjustments >= MAX_ADJUSTMENTS:
                    continue

                # Check CE leg doubling
                ce_now_series = ce_bars.loc[ce_bars["timestamp"] <= ts, "close"]
                pe_now_series = pe_bars.loc[pe_bars["timestamp"] <= ts, "close"]

                if ce_now_series.empty or pe_now_series.empty:
                    continue

                ce_now = ce_now_series.iloc[-1]
                pe_now = pe_now_series.iloc[-1]

                # CE adjustment
                if ce_entry_price > 0 and ce_now >= ce_entry_price * PREMIUM_DOUBLE_FACTOR:
                    leg_pnl = (ce_entry_price - ce_now) * self.cfg.lot_size
                    day_pnl += leg_pnl
                    all_trades.append(leg_pnl)

                    # Re-enter further OTM
                    interval = 100 if self.cfg.symbol == "BANKNIFTY" else 50
                    new_ce_strike = ce_strike + interval
                    new_ce_bars = session[
                        (session["strike"] == new_ce_strike) & (session["option_type"] == "CE")
                    ].copy()
                    if not new_ce_bars.empty:
                        new_ce_after = new_ce_bars.loc[new_ce_bars["timestamp"] <= ts, "close"]
                        if not new_ce_after.empty:
                            ce_entry_price = new_ce_after.iloc[-1]
                            ce_bars = new_ce_bars
                            ce_strike = new_ce_strike
                            adjustments += 1

                # PE adjustment
                if adjustments < MAX_ADJUSTMENTS and pe_entry_price > 0 and pe_now >= pe_entry_price * PREMIUM_DOUBLE_FACTOR:
                    leg_pnl = (pe_entry_price - pe_now) * self.cfg.lot_size
                    day_pnl += leg_pnl
                    all_trades.append(leg_pnl)

                    interval = 100 if self.cfg.symbol == "BANKNIFTY" else 50
                    new_pe_strike = pe_strike - interval
                    new_pe_bars = session[
                        (session["strike"] == new_pe_strike) & (session["option_type"] == "PE")
                    ].copy()
                    if not new_pe_bars.empty:
                        new_pe_after = new_pe_bars.loc[new_pe_bars["timestamp"] <= ts, "close"]
                        if not new_pe_after.empty:
                            pe_entry_price = new_pe_after.iloc[-1]
                            pe_bars = new_pe_bars
                            pe_strike = new_pe_strike
                            adjustments += 1

            # Final exit
            ce_last = ce_bars.loc[ce_bars["time"] <= exit_t, "close"]
            pe_last = pe_bars.loc[pe_bars["time"] <= exit_t, "close"]
            if not ce_last.empty and not pe_last.empty:
                ce_exit = ce_last.iloc[-1]
                pe_exit = pe_last.iloc[-1]
                leg_pnl = (ce_entry_price - ce_exit + pe_entry_price - pe_exit) * self.cfg.lot_size
                day_pnl += leg_pnl
                all_trades.append(leg_pnl)

            daily_pnls.append((day, day_pnl))

        return self._compute_stats(daily_pnls, all_trades)

    @staticmethod
    def _compute_stats(daily_pnls: list[tuple], trades: list[float]) -> BacktestResult:
        if not daily_pnls:
            return BacktestResult()

        pnl_series = pd.Series(
            [p for _, p in daily_pnls],
            index=pd.DatetimeIndex([d for d, _ in daily_pnls]),
            name="daily_pnl",
        )

        cum = pnl_series.cumsum()
        running_max = cum.cummax()
        drawdown = cum - running_max
        max_dd = drawdown.min()

        mean_daily = pnl_series.mean()
        std_daily = pnl_series.std()
        sharpe = (mean_daily / std_daily * ANNUALISE_FACTOR) if std_daily > 0 else 0.0

        winners = [t for t in trades if t > 0]
        losers = [t for t in trades if t <= 0]
        gross_win = sum(winners)
        gross_loss = abs(sum(losers))
        pf = (gross_win / gross_loss) if gross_loss > 0 else float("inf")

        return BacktestResult(
            total_trades=len(trades),
            winners=len(winners),
            losers=len(losers),
            gross_pnl=sum(trades),
            net_pnl=sum(trades),
            max_drawdown=abs(max_dd),
            sharpe_ratio=sharpe,
            win_rate=len(winners) / len(trades) if trades else 0.0,
            profit_factor=pf,
            daily_pnl=pnl_series,
        )


# ── CLI entry point ──────────────────────────────────────────────────────

def main():
    """Run strangle_oi in live mode or backtest mode from CLI."""
    import argparse
    import os

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s — %(message)s",
    )

    parser = argparse.ArgumentParser(description="ThetaKine OI-Based OTM Short Strangle")
    parser.add_argument("--mode", choices=["live", "backtest"], required=True)
    parser.add_argument("--data", help="Path to Parquet file or directory (backtest mode)")
    parser.add_argument("--host", default="http://10.10.10.1:5000", help="OpenAlgo host (live mode)")
    parser.add_argument("--apikey", default=os.environ.get("OPENALGO_API_KEY", ""), help="OpenAlgo API key")
    parser.add_argument("--symbol", default="NIFTY")
    parser.add_argument("--lot-size", type=int, default=75)
    args = parser.parse_args()

    cfg = StrategyConfig(
        symbol=args.symbol,
        lot_size=args.lot_size,
        max_rolls=MAX_ADJUSTMENTS,
        entry_time=dt_time(9, 45),
        exit_time=dt_time(15, 20),
        openalgo_host=args.host,
        openalgo_api_key=args.apikey,
    )
    strat = StrangleOI(cfg)

    if args.mode == "backtest":
        if not args.data:
            parser.error("--data is required for backtest mode")
        df = pd.read_parquet(args.data)
        result = strat.backtest(df)
        print(result.summary())
    else:
        strat.run_live()


if __name__ == "__main__":
    main()
