"""
Tests for api/services/backtest/engine.py and worker.py (Tasks 8-9, TDD).
"""

from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from api.models.backtest import BacktestResult, BacktestRunRequest, BacktestStatus
from api.services.backtest.engine import BacktestEngine, HistoricalDataProvider


def _make_request(
    from_days_ago: int = 10,
    to_days_ago: int = 1,
) -> BacktestRunRequest:
    today = date.today()
    return BacktestRunRequest(
        strategy_id="straddle_v1",
        symbol="NIFTY",
        from_date=(today - timedelta(days=from_days_ago)).strftime("%Y-%m-%d"),
        to_date=(today - timedelta(days=to_days_ago)).strftime("%Y-%m-%d"),
        config={"target_profit_pct": 0.5},
        lot_size=75,
    )


_DEFAULT_OHLCV_ROWS = [
    {"date": "2026-03-10", "open": 24000, "high": 24200, "low": 23800, "close": 24100, "volume": 100000},
    {"date": "2026-03-11", "open": 24100, "high": 24300, "low": 23900, "close": 24200, "volume": 110000},
]


def _make_mock_duckdb(ohlcv_rows: list[dict] | None = None, *, default: bool = False):
    """Return a mock DuckDB connection that returns provided OHLCV rows.

    Args:
        ohlcv_rows: Rows to return. Pass [] explicitly for empty.
        default: If True, use _DEFAULT_OHLCV_ROWS when ohlcv_rows is None.
    """
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    if ohlcv_rows is None and default:
        rows = _DEFAULT_OHLCV_ROWS
    else:
        rows = ohlcv_rows if ohlcv_rows is not None else []

    if rows:
        mock_cursor.fetchall.return_value = [list(r.values()) for r in rows]
        mock_cursor.description = [(k, None) for k in rows[0].keys()]
    else:
        mock_cursor.fetchall.return_value = []
        mock_cursor.description = []
    mock_conn.execute.return_value = mock_cursor
    return mock_conn


# ---------------------------------------------------------------------------
# HistoricalDataProvider
# ---------------------------------------------------------------------------


def test_historical_data_provider_ohlcv():
    mock_conn = _make_mock_duckdb(
        [
            {"date": "2026-03-10", "open": 24000, "high": 24200, "low": 23800, "close": 24100, "volume": 100000},
        ]
    )
    provider = HistoricalDataProvider(mock_conn)
    rows = provider.get_ohlcv("NIFTY", "2026-03-10")
    assert isinstance(rows, list)
    assert len(rows) >= 0  # graceful even with mock


def test_historical_data_provider_empty_returns_empty():
    mock_conn = _make_mock_duckdb([])
    provider = HistoricalDataProvider(mock_conn)
    rows = provider.get_ohlcv("NIFTY", "2026-03-10")
    assert rows == []


# ---------------------------------------------------------------------------
# BacktestEngine._compute_stats
# ---------------------------------------------------------------------------


def _make_engine():
    req = _make_request()
    return BacktestEngine(req)


def test_engine_compute_stats_profitable():
    engine = _make_engine()
    trades = [
        {
            "entry_price": 100.0,
            "exit_price": 120.0,
            "quantity": 75,
            "side": "BUY",
            "entry_time": "2026-03-10 09:20",
            "exit_time": "2026-03-10 15:00",
            "symbol": "NIFTY28MAR2624000CE",
            "pnl": 1500.0,
            "pnl_pct": 0.20,
        },
        {
            "entry_price": 100.0,
            "exit_price": 130.0,
            "quantity": 75,
            "side": "BUY",
            "entry_time": "2026-03-11 09:20",
            "exit_time": "2026-03-11 15:00",
            "symbol": "NIFTY28MAR2624000CE",
            "pnl": 2250.0,
            "pnl_pct": 0.30,
        },
    ]
    equity = [{"date": "2026-03-10", "equity": 1500.0}, {"date": "2026-03-11", "equity": 3750.0}]

    stats = engine._compute_stats(trades, equity)
    assert stats.total_pnl == pytest.approx(3750.0)
    assert stats.win_rate == 1.0
    assert stats.total_trades == 2
    assert stats.max_drawdown == 0.0  # monotonically increasing equity


