"""Tests for Data Import services (Phase 7)."""

import pytest

from api.services.data.historify import get_import_status

pytestmark = pytest.mark.asyncio


def test_import_status_empty():
    """get_import_status returns valid structure even with no data."""
    status = get_import_status()
    assert "dhan_last_sync" in status
    assert "jugaad_last_sync" in status
    assert "dhan_rows" in status
    assert "jugaad_rows" in status
    assert "active_jobs" in status
    assert isinstance(status["active_jobs"], list)


def test_dhan_service_import():
    """Dhan service module imports without error."""
    from api.services.data.dhan import (
        download_expired_options,
        get_available_expiries,
        incremental_sync,
    )

    assert callable(download_expired_options)
    assert callable(get_available_expiries)
    assert callable(incremental_sync)


def test_jugaad_service_import():
    """Jugaad service module imports without error."""
    from api.services.data.jugaad import (
        fetch_bhavcopy,
        fetch_fii_dii,
        fetch_live_option_chain,
        sync_bhavcopies,
    )

    assert callable(fetch_bhavcopy)
    assert callable(fetch_fii_dii)
    assert callable(fetch_live_option_chain)
    assert callable(sync_bhavcopies)


def test_historify_service_import():
    """Historify service module imports without error."""
    from api.services.data.historify import (
        get_import_status,
        query_ohlcv,
        query_options,
        register_parquet_directory,
    )

    assert callable(register_parquet_directory)
    assert callable(query_ohlcv)
    assert callable(query_options)
    assert callable(get_import_status)


async def test_import_status_endpoint(authed_client):
    """GET /api/settings/import/status returns import status."""
    resp = await authed_client.get("/api/settings/import/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "dhan_last_sync" in data
    assert "jugaad_last_sync" in data


async def test_import_status_requires_auth(client):
    """Import status endpoint requires auth."""
    resp = await client.get("/api/settings/import/status")
    assert resp.status_code == 401
