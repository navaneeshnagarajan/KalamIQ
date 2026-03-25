"""
Tests for api/services/analytics/payoff.py (Task 6, TDD).
"""

from api.models.analytics import PayoffLeg, PayoffRequest, PayoffResponse
from api.services.analytics.payoff import _find_breakevens, compute_payoff

# ---------------------------------------------------------------------------
# _find_breakevens
# ---------------------------------------------------------------------------


def test_find_breakevens_single_crossing():
    import numpy as np

    spots = np.array([90.0, 95.0, 100.0, 105.0, 110.0])
    payoffs = np.array([-500.0, -250.0, 0.0, 250.0, 500.0])
    bes = _find_breakevens(spots, payoffs)
    assert len(bes) >= 1
    assert abs(bes[0] - 100.0) < 1.0


def test_find_breakevens_no_crossing():
    import numpy as np

    spots = np.array([90.0, 95.0, 100.0])
    payoffs = np.array([100.0, 200.0, 300.0])  # always positive
    bes = _find_breakevens(spots, payoffs)
    assert bes == []


def test_find_breakevens_two_crossings():
    import numpy as np

    spots = np.linspace(20000, 28000, 200)
    # Straddle-like: profits only outside two breakevens
    payoffs = -1 * (abs(spots - 24000) - 500) * 75  # breakevens at ~23500 and ~24500
    bes = _find_breakevens(spots, payoffs)
    assert len(bes) == 2


# ---------------------------------------------------------------------------
# compute_payoff
# ---------------------------------------------------------------------------


def test_long_call_payoff():
    """Long call: breakeven at strike + premium."""
    req = PayoffRequest(
        legs=[PayoffLeg(strike=24000, type="CE", action="BUY", premium=200.0, lots=1)],
        lot_size=1,
    )
    result = compute_payoff(req)
    assert isinstance(result, PayoffResponse)
    assert len(result.spots) > 0
    assert len(result.payoffs) == len(result.spots)
    # Breakeven near 24200
    if result.breakeven_points:
        assert abs(result.breakeven_points[0] - 24200) < 10


def test_short_put_payoff():
    """Short put: breakeven at strike - premium."""
    req = PayoffRequest(
        legs=[PayoffLeg(strike=24000, type="PE", action="SELL", premium=150.0, lots=1)],
        lot_size=1,
    )
    result = compute_payoff(req)
    assert isinstance(result, PayoffResponse)
    if result.breakeven_points:
        assert abs(result.breakeven_points[0] - 23850) < 10


def test_straddle_payoff_symmetric():
    """ATM straddle: two breakevens symmetrically placed."""
    premium = 200.0
    req = PayoffRequest(
        legs=[
            PayoffLeg(strike=24000, type="CE", action="BUY", premium=premium, lots=1),
            PayoffLeg(strike=24000, type="PE", action="BUY", premium=premium, lots=1),
        ],
        lot_size=1,
    )
    result = compute_payoff(req)
    assert len(result.breakeven_points) == 2
    lower, upper = sorted(result.breakeven_points)
    assert lower < 24000 < upper
    # Symmetric
    assert abs((24000 - lower) - (upper - 24000)) < 5


def test_iron_condor_payoff_bounded():
    """Iron condor: bounded max profit and max loss."""
    req = PayoffRequest(
        legs=[
            PayoffLeg(strike=23500, type="PE", action="BUY", premium=50, lots=1),
            PayoffLeg(strike=23700, type="PE", action="SELL", premium=100, lots=1),
            PayoffLeg(strike=24300, type="CE", action="SELL", premium=100, lots=1),
            PayoffLeg(strike=24500, type="CE", action="BUY", premium=50, lots=1),
        ],
        lot_size=75,
    )
    result = compute_payoff(req)
    assert result.max_profit > 0
    assert result.max_loss < 0
    # No unbounded notes (iron condor is bounded)
    assert result.max_profit_note is None
    assert result.max_loss_note is None


def test_empty_legs():
    req = PayoffRequest(legs=[], lot_size=75)
    result = compute_payoff(req)
    assert result.spots == []
    assert result.payoffs == []
    assert result.breakeven_points == []
    assert result.max_profit == 0.0
    assert result.max_loss == 0.0


def test_breakeven_interpolation_accuracy():
    """Long call: analytical breakeven = strike + premium."""
    strike = 24000
    premium = 300.0
    req = PayoffRequest(
        legs=[PayoffLeg(strike=strike, type="CE", action="BUY", premium=premium, lots=1)],
        lot_size=1,
    )
    result = compute_payoff(req)
    if result.breakeven_points:
        be = result.breakeven_points[0]
        assert abs(be - (strike + premium)) < 0.01 * premium  # within 1% of premium


def test_unbounded_profit_note_naked_call_buy():
    """Naked call buy: profit is unbounded above."""
    req = PayoffRequest(
        legs=[PayoffLeg(strike=24000, type="CE", action="BUY", premium=200.0, lots=1)],
        lot_size=1,
        spot_range=(22000.0, 26000.0),
    )
    result = compute_payoff(req)
    assert result.max_profit_note is not None


def test_custom_spot_range():
    req = PayoffRequest(
        legs=[PayoffLeg(strike=24000, type="CE", action="BUY", premium=200.0, lots=1)],
        lot_size=1,
        spot_range=(23000.0, 25000.0),
    )
    result = compute_payoff(req)
    assert min(result.spots) >= 23000
    assert max(result.spots) <= 25000


def test_payoff_lot_size_scaling():
    """Payoff should scale linearly with lot_size."""
    req1 = PayoffRequest(
        legs=[PayoffLeg(strike=24000, type="CE", action="BUY", premium=200.0, lots=1)],
        lot_size=1,
    )
    req2 = PayoffRequest(
        legs=[PayoffLeg(strike=24000, type="CE", action="BUY", premium=200.0, lots=1)],
        lot_size=75,
    )
    r1 = compute_payoff(req1)
    r2 = compute_payoff(req2)
    # Same number of points (same spot range, same structure)
    assert len(r1.payoffs) == len(r2.payoffs)
    # r2 payoffs should be 75× r1 payoffs (within rounding tolerance)
    for p1, p2 in zip(r1.payoffs, r2.payoffs):
        assert abs(p2 - p1 * 75) < 0.5