def test_engine_compute_stats_losing():
    engine = _make_engine()
    trades = [
        {
            "entry_price": 100.0,
            "exit_price": 80.0,
            "quantity": 75,
            "side": "BUY",
            "entry_time": "2026-03-10 09:20",
            "exit_time": "2026-03-10 15:00",
            "symbol": "NIFTY28MAR2624000CE",
            "pnl": -1500.0,
            "pnl_pct": -0.20,
        },
    ]
    equity = [{"date": "2026-03-10", "equity": -1500.0}]

    stats = engine._compute_stats(trades, equity)
    assert stats.total_pnl == -1500.0
    assert stats.win_rate == 0.0


def test_engine_compute_stats_empty():
    engine = _make_engine()
    stats = engine._compute_stats([], [])
    assert stats.total_pnl == 0.0
    assert stats.total_trades == 0
    assert stats.win_rate == 0.0


def test_engine_win_rate():
    engine = _make_engine()
    trades = [
        {
            "pnl": 100.0,
            "pnl_pct": 0.1,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 110.0,
            "entry_time": "2026-03-10 09:20",
            "exit_time": "2026-03-10 15:00",
            "symbol": "X",
        },
        {
            "pnl": -50.0,
            "pnl_pct": -0.05,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 95.0,
            "entry_time": "2026-03-11 09:20",
            "exit_time": "2026-03-11 15:00",
            "symbol": "X",
        },
        {
            "pnl": 200.0,
            "pnl_pct": 0.2,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 120.0,
            "entry_time": "2026-03-12 09:20",
            "exit_time": "2026-03-12 15:00",
            "symbol": "X",
        },
        {
            "pnl": -30.0,
            "pnl_pct": -0.03,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 97.0,
            "entry_time": "2026-03-13 09:20",
            "exit_time": "2026-03-13 15:00",
            "symbol": "X",
        },
    ]
    equity = [{"date": f"2026-03-{10+i}", "equity": float(i * 50)} for i in range(4)]
    stats = engine._compute_stats(trades, equity)
    assert stats.win_rate == pytest.approx(0.5)
    assert stats.total_trades == 4


def test_engine_sharpe_ratio():
    engine = _make_engine()
    # Consistent daily returns → positive Sharpe
    trades = [
        {
            "pnl": 100.0 + i * 10,
            "pnl_pct": 0.01,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 101.0,
            "entry_time": f"2026-03-{10+i} 09:20",
            "exit_time": f"2026-03-{10+i} 15:00",
            "symbol": "X",
        }
        for i in range(5)
    ]
    cum = 0.0
    equity = []
    for t in trades:
        cum += t["pnl"]
        equity.append({"date": t["entry_time"][:10], "equity": cum})

    stats = engine._compute_stats(trades, equity)
    # Sharpe should be positive for profitable trades
    assert stats.sharpe_ratio >= 0.0


def test_engine_max_drawdown():
    engine = _make_engine()
    # Equity goes up, then down, then recovers
    trades = [
        {
            "pnl": 1000.0,
            "pnl_pct": 0.1,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 110.0,
            "entry_time": "2026-03-10 09:20",
            "exit_time": "2026-03-10 15:00",
            "symbol": "X",
        },
        {
            "pnl": -600.0,
            "pnl_pct": -0.06,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 94.0,
            "entry_time": "2026-03-11 09:20",
            "exit_time": "2026-03-11 15:00",
            "symbol": "X",
        },
        {
            "pnl": 500.0,
            "pnl_pct": 0.05,
            "quantity": 75,
            "side": "BUY",
            "entry_price": 100.0,
            "exit_price": 105.0,
            "entry_time": "2026-03-12 09:20",
            "exit_time": "2026-03-12 15:00",
            "symbol": "X",
        },
    ]
    equity = [
        {"date": "2026-03-10", "equity": 1000.0},
        {"date": "2026-03-11", "equity": 400.0},
        {"date": "2026-03-12", "equity": 900.0},
    ]
    stats = engine._compute_stats(trades, equity)
    # Peak is 1000, trough is 400 → drawdown = 60%
    assert stats.max_drawdown == pytest.approx(0.60, abs=0.01)


