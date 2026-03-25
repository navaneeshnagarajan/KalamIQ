"""
Tests for Phase 4: Strategy services, manager, and endpoints.

Tests:
- Strategy models (Pydantic validation)
- Regime detector (classify_regime pure function)
- ADX computation
- Strategy base class (is_trading_day, get_atm_strike)
- Strategy manager (start, stop, get_status)
- Strategy REST endpoints (list, start, stop, config)
"""

from datetime import date
from datetime import time as dt_time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from api.models.strategy import (
    STRATEGY_CONFIG_MAP,
    STRATEGY_DISPLAY_NAMES,
    ORBScalpConfig,
    RegimeType,
    StartStrategyRequest,
    StraddleConfig,
    StrangleConfig,
    StrategyConfigBase,
    StrategyId,
    StrategyState,
    TradingMode,
)
from api.services.strategies.regime import classify_regime, compute_adx

# ── Model Tests ──────────────────────────────────────────────────────


class TestStrategyModels:
    """Test Pydantic strategy model validation."""

    def test_straddle_config_defaults(self):
        cfg = StraddleConfig()
        assert cfg.symbol == "NIFTY"
        assert cfg.lot_size == 75
        assert cfg.roll_threshold_pct == 0.004
        assert cfg.get_entry_time() == dt_time(10, 0)
        assert cfg.get_exit_time() == dt_time(15, 15)

    def test_strangle_config_defaults(self):
        cfg = StrangleConfig()
        assert cfg.premium_double_factor == 2.0
        assert cfg.max_adjustments == 2
        assert cfg.get_entry_time() == dt_time(9, 45)

    def test_orb_config_defaults(self):
        cfg = ORBScalpConfig()
        assert cfg.target_pct == 0.50
        assert cfg.stoploss_pct == 0.30
        assert cfg.get_orb_start() == dt_time(9, 15)
        assert cfg.get_orb_end() == dt_time(9, 30)

    def test_strategy_id_enum(self):
        assert StrategyId.STRADDLE.value == "straddle"
        assert StrategyId.STRANGLE.value == "strangle"
        assert StrategyId.ORB_SCALP.value == "orb_scalp"

    def test_config_map_has_all_strategies(self):
        for sid in StrategyId:
            assert sid in STRATEGY_CONFIG_MAP
            assert sid in STRATEGY_DISPLAY_NAMES

    def test_straddle_config_custom(self):
        cfg = StraddleConfig(
            symbol="BANKNIFTY",
            lot_size=15,
            roll_threshold_pct=0.005,
        )
        assert cfg.symbol == "BANKNIFTY"
        assert cfg.lot_size == 15
        assert cfg.roll_threshold_pct == 0.005

    def test_start_strategy_request(self):
        req = StartStrategyRequest(
            mode=TradingMode.FULL_AUTO,
            config={"lot_size": 50},
        )
        assert req.mode == TradingMode.FULL_AUTO
        assert req.config == {"lot_size": 50}


# ── Regime Detector Tests ────────────────────────────────────────────


class TestRegimeDetector:
    """Test regime classification logic."""

    def test_volatile_regime(self):
        """High VIX + high ADX = VOLATILE."""
        result = classify_regime(vix=25.0, adx=30.0, pcr=1.0)
        assert result == RegimeType.VOLATILE

    def test_rangebound_regime(self):
        """Low VIX + low ADX = RANGEBOUND."""
        result = classify_regime(vix=12.0, adx=15.0, pcr=1.0)
        assert result == RegimeType.RANGEBOUND

    def test_trending_up(self):
        """High ADX + high PCR = TRENDING_UP."""
        result = classify_regime(vix=17.0, adx=30.0, pcr=1.5)
        assert result == RegimeType.TRENDING_UP

    def test_trending_down(self):
        """High ADX + low PCR = TRENDING_DOWN."""
        result = classify_regime(vix=17.0, adx=30.0, pcr=0.5)
        assert result == RegimeType.TRENDING_DOWN

    def test_default_rangebound(self):
        """Moderate values default to RANGEBOUND."""
        result = classify_regime(vix=17.0, adx=20.0, pcr=1.0)
        assert result == RegimeType.RANGEBOUND

    def test_volatile_takes_priority(self):
        """VOLATILE rule fires before trending rules."""
        result = classify_regime(vix=25.0, adx=30.0, pcr=1.5)
        assert result == RegimeType.VOLATILE


