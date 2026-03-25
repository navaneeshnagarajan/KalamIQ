"""
Integration tests for analytics REST endpoints (Task 11, TDD).
"""

from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest


def _future_expiry(days: int = 30) -> str:
    return (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _greeks_payload(expiry: str | None = None) -> dict:
    return {
        "spot": 24000,
        "strike": 24000,
        "expiry_date": expiry or _future_expiry(30),
        "option_type": "CE",
        "iv": 0.15,
        "risk_free_rate": 0.065,
    }


def _iv_payload(expiry: str | None = None) -> dict:
    return {
        "spot": 24000,
        "strike": 24000,
        "expiry_date": expiry or _future_expiry(30),
        "option_type": "CE",
        "market_price": 350.0,
        "risk_free_rate": 0.065,
    }


# ---------------------------------------------------------------------------
# Greeks endpoints
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_greeks_requires_auth(client):
    resp = await client.post("/api/analytics/greeks", json=_greeks_payload())
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_post_greeks_returns_response(authed_client):
    resp = await authed_client.post("/api/analytics/greeks", json=_greeks_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert "delta" in data
    assert "gamma" in data
    assert "theta" in data
    assert "vega" in data
    assert "price" in data


@pytest.mark.asyncio
async def test_post_greeks_atm_delta_near_half(authed_client):
    resp = await authed_client.post("/api/analytics/greeks", json=_greeks_payload())
    assert resp.status_code == 200
    delta = resp.json()["delta"]
    assert 0.3 <= delta <= 0.7


@pytest.mark.asyncio
async def test_post_iv_requires_auth(client):
    resp = await client.post("/api/analytics/iv", json=_iv_payload())
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_post_iv_returns_float(authed_client):
    resp = await authed_client.post("/api/analytics/iv", json=_iv_payload())
    assert resp.status_code == 200
    iv = resp.json()
    assert isinstance(iv, float)
    assert iv > 0


@pytest.mark.asyncio
async def test_post_portfolio_greeks_requires_auth(client):
    payload = {
        "positions": [
            {
                "strike": 24000,
                "expiry_date": _future_expiry(30),
                "option_type": "CE",
                "iv": 0.15,
                "lots": 1,
                "lot_size": 75,
            }
        ],
        "spot": 24000,
    }
    resp = await client.post("/api/analytics/portfolio-greeks", json=payload)
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_post_portfolio_greeks_success(authed_client):
    payload = {
        "positions": [
            {
                "strike": 24000,
                "expiry_date": _future_expiry(30),
                "option_type": "CE",
                "iv": 0.15,
                "lots": 1,
                "lot_size": 75,
            }
        ],
        "spot": 24000,
    }
    resp = await authed_client.post("/api/analytics/portfolio-greeks", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "positions" in data
    assert "delta" in data["total"]


# ---------------------------------------------------------------------------
# Payoff endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_payoff_requires_auth(client):
    payload = {
        "legs": [{"strike": 24000, "type": "CE", "action": "BUY", "premium": 200.0}],
        "lot_size": 1,
    }
    resp = await client.post("/api/analytics/payoff", json=payload)
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_post_payoff_success(authed_client):
    payload = {
        "legs": [{"strike": 24000, "type": "CE", "action": "BUY", "premium": 200.0}],
        "lot_size": 1,
    }
    resp = await authed_client.post("/api/analytics/payoff", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "spots" in data
    assert "payoffs" in data
    assert "breakeven_points" in data
    assert len(data["spots"]) > 0


@pytest.mark.asyncio
async def test_post_payoff_straddle(authed_client):
    payload = {
        "legs": [
            {"strike": 24000, "type": "CE", "action": "BUY", "premium": 200.0, "lots": 1},
            {"strike": 24000, "type": "PE", "action": "BUY", "premium": 200.0, "lots": 1},
        ],
        "lot_size": 1,
    }
    resp = await authed_client.post("/api/analytics/payoff", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["breakeven_points"]) == 2


# ---------------------------------------------------------------------------
# Screener endpoints (mock broker)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_screener_requires_auth(client):
    resp = await client.get("/api/analytics/screener?underlying=NIFTY")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_pcr_requires_auth(client):
    resp = await client.get("/api/analytics/pcr?underlying=NIFTY")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_pcr_success(authed_client):
    mock_broker = AsyncMock()
    mock_broker.get_option_chain = AsyncMock(
        return_value={
            "data": [
                {"strikePrice": 24000.0, "CE": {"openInterest": 50000}, "PE": {"openInterest": 40000}},
                {"strikePrice": 24100.0, "CE": {"openInterest": 30000}, "PE": {"openInterest": 35000}},
            ]
        }
    )
    with patch("api.routers.analytics.get_broker", return_value=mock_broker):
        resp = await authed_client.get("/api/analytics/pcr?underlying=NIFTY")
    assert resp.status_code == 200
    data = resp.json()
    assert "pcr" in data
    assert data["pcr"] > 0


@pytest.mark.asyncio
async def test_get_max_pain_requires_auth(client):
    resp = await client.get("/api/analytics/max-pain?underlying=NIFTY")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_iv_rank_requires_auth(client):
    resp = await client.get("/api/analytics/iv-rank?underlying=NIFTY")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# IV Surface endpoints (mock broker)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_iv_smile_requires_auth(client):
    resp = await client.get(f"/api/analytics/iv-smile?underlying=NIFTY&expiry={_future_expiry(7)}")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_iv_surface_requires_auth(client):
    resp = await client.get(f"/api/analytics/iv-surface?underlying=NIFTY&expiries={_future_expiry(7)}")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Portfolio risk endpoints (mock broker + trading service)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_risk_summary_requires_auth(client):
    resp = await client.get("/api/analytics/risk-summary")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_post_var_requires_auth(client):
    resp = await client.post("/api/analytics/var", json={"confidence": 0.95})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_post_scenarios_requires_auth(client):
    resp = await client.post("/api/analytics/scenarios", json={})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_theta_decay_requires_auth(client):
    resp = await client.get("/api/analytics/theta-decay?days=5")
    assert resp.status_code == 401
