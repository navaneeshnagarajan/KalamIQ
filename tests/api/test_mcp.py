"""Tests for MCP server components (Phase 7)."""

import pytest

from api.models.settings import (
    ApiKeyConfig,
    LLMConfig,
    NotificationConfig,
    RiskParams,
    SettingsResponse,
    UIPreferences,
    UserSettings,
)

pytestmark = pytest.mark.asyncio


def test_user_settings_defaults():
    """UserSettings returns correct defaults."""
    settings = UserSettings()
    assert settings.risk.max_daily_loss_inr == 5000.0
    assert settings.risk.kill_switch_enabled is True
    assert settings.llm.default_provider == "claude"
    assert settings.notifications.sound_enabled is True
    assert settings.ui.animation_intensity == "full"
    assert settings.api_keys.mcp_api_key == ""


def test_settings_response_masks_keys():
    """SettingsResponse omits raw API keys."""
    settings = UserSettings(
        api_keys=ApiKeyConfig(openalgo_api_key="secret-123", anthropic_api_key="sk-ant-test"),
    )
    # Build response as the router does
    api_keys_configured = {
        field_name: bool(getattr(settings.api_keys, field_name))
        for field_name in settings.api_keys.model_fields
        if field_name != "openalgo_host"
    }
    response = SettingsResponse(
        risk=settings.risk,
        llm=settings.llm,
        notifications=settings.notifications,
        ui=settings.ui,
        api_keys_configured=api_keys_configured,
    )
    # No raw key values in response
    resp_dict = response.model_dump()
    assert "api_keys" not in resp_dict
    assert resp_dict["api_keys_configured"]["openalgo_api_key"] is True
    assert resp_dict["api_keys_configured"]["anthropic_api_key"] is True
    assert resp_dict["api_keys_configured"]["dhan_access_token"] is False


def test_risk_params_validation():
    """RiskParams accepts valid values."""
    risk = RiskParams(max_daily_loss_inr=25000.0, max_positions=50)
    assert risk.max_daily_loss_inr == 25000.0
    assert risk.max_positions == 50


def test_llm_config_providers():
    """LLMConfig supports all expected providers."""
    llm = LLMConfig(default_provider="grok", grok_model="grok-3")
    assert llm.default_provider == "grok"
    assert llm.grok_model == "grok-3"


async def test_mcp_audit_log(setup_test_db):
    """MCP audit log writes to trade_audit_log table."""
    from api.mcp.server import audit_log

    await audit_log(
        action="test_action",
        agent_id="test-agent",
        request_data={"symbol": "NIFTY"},
        response_data={"status": "ok"},
        symbol="NIFTY",
    )

    # Verify it was written
    import aiosqlite

    from api.core.database import get_db_path

    async with aiosqlite.connect(get_db_path()) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM trade_audit_log WHERE action = 'test_action'"
        )
        row = await cursor.fetchone()
        assert row is not None
        assert row["source"] == "mcp:test-agent"
        assert row["symbol"] == "NIFTY"
