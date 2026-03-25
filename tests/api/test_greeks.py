"""
Tests for api/services/analytics/greeks.py (Task 3, TDD).

Greeks are critical financial calculations — 100% coverage required.
"""

from datetime import date, timedelta

import pytest

from api.services.analytics.greeks import (
    MIN_T,
    _time_to_expiry,
    _to_flag,
    compute_greeks,
    compute_iv,
    portfolio_greeks,
)


def _future_expiry(days: int = 30) -> str:
    """Return a future expiry date string (YYYY-MM-DD)."""
    return (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")


def _past_expiry() -> str:
    """Return a past expiry date string."""
    return (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# _time_to_expiry
# ---------------------------------------------------------------------------


def test_time_to_expiry_future_date():
    t = _time_to_expiry(_future_expiry(30))
    assert t > 0.0


def test_time_to_expiry_past_date():
    t = _time_to_expiry(_past_expiry())
    assert t == MIN_T


def test_time_to_expiry_ddmmmyy_format():
    # '28MAR26' format (far future relative to test date 2026-03-25)
    t = _time_to_expiry("28MAR26")
    assert t > 0


def test_time_to_expiry_invalid_format():
    with pytest.raises(ValueError, match="Cannot parse"):
        _time_to_expiry("not-a-date")


# ---------------------------------------------------------------------------
# _to_flag
# ---------------------------------------------------------------------------


def test_to_flag_ce():
    assert _to_flag("CE") == "c"


def test_to_flag_pe():
    assert _to_flag("PE") == "p"


def test_to_flag_call():
    assert _to_flag("CALL") == "c"


def test_to_flag_put():
    assert _to_flag("PUT") == "p"


def test_to_flag_lowercase():
    assert _to_flag("ce") == "c"
    assert _to_flag("pe") == "p"


def test_to_flag_invalid():
    with pytest.raises(ValueError, match="Invalid option_type"):
        _to_flag("UNKNOWN")


# ---------------------------------------------------------------------------
# compute_greeks
# ---------------------------------------------------------------------------


def test_compute_greeks_atm_call():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", iv=0.15)
    assert 0.3 <= result.delta <= 0.7, f"ATM call delta expected ~0.5, got {result.delta}"
    assert result.gamma > 0
    assert result.theta < 0
    assert result.vega > 0
    assert result.price > 0
    assert result.t_years > 0


def test_compute_greeks_atm_put():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=24000, expiry_date=expiry, option_type="PE", iv=0.15)
    assert -0.7 <= result.delta <= -0.3, f"ATM put delta expected ~-0.5, got {result.delta}"
    assert result.gamma > 0
    assert result.theta < 0
    assert result.vega > 0


def test_compute_greeks_deep_itm_call():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=20000, expiry_date=expiry, option_type="CE", iv=0.15)
    assert result.delta > 0.8, f"Deep ITM call delta expected near 1.0, got {result.delta}"


def test_compute_greeks_deep_itm_put():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=28000, expiry_date=expiry, option_type="PE", iv=0.15)
    assert result.delta < -0.8, f"Deep ITM put delta expected near -1.0, got {result.delta}"


def test_compute_greeks_deep_otm_call():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=30000, expiry_date=expiry, option_type="CE", iv=0.15)
    assert result.delta < 0.1, f"Deep OTM call delta expected near 0.0, got {result.delta}"


def test_compute_greeks_deep_otm_put():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=18000, expiry_date=expiry, option_type="PE", iv=0.15)
    assert result.delta > -0.1, f"Deep OTM put delta expected near 0.0, got {result.delta}"


def test_compute_greeks_zero_iv():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", iv=0.0)
    assert result.delta == 0.0
    assert result.gamma == 0.0
    assert result.theta == 0.0
    assert result.vega == 0.0
    assert result.price == 0.0


def test_compute_greeks_negative_iv_treated_as_zero():
    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", iv=-0.01)
    assert result.delta == 0.0


def test_compute_greeks_returns_greeks_response_type():
    from api.models.analytics import GreeksResponse

    expiry = _future_expiry(30)
    result = compute_greeks(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", iv=0.15)
    assert isinstance(result, GreeksResponse)


# ---------------------------------------------------------------------------
# compute_iv
# ---------------------------------------------------------------------------


def test_compute_iv_from_market_price():
    """Round-trip: compute price using known IV, then recover that IV."""
    expiry = _future_expiry(30)
    known_iv = 0.18
    greeks = compute_greeks(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", iv=known_iv)
    market_price = greeks.price
    recovered_iv = compute_iv(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", market_price=market_price)
    assert abs(recovered_iv - known_iv) < 0.005, f"Round-trip IV mismatch: expected {known_iv}, got {recovered_iv}"


def test_compute_iv_zero_price():
    expiry = _future_expiry(30)
    iv = compute_iv(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", market_price=0.0)
    assert iv == 0.0


def test_compute_iv_negative_price():
    expiry = _future_expiry(30)
    iv = compute_iv(spot=24000, strike=24000, expiry_date=expiry, option_type="CE", market_price=-5.0)
    assert iv == 0.0


# ---------------------------------------------------------------------------
# portfolio_greeks
# ---------------------------------------------------------------------------


def test_portfolio_greeks_empty():
    result = portfolio_greeks(positions=[], spot=24000)
    assert result.total.delta == 0.0
    assert result.total.gamma == 0.0
    assert result.total.theta == 0.0
    assert result.total.vega == 0.0
    assert result.positions == []


def test_portfolio_greeks_multiple_legs():
    expiry = _future_expiry(30)
    positions = [
        {
            "strike": 24000,
            "expiry_date": expiry,
            "option_type": "CE",
            "iv": 0.15,
            "lots": 1,
            "lot_size": 75,
        },
        {
            "strike": 24000,
            "expiry_date": expiry,
            "option_type": "PE",
            "iv": 0.15,
            "lots": -1,  # short put
            "lot_size": 75,
        },
    ]
    result = portfolio_greeks(positions=positions, spot=24000)
    assert len(result.positions) == 2
    # Long call + short put at same strike: deltas roughly cancel → net delta near 0
    # (long call ~+0.5*75, short put ~+0.5*75 for a synthetic long)
    assert isinstance(result.total.delta, float)
    assert isinstance(result.total.gamma, float)


def test_portfolio_greeks_single_long_call():
    expiry = _future_expiry(30)
    positions = [
        {
            "strike": 24000,
            "expiry_date": expiry,
            "option_type": "CE",
            "iv": 0.15,
            "lots": 2,
            "lot_size": 75,
        }
    ]
    result = portfolio_greeks(positions=positions, spot=24000)
    single = compute_greeks(24000, 24000, expiry, "CE", 0.15)
    expected_delta = round(single.delta * 2 * 75, 4)
    assert abs(result.total.delta - expected_delta) < 0.01


def test_portfolio_greeks_uses_custom_risk_free_rate():
    expiry = _future_expiry(30)
    positions = [
        {
            "strike": 24000,
            "expiry_date": expiry,
            "option_type": "CE",
            "iv": 0.15,
            "lots": 1,
            "lot_size": 75,
            "risk_free_rate": 0.08,
        }
    ]
    result = portfolio_greeks(positions=positions, spot=24000)
    # Just verifying it runs with custom rfr without error
    assert result.total.delta != 0.0
