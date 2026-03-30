"""
Strategy Lifecycle Manager.

Singleton that manages all strategy instances:
- Registry of available strategies
- start(id, mode, config) -- creates asyncio task
- stop(id) -- cancels task, closes positions
- get_status(id?) -- current state of one or all
- Persists state to SQLite
- Publishes status changes to Redis pub/sub
- Telegram alerts on start/stop/error (Task 1)
- Auto kill switch via periodic PnL monitor (Task 2)
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any

import aiosqlite

from api.core.config import get_settings
from api.core.database import get_db_path
from api.models.strategy import (
    STRATEGY_CONFIG_MAP,
    STRATEGY_DISPLAY_NAMES,
    StrategyId,
    StrategyState,
    StrategyStatusResponse,
    TradingMode,
)
from api.services.broker.openalgo import OpenAlgoBroker, get_broker
from api.services.strategies.base import IST, AsyncBaseStrategy
from api.services.strategies.orb_scalp import ORBScalpStrategy
from api.services.strategies.straddle import StraddleStrategy
from api.services.strategies.strangle import StrangleStrategy

logger = logging.getLogger("kalamiq.strategies.manager")


def _create_strategy(
    strategy_id: StrategyId,
    config_dict: dict[str, Any],
    broker: OpenAlgoBroker,
) -> AsyncBaseStrategy:
    """Factory to create a strategy instance from ID and config dict."""
    config_cls = STRATEGY_CONFIG_MAP[strategy_id]
    config = config_cls(**config_dict)

    if strategy_id == StrategyId.STRADDLE:
        return StraddleStrategy(config=config, broker=broker)
    elif strategy_id == StrategyId.STRANGLE:
        return StrangleStrategy(config=config, broker=broker)
    elif strategy_id == StrategyId.ORB_SCALP:
        return ORBScalpStrategy(config=config, broker=broker)
    else:
        raise ValueError(f"Unknown strategy: {strategy_id}")


class StrategyManager:
    """Manages strategy lifecycle: start, stop, monitor."""

    def __init__(self, broker: OpenAlgoBroker | None = None):
        self._broker = broker or get_broker()
        self._strategies: dict[str, AsyncBaseStrategy] = {}
        self._tasks: dict[str, asyncio.Task] = {}
        self._configs: dict[str, dict[str, Any]] = {}
        self._modes: dict[str, TradingMode] = {}
        self._started_at: dict[str, str] = {}
        self._stopped_at: dict[str, str] = {}
        self._error_messages: dict[str, str] = {}
        self._status_callbacks: list = []
        self._lock = asyncio.Lock()  # Prevent concurrent start/stop race (review I5)
        self._pnl_monitor_task: asyncio.Task | None = None  # Task 2: kill switch monitor

    # ── Initialization ───────────────────────────────────────────────

    async def initialize(self) -> None:
        """Load saved strategy configs from SQLite."""
        try:
            async with aiosqlite.connect(get_db_path()) as db:
                db.row_factory = aiosqlite.Row
                async with db.execute("SELECT strategy_id, config_json FROM strategy_configs") as cursor:
                    async for row in cursor:
                        sid = row["strategy_id"]
                        config = json.loads(row["config_json"])
                        self._configs[sid] = config
                        logger.info("Loaded config for %s", sid)
        except Exception as e:
            logger.warning("Failed to load strategy configs: %s", e)

        # Ensure default configs exist for all strategies
        for sid in StrategyId:
            if sid.value not in self._configs:
                config_cls = STRATEGY_CONFIG_MAP[sid]
                self._configs[sid.value] = config_cls().model_dump()

        # Task 2: Start kill switch PnL monitor
        self._pnl_monitor_task = asyncio.create_task(
            self._monitor_daily_pnl(),
            name="pnl-kill-switch-monitor",
        )

    async def shutdown(self) -> None:
        """Stop all running strategies gracefully."""
        # Task 2: Cancel PnL monitor first
        if self._pnl_monitor_task and not self._pnl_monitor_task.done():
            self._pnl_monitor_task.cancel()
            try:
                await self._pnl_monitor_task
            except (asyncio.CancelledError, Exception):
                pass
        for sid in list(self._tasks.keys()):
            await self.stop(sid)
        logger.info("All strategies stopped.")

    # ── Status ───────────────────────────────────────────────────────

    def get_state(self, strategy_id: str) -> StrategyState:
        """Get current state of a strategy."""
        if strategy_id in self._strategies:
            return self._strategies[strategy_id].state
        return StrategyState.IDLE

    def get_status(self, strategy_id: str) -> StrategyStatusResponse:
        """Get full status of a single strategy."""
        sid = strategy_id
        strat = self._strategies.get(sid)
        config = self._configs.get(sid, {})

        # Safe display name lookup
        try:
            display_name = STRATEGY_DISPLAY_NAMES.get(StrategyId(sid), sid.replace("_", " ").title())
        except ValueError:
            display_name = sid.replace("_", " ").title()

        return StrategyStatusResponse(
            id=sid,
            name=sid,
            display_name=display_name,
            state=strat.state if strat else StrategyState.IDLE,
            mode=self._modes.get(sid, TradingMode.SEMI_AUTO),
            pnl=strat.pnl if strat else 0.0,
            trades=len(strat.trades) if strat else 0,
            started_at=self._started_at.get(sid),
            stopped_at=self._stopped_at.get(sid),
            config=config,
            error_message=self._error_messages.get(sid),
        )

    def get_all_statuses(self) -> list[StrategyStatusResponse]:
        """Get status of all registered strategies."""
        statuses = []
        for sid in StrategyId:
            statuses.append(self.get_status(sid.value))
        return statuses

    # ── Start / Stop ─────────────────────────────────────────────────

    async def start(
        self,
        strategy_id: str,
        mode: TradingMode = TradingMode.SEMI_AUTO,
        config_overrides: dict[str, Any] | None = None,
    ) -> StrategyStatusResponse:
        """Start a strategy (locked to prevent concurrent start race)."""
        async with self._lock:
            return await self._start_inner(strategy_id, mode, config_overrides)

    async def _start_inner(
        self,
        strategy_id: str,
        mode: TradingMode = TradingMode.SEMI_AUTO,
        config_overrides: dict[str, Any] | None = None,
    ) -> StrategyStatusResponse:
        # Validate strategy ID
        try:
            sid_enum = StrategyId(strategy_id)
        except ValueError:
            raise ValueError(f"Unknown strategy: {strategy_id}")

        # Check not already running
        if strategy_id in self._tasks and not self._tasks[strategy_id].done():
            raise RuntimeError(f"Strategy {strategy_id} is already running")

        # Merge config
        base_config = self._configs.get(strategy_id, {}).copy()
        if config_overrides:
            base_config.update(config_overrides)
        self._configs[strategy_id] = base_config

        # Save config to DB
        await self._save_config(strategy_id, base_config)

        # Create strategy instance
        strat = _create_strategy(sid_enum, base_config, self._broker)
        strat.mode = mode
        self._strategies[strategy_id] = strat
        self._modes[strategy_id] = mode
        self._started_at[strategy_id] = datetime.now(IST).isoformat()
        self._stopped_at.pop(strategy_id, None)
        self._error_messages.pop(strategy_id, None)

        # Register status listener
        async def _on_status_change(s: AsyncBaseStrategy):
            await self._publish_status(strategy_id)

        strat.add_status_listener(_on_status_change)

        # Launch as asyncio task
        task = asyncio.create_task(
            self._run_strategy(strategy_id, strat),
            name=f"strategy-{strategy_id}",
        )
        self._tasks[strategy_id] = task

        logger.info("Started %s in %s mode", strategy_id, mode.value)

        # Task 1: Telegram alert — fire-and-forget, non-fatal
        asyncio.create_task(
            self._tg_strategy_started(strategy_id, mode.value),
            name=f"tg-started-{strategy_id}",
        )

        # Record the run
        await self._record_run(strategy_id, "start", mode.value)

        return self.get_status(strategy_id)

    async def stop(self, strategy_id: str) -> StrategyStatusResponse:
        """Stop a running strategy."""
        strat = self._strategies.get(strategy_id)
        task = self._tasks.get(strategy_id)

        if strat:
            strat.request_stop()

        if task and not task.done():
            # Wait for graceful shutdown (max 10s)
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=10.0)
            except TimeoutError:
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass

        self._stopped_at[strategy_id] = datetime.now(IST).isoformat()
        self._tasks.pop(strategy_id, None)

        logger.info("Stopped %s", strategy_id)

        # Task 1: Telegram alert — fire-and-forget, non-fatal
        strat = self._strategies.get(strategy_id)
        pnl = strat.pnl if strat else 0.0
        trades = len(strat.trades) if strat else 0
        asyncio.create_task(
            self._tg_strategy_stopped(strategy_id, pnl, trades),
            name=f"tg-stopped-{strategy_id}",
        )

        await self._record_run(strategy_id, "stop", "")

        return self.get_status(strategy_id)

    # ── Update config ────────────────────────────────────────────────

    async def update_config(self, strategy_id: str, config_updates: dict[str, Any]) -> dict[str, Any]:
        """Update strategy config (must be stopped to update)."""
        if strategy_id in self._tasks and not self._tasks[strategy_id].done():
            raise RuntimeError(f"Cannot update config while {strategy_id} is running. Stop it first.")

        config = self._configs.get(strategy_id, {})
        config.update(config_updates)
        self._configs[strategy_id] = config
        await self._save_config(strategy_id, config)
        return config

    # ── Internal ─────────────────────────────────────────────────────

    async def _run_strategy(self, strategy_id: str, strat: AsyncBaseStrategy) -> None:
        """Wrapper around strategy's run_session with error handling."""
        try:
            await strat.run_session()
        except asyncio.CancelledError:
            logger.info("Strategy %s cancelled", strategy_id)
        except Exception as e:
            error_msg = str(e)
            self._error_messages[strategy_id] = error_msg
            logger.exception("Strategy %s failed: %s", strategy_id, e)
            # Task 1: Telegram error alert — fire-and-forget, non-fatal
            asyncio.create_task(
                self._tg_error_alert(strategy_id, error_msg),
                name=f"tg-error-{strategy_id}",
            )
        finally:
            self._stopped_at[strategy_id] = datetime.now(IST).isoformat()

    async def _save_config(self, strategy_id: str, config: dict[str, Any]) -> None:
        """Persist strategy config to SQLite."""
        try:
            async with aiosqlite.connect(get_db_path()) as db:
                await db.execute(
                    """INSERT INTO strategy_configs (strategy_id, config_json, updated_at)
                       VALUES (?, ?, datetime('now'))
                       ON CONFLICT(strategy_id) DO UPDATE SET
                       config_json = excluded.config_json,
                       updated_at = excluded.updated_at""",
                    (strategy_id, json.dumps(config)),
                )
                await db.commit()
        except Exception as e:
            logger.warning("Failed to save config for %s: %s", strategy_id, e)

    async def _record_run(self, strategy_id: str, action: str, mode: str) -> None:
        """Record a strategy start/stop event."""
        try:
            async with aiosqlite.connect(get_db_path()) as db:
                strat = self._strategies.get(strategy_id)
                pnl = strat.pnl if strat else 0.0
                trades = len(strat.trades) if strat else 0
                await db.execute(
                    """INSERT INTO strategy_runs
                       (strategy_id, action, mode, pnl, trade_count)
                       VALUES (?, ?, ?, ?, ?)""",
                    (strategy_id, action, mode, pnl, trades),
                )
                await db.commit()
        except Exception as e:
            logger.warning("Failed to record run for %s: %s", strategy_id, e)

    async def _publish_status(self, strategy_id: str) -> None:
        """Publish status update to Redis pub/sub (if available)."""
        try:
            from api.core.redis import redis_publish

            status = self.get_status(strategy_id)
            await redis_publish(
                "strategy:status",
                status.model_dump_json(),
            )
        except Exception:
            pass  # Redis might not be available

    # ── Telegram helpers (Task 1) ────────────────────────────────────

    async def _tg_strategy_started(self, strategy_id: str, mode: str) -> None:
        """Send Telegram alert when a strategy starts (non-fatal)."""
        try:
            from api.services.alerts.telegram import get_telegram_service

            tg = get_telegram_service()
            if tg.enabled:
                await tg.send_strategy_started(strategy_id, mode)
        except Exception as e:
            logger.debug("Telegram start alert failed (non-fatal): %s", e)

    async def _tg_strategy_stopped(self, strategy_id: str, pnl: float, trades: int) -> None:
        """Send Telegram alert when a strategy stops (non-fatal)."""
        try:
            from api.services.alerts.telegram import get_telegram_service

            tg = get_telegram_service()
            if tg.enabled:
                await tg.send_strategy_stopped(strategy_id, pnl, trades)
        except Exception as e:
            logger.debug("Telegram stop alert failed (non-fatal): %s", e)

    async def _tg_error_alert(self, strategy_id: str, error_msg: str) -> None:
        """Send Telegram error alert (non-fatal)."""
        try:
            from api.services.alerts.telegram import get_telegram_service

            tg = get_telegram_service()
            if tg.enabled:
                await tg.send_error_alert(strategy_id, error_msg)
        except Exception as e:
            logger.debug("Telegram error alert failed (non-fatal): %s", e)

    # ── Kill switch PnL monitor (Task 2) ────────────────────────────

    async def _monitor_daily_pnl(self) -> None:
        """Background task: check aggregate PnL every 30s, trigger kill switch if threshold breached."""
        while True:
            try:
                await asyncio.sleep(30)
                settings = get_settings()
                kill_enabled = settings.kill_switch_enabled
                if not kill_enabled:
                    continue  # Fast path — monitoring disabled

                threshold = settings.kill_switch_loss_inr
                total_pnl = sum(s.pnl for s in self._strategies.values())

                if total_pnl < -abs(threshold):
                    logger.critical(
                        "KILL SWITCH: Daily loss %.2f exceeds threshold %.2f",
                        abs(total_pnl),
                        threshold,
                    )
                    # Send Telegram BEFORE stopping (shutdown may cancel this task)
                    try:
                        from api.services.alerts.telegram import get_telegram_service

                        tg = get_telegram_service()
                        if tg.enabled:
                            await tg.send_error_alert(
                                "ALL",
                                f"KILL SWITCH TRIGGERED: Daily loss \u20b9{abs(total_pnl):.0f} exceeded threshold \u20b9{threshold:.0f}",
                            )
                    except Exception:
                        pass
                    # Stop all strategies directly (don't call shutdown() which cancels this task)
                    for sid in list(self._tasks.keys()):
                        try:
                            await self.stop(sid)
                        except Exception:
                            pass
                    break  # Stop monitoring after kill switch fires
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.warning("PnL monitor error: %s", e)


# ── Singleton ────────────────────────────────────────────────────────

_manager_instance: StrategyManager | None = None


def get_strategy_manager() -> StrategyManager:
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = StrategyManager()
    return _manager_instance


async def init_strategy_manager() -> StrategyManager:
    """Initialize the strategy manager (call in lifespan startup)."""
    manager = get_strategy_manager()
    await manager.initialize()
    return manager


async def shutdown_strategy_manager() -> None:
    """Shutdown the strategy manager (call in lifespan shutdown)."""
    global _manager_instance
    if _manager_instance:
        await _manager_instance.shutdown()
        _manager_instance = None
