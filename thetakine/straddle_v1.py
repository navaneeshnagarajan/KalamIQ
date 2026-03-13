"""
thetakine.straddle_v1 — ATM Short Straddle with Rolling Adjustments.

Entry:  10:00 AM IST — sell ATM CE + PE
Roll:   when spot moves ±0.4% from entry reference, close losing leg + re-enter ATM
Limits: max 3 rolls/day, forced exit 3:15 PM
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

logger = logging.getLogger("thetakine.straddle_v1")

ROLL_THRESHOLD_PCT = 0.004   # ±0.4%
ANNUALISE_FACTOR = math.sqrt(252)


@dataclass
class _LiveState:
    """Mutable state for one live session."""
    entry_spot: float = 0.0
    atm_strike: float = 0.0
    ce_symbol: str = ""
    pe_symbol: str = ""
    is_entered: bool = False


class StraddleV1(BaseStrategy):
    """ATM short straddle that rolls when spot drifts ±0.4% from entry."""

    def __init__(self, config: StrategyConfig | None = None):
        if config is None:
            config = StrategyConfig(
                symbol="NIFTY",
                exchange="NFO",
                product_type="MIS",
                lot_size=75,
                max_rolls=3,
                entry_time=dt_time(10, 0),
                exit_time=dt_time(15, 15),
            )
        super().__init__(config)
        self._state = _LiveState()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _option_symbol(self, strike: float, opt_type: str) -> str:
        """Build NSE option symbol using OpenAlgo optionsymbol endpoint.

        Falls back to a format string if the API call fails.
        """
        try:
            resp = self.client.optionchain(
                underlying=self.cfg.symbol,
                exchange="NSE_INDEX",
                strike_count=5,
            )
            if resp.get("status") == "success":
                for row in resp.get("chain", []):
                    if row["strike"] == strike:
                        key = "ce" if opt_type == "CE" else "pe"
                        if row.get(key):
                            return row[key]["symbol"]
        except Exception as e:
            logger.warning("optionchain lookup failed: %s — using fallback symbol", e)

        # Fallback: caller should handle if this doesn't match a real symbol
        return f"{self.cfg.symbol}{strike:.0f}{opt_type}"

    def _sell_straddle(self, spot: float) -> None:
        """Sell ATM CE + PE at current spot."""
        strike = self.get_atm_strike(spot)
        ce_sym = self._option_symbol(strike, "CE")
        pe_sym = self._option_symbol(strike, "PE")
        qty = self.cfg.lot_size

        self.place_order(ce_sym, "SELL", qty, position_size=-qty)
        self.place_order(pe_sym, "SELL", qty, position_size=-qty)

        self._state.entry_spot = spot
        self._state.atm_strike = strike
        self._state.ce_symbol = ce_sym
        self._state.pe_symbol = pe_sym
        self._state.is_entered = True

        logger.info(
            "Sold straddle: %s + %s @ strike=%.0f spot=%.2f",
            ce_sym, pe_sym, strike, spot,
        )

    def _close_leg(self, symbol: str) -> None:
        """Buy back a single short leg."""
        self.place_order(symbol, "BUY", self.cfg.lot_size, position_size=0)
        logger.info("Closed leg: %s", symbol)

    # ── BaseStrategy interface ───────────────────────────────────────────

    def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        self._sell_straddle(spot)

    def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        if self.rolls_today >= self.cfg.max_rolls:
            return

        move_pct = (spot - self._state.entry_spot) / self._state.entry_spot

        if abs(move_pct) < ROLL_THRESHOLD_PCT:
            return

        # Roll: close the losing leg, re-enter ATM straddle
        if move_pct > 0:
            # Spot went up → PE is winning, CE is losing
            self._close_leg(self._state.ce_symbol)
            logger.info("Rolling CE leg — spot moved +%.2f%% from entry", move_pct * 100)
        else:
            # Spot went down → CE is winning, PE is losing
            self._close_leg(self._state.pe_symbol)
            logger.info("Rolling PE leg — spot moved %.2f%% from entry", move_pct * 100)

        # Close the other leg too, then re-enter fresh straddle at new ATM
        if move_pct > 0:
            self._close_leg(self._state.pe_symbol)
        else:
            self._close_leg(self._state.ce_symbol)

        self.rolls_today += 1
        self._sell_straddle(spot)
        logger.info("Roll %d/%d complete at spot=%.2f", self.rolls_today, self.cfg.max_rolls, spot)

    def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        self.close_all()
        self._state.is_entered = False
        logger.info("Exited all positions at spot=%.2f", spot)

    # ── Backtest ─────────────────────────────────────────────────────────

    def backtest(self, df: pd.DataFrame) -> BacktestResult:
        """Simulate ATM short straddle on historical options data.

        Parameters
        ----------
        df : pd.DataFrame
            Must contain: timestamp, open, high, low, close, spot, strike, symbol.
            Typically Dhan Parquet data with columns:
            [timestamp, open, high, low, close, volume, iv, oi, spot, strike, symbol]
            Both CE and PE rows for each timestamp.

        Returns
        -------
        BacktestResult
        """
        df = df.copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)

        # Determine option type from symbol suffix
        if "option_type" not in df.columns:
            df["option_type"] = df["symbol"].str.extract(r"(CE|PE)$", expand=False)

        df["date"] = df["timestamp"].dt.date
        df["time"] = df["timestamp"].dt.time

        entry_t = self.cfg.entry_time
        exit_t = self.cfg.exit_time

        daily_pnls: list[tuple] = []   # (date, pnl)
        all_trades: list[float] = []   # per-trade pnl

        for day, day_df in df.groupby("date"):
            if not is_trading_day(day):
                continue

            # Filter to market hours
            session = day_df[(day_df["time"] >= entry_t) & (day_df["time"] <= exit_t)]
            if session.empty:
                continue

            # Get spot at entry time — closest bar to entry_time
            entry_bars = session[session["time"] >= entry_t].head(1)
            if entry_bars.empty:
                continue
            spot_at_entry = entry_bars.iloc[0]["spot"]
            if pd.isna(spot_at_entry) or spot_at_entry <= 0:
                continue

            atm = self.get_atm_strike(spot_at_entry)
            ref_spot = spot_at_entry
            rolls = 0
            day_pnl = 0.0

            # Get CE and PE bars at ATM for this day
            ce_bars = session[(session["strike"] == atm) & (session["option_type"] == "CE")].copy()
            pe_bars = session[(session["strike"] == atm) & (session["option_type"] == "PE")].copy()

            if ce_bars.empty or pe_bars.empty:
                continue

            # Entry prices (first bar close as proxy for fill)
            ce_entry = ce_bars.iloc[0]["close"]
            pe_entry = pe_bars.iloc[0]["close"]

            if pd.isna(ce_entry) or pd.isna(pe_entry):
                continue

            # Walk through minute bars
            spot_series = session.drop_duplicates("timestamp").set_index("timestamp")["spot"].dropna()

            ce_exit = ce_entry
            pe_exit = pe_entry

            for ts, spot in spot_series.items():
                t_now = ts.time() if hasattr(ts, "time") else ts

                # Check exit time
                if t_now >= exit_t:
                    break

                # Check roll trigger
                if rolls < self.cfg.max_rolls:
                    move_pct = (spot - ref_spot) / ref_spot
                    if abs(move_pct) >= ROLL_THRESHOLD_PCT:
                        # Realize P&L on current straddle
                        ce_now = ce_bars.loc[ce_bars["timestamp"] <= ts, "close"]
                        pe_now = pe_bars.loc[pe_bars["timestamp"] <= ts, "close"]
                        if not ce_now.empty and not pe_now.empty:
                            ce_exit = ce_now.iloc[-1]
                            pe_exit = pe_now.iloc[-1]

                        leg_pnl = (ce_entry - ce_exit + pe_entry - pe_exit) * self.cfg.lot_size
                        day_pnl += leg_pnl
                        all_trades.append(leg_pnl)

                        # Re-enter at new ATM
                        new_atm = self.get_atm_strike(spot)
                        ce_bars = session[(session["strike"] == new_atm) & (session["option_type"] == "CE")].copy()
                        pe_bars = session[(session["strike"] == new_atm) & (session["option_type"] == "PE")].copy()

                        if ce_bars.empty or pe_bars.empty:
                            break

                        ce_after_roll = ce_bars.loc[ce_bars["timestamp"] <= ts, "close"]
                        pe_after_roll = pe_bars.loc[pe_bars["timestamp"] <= ts, "close"]

                        if ce_after_roll.empty or pe_after_roll.empty:
                            break

                        ce_entry = ce_after_roll.iloc[-1]
                        pe_entry = pe_after_roll.iloc[-1]
                        ref_spot = spot
                        atm = new_atm
                        rolls += 1

            # Final exit: last bar of session
            ce_last = ce_bars.loc[ce_bars["time"] <= exit_t, "close"]
            pe_last = pe_bars.loc[pe_bars["time"] <= exit_t, "close"]
            if not ce_last.empty and not pe_last.empty:
                ce_exit = ce_last.iloc[-1]
                pe_exit = pe_last.iloc[-1]
                leg_pnl = (ce_entry - ce_exit + pe_entry - pe_exit) * self.cfg.lot_size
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
    """Run straddle_v1 in live mode or backtest mode from CLI."""
    import argparse
    import os

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s — %(message)s",
    )

    parser = argparse.ArgumentParser(description="ThetaKine ATM Short Straddle v1")
    parser.add_argument("--mode", choices=["live", "backtest"], required=True)
    parser.add_argument("--data", help="Path to Parquet file or directory (backtest mode)")
    parser.add_argument("--host", default="http://10.10.10.1:5000", help="OpenAlgo host (live mode)")
    parser.add_argument("--apikey", default=os.environ.get("OPENALGO_API_KEY", ""), help="OpenAlgo API key")
    parser.add_argument("--symbol", default="NIFTY")
    parser.add_argument("--lot-size", type=int, default=75)
    parser.add_argument("--max-rolls", type=int, default=3)
    args = parser.parse_args()

    cfg = StrategyConfig(
        symbol=args.symbol,
        lot_size=args.lot_size,
        max_rolls=args.max_rolls,
        openalgo_host=args.host,
        openalgo_api_key=args.apikey,
    )
    strat = StraddleV1(cfg)

    if args.mode == "backtest":
        if not args.data:
            parser.error("--data is required for backtest mode")
        if os.path.isdir(args.data):
            df = pd.read_parquet(args.data)
        else:
            df = pd.read_parquet(args.data)
        result = strat.backtest(df)
        print(result.summary())
    else:
        strat.run_live()


if __name__ == "__main__":
    main()
