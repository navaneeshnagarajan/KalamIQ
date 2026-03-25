"""Settings CRUD router -- user preferences, risk params, LLM config, API keys.

All endpoints require JWT auth. Settings are scoped to the authenticated user.
API keys are never returned in GET responses -- only a dict[str, bool] indicating
which keys are configured.
"""

import json
import time

import aiosqlite
import httpx
from fastapi import APIRouter, Depends, HTTPException

from api.core.auth import get_current_user
from api.core.database import get_db
from api.models.settings import (
    ApiKeyConfig,
    ConnectionTestRequest,
    ConnectionTestResponse,
    LLMConfig,
    NotificationConfig,
    RiskParams,
    SettingsResponse,
    UIPreferences,
    UserSettings,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


# --------------- Helpers ---------------


async def _load_settings(db: aiosqlite.Connection, user_id: int) -> UserSettings:
    """Load settings from SQLite. Returns defaults if no row exists."""
    cursor = await db.execute(
        "SELECT settings_json FROM user_settings WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    if row and row["settings_json"]:
        data = json.loads(row["settings_json"])
        return UserSettings.model_validate(data)
    return UserSettings()


async def _save_settings(db: aiosqlite.Connection, user_id: int, settings: UserSettings) -> None:
    """Persist settings to SQLite."""
    settings_json = settings.model_dump_json()
    await db.execute(
        """INSERT INTO user_settings (user_id, settings_json, updated_at)
           VALUES (?, ?, datetime('now'))
           ON CONFLICT(user_id)
           DO UPDATE SET settings_json = excluded.settings_json,
                         updated_at = excluded.updated_at""",
        (user_id, settings_json),
    )
    await db.commit()


def _mask_api_keys(api_keys: ApiKeyConfig) -> dict[str, bool]:
    """Return a dict indicating which API keys are configured (non-empty)."""
    return {
        field_name: bool(getattr(api_keys, field_name))
        for field_name in ApiKeyConfig.model_fields
        if field_name != "openalgo_host"  # host is not a secret
    }


def _to_response(settings: UserSettings) -> SettingsResponse:
    """Convert full settings to response with masked API keys."""
    return SettingsResponse(
        risk=settings.risk,
        llm=settings.llm,
        notifications=settings.notifications,
        ui=settings.ui,
        api_keys_configured=_mask_api_keys(settings.api_keys),
    )


# --------------- Endpoints ---------------


@router.get("", response_model=SettingsResponse)
async def get_settings(
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Get current settings with masked API keys."""
    settings = await _load_settings(db, user["id"])
    return _to_response(settings)


@router.put("", response_model=SettingsResponse)
async def update_settings(
    update: UserSettings,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Full settings update. Empty API key strings = 'don't change'."""
    current = await _load_settings(db, user["id"])

    # Merge API keys: only overwrite non-empty values
    merged_keys = current.api_keys.model_dump()
    for field_name, new_value in update.api_keys.model_dump().items():
        if new_value:  # Only update if non-empty
            merged_keys[field_name] = new_value
    update.api_keys = ApiKeyConfig.model_validate(merged_keys)

    await _save_settings(db, user["id"], update)
    return _to_response(update)


@router.put("/risk", response_model=SettingsResponse)
async def update_risk(
    risk: RiskParams,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Partial update: risk params only."""
    settings = await _load_settings(db, user["id"])
    settings.risk = risk
    await _save_settings(db, user["id"], settings)
    return _to_response(settings)


@router.put("/llm", response_model=SettingsResponse)
async def update_llm(
    llm: LLMConfig,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Partial update: LLM config only."""
    settings = await _load_settings(db, user["id"])
    settings.llm = llm
    await _save_settings(db, user["id"], settings)
    return _to_response(settings)


@router.put("/notifications", response_model=SettingsResponse)
async def update_notifications(
    notifications: NotificationConfig,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Partial update: notification prefs only."""
    settings = await _load_settings(db, user["id"])
    settings.notifications = notifications
    await _save_settings(db, user["id"], settings)
    return _to_response(settings)


@router.put("/ui", response_model=SettingsResponse)
async def update_ui(
    ui: UIPreferences,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Partial update: UI prefs only."""
    settings = await _load_settings(db, user["id"])
    settings.ui = ui
    await _save_settings(db, user["id"], settings)
    return _to_response(settings)


@router.put("/api-keys", response_model=SettingsResponse)
async def update_api_keys(
    api_keys: ApiKeyConfig,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Partial update: API keys only. Empty strings = 'don't change'."""
    settings = await _load_settings(db, user["id"])

    merged = settings.api_keys.model_dump()
    for field_name, new_value in api_keys.model_dump().items():
        if new_value:
            merged[field_name] = new_value
    settings.api_keys = ApiKeyConfig.model_validate(merged)

    await _save_settings(db, user["id"], settings)
    return _to_response(settings)


@router.post("/test-connection", response_model=ConnectionTestResponse)
async def test_connection(
    req: ConnectionTestRequest,
    user: dict = Depends(get_current_user),
    db: aiosqlite.Connection = Depends(get_db),
):
    """Test a provider connection. Returns latency and status."""
    settings = await _load_settings(db, user["id"])

    provider = req.provider.lower()
    url: str | None = None
    headers: dict[str, str] = {}

    if provider == "openalgo":
        url = f"{settings.api_keys.openalgo_host}/api/v1/funds"
        if settings.api_keys.openalgo_api_key:
            headers["Authorization"] = f"Bearer {settings.api_keys.openalgo_api_key}"
    elif provider == "lmstudio":
        url = f"{settings.llm.lmstudio_endpoint}/models"
    elif provider == "ollama":
        url = f"{settings.llm.ollama_endpoint}/models"
    elif provider == "openclaw":
        url = f"{settings.llm.openclaw_endpoint}/health"
    elif provider == "claude":
        url = "https://api.anthropic.com/v1/messages"
        if settings.api_keys.anthropic_api_key:
            headers["x-api-key"] = settings.api_keys.anthropic_api_key
            headers["anthropic-version"] = "2023-06-01"
        else:
            return ConnectionTestResponse(ok=False, error="API key not configured")
    elif provider == "openai":
        url = "https://api.openai.com/v1/models"
        if settings.api_keys.openai_api_key:
            headers["Authorization"] = f"Bearer {settings.api_keys.openai_api_key}"
        else:
            return ConnectionTestResponse(ok=False, error="API key not configured")
    elif provider == "gemini":
        if not settings.api_keys.gemini_api_key:
            return ConnectionTestResponse(ok=False, error="API key not configured")
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={settings.api_keys.gemini_api_key}"
    elif provider == "grok":
        url = "https://api.x.ai/v1/models"
        if settings.api_keys.grok_api_key:
            headers["Authorization"] = f"Bearer {settings.api_keys.grok_api_key}"
        else:
            return ConnectionTestResponse(ok=False, error="API key not configured")
    else:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider}")

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            resp = await client.get(url, headers=headers)
            elapsed = (time.perf_counter() - start) * 1000
            if resp.status_code < 500:
                return ConnectionTestResponse(ok=True, latency_ms=round(elapsed, 1))
            return ConnectionTestResponse(
                ok=False, latency_ms=round(elapsed, 1), error=f"HTTP {resp.status_code}"
            )
    except Exception as e:
        elapsed = (time.perf_counter() - start) * 1000
        return ConnectionTestResponse(ok=False, latency_ms=round(elapsed, 1), error=str(e))


# --------------- Data Import Endpoints ---------------


@router.post("/import/dhan")
async def trigger_dhan_import(
    user: dict = Depends(get_current_user),
):
    """Trigger Dhan options data sync."""
    from api.services.data.dhan import incremental_sync

    try:
        result = await incremental_sync(symbol="NIFTY")
        return {"status": "ok", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/import/jugaad")
async def trigger_jugaad_import(
    user: dict = Depends(get_current_user),
):
    """Trigger jugaad bhavcopy sync for the last 7 days."""
    from datetime import datetime, timedelta

    from api.services.data.jugaad import sync_bhavcopies

    to_date = datetime.now().strftime("%Y-%m-%d")
    from_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

    try:
        result = await sync_bhavcopies(from_date, to_date)
        return {"status": "ok", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/import/status")
async def get_import_status(
    user: dict = Depends(get_current_user),
):
    """Get data import status: last sync, row counts, active jobs."""
    from api.services.data.historify import get_import_status as _get_status

    return _get_status()
