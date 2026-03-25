"""Tests for Settings CRUD endpoints (Phase 7)."""

import pytest

pytestmark = pytest.mark.asyncio


async def test_get_settings_defaults(authed_client):
    """GET /api/settings returns defaults for new user."""
    resp = await authed_client.get("/api/settings")
    assert resp.status_code == 200
    data = resp.json()
    # Should have all sections
    assert "risk" in data
    assert "llm" in data
    assert "notifications" in data
    assert "ui" in data
    assert "api_keys_configured" in data
    # Defaults
    assert data["risk"]["max_daily_loss_inr"] == 5000.0
    assert data["risk"]["kill_switch_enabled"] is True
    assert data["llm"]["default_provider"] == "claude"
    assert data["notifications"]["sound_enabled"] is True
    # API keys should all be False (not configured)
    assert all(v is False for v in data["api_keys_configured"].values())


async def test_api_keys_masked(authed_client):
    """API keys are never returned in GET response."""
    resp = await authed_client.get("/api/settings")
    assert resp.status_code == 200
    data = resp.json()
    # Should NOT have raw api_keys section
    assert "api_keys" not in data
    # Should have api_keys_configured (booleans only)
    assert isinstance(data["api_keys_configured"], dict)


async def test_update_risk(authed_client):
    """PUT /api/settings/risk updates risk params."""
    resp = await authed_client.put(
        "/api/settings/risk",
        json={
            "max_daily_loss_inr": 10000.0,
            "max_positions": 20,
            "max_lots_per_order": 10,
            "kill_switch_loss_inr": 25000.0,
            "kill_switch_enabled": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["risk"]["max_daily_loss_inr"] == 10000.0
    assert data["risk"]["max_positions"] == 20
    assert data["risk"]["kill_switch_enabled"] is False

    # Verify persistence
    get_resp = await authed_client.get("/api/settings")
    assert get_resp.json()["risk"]["max_daily_loss_inr"] == 10000.0


async def test_update_llm(authed_client):
    """PUT /api/settings/llm updates LLM config."""
    resp = await authed_client.put(
        "/api/settings/llm",
        json={
            "default_provider": "lmstudio",
            "claude_model": "claude-sonnet-4-20250514",
            "lmstudio_endpoint": "http://127.0.0.1:1234/v1",
            "lmstudio_model": "qwen3-8b",
            "openclaw_endpoint": "http://127.0.0.1:18789",
            "openai_model": "gpt-4o-mini",
            "gemini_model": "gemini-2.0-flash",
            "grok_model": "grok-3-mini",
            "ollama_endpoint": "http://127.0.0.1:11434/v1",
            "ollama_model": "qwen3:8b",
            "auto_router_enabled": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["llm"]["default_provider"] == "lmstudio"
    assert data["llm"]["auto_router_enabled"] is True


async def test_update_notifications(authed_client):
    """PUT /api/settings/notifications updates notification config."""
    resp = await authed_client.put(
        "/api/settings/notifications",
        json={
            "telegram_enabled": True,
            "browser_push_enabled": True,
            "sound_enabled": False,
            "trade_alerts": True,
            "strategy_alerts": False,
            "kill_switch_alerts": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["notifications"]["telegram_enabled"] is True
    assert data["notifications"]["sound_enabled"] is False


async def test_update_ui(authed_client):
    """PUT /api/settings/ui updates UI preferences."""
    resp = await authed_client.put(
        "/api/settings/ui",
        json={
            "animation_intensity": "reduced",
            "performance_mode": True,
            "layout_preset": "compact",
            "chart_theme": "cosmic",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ui"]["animation_intensity"] == "reduced"
    assert data["ui"]["performance_mode"] is True


async def test_update_api_keys(authed_client):
    """PUT /api/settings/api-keys updates API keys (masked in response)."""
    resp = await authed_client.put(
        "/api/settings/api-keys",
        json={
            "openalgo_host": "http://127.0.0.1:5000",
            "openalgo_api_key": "test-key-123",
            "dhan_access_token": "",
            "telegram_bot_token": "",
            "telegram_chat_id": "",
            "anthropic_api_key": "sk-ant-test",
            "openai_api_key": "",
            "gemini_api_key": "",
            "grok_api_key": "",
            "mcp_api_key": "",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    # Keys should be masked
    assert data["api_keys_configured"]["openalgo_api_key"] is True
    assert data["api_keys_configured"]["anthropic_api_key"] is True
    assert data["api_keys_configured"]["dhan_access_token"] is False


async def test_api_keys_dont_overwrite_empty(authed_client):
    """Empty strings in API key update should not overwrite existing values."""
    # First set a key
    await authed_client.put(
        "/api/settings/api-keys",
        json={
            "openalgo_host": "http://127.0.0.1:5000",
            "openalgo_api_key": "my-secret-key",
            "dhan_access_token": "",
            "telegram_bot_token": "",
            "telegram_chat_id": "",
            "anthropic_api_key": "",
            "openai_api_key": "",
            "gemini_api_key": "",
            "grok_api_key": "",
            "mcp_api_key": "",
        },
    )
    # Now update with empty string for that key -- should not overwrite
    resp = await authed_client.put(
        "/api/settings/api-keys",
        json={
            "openalgo_host": "http://127.0.0.1:5000",
            "openalgo_api_key": "",
            "dhan_access_token": "new-dhan-token",
            "telegram_bot_token": "",
            "telegram_chat_id": "",
            "anthropic_api_key": "",
            "openai_api_key": "",
            "gemini_api_key": "",
            "grok_api_key": "",
            "mcp_api_key": "",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["api_keys_configured"]["openalgo_api_key"] is True  # Still set
    assert data["api_keys_configured"]["dhan_access_token"] is True  # Newly set


async def test_auth_required(client):
    """Settings endpoints return 401 without auth."""
    resp = await client.get("/api/settings")
    assert resp.status_code == 401

    resp = await client.put("/api/settings/risk", json={"max_daily_loss_inr": 100})
    assert resp.status_code == 401


async def test_test_connection_unknown_provider(authed_client):
    """test-connection with unknown provider returns 400."""
    resp = await authed_client.post(
        "/api/settings/test-connection",
        json={"provider": "nonexistent"},
    )
    assert resp.status_code == 400
