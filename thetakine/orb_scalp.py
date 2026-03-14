"""
thetakine.orb_scalp — Opening Range Breakout Scalper.

ORB window: 9:15–9:30 AM, track high/low of first 15 minutes.
Entry:  first breakout — spot > ORB high → buy ATM CE; spot < ORB low → buy ATM PE.
Target: 50% of ORB range on option premium.
SL:     option premium drops 30% from entry.
Exit:   forced at 2:30 PM (no overnight).
Only one entry per day (first breakout direction).
Modes:  live (OpenAlgo API) or backtest (Dhan Parquet DataFrame)
"""

import logging
import math
import time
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

logger = logging.getLogger("thetakine.orb_scalp")

ORB_START = dt_time(9, 15)
ORB_END = dt_time(9, 30)
TARGET_PCT = 0.50     # 50% of ORB range as target profit on option
STOPLOSS_PCT = 0.30   # 30% drop in option premium from entry
ANNUALISE_FACTOR = math.sqrt(252)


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
    direction: str = ""          # "LONG_CE" or "LONG_PE"
    option_symbol: str = ""
    entry_premium: float = 0.0
    target_premium: float = 0.0
    sl_premium: float = 0.0
    is_entered: bool = False
    is_orb_captured: bool = False
    is_done: bool = False        # no more entries today


