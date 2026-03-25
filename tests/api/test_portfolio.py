"""
Tests for api/services/analytics/portfolio.py (Task 7, TDD).
"""

import math
from datetime import date, timedelta

from api.services.analytics.portfolio import (
    _norm_ppf,
    max_loss_estimate,
    parse_option_symbol,
    scenario_pnl,
    theta_decay_curve,
    var_estimate,
)


def _future_expiry(days: int = 30) -> str:
    return (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")


def _make_positions(expiry: str | None = None) -> list[dict]:
    exp = expiry or _future_expiry(30)
    return [
        {
            "symbol": "NIFTY30APR2624000CE",
            "strike": 24000.0,
            "expiry_date": exp,
            "option_type": "CE",
            "iv": 0.15,
            "lots": 1,
            "lot_size": 75,
            "ltp": 300.0,
            "avg_price": 250.0,
        },
        {
            "symbol": "NIFTY30APR2624000PE",
            "strike": 24000.0,
            "expiry_date": exp,
            "option_type": "PE",
            "iv": 0.16,
            "lots": -1,  # short put
            "lot_size": 75,
            "ltp": 280.0,
            "avg_price": 320.0,
        },
    ]


# ---------------------------------------------------------------------------
# parse_option_symbol
# ---------------------------------------------------------------------------


def test_parse_option_symbol_nifty_ce():
    result = parse_option_symbol("NIFTY28MAR2624000CE")
    assert result["underlying"] == "NIFTY"
    assert result["strike"] == 24000.0
    assert result["option_type"] == "CE"
    assert "expiry" in result


def test_parse_option_symbol_banknifty_pe():
    result = parse_option_symbol("BANKNIFTY28MAR2651000PE")
    assert result["underlying"] == "BANKNIFTY"
    assert result["strike"] == 51000.0
    assert result["option_type"] == "PE"


def test_parse_option_symbol_equity():
    """Non-option symbol returns empty option_type."""
    result = parse_option_symbol("RELIANCE")
    assert result["option_type"] == ""


def test_parse_option_symbol_unknown():
    result = parse_option_symbol("UNKNOWN123")
    assert result["option_type"] == ""


# ---------------------------------------------------------------------------
# _norm_ppf
# ---------------------------------------------------------------------------


def test_norm_ppf_standard_values():
    """Verify standard normal quantiles without scipy."""
    # 95% confidence → z ≈ 1.645
    z95 = _norm_ppf(0.95)
    assert abs(z95 - 1.645) < 0.01, f"Expected ~1.645, got {z95}"

    # 99% confidence → z ≈ 2.326
    z99 = _norm_ppf(0.99)
    assert abs(z99 - 2.326) < 0.01, f"Expected ~2.326, got {z99}"

    # 50% → z = 0
    z50 = _norm_ppf(0.50)
    assert abs(z50) < 0.01


def test_norm_ppf_monotonic():
    """Higher confidence → higher z-score."""
    assert _norm_ppf(0.90) < _norm_ppf(0.95) < _norm_ppf(0.99)


# ---------------------------------------------------------------------------
# var_estimate
# ---------------------------------------------------------------------------


def test_var_estimate_positive_delta():
    """VaR should be positive (a loss amount)."""
    result = var_estimate(
        net_delta=1500.0,
        net_gamma=0.5,
        spot=24000.0,
        confidence=0.95,
    )
    assert result.var_1day_inr > 0
    assert result.var_5day_inr > result.var_1day_inr
    assert result.z_score > 0
    assert result.confidence == 0.95


def test_var_estimate_zero_positions():
    result = var_estimate(
        net_delta=0.0,
        net_gamma=0.0,
        spot=24000.0,
        confidence=0.95,
    )
    assert result.var_1day_inr == 0.0
    assert result.var_5day_inr == 0.0


def test_var_estimate_five_day_is_sqrt5():
    """5-day VaR should be 1-day × sqrt(5)."""
    result = var_estimate(
        net_delta=1000.0,
        net_gamma=0.0,
        spot=24000.0,
        confidence=0.95,
    )
    expected_5day = result.var_1day_inr * math.sqrt(5)
    assert abs(result.var_5day_inr - expected_5day) < 1.0


# ---------------------------------------------------------------------------
# scenario_pnl
# ---------------------------------------------------------------------------


def test_scenario_pnl_grid():
    positions = _make_positions()
    spot_moves = [-0.05, 0.0, 0.05]
    iv_changes = [-0.02, 0.0, 0.02]
    result = scenario_pnl(positions, 24000.0, spot_moves, iv_changes)
    # 3 × 3 = 9 scenarios
    assert len(result) == 9


def test_scenario_pnl_default_ranges():
    """Default: 7 spot moves × 5 IV changes = 35 scenarios."""
    positions = _make_positions()
    result = scenario_pnl(positions, 24000.0, None, None)
    assert len(result) == 35


def test_scenario_pnl_zero_iv_change_no_change():
    """With zero spot and IV changes, PnL should be near zero."""
    positions = _make_positions()
    result = scenario_pnl(positions, 24000.0, [0.0], [0.0])
    assert len(result) == 1
    # Small numeric drift acceptable but should be close to 0
    assert abs(result[0].pnl) < 50.0


def test_scenario_pnl_structure():
    positions = _make_positions()
    result = scenario_pnl(positions, 24000.0, [0.0], [0.0])
    pt = result[0]
    assert hasattr(pt, "spot_move_pct")
    assert hasattr(pt, "iv_change")
    assert hasattr(pt, "new_spot")
    assert hasattr(pt, "portfolio_value")
    assert hasattr(pt, "pnl")


# ---------------------------------------------------------------------------
# theta_decay_curve
# ---------------------------------------------------------------------------


def test_theta_decay_curve_days():
    positions = _make_positions()
    result = theta_decay_curve(positions, 24000.0, days=5)
    assert len(result) == 5


def test_theta_decay_monotonic():
    """Cumulative theta should change monotonically (options always decay)."""
    positions = _make_positions()
    result = theta_decay_curve(positions, 24000.0, days=7)
    if len(result) > 1:
        cum_thetas = [p.cumulative_theta for p in result]
        # All moves should be in the same direction
        diffs = [cum_thetas[i + 1] - cum_thetas[i] for i in range(len(cum_thetas) - 1)]
        if diffs:
            # All same sign (or zero)
            assert all(d <= 0.01 for d in diffs) or all(d >= -0.01 for d in diffs)


def test_theta_decay_curve_structure():
    positions = _make_positions()
    result = theta_decay_curve(positions, 24000.0, days=3)
    for pt in result:
        assert hasattr(pt, "day")
        assert hasattr(pt, "date")
        assert hasattr(pt, "theta")
        assert hasattr(pt, "cumulative_theta")
        assert hasattr(pt, "portfolio_value")


# ---------------------------------------------------------------------------
# max_loss_estimate
# ---------------------------------------------------------------------------


def test_max_loss_scans_extremes():
    positions = _make_positions()
    result = max_loss_estimate(positions, 24000.0)
    assert "max_loss" in result
    assert "worst_spot" in result
    assert result["max_loss"] <= 0  # max loss is a negative or zero number


def test_max_loss_empty_positions():
    result = max_loss_estimate([], 24000.0)
    assert result["max_loss"] == 0.0