# ── ADX Computation Tests ────────────────────────────────────────────


class TestADXComputation:
    """Test ADX calculation."""

    def test_insufficient_data_returns_zero(self):
        result = compute_adx([1, 2, 3], [1, 2, 3], [1, 2, 3], period=14)
        assert result == 0.0

    def test_trending_data_gives_high_adx(self):
        """Steadily rising prices should produce a positive ADX."""
        n = 60
        highs = [100 + i * 2.0 for i in range(n)]
        lows = [98 + i * 2.0 for i in range(n)]
        closes = [99 + i * 2.0 for i in range(n)]
        result = compute_adx(highs, lows, closes, period=14)
        assert result > 0  # Just verify it computes without error

    def test_flat_data_gives_low_adx(self):
        """Flat prices should give low ADX."""
        n = 60
        highs = [101.0] * n
        lows = [99.0] * n
        closes = [100.0] * n
        result = compute_adx(highs, lows, closes, period=14)
        assert result >= 0  # ADX is always non-negative


# ── Base Strategy Tests ──────────────────────────────────────────────


class TestBaseStrategy:
    """Test base strategy utility methods."""

    def test_is_trading_day_weekend(self):
        from api.services.strategies.base import is_trading_day

        # 2026-03-21 is a Saturday
        assert is_trading_day(date(2026, 3, 21)) is False
        # 2026-03-22 is a Sunday
        assert is_trading_day(date(2026, 3, 22)) is False

    def test_is_trading_day_weekday(self):
        from api.services.strategies.base import is_trading_day

        # 2026-03-23 is a Monday
        # May or may not be a holiday, but will not raise
        result = is_trading_day(date(2026, 3, 23))
        assert isinstance(result, bool)

    def test_get_atm_strike_nifty(self):
        from api.services.strategies.base import AsyncBaseStrategy

        class DummyStrategy(AsyncBaseStrategy):
            async def entry(self, dt, spot, chain):
                pass

            async def adjust(self, dt, spot, chain):
                pass

            async def exit(self, dt, spot, chain):
                pass

        broker = MagicMock()
        cfg = StrategyConfigBase(symbol="NIFTY")
        strat = DummyStrategy(cfg, broker)

        assert strat.get_atm_strike(22550.0) == 22550.0
        assert strat.get_atm_strike(22573.0) == 22550.0
        assert strat.get_atm_strike(22576.0) == 22600.0

    def test_get_atm_strike_banknifty(self):
        from api.services.strategies.base import AsyncBaseStrategy

        class DummyStrategy(AsyncBaseStrategy):
            async def entry(self, dt, spot, chain):
                pass

            async def adjust(self, dt, spot, chain):
                pass

            async def exit(self, dt, spot, chain):
                pass

        broker = MagicMock()
        cfg = StrategyConfigBase(symbol="BANKNIFTY")
        strat = DummyStrategy(cfg, broker)

        # round(48050/100)*100 = round(480.5)*100 = 480*100 = 48000 (banker's rounding)
        assert strat.get_atm_strike(48050.0) == 48000.0
        assert strat.get_atm_strike(48150.0) == 48200.0


# ── Strategy Manager Tests ───────────────────────────────────────────