class ORBScalp(BaseStrategy):
    """Opening Range Breakout — buy ATM CE/PE on first ORB break."""

    def __init__(self, config: StrategyConfig | None = None):
        if config is None:
            config = StrategyConfig(
                symbol="NIFTY",
                exchange="NFO",
                product_type="MIS",
                lot_size=75,
                max_rolls=0,
                entry_time=dt_time(9, 15),
                exit_time=dt_time(14, 30),
            )
        super().__init__(config)
        self._state = _LiveState()
        self._orb_spot_samples: list[float] = []

    # ── Helpers ──────────────────────────────────────────────────────────

    def _option_symbol(self, strike: float, opt_type: str) -> str:
        """Build NSE option symbol using OpenAlgo optionchain endpoint."""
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

        return f"{self.cfg.symbol}{strike:.0f}{opt_type}"

    def _get_option_premium(self, symbol: str) -> float:
        """Fetch current LTP for an option."""
        try:
            resp = self.client.quotes(symbol=symbol, exchange=self.cfg.exchange)
            return float(resp.get("ltp", 0))
        except Exception as e:
            logger.warning("Failed to get premium for %s: %s", symbol, e)
            return 0.0

    def _capture_orb_sample(self, spot: float) -> None:
        """Collect spot samples during the ORB window (9:15-9:30)."""
        self._orb_spot_samples.append(spot)

    def _finalize_orb(self) -> _ORBRange:
        """Compute ORB high/low from collected samples."""
        if not self._orb_spot_samples:
            return _ORBRange()
        orb = _ORBRange(
            high=max(self._orb_spot_samples),
            low=min(self._orb_spot_samples),
        )
        logger.info("ORB captured: high=%.2f, low=%.2f, range=%.2f", orb.high, orb.low, orb.range)
        return orb

    def _enter_breakout(self, spot: float, direction: str) -> None:
        """Enter a breakout trade — buy ATM CE or PE."""
        atm = self.get_atm_strike(spot)
        opt_type = "CE" if direction == "LONG_CE" else "PE"
        sym = self._option_symbol(atm, opt_type)
        qty = self.cfg.lot_size

        self.place_order(sym, "BUY", qty, position_size=qty)
        premium = self._get_option_premium(sym)

        orb_range = self._state.orb.range if self._state.orb else 0
        target_points = orb_range * TARGET_PCT

        self._state.direction = direction
        self._state.option_symbol = sym
        self._state.entry_premium = premium
        self._state.target_premium = premium + target_points
        self._state.sl_premium = premium * (1 - STOPLOSS_PCT)
        self._state.is_entered = True

        logger.info(
            "ORB breakout %s: %s @ ₹%.2f | target=₹%.2f | SL=₹%.2f | ORB range=%.2f",
            direction, sym, premium, self._state.target_premium, self._state.sl_premium, orb_range,
        )

    # ── BaseStrategy interface ───────────────────────────────────────────

    def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Called at entry_time (9:15). Start collecting ORB samples."""
        self._orb_spot_samples = []
        self._state = _LiveState()
        self._capture_orb_sample(spot)

    def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        t = dt.time()

        # Phase 1: ORB collection window (9:15 – 9:30)
        if t < ORB_END:
            self._capture_orb_sample(spot)
            return

        # Phase 2: finalize ORB if not done yet
        if not self._state.is_orb_captured:
            self._state.orb = self._finalize_orb()
            self._state.is_orb_captured = True
            if not self._state.orb.is_valid:
                logger.warning("Invalid ORB range — skipping today")
                self._state.is_done = True
                return

        # Already done for the day (entered and exited, or invalid ORB)
        if self._state.is_done:
            return

        # Phase 3: look for breakout (not yet entered)
        if not self._state.is_entered:
            if spot > self._state.orb.high:
                self._enter_breakout(spot, "LONG_CE")
            elif spot < self._state.orb.low:
                self._enter_breakout(spot, "LONG_PE")
            return

        # Phase 4: manage open position — check target/SL
        current_premium = self._get_option_premium(self._state.option_symbol)

        if current_premium >= self._state.target_premium:
            logger.info(
                "Target hit: ₹%.2f >= ₹%.2f — closing %s",
                current_premium, self._state.target_premium, self._state.option_symbol,
            )
            self.place_order(self._state.option_symbol, "SELL", self.cfg.lot_size, position_size=0)
            self._state.is_entered = False
            self._state.is_done = True
            return

        if current_premium <= self._state.sl_premium:
            logger.info(
                "SL hit: ₹%.2f <= ₹%.2f — closing %s",
                current_premium, self._state.sl_premium, self._state.option_symbol,
            )
            self.place_order(self._state.option_symbol, "SELL", self.cfg.lot_size, position_size=0)
            self._state.is_entered = False
            self._state.is_done = True
            return

    def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        if not self._state.is_entered:
            return
        self.close_all()
        self._state.is_entered = False
        self._state.is_done = True
        logger.info("Forced exit at 2:30 PM, spot=%.2f", spot)

    # ── Backtest ─────────────────────────────────────────────────────────

    def backtest(self, df: pd.DataFrame) -> BacktestResult:
        """Simulate ORB scalper on historical options data.

        Parameters
        ----------
        df : pd.DataFrame
            Must contain: timestamp, open, high, low, close, spot, strike, symbol.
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

        exit_t = self.cfg.exit_time  # 2:30 PM

        daily_pnls: list[tuple] = []
        all_trades: list[float] = []

        for day, day_df in df.groupby("date"):
            if not is_trading_day(day):
                continue

            # ORB window bars
            orb_bars = day_df[(day_df["time"] >= ORB_START) & (day_df["time"] < ORB_END)]
            spot_in_orb = orb_bars.drop_duplicates("timestamp")["spot"].dropna()

            if spot_in_orb.empty:
                continue

            orb_high = spot_in_orb.max()
            orb_low = spot_in_orb.min()
            orb_range = orb_high - orb_low

            if orb_range <= 0:
                continue

            # Post-ORB session bars
            session = day_df[(day_df["time"] >= ORB_END) & (day_df["time"] <= exit_t)]
            if session.empty:
                continue

            spot_series = session.drop_duplicates("timestamp").set_index("timestamp")["spot"].dropna()

            # Look for first breakout
            entered = False
            direction = ""
            entry_strike = 0.0
            opt_type = ""
            entry_premium = 0.0
            target_premium = 0.0
            sl_premium = 0.0
            trade_pnl = 0.0
            opt_bars = pd.DataFrame()

            for ts, spot in spot_series.items():
                t_now = ts.time() if hasattr(ts, "time") else ts

                if t_now >= exit_t:
                    break

                if not entered:
                    # Check for breakout
                    if spot > orb_high:
                        direction = "LONG_CE"
                        opt_type = "CE"
                    elif spot < orb_low:
                        direction = "LONG_PE"
                        opt_type = "PE"
                    else:
                        continue

                    # Enter: buy ATM option
                    entry_strike = self.get_atm_strike(spot)
                    opt_bars = session[
                        (session["strike"] == entry_strike) & (session["option_type"] == opt_type)
                    ]
                    if opt_bars.empty:
                        break

                    entry_row = opt_bars.loc[opt_bars["timestamp"] <= ts, "close"]
                    if entry_row.empty:
                        break

                    entry_premium = entry_row.iloc[-1]
                    if pd.isna(entry_premium) or entry_premium <= 0:
                        break

                    target_points = orb_range * TARGET_PCT
                    target_premium = entry_premium + target_points
                    sl_premium = entry_premium * (1 - STOPLOSS_PCT)
                    entered = True
                    continue

                # Manage position
                opt_now_series = opt_bars.loc[opt_bars["timestamp"] <= ts, "close"]
                if opt_now_series.empty:
                    continue

                current_premium = opt_now_series.iloc[-1]

                if current_premium >= target_premium:
                    trade_pnl = (current_premium - entry_premium) * self.cfg.lot_size
                    all_trades.append(trade_pnl)
                    entered = False
                    break

                if current_premium <= sl_premium:
                    trade_pnl = (current_premium - entry_premium) * self.cfg.lot_size
                    all_trades.append(trade_pnl)
                    entered = False
                    break

            # Force exit if still entered at end of session
            if entered and not opt_bars.empty:
                last_premium_series = opt_bars.loc[opt_bars["time"] <= exit_t, "close"]
                if not last_premium_series.empty:
                    last_premium = last_premium_series.iloc[-1]
                    trade_pnl = (last_premium - entry_premium) * self.cfg.lot_size
                    all_trades.append(trade_pnl)

            day_pnl = sum(all_trades[len(all_trades) - (1 if entered or trade_pnl != 0 else 0):])
            # Simpler: just track daily P&L from trades generated today
            daily_pnls.append((day, trade_pnl))
            trade_pnl = 0.0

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
    """Run orb_scalp in live mode or backtest mode from CLI."""
    import argparse
    import os

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s — %(message)s",
    )

    parser = argparse.ArgumentParser(description="ThetaKine Opening Range Breakout Scalper")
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
        max_rolls=0,
        entry_time=dt_time(9, 15),
        exit_time=dt_time(14, 30),
        openalgo_host=args.host,
        openalgo_api_key=args.apikey,
    )
    strat = ORBScalp(cfg)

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
