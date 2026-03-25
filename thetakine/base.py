"""
thetakine.base — Abstract base class for all ThetaKine strategies.

All strategies inherit from BaseStrategy and implement entry(), adjust(), exit().
Supports both live trading (via OpenAlgo API) and backtesting on historical Parquet data.
"""

import functools
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import time
from datetime import date, datetime
from datetime import time as dt_time
from datetime import timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from openalgo import api as OpenAlgoAPI

IST = ZoneInfo("Asia/Kolkata")

logger = logging.getLogger("thetakine")


@functools.lru_cache(maxsize=None)
def _nse_holidays(year: int) -> set[date]:
    """Fetch NSE trading holidays for a given year using jugaad-data.

    Falls back to an empty set if jugaad-data is unavailable or the API fails,
    so strategies still run on weekdays even without the holiday calendar.
    """
    try:
        from jugaad_data.nse import NSELive
        nse = NSELive()
        holidays_raw = nse.holiday_list()
        # API returns a dict with keys like "CM", "FO", etc.
        cm_holidays = holidays_raw.get("CM", []) if isinstance(holidays_raw, dict) else holidays_raw
        dates = set()
        for h in cm_holidays:
            try:
                d = pd.to_datetime(h.get("tradingDate", h.get("date", ""))).date()
                if d.year == year:
                    dates.add(d)
            except Exception:
                continue
        return dates
    except Exception as e:
        logger.warning("Could not fetch NSE holidays via jugaad-data: %s — assuming none", e)
        return set()


def is_trading_day(d: date) -> bool:
    """Return True if *d* is a weekday and not an NSE holiday."""
    if d.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    return d not in _nse_holidays(d.year)


@dataclass
class RiskParams:
    """Per-strategy risk limits."""
    max_loss_per_day: float = 10_000.0       # ₹ absolute
    max_loss_per_trade: float = 5_000.0
    max_position_value: float = 500_000.0
    trailing_sl_points: float = 0.0


@dataclass
class StrategyConfig:
    """Common configuration shared by all ThetaKine strategies."""
    symbol: str = "NIFTY"
    exchange: str = "NFO"
    product_type: str = "MIS"
    lot_size: int = 75
    max_rolls: int = 3
    entry_time: dt_time = dt_time(10, 0)   # 10:00 AM IST
    exit_time: dt_time = dt_time(15, 15)   # 3:15 PM IST
    risk: RiskParams = field(default_factory=RiskParams)

    # OpenAlgo connection (live mode only)
    openalgo_host: str = "http://10.10.10.1:5000"
    openalgo_api_key: str = ""
    strategy_tag: str = "ThetaKine"


@dataclass
class Trade:
    """Record of a single leg entry or exit."""
    timestamp: datetime
    symbol: str
    action: str          # BUY / SELL
    quantity: int
    price: float
    order_id: str = ""
    tag: str = ""


@dataclass
class BacktestResult:
    """Summary statistics returned by backtest()."""
    total_trades: int = 0
    winners: int = 0
    losers: int = 0
    gross_pnl: float = 0.0
    net_pnl: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    daily_pnl: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))

    def summary(self) -> str:
        return (
            f"Trades: {self.total_trades} | Win rate: {self.win_rate:.1%} | "
            f"PnL: ₹{self.net_pnl:,.0f} | Sharpe: {self.sharpe_ratio:.2f} | "
            f"Max DD: ₹{self.max_drawdown:,.0f} | PF: {self.profit_factor:.2f}"
        )


