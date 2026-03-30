"""
Market scenario engine for MiroFish simulation (Phase 8B).

Predefined scenarios inject known market shocks.
Custom scenarios are parsed into ScenarioEffect structures.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class PredefinedScenario(str, Enum):
    RBI_RATE_CUT = "rbi_rate_cut"
    RBI_RATE_HIKE = "rbi_rate_hike"
    FII_OUTFLOW = "fii_outflow"
    FII_INFLOW = "fii_inflow"
    EARNINGS_BEAT = "earnings_beat"
    EARNINGS_MISS = "earnings_miss"
    VIX_SPIKE = "vix_spike"
    GLOBAL_SELLOFF = "global_selloff"
    RUPEE_CRASH = "rupee_crash"


@dataclass
class ScenarioEffect:
    description: str
    price_shock_pct: float  # immediate price impact
    volatility_multiplier: float  # 1.0 = no change
    sentiment_shift: float  # -1.0 to +1.0
    fii_bias_shift: float
    dii_bias_shift: float
    retail_panic_factor: float  # 0-1
    duration_ticks: int


PREDEFINED_SCENARIOS: dict[PredefinedScenario, ScenarioEffect] = {
    PredefinedScenario.RBI_RATE_CUT: ScenarioEffect(
        description="RBI announces 25bps repo rate cut",
        price_shock_pct=0.8,
        volatility_multiplier=1.3,
        sentiment_shift=0.4,
        fii_bias_shift=0.2,
        dii_bias_shift=0.3,
        retail_panic_factor=0.1,
        duration_ticks=20,
    ),
    PredefinedScenario.RBI_RATE_HIKE: ScenarioEffect(
        description="RBI raises repo rate by 25bps",
        price_shock_pct=-0.6,
        volatility_multiplier=1.4,
        sentiment_shift=-0.3,
        fii_bias_shift=-0.2,
        dii_bias_shift=0.1,
        retail_panic_factor=0.3,
        duration_ticks=20,
    ),
    PredefinedScenario.FII_OUTFLOW: ScenarioEffect(
        description="Heavy FII selling — Rs.5000cr+ outflow",
        price_shock_pct=-1.2,
        volatility_multiplier=1.5,
        sentiment_shift=-0.5,
        fii_bias_shift=-0.6,
        dii_bias_shift=0.2,
        retail_panic_factor=0.5,
        duration_ticks=30,
    ),
    PredefinedScenario.FII_INFLOW: ScenarioEffect(
        description="Strong FII buying — Rs.4000cr+ inflow",
        price_shock_pct=0.9,
        volatility_multiplier=1.2,
        sentiment_shift=0.4,
        fii_bias_shift=0.5,
        dii_bias_shift=0.1,
        retail_panic_factor=0.0,
        duration_ticks=25,
    ),
    PredefinedScenario.EARNINGS_BEAT: ScenarioEffect(
        description="Major index heavyweight beats earnings estimates by 15%+",
        price_shock_pct=1.5,
        volatility_multiplier=1.4,
        sentiment_shift=0.6,
        fii_bias_shift=0.3,
        dii_bias_shift=0.3,
        retail_panic_factor=0.0,
        duration_ticks=15,
    ),
    PredefinedScenario.EARNINGS_MISS: ScenarioEffect(
        description="Major index heavyweight misses earnings by 20%+",
        price_shock_pct=-1.8,
        volatility_multiplier=1.6,
        sentiment_shift=-0.6,
        fii_bias_shift=-0.4,
        dii_bias_shift=0.1,
        retail_panic_factor=0.6,
        duration_ticks=15,
    ),
    PredefinedScenario.VIX_SPIKE: ScenarioEffect(
        description="India VIX spikes 30%+ intraday",
        price_shock_pct=-0.5,
        volatility_multiplier=2.0,
        sentiment_shift=-0.4,
        fii_bias_shift=-0.1,
        dii_bias_shift=0.0,
        retail_panic_factor=0.7,
        duration_ticks=25,
    ),
    PredefinedScenario.GLOBAL_SELLOFF: ScenarioEffect(
        description="US markets crash 3%+ overnight, global risk-off",
        price_shock_pct=-2.0,
        volatility_multiplier=1.8,
        sentiment_shift=-0.7,
        fii_bias_shift=-0.5,
        dii_bias_shift=0.2,
        retail_panic_factor=0.8,
        duration_ticks=40,
    ),
    PredefinedScenario.RUPEE_CRASH: ScenarioEffect(
        description="INR depreciates 1.5%+ against USD in a day",
        price_shock_pct=-1.0,
        volatility_multiplier=1.5,
        sentiment_shift=-0.4,
        fii_bias_shift=-0.4,
        dii_bias_shift=0.1,
        retail_panic_factor=0.4,
        duration_ticks=30,
    ),
}


def get_predefined_scenario(name: str) -> ScenarioEffect | None:
    """Look up a predefined scenario by name.

    Args:
        name: Scenario name string matching PredefinedScenario enum values.

    Returns:
        ScenarioEffect if found, None otherwise.
    """
    try:
        return PREDEFINED_SCENARIOS[PredefinedScenario(name)]
    except (ValueError, KeyError):
        return None


def create_custom_scenario(text: str, severity: float) -> ScenarioEffect:
    """Create a scenario effect from custom freetext and severity (0-1).

    Detects negative keywords to determine market sentiment direction.
    All effect magnitudes are scaled proportionally to severity.

    Args:
        text: Natural language scenario description (e.g. "RBI rate hike").
        severity: Impact severity from 0.0 (trivial) to 1.0 (extreme).

    Returns:
        ScenarioEffect calibrated to the text sentiment and severity.
    """
    is_negative = any(
        w in text.lower()
        for w in [
            "crash",
            "sell",
            "drop",
            "fall",
            "panic",
            "outflow",
            "miss",
            "war",
            "hike",
            "spike",
            "crisis",
            "default",
            "recession",
            "ban",
            "sanction",
            "collapse",
        ]
    )
    sign = -1.0 if is_negative else 1.0
    return ScenarioEffect(
        description=text,
        price_shock_pct=sign * severity * 2.0,
        volatility_multiplier=1.0 + severity,
        sentiment_shift=sign * severity * 0.6,
        fii_bias_shift=sign * severity * 0.3,
        dii_bias_shift=-sign * severity * 0.1,  # DII often contrarian
        retail_panic_factor=severity * 0.5 if is_negative else 0.0,
        duration_ticks=int(15 + severity * 25),
    )


def apply_scenario_to_state(
    market_state: dict,
    effect: ScenarioEffect,
    ticks_since_injection: int,
) -> dict:
    """Apply a linearly-decaying scenario effect to the current market state.

    Merges scenario overrides into a copy of market_state. After
    effect.duration_ticks the effect expires and the original state
    is returned unchanged.

    Args:
        market_state: Current market state dict.
        effect: The scenario effect to apply.
        ticks_since_injection: How many ticks have elapsed since injection.

    Returns:
        Updated market state dict with scenario fields merged in.
    """
    if ticks_since_injection >= effect.duration_ticks:
        return market_state  # Expired — no longer active

    decay = 1.0 - (ticks_since_injection / effect.duration_ticks)
    state = market_state.copy()
    state["scenario_active"] = True
    state["scenario_description"] = effect.description
    state["price_shock_pct"] = effect.price_shock_pct * decay
    state["volatility_multiplier"] = 1.0 + (effect.volatility_multiplier - 1.0) * decay
    state["sentiment_shift"] = effect.sentiment_shift * decay
    state["retail_panic_factor"] = effect.retail_panic_factor * decay
    return state


def build_scenario_prompt(effect: ScenarioEffect, ticks_since: int) -> str:
    """Convert a scenario into a short text fragment for agent decision prompts.

    Returns an empty string if the scenario has expired.

    Args:
        effect: The active scenario effect.
        ticks_since: How many ticks have elapsed since injection.

    Returns:
        Bracketed intensity label + description, or empty string if expired.
    """
    decay = max(0.0, 1.0 - (ticks_since / max(1, effect.duration_ticks)))
    if decay <= 0:
        return ""
    intensity = "BREAKING" if decay > 0.7 else "ONGOING" if decay > 0.3 else "FADING"
    return f"[{intensity} NEWS] {effect.description} (impact: {decay:.0%} remaining)"
