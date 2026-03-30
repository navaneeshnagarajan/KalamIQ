"""
Tests for Phase 9: Telegram wiring, kill switch config, WS reader.
"""

import asyncio

import pytest

from api.core.config import get_settings

# ── Kill Switch Config ──────────────────────────────────────────


def test_kill_switch_config_defaults():
    """Kill switch is disabled by default with 50K threshold."""
    settings = get_settings()
    assert settings.kill_switch_enabled is False
    assert settings.kill_switch_loss_inr == 50000.0


# ── WS Reader ──────────────────────────────────────────────────


def test_ws_reader_class_init():
    """WS reader can be instantiated with config."""
    from api.services.broker.ws_reader import OpenAlgoWSReader

    reader = OpenAlgoWSReader(
        openalgo_host="http://localhost:5000",
        api_key="test-key",
        symbols=["NIFTY", "BANKNIFTY"],
    )
    assert reader.host == "http://localhost:5000"
    assert reader.api_key == "test-key"
    assert reader.symbols == ["NIFTY", "BANKNIFTY"]
    assert reader._stop is False


def test_ws_reader_default_symbols():
    """WS reader defaults to NIFTY + BANKNIFTY."""
    from api.services.broker.ws_reader import OpenAlgoWSReader

    reader = OpenAlgoWSReader(
        openalgo_host="http://localhost:5000",
        api_key="key",
    )
    assert "NIFTY" in reader.symbols
    assert "BANKNIFTY" in reader.symbols


@pytest.mark.asyncio
async def test_ws_reader_start_stop():
    """WS reader start/stop lifecycle (no actual WS connection)."""
    from api.services.broker.ws_reader import OpenAlgoWSReader

    reader = OpenAlgoWSReader(
        openalgo_host="http://localhost:5000",
        api_key="test",
    )
    # Start creates a task
    await reader.start()
    assert reader._task is not None
    assert not reader._task.done()

    # Stop cancels it
    await reader.stop()
    assert reader._stop is True


@pytest.mark.asyncio
async def test_ws_reader_singleton_no_key():
    """start_ws_reader() is a no-op when API key is not set."""
    from api.services.broker.ws_reader import start_ws_reader, stop_ws_reader

    # With empty API key, should not start
    await start_ws_reader()
    # Should not crash even without Redis or OpenAlgo
    await stop_ws_reader()


# ── Strategy Manager Telegram Integration ────────────────────────


def test_strategy_manager_has_pnl_monitor():
    """Strategy manager has the PnL monitor method."""
    from api.services.strategies.manager import StrategyManager

    manager = StrategyManager()
    assert hasattr(manager, "_monitor_daily_pnl")
    assert asyncio.iscoroutinefunction(manager._monitor_daily_pnl)


def test_strategy_manager_has_telegram_helpers():
    """Strategy manager has fire-and-forget Telegram helper methods."""

    # Check the module has the private telegram helpers
    import api.services.strategies.manager as mgr_module

    # The helpers should be defined (either as methods or module-level functions)
    source = open(mgr_module.__file__).read()
    assert "send_strategy_started" in source or "_tg_strategy_started" in source
    assert "send_strategy_stopped" in source or "_tg_strategy_stopped" in source
    assert "send_error_alert" in source or "_tg_error_alert" in source