class BaseStrategy(ABC):
    """Abstract base for all ThetaKine autonomous strategies.

    Subclasses must implement:
        entry(dt, spot, chain)  — open positions
        adjust(dt, spot, chain) — roll / hedge mid-session
        exit(dt, spot, chain)   — close all positions

    The run_live() loop calls these at the right times.
    backtest() simulates the same logic on a historical DataFrame.
    """

    def __init__(self, config: StrategyConfig):
        self.cfg = config
        self.trades: list[Trade] = []
        self.rolls_today: int = 0
        self._client: OpenAlgoAPI | None = None

    # ── OpenAlgo client (lazy) ───────────────────────────────────────────

    @property
    def client(self) -> OpenAlgoAPI:
        if self._client is None:
            if not self.cfg.openalgo_api_key:
                raise RuntimeError("openalgo_api_key is required for live trading")
            self._client = OpenAlgoAPI(
                api_key=self.cfg.openalgo_api_key,
                host=self.cfg.openalgo_host,
            )
        return self._client

    # ── Helpers for subclasses ───────────────────────────────────────────

    def place_order(self, symbol: str, action: str, quantity: int, position_size: int) -> dict:
        """Place a smart order via OpenAlgo and record the trade."""
        resp = self.client.placesmartorder(
            strategy=self.cfg.strategy_tag,
            symbol=symbol,
            action=action,
            exchange=self.cfg.exchange,
            product=self.cfg.product_type,
            quantity=quantity,
            position_size=position_size,
        )
        logger.info("Order %s %s %d x %s → %s", action, symbol, quantity, self.cfg.strategy_tag, resp)
        self.trades.append(Trade(
            timestamp=datetime.now(IST),
            symbol=symbol,
            action=action,
            quantity=quantity,
            price=0.0,  # filled price comes from tradebook later
            order_id=str(resp.get("orderid", "")),
            tag=self.cfg.strategy_tag,
        ))
        return resp

    def close_all(self) -> dict:
        """Close all positions for this strategy tag."""
        resp = self.client.closeposition(strategy=self.cfg.strategy_tag)
        logger.info("Close all positions for %s → %s", self.cfg.strategy_tag, resp)
        return resp

    def get_spot_price(self) -> float:
        """Fetch current spot LTP for the underlying index."""
        exchange = "NSE_INDEX" if self.cfg.symbol in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX") else "NSE"
        resp = self.client.quotes(symbol=self.cfg.symbol, exchange=exchange)
        return float(resp.get("ltp", 0))

    def get_atm_strike(self, spot: float) -> float:
        """Round spot to nearest strike interval (50 for NIFTY, 100 for BANKNIFTY)."""
        interval = 100 if self.cfg.symbol == "BANKNIFTY" else 50
        return round(spot / interval) * interval

    def now_ist(self) -> datetime:
        return datetime.now(IST)

    # ── Abstract interface ───────────────────────────────────────────────

    @abstractmethod
    def entry(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Open initial positions. Called once at entry_time."""
        ...

    @abstractmethod
    def adjust(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Mid-session adjustment (roll, hedge). Called every tick/bar."""
        ...

    @abstractmethod
    def exit(self, dt: datetime, spot: float, chain: dict | None) -> None:
        """Close all positions. Called at exit_time or on risk breach."""
        ...

    @abstractmethod
    def backtest(self, df: pd.DataFrame) -> BacktestResult:
        """Run strategy on historical data and return performance metrics.

        Parameters
        ----------
        df : pd.DataFrame
            Historical options data with columns:
            timestamp, open, high, low, close, volume, iv, oi, spot, strike, symbol
            (Dhan Parquet format from data/dhan_downloader.py)

        Returns
        -------
        BacktestResult with Sharpe, max drawdown, win rate, profit factor.
        """
        ...

    # ── Live execution loop ──────────────────────────────────────────────

    def run_live(self, poll_interval_sec: float = 5.0) -> None:
        """Main live trading loop. Runs entry → adjust → exit for one session.

        Call this from a scheduler (cron / systemd timer) on trading days.
        """
        today = self.now_ist().date()

        if not is_trading_day(today):
            logger.info("Not a trading day (%s) — skipping.", today)
            return

        logger.info("=== %s live session starting for %s ===", type(self).__name__, today)
        self.rolls_today = 0
        entered = False

        try:
            while True:
                now = self.now_ist()
                t = now.time()

                # Past exit time — force close
                if t >= self.cfg.exit_time:
                    if entered:
                        spot = self.get_spot_price()
                        self.exit(now, spot, None)
                        logger.info("Exit time reached. Session complete.")
                    break

                # Entry window
                if not entered and t >= self.cfg.entry_time:
                    spot = self.get_spot_price()
                    self.entry(now, spot, None)
                    entered = True
                    logger.info("Entry complete at spot=%.2f", spot)

                # Adjustment ticks
                if entered:
                    spot = self.get_spot_price()
                    self.adjust(now, spot, None)

                time.sleep(poll_interval_sec)

        except KeyboardInterrupt:
            logger.warning("Interrupted — closing all positions.")
            self.close_all()
        except Exception:
            logger.exception("Unhandled error — closing all positions.")
            self.close_all()
            raise