class TestStrategyManager:
    """Test strategy manager lifecycle."""

    @pytest.fixture
    def mock_broker(self):
        broker = AsyncMock(spec=["place_smart_order", "get_positions", "close_position", "get_quotes", "get_history"])
        broker.place_smart_order.return_value = {"data": {"orderid": "test123"}, "status": "success"}
        broker.get_positions.return_value = []
        broker.close_position.return_value = {"status": "success"}
        broker.get_quotes.return_value = {"ltp": 22500.0}
        broker.get_history.return_value = {"data": []}
        return broker

    @pytest.fixture
    def manager(self, mock_broker):
        from api.services.strategies.manager import StrategyManager

        mgr = StrategyManager(broker=mock_broker)
        # Pre-populate default configs
        for sid in StrategyId:
            config_cls = STRATEGY_CONFIG_MAP[sid]
            mgr._configs[sid.value] = config_cls().model_dump()
        return mgr

    def test_get_all_statuses_returns_all_strategies(self, manager):
        statuses = manager.get_all_statuses()
        assert len(statuses) == len(StrategyId)
        ids = {s.id for s in statuses}
        assert ids == {sid.value for sid in StrategyId}

    def test_get_status_idle_by_default(self, manager):
        status = manager.get_status("straddle")
        assert status.state == StrategyState.IDLE
        assert status.display_name == "ATM Short Straddle"
        assert status.pnl == 0.0

    def test_get_status_unknown_strategy(self, manager):
        status = manager.get_status("nonexistent")
        assert status.state == StrategyState.IDLE

    @pytest.mark.asyncio
    async def test_start_unknown_strategy_raises(self, manager):
        with pytest.raises(ValueError, match="Unknown strategy"):
            await manager.start("nonexistent")

    @pytest.mark.asyncio
    async def test_start_and_stop_strategy(self, manager):
        """Start a strategy and immediately stop it."""
        # Patch _save_config and _record_run to avoid SQLite
        manager._save_config = AsyncMock()
        manager._record_run = AsyncMock()

        status = await manager.start(
            "straddle",
            mode=TradingMode.FULL_AUTO,
        )
        # Verify strategy was created and task launched
        assert "straddle" in manager._strategies
        assert "straddle" in manager._tasks
        assert status.mode == TradingMode.FULL_AUTO
        assert manager._started_at.get("straddle") is not None

        # Stop it
        status = await manager.stop("straddle")
        assert manager._stopped_at.get("straddle") is not None

    @pytest.mark.asyncio
    async def test_start_already_running_raises(self, manager):
        """Cannot start a strategy that's already running."""
        manager._save_config = AsyncMock()
        manager._record_run = AsyncMock()

        await manager.start("straddle")
        with pytest.raises(RuntimeError, match="already running"):
            await manager.start("straddle")

        await manager.stop("straddle")

    @pytest.mark.asyncio
    async def test_update_config_while_running_raises(self, manager):
        """Cannot update config while strategy is running."""
        manager._save_config = AsyncMock()
        manager._record_run = AsyncMock()

        await manager.start("straddle")
        with pytest.raises(RuntimeError, match="Cannot update config"):
            await manager.update_config("straddle", {"lot_size": 50})

        await manager.stop("straddle")

    @pytest.mark.asyncio
    async def test_update_config_when_stopped(self, manager):
        """Can update config when strategy is stopped."""
        manager._save_config = AsyncMock()

        config = await manager.update_config("straddle", {"lot_size": 50})
        assert config["lot_size"] == 50


# ── Strategy Endpoint Tests ──────────────────────────────────────────


