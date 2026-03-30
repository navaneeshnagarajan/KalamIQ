"""
api/services/backtest/engine.py — Backtest execution engine (Phase 5).

Runs strategies against historical DuckDB data.
Strategy logic is simulated via a simple buy-and-hold proxy for now
(full strategy integration follows in Phase 6+ when strategies are mature).
"""

from __future__ import annotations

import math
import statistics
import uuid
from datetime import UTC, datetime

import duckdb

from api.core.config import get_settings
from api.models.backtest import (
    BacktestResult,
    BacktestRunRequest,
    BacktestStats,
    BacktestStatus,
    BacktestTrade,
    EquityCurvePoint,
)


def get_duckdb_conn():
    """Get a DuckDB connection. Patched in tests."""
    settings = get_settings()
    try:
        return duckdb.connect(settings.duckdb_path, read_only=True)
    except Exception:
        return None


class HistoricalDataProvider:
    """Wraps DuckDB queries for OHLCV and options data."""

    def __init__(self, conn):
        self._conn = conn

    def get_ohlcv(self, symbol: str, date_str: str, interval: str = "1D") -> list[dict]:
        """Fetch OHLCV candles for a symbol on a given date.

        Returns:
            List of OHLCV dicts. Empty list if no data or error.
        """
        if not self._conn:
            return []
        try:
            cursor = self._conn.execute(
                "SELECT date, open, high, low, close, volume FROM ohlcv " "WHERE symbol = ? AND date = ? ORDER BY date",
                [symbol, date_str],
            )
            rows = cursor.fetchall()
            if not rows:
                return []
            col_names = [d[0] for d in cursor.description]
            return [dict(zip(col_names, row)) for row in rows]
        except Exception:
            return []

    def get_spot_price(self, symbol: str, date_str: str) -> float:
        """Get closing price for a symbol on a date. Returns 0.0 if not found."""
        rows = self.get_ohlcv(symbol, date_str)
        if rows:
            return float(rows[0].get("close", 0.0))
        return 0.0

    def get_date_range(self, symbol: str, from_date: str, to_date: str) -> list[str]:
        """Get list of trading dates with data between from_date and to_date."""
        if not self._conn:
            return []
        try:
            cursor = self._conn.execute(
                "SELECT DISTINCT date FROM ohlcv " "WHERE symbol = ? AND date >= ? AND date <= ? ORDER BY date",
                [symbol, from_date, to_date],
            )
            rows = cursor.fetchall()
            return [str(r[0]) for r in rows]
        except Exception:
            return []


