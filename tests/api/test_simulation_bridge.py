"""
Tests for Phase 8C: Simulation → Execution Bridge.

Covers:
- Consensus → signal conversion
- Monte Carlo fan generation
- Bridge API endpoint
"""

import pytest

from api.models.simulation import ConsensusPrediction
from api.services.ai.simulation_bridge import (
    consensus_to_signal,
    generate_monte_carlo_fan,
)

# ── Signal Generation ────────────────────────────────────────────


def test_bullish_consensus_generates_buy_signal():
    consensus = ConsensusPrediction(
        direction="BULLISH",
        confidence=0.8,
        price_target=25000,
        price_target_low=24500,
        price_target_high=25500,
        bull_pct=0.7,
        bear_pct=0.2,
        neutral_pct=0.1,
        strongest_bull_argument="Strong momentum breakout",
    )
    signal = consensus_to_signal(consensus, "NIFTY", "run-1")
    assert signal.direction == "BULLISH"
    assert signal.entry_bias == "BUY"
    assert signal.confidence > 0.5
    assert signal.symbol == "NIFTY"
    assert "bullish" in signal.reasoning.lower() or "bull" in signal.reasoning.lower()


def test_bearish_consensus_generates_sell_signal():
    consensus = ConsensusPrediction(
        direction="BEARISH",
        confidence=0.75,
        price_target=23000,
        price_target_low=22500,
        price_target_high=23500,
        bull_pct=0.15,
        bear_pct=0.75,
        neutral_pct=0.1,
        strongest_bear_argument="FII outflow detected",
    )
    signal = consensus_to_signal(consensus, "NIFTY", "run-2")
    assert signal.direction == "BEARISH"
    assert signal.entry_bias == "SELL"
    assert signal.confidence > 0.5


def test_neutral_consensus_generates_hold():
    consensus = ConsensusPrediction(
        direction="NEUTRAL",
        confidence=0.4,
        bull_pct=0.35,
        bear_pct=0.35,
        neutral_pct=0.3,
    )
    signal = consensus_to_signal(consensus, "NIFTY", "run-3")
    assert signal.entry_bias == "HOLD"
    assert signal.confidence < 0.5


def test_low_confidence_bullish_generates_hold():
    consensus = ConsensusPrediction(
        direction="BULLISH",
        confidence=0.3,
        bull_pct=0.45,
        bear_pct=0.40,
        neutral_pct=0.15,
    )
    signal = consensus_to_signal(consensus, "NIFTY", "run-4")
    # Low confidence + near-equal bull/bear → HOLD
    assert signal.entry_bias == "HOLD"


def test_signal_has_all_fields():
    consensus = ConsensusPrediction(
        direction="BULLISH",
        confidence=0.9,
        price_target=25000,
        price_target_low=24500,
        price_target_high=25500,
        bull_pct=0.8,
        bear_pct=0.1,
        neutral_pct=0.1,
    )
    signal = consensus_to_signal(consensus, "BANKNIFTY", "run-5")
    assert signal.symbol == "BANKNIFTY"
    assert signal.simulation_run_id == "run-5"
    assert signal.timestamp  # not empty
    assert signal.price_target == 25000
    assert signal.price_target_low == 24500
    assert signal.price_target_high == 25500


# ── Monte Carlo Fan ──────────────────────────────────────────────


def test_monte_carlo_generates_5_percentile_paths():
    consensus = ConsensusPrediction(
        direction="BULLISH",
        confidence=0.7,
        price_target=25000,
        price_target_low=24500,
        price_target_high=25500,
    )
    fan = generate_monte_carlo_fan(24000, consensus, steps=10, n_simulations=100)
    assert len(fan.paths) == 5
    percentiles = {p.percentile for p in fan.paths}
    assert percentiles == {5, 25, 50, 75, 95}


def test_monte_carlo_paths_have_correct_length():
    consensus = ConsensusPrediction(
        direction="NEUTRAL",
        confidence=0.5,
    )
    fan = generate_monte_carlo_fan(24000, consensus, steps=15, n_simulations=50)
    for path in fan.paths:
        assert len(path.prices) == 16  # steps + 1 (includes initial price)


def test_monte_carlo_starts_at_current_price():
    consensus = ConsensusPrediction(direction="NEUTRAL", confidence=0.5)
    fan = generate_monte_carlo_fan(24000, consensus, steps=10, n_simulations=100)
    for path in fan.paths:
        # First point should be very close to current price (exactly 24000 for all)
        assert abs(path.prices[0] - 24000) < 1


def test_monte_carlo_p5_below_p95():
    consensus = ConsensusPrediction(
        direction="BULLISH",
        confidence=0.8,
        price_target=25000,
        price_target_low=24500,
        price_target_high=25500,
    )
    fan = generate_monte_carlo_fan(24000, consensus, steps=20, n_simulations=200)
    p5 = next(p for p in fan.paths if p.percentile == 5)
    p95 = next(p for p in fan.paths if p.percentile == 95)
    # At the end, p5 should be below p95
    assert p5.prices[-1] < p95.prices[-1]


def test_monte_carlo_bullish_drift():
    consensus = ConsensusPrediction(
        direction="BULLISH",
        confidence=0.9,
        price_target=26000,
        price_target_low=25000,
        price_target_high=27000,
    )
    fan = generate_monte_carlo_fan(24000, consensus, steps=20, n_simulations=500)
    p50 = next(p for p in fan.paths if p.percentile == 50)
    # Median should drift upward for bullish consensus
    assert p50.prices[-1] > 24000


def test_monte_carlo_fan_metadata():
    consensus = ConsensusPrediction(direction="NEUTRAL", confidence=0.5)
    fan = generate_monte_carlo_fan(24000, consensus, steps=10)
    assert fan.current_price == 24000
    assert fan.steps == 10
    assert fan.timestamp  # not empty


# ── Bridge API Endpoint ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_bridge_endpoint_no_simulation(authed_client):
    """Bridge returns empty when no simulation exists for symbol."""
    resp = await authed_client.get("/api/simulation/bridge/NIFTY?current_price=24000")
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_simulation"] is False
    assert data["signal"] is None
    assert data["monte_carlo"] is None


@pytest.mark.asyncio
async def test_bridge_endpoint_requires_auth(client):
    """Bridge endpoint requires authentication."""
    resp = await client.get("/api/simulation/bridge/NIFTY?current_price=24000")
    assert resp.status_code == 401