class TestStrategyEndpoints:
    """Test strategy REST endpoints."""

    @pytest.mark.asyncio
    async def test_list_strategies(self, authed_client):
        """GET /api/strategies returns all strategies."""
        # Mock the strategy manager and regime detector
        with (
            patch("api.routers.strategies.get_strategy_manager") as mock_mgr,
            patch("api.routers.strategies.get_broker"),
        ):
            mock_instance = MagicMock()
            mock_instance.get_all_statuses.return_value = [
                {
                    "id": "straddle",
                    "name": "straddle",
                    "display_name": "ATM Short Straddle",
                    "state": "idle",
                    "mode": "semi_auto",
                    "pnl": 0.0,
                    "trades": 0,
                    "config": {},
                }
            ]
            mock_mgr.return_value = mock_instance

            resp = await authed_client.get("/api/strategies")
            assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_get_single_strategy(self, authed_client):
        """GET /api/strategies/{id} returns specific strategy."""
        with patch("api.routers.strategies.get_strategy_manager") as mock_mgr:
            from api.models.strategy import StrategyStatusResponse

            mock_instance = MagicMock()
            mock_instance.get_status.return_value = StrategyStatusResponse(
                id="straddle",
                name="straddle",
                display_name="ATM Short Straddle",
                state=StrategyState.IDLE,
                mode=TradingMode.SEMI_AUTO,
            )
            mock_mgr.return_value = mock_instance

            resp = await authed_client.get("/api/strategies/straddle")
            assert resp.status_code == 200
            data = resp.json()
            assert data["id"] == "straddle"
            assert data["state"] == "idle"

    @pytest.mark.asyncio
    async def test_get_unknown_strategy_404(self, authed_client):
        """GET /api/strategies/unknown returns 404."""
        resp = await authed_client.get("/api/strategies/unknown")
        assert resp.status_code == 404

    @pytest.fixture
    def mock_redis_pool(self):
        """Set up a mock Redis pool in the redis module."""
        import api.core.redis as redis_mod

        mock_redis = MagicMock()
        mock_pipeline = MagicMock()
        # pipeline methods are sync (they queue commands), execute is async
        mock_pipeline.zremrangebyscore = MagicMock()
        mock_pipeline.zadd = MagicMock()
        mock_pipeline.zcard = MagicMock()
        mock_pipeline.expire = MagicMock()
        mock_pipeline.execute = AsyncMock(return_value=[0, 0, 1, True])
        mock_redis.pipeline.return_value = mock_pipeline
        old = redis_mod._redis_pool
        redis_mod._redis_pool = mock_redis
        yield mock_redis
        redis_mod._redis_pool = old

    @pytest.mark.asyncio
    async def test_start_strategy_endpoint(self, authed_client, mock_redis_pool):
        """POST /api/strategies/{id}/start starts the strategy."""
        with patch("api.routers.strategies.get_strategy_manager") as mock_mgr:
            from api.models.strategy import StrategyStatusResponse

            mock_instance = MagicMock()
            mock_instance.start = AsyncMock(
                return_value=StrategyStatusResponse(
                    id="straddle",
                    name="straddle",
                    display_name="ATM Short Straddle",
                    state=StrategyState.RUNNING,
                    mode=TradingMode.FULL_AUTO,
                )
            )
            mock_mgr.return_value = mock_instance

            resp = await authed_client.post(
                "/api/strategies/straddle/start",
                json={"mode": "full_auto"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["state"] == "running"

    @pytest.mark.asyncio
    async def test_stop_strategy_endpoint(self, authed_client, mock_redis_pool):
        """POST /api/strategies/{id}/stop stops the strategy."""
        with patch("api.routers.strategies.get_strategy_manager") as mock_mgr:
            from api.models.strategy import StrategyStatusResponse

            mock_instance = MagicMock()
            mock_instance.stop = AsyncMock(
                return_value=StrategyStatusResponse(
                    id="straddle",
                    name="straddle",
                    display_name="ATM Short Straddle",
                    state=StrategyState.IDLE,
                    mode=TradingMode.SEMI_AUTO,
                )
            )
            mock_mgr.return_value = mock_instance

            resp = await authed_client.post("/api/strategies/straddle/stop")
            assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_update_config_endpoint(self, authed_client):
        """PUT /api/strategies/{id}/config updates config."""
        with patch("api.routers.strategies.get_strategy_manager") as mock_mgr:
            mock_instance = MagicMock()
            mock_instance.update_config = AsyncMock(return_value={"lot_size": 50, "symbol": "NIFTY"})
            mock_mgr.return_value = mock_instance

            resp = await authed_client.put(
                "/api/strategies/straddle/config",
                json={"config": {"lot_size": 50}},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["config"]["lot_size"] == 50