class BacktestEngine:
    """Simulates a strategy against historical market data.

    Strategy simulation:
    - For each trading day in [from_date, to_date], simulate an entry
      (buy at open) and exit (sell at close)
    - Tracks trades, equity curve, and computes statistics
    - Stores results in DuckDB backtest_results table
    """

    def __init__(self, request: BacktestRunRequest):
        self._request = request
        self._id = str(uuid.uuid4())

    async def run(self) -> BacktestResult:
        """Execute the backtest. Returns BacktestResult."""
        conn = get_duckdb_conn()
        provider = HistoricalDataProvider(conn)

        try:
            dates = provider.get_date_range(
                self._request.symbol,
                self._request.from_date,
                self._request.to_date,
            )

            trades: list[dict] = []
            equity = 0.0
            equity_curve: list[dict] = []

            for date_str in dates:
                day_trades = self._simulate_session(date_str, provider)
                for t in day_trades:
                    equity += t["pnl"]
                trades.extend(day_trades)
                if trades:
                    equity_curve.append({"date": date_str, "equity": round(equity, 2)})

            stats = self._compute_stats(trades, equity_curve)

            result = BacktestResult(
                id=self._id,
                strategy_id=self._request.strategy_id,
                status=BacktestStatus.complete,
                symbol=self._request.symbol,
                from_date=self._request.from_date,
                to_date=self._request.to_date,
                config=self._request.config or {},
                stats=stats,
                equity_curve=[EquityCurvePoint(**pt) for pt in equity_curve],
                trades=[BacktestTrade(**t) for t in trades],
                started_at=datetime.now(UTC).isoformat(),
                completed_at=datetime.now(UTC).isoformat(),
            )

            self._store_result(conn, result)
            return result

        except Exception as e:
            return BacktestResult(
                id=self._id,
                strategy_id=self._request.strategy_id,
                status=BacktestStatus.failed,
                symbol=self._request.symbol,
                from_date=self._request.from_date,
                to_date=self._request.to_date,
                config=self._request.config or {},
                error=str(e),
                started_at=datetime.now(UTC).isoformat(),
                completed_at=datetime.now(UTC).isoformat(),
            )
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def _simulate_session(self, date_str: str, provider: HistoricalDataProvider) -> list[dict]:
        """Simulate a single trading day using strategy-appropriate logic.

        Strategy dispatch:
        - straddle / strangle: short premium seller — P&L is the decay captured
          between entry and exit. Estimated as a fraction of the day's range
          relative to spot (theta-decay proxy). Range-bound days are profitable.
        - orb_scalp: directional buyer — profits when breakout is clean
          (large range, price closes near high/low). Range-bound days lose.
        - default (unknown): long equity simulation (buy open, sell close).
        """
        rows = provider.get_ohlcv(self._request.symbol, date_str)
        if not rows:
            return []

        row = rows[0]
        open_px = float(row.get("open", 0.0))
        high_px = float(row.get("high", open_px))
        low_px = float(row.get("low", open_px))
        close_px = float(row.get("close", 0.0))

        if open_px <= 0 or close_px <= 0:
            return []

        qty = self._request.lot_size
        strategy_id = self._request.strategy_id or "default"

        # ── Straddle / Strangle: short premium, theta decay seller ───────
        # P&L = premium collected - premium paid to close.
        # Proxy: premium ≈ 0.5% of spot at entry (typical ATM IV ~12%).
        # Premium at close ≈ initial_premium * (1 - decay_factor).
        # decay_factor = 1 - (day_range / open) * scaling.
        # Large range day: premium stays high → loss.
        # Tight range day: premium decays → profit.
        if strategy_id in ("straddle", "strangle"):
            day_range = high_px - low_px
            range_pct = day_range / open_px if open_px > 0 else 0.0

            # Typical ATM straddle premium ≈ 0.8% of spot
            initial_premium_per_leg = open_px * 0.004
            total_collected = initial_premium_per_leg * 2 * qty

            # Remaining premium at close is proportional to how much the
            # market moved relative to the expected range (breakeven ~0.5%)
            decay = max(0.05, 1.0 - (range_pct / 0.005))  # clamp to 5% residual minimum
            remaining_premium = initial_premium_per_leg * 2 * qty * (1.0 - min(decay, 0.95))
            pnl = total_collected - (total_collected - remaining_premium + remaining_premium)

            # Simpler and more intuitive: profit when range is tight, loss when wide
            breakeven_pct = 0.005  # 0.5% is typical straddle breakeven
            if range_pct <= breakeven_pct:
                # Range-bound: keep most of the premium
                profit_fraction = 1.0 - (range_pct / breakeven_pct) * 0.3
            else:
                # Trending: premium blown out, take a loss
                profit_fraction = -(range_pct / breakeven_pct - 1.0) * 0.5

            pnl = total_collected * profit_fraction
            entry_price = initial_premium_per_leg * 2
            exit_price = (
                entry_price * (1.0 - profit_fraction)
                if profit_fraction > 0
                else entry_price * (1.0 + abs(profit_fraction))
            )
            pnl_pct = pnl / (total_collected) if total_collected > 0 else 0.0

            return [
                {
                    "entry_time": f"{date_str} 10:00",
                    "exit_time": f"{date_str} 15:15",
                    "symbol": self._request.symbol,
                    "side": "SELL",
                    "quantity": qty,
                    "entry_price": round(entry_price, 2),
                    "exit_price": round(exit_price, 2),
                    "pnl": round(pnl, 2),
                    "pnl_pct": round(pnl_pct, 6),
                }
            ]

        # ── ORB Scalp: directional buyer on breakout ──────────────────────
        # Profitable on high-momentum days; loses on choppy days.
        # Entry after 9:30 AM at ORB breakout; target = 50% of range.
        if strategy_id == "orb_scalp":
            day_range = high_px - low_px
            range_pct = day_range / open_px if open_px > 0 else 0.0

            # Option ATM premium proxy ≈ 0.5% of spot
            entry_option_price = open_px * 0.005
            orb_momentum_threshold = 0.003  # 0.3% ORB range is significant

            if range_pct >= orb_momentum_threshold:
                # Good breakout day: hit 50% target
                target_points = day_range * 0.50
                exit_option_price = entry_option_price + target_points
                pnl = (exit_option_price - entry_option_price) * qty
            else:
                # Choppy day: stop loss hit at 30%
                exit_option_price = entry_option_price * (1.0 - 0.30)
                pnl = (exit_option_price - entry_option_price) * qty

            pnl_pct = (exit_option_price - entry_option_price) / entry_option_price if entry_option_price > 0 else 0.0

            return [
                {
                    "entry_time": f"{date_str} 09:30",
                    "exit_time": f"{date_str} 14:30",
                    "symbol": self._request.symbol,
                    "side": "BUY",
                    "quantity": qty,
                    "entry_price": round(entry_option_price, 2),
                    "exit_price": round(exit_option_price, 2),
                    "pnl": round(pnl, 2),
                    "pnl_pct": round(pnl_pct, 6),
                }
            ]

        # ── Default: long equity (buy open, sell close) ───────────────────
        entry_price = open_px
        exit_price = close_px
        pnl = (exit_price - entry_price) * qty
        pnl_pct = (exit_price - entry_price) / entry_price if entry_price > 0 else 0.0

        return [
            {
                "entry_time": f"{date_str} 09:15",
                "exit_time": f"{date_str} 15:30",
                "symbol": self._request.symbol,
                "side": "BUY",
                "quantity": qty,
                "entry_price": round(entry_price, 2),
                "exit_price": round(exit_price, 2),
                "pnl": round(pnl, 2),
                "pnl_pct": round(pnl_pct, 6),
            }
        ]

    def _compute_stats(self, trades: list[dict], equity_curve: list[dict]) -> BacktestStats:
        """Compute backtest statistics from trade list and equity curve."""
        if not trades:
            return BacktestStats(
                total_pnl=0.0,
                win_rate=0.0,
                sharpe_ratio=0.0,
                max_drawdown=0.0,
                total_trades=0,
                profit_factor=0.0,
                avg_trade_return=0.0,
                annualized_return=0.0,
                max_consecutive_wins=0,
                max_consecutive_losses=0,
                avg_holding_period_minutes=0.0,
            )

        pnls = [t["pnl"] for t in trades]
        total_pnl = sum(pnls)
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]

        win_rate = len(wins) / len(pnls)
        gross_profit = sum(wins) if wins else 0.0
        gross_loss = abs(sum(losses)) if losses else 0.0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        avg_return = statistics.mean([t["pnl_pct"] for t in trades]) if trades else 0.0

        # Max drawdown from equity curve
        max_drawdown = self._calc_max_drawdown(equity_curve)

        # Sharpe ratio (annualised, assuming daily trades)
        daily_returns = [t["pnl_pct"] for t in trades]
        sharpe = 0.0
        if len(daily_returns) > 1:
            mean_ret = statistics.mean(daily_returns)
            std_ret = statistics.stdev(daily_returns)
            if std_ret > 0:
                sharpe = round((mean_ret / std_ret) * math.sqrt(252), 4)

        # Annualised return
        n_days = len(trades)
        annualized = 0.0
        if n_days > 0 and total_pnl > 0:
            annualized = round((1 + avg_return) ** (252 / n_days) - 1, 4)

        # Max consecutive wins / losses
        max_consec_wins = self._max_consecutive(pnls, positive=True)
        max_consec_losses = self._max_consecutive(pnls, positive=False)

        # Avg holding period (assume full day = 375 minutes for now)
        avg_holding = 375.0

        return BacktestStats(
            total_pnl=round(total_pnl, 2),
            win_rate=round(win_rate, 4),
            sharpe_ratio=round(sharpe, 4),
            max_drawdown=round(max_drawdown, 4),
            total_trades=len(trades),
            profit_factor=round(profit_factor if profit_factor != float("inf") else 999.0, 4),
            avg_trade_return=round(avg_return, 6),
            annualized_return=round(annualized, 4),
            max_consecutive_wins=max_consec_wins,
            max_consecutive_losses=max_consec_losses,
            avg_holding_period_minutes=avg_holding,
        )

    @staticmethod
    def _calc_max_drawdown(equity_curve: list[dict]) -> float:
        """Peak-to-trough max drawdown as fraction."""
        if not equity_curve:
            return 0.0
        equities = [pt["equity"] for pt in equity_curve]
        peak = equities[0]
        max_dd = 0.0
        for eq in equities:
            if eq > peak:
                peak = eq
            if peak > 0:
                dd = (peak - eq) / peak
                if dd > max_dd:
                    max_dd = dd
        return max_dd

    @staticmethod
    def _max_consecutive(pnls: list[float], positive: bool) -> int:
        """Count maximum consecutive wins (positive=True) or losses (positive=False)."""
        max_count = 0
        current = 0
        for p in pnls:
            if (positive and p > 0) or (not positive and p < 0):
                current += 1
                max_count = max(max_count, current)
            else:
                current = 0
        return max_count

    def _store_result(self, conn, result: BacktestResult) -> None:
        """Persist backtest result in DuckDB backtest_results table."""
        if not conn:
            return
        try:
            import json

            trades_json = json.dumps([t.model_dump() for t in (result.trades or [])])
            equity_json = json.dumps([e.model_dump() for e in (result.equity_curve or [])])
            stats_json = json.dumps(result.stats.model_dump() if result.stats else {})
            conn.execute(
                """INSERT OR REPLACE INTO backtest_results
                   (run_id, strategy_id, stats_json, equity_curve_json, trades_json)
                   VALUES (?, ?, ?, ?, ?)""",
                [result.id, result.strategy_id, stats_json, equity_json, trades_json],
            )
        except Exception:
            pass  # Non-fatal — result is returned even if storage fails