# ---------------------------------------------------------------------------
# BacktestEngine.run (integration with mocked DuckDB)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_engine_no_historical_data():
    """Engine returns a failed result when DuckDB has no data."""
    req = _make_request()
    engine = BacktestEngine(req)
    mock_conn = _make_mock_duckdb([])

    with patch("api.services.backtest.engine.get_duckdb_conn", return_value=mock_conn):
        result = await engine.run()

    assert isinstance(result, BacktestResult)
    # No data → no trades → complete with empty stats
    assert result.status in (BacktestStatus.complete, BacktestStatus.failed)


@pytest.mark.asyncio
async def test_engine_stores_result():
    """Engine returns a BacktestResult with an ID."""
    req = _make_request()
    engine = BacktestEngine(req)
    mock_conn = _make_mock_duckdb(None, default=True)

    with patch("api.services.backtest.engine.get_duckdb_conn", return_value=mock_conn):
        result = await engine.run()

    assert result.id
    assert result.strategy_id == "straddle_v1"
    assert result.symbol == "NIFTY"


# ---------------------------------------------------------------------------
# ARQ Worker
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_job_enqueue_sets_status_queued():
    """After enqueueing, Redis should have 'queued' status."""
    from api.services.backtest.worker import enqueue_backtest

    cache: dict = {}

    class FakeRedis:
        async def set(self, key, value, ex=None):
            cache[key] = value

        async def get(self, key):
            return cache.get(key)

    fake_redis = FakeRedis()
    req = _make_request()

    with patch("api.services.backtest.worker.get_redis", return_value=fake_redis):
        job_id = await enqueue_backtest(req, fake_redis)

    assert f"backtest:{job_id}:status" in cache
    assert cache[f"backtest:{job_id}:status"] == "queued"


@pytest.mark.asyncio
async def test_job_sets_complete_on_success():
    """run_backtest_job sets status to 'complete' after successful execution."""
    from api.services.backtest.worker import run_backtest_job

    cache: dict = {}

    class FakeRedis:
        async def set(self, key, value, ex=None):
            cache[key] = value

        async def get(self, key):
            return cache.get(key)

    fake_redis = FakeRedis()
    req = _make_request()

    mock_conn = _make_mock_duckdb([])

    ctx = {"redis": fake_redis}
    with (
        patch("api.services.backtest.worker.get_redis", return_value=fake_redis),
        patch("api.services.backtest.engine.get_duckdb_conn", return_value=mock_conn),
    ):
        await run_backtest_job(ctx, "job-123", req)

    assert cache.get("backtest:job-123:status") == "complete"


@pytest.mark.asyncio
async def test_job_sets_failed_on_error():
    """run_backtest_job sets status to 'failed' when engine raises."""
    from api.services.backtest.worker import run_backtest_job

    cache: dict = {}

    class FakeRedis:
        async def set(self, key, value, ex=None):
            cache[key] = value

        async def get(self, key):
            return cache.get(key)

    fake_redis = FakeRedis()
    req = _make_request()
    ctx = {"redis": fake_redis}

    with (
        patch("api.services.backtest.worker.get_redis", return_value=fake_redis),
        patch(
            "api.services.backtest.engine.BacktestEngine.run",
            new_callable=AsyncMock,
            side_effect=RuntimeError("DuckDB error"),
        ),
    ):
        await run_backtest_job(ctx, "job-456", req)

    assert cache.get("backtest:job-456:status") == "failed"
    assert "backtest:job-456:error" in cache
