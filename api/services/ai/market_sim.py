"""
MiroFish Multi-Agent Market Simulation Engine (Phase 8B).

Spawns AI trader agents with persona-specific personalities that simulate
Indian F&O market behaviour and converge on consensus price predictions.

Architecture:
- Agents are plain dataclass objects, NOT coroutines.
- LLM decisions are batched via asyncio.gather on all agents in a tick.
- SimulatedOrderBook computes price from weighted buy/sell pressure.
- Local LLM (lmstudio) drives agent decisions; Claude generates the final report.
- Rule-based fallback activates automatically when LLM is unavailable.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from api.core.config import get_settings
from api.models.simulation import (
    AgentPersona,
    ConsensusPrediction,
    SimulationConfig,
    SimulationRunRequest,
)
from api.services.ai.scenarios import (
    ScenarioEffect,
    apply_scenario_to_state,
    build_scenario_prompt,
    create_custom_scenario,
    get_predefined_scenario,
)
from api.services.ai.simulation_log import SimulationLog

logger = logging.getLogger("kalamiq.simulation")

# ---------------------------------------------------------------------------
# Persona configuration
# ---------------------------------------------------------------------------

PERSONA_CONFIGS: dict[AgentPersona, dict[str, Any]] = {
    AgentPersona.FII: {
        "bias": "macro-driven",
        "risk_appetite": 7,
        "emotional_factor": 3,
        "lot_range": (5, 20),
        "system_prompt": (
            "You are a Foreign Institutional Investor (FII) trading Indian F&O. "
            "You are driven by macro factors: USD/INR rate, global risk sentiment, "
            "Fed policy, crude oil prices, and India's current account deficit. "
            "You think in large blocks and move markets. "
            "When global risk-off, you SELL aggressively. When risk-on, you BUY."
        ),
    },
    AgentPersona.DII: {
        "bias": "value-contrarian",
        "risk_appetite": 5,
        "emotional_factor": 2,
        "lot_range": (3, 15),
        "system_prompt": (
            "You are a Domestic Institutional Investor (DII) — mutual fund or insurance. "
            "You are patient, value-driven, and often contrarian to FIIs. "
            "When FIIs sell, you tend to BUY the dip. When markets are frothy, you reduce exposure. "
            "You prioritise long-term fundamentals over short-term noise."
        ),
    },
    AgentPersona.RETAIL: {
        "bias": "momentum-emotional",
        "risk_appetite": 8,
        "emotional_factor": 9,
        "lot_range": (1, 3),
        "system_prompt": (
            "You are a retail F&O trader in India. "
            "You are driven by FOMO, tips from social media, and momentum. "
            "You tend to BUY at tops and SELL at bottoms due to panic. "
            "You use maximum 2-3 lots and your stop-loss discipline is poor. "
            "You are heavily influenced by news headlines and broker calls."
        ),
    },
    AgentPersona.ALGO: {
        "bias": "quantitative",
        "risk_appetite": 6,
        "emotional_factor": 1,
        "lot_range": (2, 10),
        "system_prompt": (
            "You are an algorithmic trading system executing quantitative strategies. "
            "You respond to price levels, volume, momentum signals, and statistical arbitrage. "
            "You have no emotions — you follow your model output precisely. "
            "You react faster than humans and fade strong moves (mean-revert) or "
            "follow breakouts depending on your current regime classification."
        ),
    },
    AgentPersona.MARKET_MAKER: {
        "bias": "neutral-liquidity",
        "risk_appetite": 4,
        "emotional_factor": 1,
        "lot_range": (5, 25),
        "system_prompt": (
            "You are a market maker providing liquidity in NIFTY/BANKNIFTY options. "
            "Your goal is to maintain a delta-neutral book. "
            "When one side is heavily bought, you SELL to provide liquidity — but hedge your delta. "
            "You profit from bid-ask spread, not directional bets. "
            "You monitor your net position carefully and rebalance every few ticks."
        ),
    },
}

# Fun names per persona (10 each — cycled mod)
AGENT_NAMES: dict[AgentPersona, list[str]] = {
    AgentPersona.FII: [
        "Goldman-F1",
        "JPMorgan-F2",
        "Blackrock-F3",
        "Fidelity-F4",
        "TRowePrice-F5",
        "Vanguard-F6",
        "Templeton-F7",
        "Aberdeen-F8",
        "Nomura-F9",
        "UBSGlobal-F10",
    ],
    AgentPersona.DII: [
        "HDFC-MF",
        "SBI-MF",
        "Axis-MF",
        "ICICI-PRU",
        "Kotak-MF",
        "Mirae-MF",
        "Nippon-MF",
        "LIC-INS",
        "GIC-INS",
        "IDFC-MF",
    ],
    AgentPersona.RETAIL: [
        "RameshBhai",
        "PriyaOpts",
        "FOMOFarhan",
        "TipsTarun",
        "DhanPatil",
        "SundaraRaj",
        "MumbaiMohan",
        "ChennaiChitra",
        "PuneProfit",
        "HydTrader",
    ],
    AgentPersona.ALGO: [
        "Quant-Alpha",
        "MomoBot-1",
        "RevBot-2",
        "StatArb-3",
        "VixBot-4",
        "DeltaBot-5",
        "SpreadBot-6",
        "BreakBot-7",
        "Gamma-Scalp-8",
        "VolSurf-9",
    ],
    AgentPersona.MARKET_MAKER: [
        "MM-Citadel",
        "MM-Susquehanna",
        "MM-JST",
        "MM-Virtu",
        "MM-Optiver",
        "MM-KCG",
        "MM-Flow",
        "MM-Sigma",
        "MM-Atom",
        "MM-Titan",
    ],
}


# ---------------------------------------------------------------------------
# Agent personality + state
# ---------------------------------------------------------------------------


@dataclass
class AgentPersonality:
    """Immutable personality profile for a simulation agent."""

    id: str
    persona: AgentPersona
    name: str
    bias: str
    risk_appetite: int  # 1-10
    lot_range: tuple[int, int]
    emotional_factor: int  # 1-10
    system_prompt: str


@dataclass
class SimulationAgent:
    """Mutable runtime state for a single simulation agent."""

    personality: AgentPersonality

    # Mutable position state
    position_side: str = "FLAT"  # FLAT, LONG, SHORT
    position_size: int = 0
    entry_price: float = 0.0
    pnl: float = 0.0
    confidence: float = 0.5
    accuracy_score: float = 0.5  # updated after each tick based on outcome
    last_action: str = "HOLD"
    last_reasoning: str = ""

    # Short circular buffer of last 3 decisions for prompt context
    decision_memory: list[str] = field(default_factory=list)

    def update_accuracy(self, price_moved_as_predicted: bool) -> None:
        """EMA-update accuracy score based on whether last prediction was right."""
        alpha = 0.1
        target = 1.0 if price_moved_as_predicted else 0.0
        self.accuracy_score = alpha * target + (1 - alpha) * self.accuracy_score

    def build_decision_prompt(
        self,
        symbol: str,
        current_price: float,
        prev_price: float,
        tick: int,
        scenario_text: str = "",
    ) -> str:
        """Build the per-tick decision prompt for this agent."""
        pct_change = ((current_price - prev_price) / max(prev_price, 1)) * 100
        memory_str = "; ".join(self.decision_memory[-3:]) if self.decision_memory else "No prior decisions"
        scenario_part = f"\nActive scenario: {scenario_text}" if scenario_text else ""
        pnl_str = f"+{self.pnl:.0f}" if self.pnl >= 0 else f"{self.pnl:.0f}"

        return (
            f"You are {self.personality.name}, a {self.personality.persona.value} trader in Indian F&O.\n"
            f"Personality: {self.personality.bias} bias, risk {self.personality.risk_appetite}/10, "
            f"emotional {self.personality.emotional_factor}/10.\n"
            f"Position: {self.position_side} {self.position_size} lots"
            + (f" @ {self.entry_price:.1f}" if self.entry_price > 0 else "")
            + f". P&L: Rs.{pnl_str}.\n"
            f"Recent decisions: {memory_str}\n"
            f"Market: {symbol} @ {current_price:.1f}, change {pct_change:+.2f}% this tick. "
            f"(Tick {tick}){scenario_part}\n"
            "Respond ONLY with valid JSON (no markdown fences, no extra text):\n"
            '{"action":"BUY|SELL|HOLD|CLOSE","lots":N,"confidence":0.0-1.0,"reasoning":"..."}'
        )

    def apply_rule_based_decision(
        self,
        current_price: float,
        prev_price: float,
        market_state: dict,
    ) -> dict:
        """Fallback rule-based decision when LLM is unavailable.

        Implements simplified heuristics per persona.
        """
        pct = ((current_price - prev_price) / max(prev_price, 1)) * 100
        sentiment = market_state.get("sentiment_shift", 0.0)
        panic = market_state.get("retail_panic_factor", 0.0)
        persona = self.personality.persona
        min_lots, max_lots = self.personality.lot_range
        lots = random.randint(min_lots, min(min_lots + 2, max_lots))

        if persona == AgentPersona.FII:
            # Macro-driven: follow global sentiment
            if sentiment > 0.2:
                return {
                    "action": "BUY",
                    "lots": lots,
                    "confidence": 0.6 + sentiment * 0.3,
                    "reasoning": "Risk-on macro signal",
                }
            elif sentiment < -0.2:
                return {
                    "action": "SELL",
                    "lots": lots,
                    "confidence": 0.6 + abs(sentiment) * 0.3,
                    "reasoning": "Risk-off macro signal",
                }

        elif persona == AgentPersona.DII:
            # Contrarian: buy dips, sell rallies
            if pct < -0.5 and self.position_side != "LONG":
                return {"action": "BUY", "lots": lots, "confidence": 0.55, "reasoning": "Buying the dip"}
            elif pct > 0.8 and self.position_side == "LONG":
                return {
                    "action": "CLOSE",
                    "lots": self.position_size,
                    "confidence": 0.55,
                    "reasoning": "Taking profit on rally",
                }

        elif persona == AgentPersona.RETAIL:
            # FOMO/panic: chase moves, panic-sell
            if panic > 0.5 and self.position_side == "LONG":
                return {"action": "CLOSE", "lots": self.position_size, "confidence": 0.4, "reasoning": "Panic selling"}
            elif pct > 0.6:
                return {"action": "BUY", "lots": 1, "confidence": 0.45, "reasoning": "FOMO — market going up!"}

        elif persona == AgentPersona.ALGO:
            # Mean reversion or momentum depending on magnitude
            if abs(pct) > 0.4:
                action = "SELL" if pct > 0 else "BUY"
                return {
                    "action": action,
                    "lots": lots,
                    "confidence": 0.65,
                    "reasoning": "Mean-reversion signal triggered",
                }
            elif abs(pct) > 0.2:
                action = "BUY" if pct > 0 else "SELL"
                return {"action": action, "lots": lots, "confidence": 0.6, "reasoning": "Momentum continuation"}

        elif persona == AgentPersona.MARKET_MAKER:
            # Always provide liquidity — flip side of last move
            action = "SELL" if pct > 0.1 else ("BUY" if pct < -0.1 else "HOLD")
            return {"action": action, "lots": lots, "confidence": 0.7, "reasoning": "Liquidity provision"}

        return {"action": "HOLD", "lots": 0, "confidence": 0.5, "reasoning": "No signal"}


# ---------------------------------------------------------------------------
# Order book + price model
# ---------------------------------------------------------------------------


class SimulatedOrderBook:
    """Computes next tick price from weighted net order pressure.

    Price formula:
        new_price = price * (1 + net_pressure * vol_mult * 0.001)

    Where:
        net_pressure = sum(buy_weight) - sum(sell_weight)
        weight = lots * confidence * accuracy_score
    """

    def __init__(self, initial_price: float, volatility_multiplier: float = 1.0):
        self.price = initial_price
        self.volatility_multiplier = volatility_multiplier
        self._buy_orders: list[tuple[int, float, float]] = []  # (lots, confidence, accuracy)
        self._sell_orders: list[tuple[int, float, float]] = []

    def clear(self) -> None:
        """Clear orders for the next tick."""
        self._buy_orders.clear()
        self._sell_orders.clear()

    def add_order(
        self,
        action: str,
        lots: int,
        confidence: float,
        accuracy: float,
    ) -> None:
        """Register an agent's order for the current tick."""
        if lots <= 0:
            return
        entry = (lots, confidence, accuracy)
        if action in ("BUY",):
            self._buy_orders.append(entry)
        elif action in ("SELL", "CLOSE"):
            self._sell_orders.append(entry)

    def compute_next_price(self, base_noise: float = 0.0002) -> float:
        """Compute the next tick price based on order pressure and noise.

        Args:
            base_noise: Random micro-noise magnitude (fraction of price).

        Returns:
            New simulated price, always positive.
        """
        buy_weight = sum(lots * conf * acc for lots, conf, acc in self._buy_orders)
        sell_weight = sum(lots * conf * acc for lots, conf, acc in self._sell_orders)
        total = buy_weight + sell_weight

        net_pressure = (buy_weight - sell_weight) / max(total, 1.0)
        noise = random.gauss(0, base_noise)
        move_pct = net_pressure * self.volatility_multiplier * 0.001 + noise
        self.price = max(1.0, self.price * (1 + move_pct))
        return self.price

    def compute_consensus(
        self,
        agents: list[SimulationAgent],
    ) -> ConsensusPrediction:
        """Compute consensus prediction from current agent states.

        Direction weighted by confidence * accuracy per agent.
        Price target derived from agent position sizes and directions.
        """
        bull_weight = 0.0
        bear_weight = 0.0
        neutral_weight = 0.0
        total_weight = 0.0

        bull_args: list[str] = []
        bear_args: list[str] = []

        for agent in agents:
            w = agent.confidence * agent.accuracy_score
            total_weight += w
            if agent.last_action == "BUY" or agent.position_side == "LONG":
                bull_weight += w
                if agent.last_reasoning and len(bull_args) < 5:
                    bull_args.append(f"{agent.personality.name}: {agent.last_reasoning}")
            elif agent.last_action in ("SELL", "CLOSE") or agent.position_side == "SHORT":
                bear_weight += w
                if agent.last_reasoning and len(bear_args) < 5:
                    bear_args.append(f"{agent.personality.name}: {agent.last_reasoning}")
            else:
                neutral_weight += w

        total_w = max(total_weight, 1e-9)
        bull_pct = bull_weight / total_w
        bear_pct = bear_weight / total_w
        neutral_pct = neutral_weight / total_w

        if bull_pct > 0.55:
            direction = "BULLISH"
            confidence = bull_pct
        elif bear_pct > 0.55:
            direction = "BEARISH"
            confidence = bear_pct
        elif bull_pct > bear_pct + 0.1:
            direction = "MILDLY_BULLISH"
            confidence = bull_pct
        elif bear_pct > bull_pct + 0.1:
            direction = "MILDLY_BEARISH"
            confidence = bear_pct
        else:
            direction = "NEUTRAL"
            confidence = neutral_pct

        # Price targets: simple ±0.5% to ±1.5% based on confidence
        target_move = (bull_pct - bear_pct) * 1.5 / 100
        price_target = self.price * (1 + target_move)
        price_target_low = self.price * (1 - 0.005)
        price_target_high = self.price * (1 + 0.015)

        # Minority report: agents who disagree with consensus
        minority_names: list[str] = []
        for agent in agents:
            is_bull = agent.last_action == "BUY" or agent.position_side == "LONG"
            is_bear = agent.last_action in ("SELL", "CLOSE") or agent.position_side == "SHORT"
            if direction in ("BULLISH", "MILDLY_BULLISH") and is_bear:
                if agent.personality.risk_appetite >= 6:  # confident bear
                    minority_names.append(agent.personality.name)
            elif direction in ("BEARISH", "MILDLY_BEARISH") and is_bull:
                if agent.personality.risk_appetite >= 6:
                    minority_names.append(agent.personality.name)

        minority_report = f"Contrarian agents: {', '.join(minority_names[:5])}" if minority_names else None

        return ConsensusPrediction(
            direction=direction,
            confidence=round(confidence, 4),
            price_target=round(price_target, 2),
            price_target_low=round(price_target_low, 2),
            price_target_high=round(price_target_high, 2),
            bull_pct=round(bull_pct, 4),
            bear_pct=round(bear_pct, 4),
            neutral_pct=round(neutral_pct, 4),
            strongest_bull_argument=bull_args[0] if bull_args else "",
            strongest_bear_argument=bear_args[0] if bear_args else "",
            minority_report=minority_report,
        )


# ---------------------------------------------------------------------------
# Agent factory
# ---------------------------------------------------------------------------


def create_agent_pool(config: SimulationConfig) -> list[SimulationAgent]:
    """Create a diverse pool of simulation agents from the config distribution.

    The distribution dict controls how many agents of each persona are created.
    Total may differ from config.agent_count; distribution is normalised.

    Args:
        config: SimulationConfig with agent_distribution and agent_count.

    Returns:
        List of SimulationAgent instances ready for simulation.
    """
    distribution = config.agent_distribution
    agents: list[SimulationAgent] = []

    for persona_str, count in distribution.items():
        try:
            persona = AgentPersona(persona_str)
        except ValueError:
            logger.warning("Unknown persona in distribution: %s", persona_str)
            continue

        cfg = PERSONA_CONFIGS[persona]
        names = AGENT_NAMES[persona]

        for i in range(count):
            name = names[i % len(names)]
            # Add index suffix when more agents than base names
            if i >= len(names):
                name = f"{name}-{i // len(names) + 1}"

            personality = AgentPersonality(
                id=str(uuid.uuid4()),
                persona=persona,
                name=name,
                bias=cfg["bias"],
                risk_appetite=cfg["risk_appetite"],
                lot_range=cfg["lot_range"],
                emotional_factor=cfg["emotional_factor"],
                system_prompt=cfg["system_prompt"],
            )
            agents.append(SimulationAgent(personality=personality))

    # If actual count diverges significantly from requested, log it
    if abs(len(agents) - config.agent_count) > 10:
        logger.info(
            "Agent pool size %d differs from requested %d (distribution controls actual count)",
            len(agents),
            config.agent_count,
        )

    return agents


# ---------------------------------------------------------------------------
# LLM helper (non-streaming, JSON response)
# ---------------------------------------------------------------------------


async def _llm_decide(
    prompt: str,
    system_prompt: str,
    router,
    provider: str = "lmstudio",
) -> dict:
    """Call LLM for a single agent decision. Returns parsed JSON dict.

    Falls back to empty dict on any failure — caller must handle fallback.

    Args:
        prompt: The per-agent decision prompt.
        system_prompt: The persona system prompt.
        provider: LLM provider name (defaults to lmstudio for speed).

    Returns:
        Parsed dict with keys: action, lots, confidence, reasoning.
        Empty dict on failure.
    """
    if router is None:
        return {}
    try:
        full_text = ""
        async for chunk in router.stream(
            messages=[{"role": "user", "content": prompt}],
            system_prompt=system_prompt,
            user_choice=provider,
        ):
            if chunk.get("type") == "text":
                full_text += chunk["text"]

        # Extract first JSON object from response
        match = re.search(r"\{[^{}]*\}", full_text, re.DOTALL)
        if match:
            return json.loads(match.group())
    except Exception as e:
        logger.debug("LLM decision failed for agent: %s", e)
    return {}


# ---------------------------------------------------------------------------
# Main simulation engine
# ---------------------------------------------------------------------------


class MarketSimulation:
    """MiroFish multi-agent market simulation orchestrator.

    Mirrors the StrategyOptimizer pattern — single async .run() method
    managed as a background asyncio.Task.
    """

    def __init__(
        self,
        run_id: str,
        request: SimulationRunRequest,
        redis: Any = None,
    ):
        self.run_id = run_id
        self.request = request
        self.redis = redis
        self.log = SimulationLog(run_id)

        self._stop_requested = False

        # Runtime state
        self._agents: list[SimulationAgent] = []
        self._order_book: SimulatedOrderBook | None = None
        self._price_path: list[dict] = []
        self._current_tick = 0
        self._scenario_effect: ScenarioEffect | None = None
        self._scenario_injection_tick: int = -1
        self._consensus: ConsensusPrediction | None = None

        # Pre-build LLM router once (reused for all agent decisions)
        self._llm_router = None
        try:
            from api.services.llm.router import LLMRouter, LLMRouterConfig

            settings = get_settings()
            self._llm_router = LLMRouter(
                LLMRouterConfig(
                    anthropic_api_key=settings.anthropic_api_key,
                    claude_model=settings.claude_model,
                    openai_api_key=settings.openai_api_key,
                    openai_model=settings.openai_model,
                    gemini_api_key=settings.gemini_api_key,
                    lmstudio_base_url=settings.lmstudio_base_url,
                    lmstudio_model=settings.lmstudio_model,
                )
            )
        except Exception:
            pass  # Rule-based fallback if no LLM

    async def run(self) -> None:
        """Main simulation loop. Called as an asyncio background task."""
        try:
            await SimulationLog.update_run_status(self.run_id, "running")
            await self._publish_progress("Initialising agents...")

            config = self.request.config
            initial_price = config.initial_price or self._default_price(self.request.symbol)

            # Build agent pool
            self._agents = create_agent_pool(config)
            self._order_book = SimulatedOrderBook(
                initial_price=initial_price,
                volatility_multiplier=config.volatility_multiplier,
            )

            # Persist agents to SQLite
            await self.log.create_agents_bulk(
                [
                    {
                        "id": a.personality.id,
                        "persona": a.personality.persona.value,
                        "name": a.personality.name,
                        "personality_json": {
                            "bias": a.personality.bias,
                            "risk_appetite": a.personality.risk_appetite,
                            "emotional_factor": a.personality.emotional_factor,
                        },
                    }
                    for a in self._agents
                ]
            )

            # Handle initial scenario from request
            if self.request.scenario_text:
                effect = get_predefined_scenario(self.request.scenario_text)
                if effect is None:
                    effect = create_custom_scenario(self.request.scenario_text, 0.5)
                self._scenario_effect = effect
                self._scenario_injection_tick = 0

            await self._publish_progress(
                f"Spawned {len(self._agents)} agents. Starting {config.ticks_per_run} ticks..."
            )

            # Main tick loop
            for tick in range(config.ticks_per_run):
                self._current_tick = tick

                if await self._should_stop():
                    logger.info("Stop signal received for simulation %s at tick %d", self.run_id, tick)
                    await SimulationLog.update_run_status(
                        self.run_id,
                        "stopped",
                        total_ticks=tick,
                        consensus_direction=self._consensus.direction if self._consensus else None,
                        consensus_confidence=self._consensus.confidence if self._consensus else None,
                        consensus_price_target=self._consensus.price_target if self._consensus else None,
                    )
                    await self._publish_progress(f"Stopped by user at tick {tick}")
                    return

                await self._run_tick(tick)

                # Progress every 10 ticks
                if tick % 10 == 0:
                    price = self._order_book.price if self._order_book else 0
                    consensus_dir = self._consensus.direction if self._consensus else "—"
                    await self._publish_progress(
                        f"Tick {tick}/{config.ticks_per_run} | " f"Price: {price:.1f} | Consensus: {consensus_dir}"
                    )

                # Brief yield to avoid starving other coroutines
                await asyncio.sleep(0)

            # Final consensus
            if self._order_book and self._agents:
                self._consensus = self._order_book.compute_consensus(self._agents)

            await SimulationLog.update_run_status(
                self.run_id,
                "completed",
                total_ticks=config.ticks_per_run,
                consensus_direction=self._consensus.direction if self._consensus else "NEUTRAL",
                consensus_confidence=self._consensus.confidence if self._consensus else 0.5,
                consensus_price_target=self._consensus.price_target if self._consensus else 0.0,
            )
            await self._publish_progress(
                f"Completed {config.ticks_per_run} ticks. "
                f"Final consensus: {self._consensus.direction if self._consensus else 'NEUTRAL'}"
            )

        except Exception as e:
            logger.exception("Simulation %s failed: %s", self.run_id, e)
            await SimulationLog.update_run_status(
                self.run_id,
                "failed",
                error=str(e),
                total_ticks=self._current_tick,
            )
            await self._publish_progress(f"Failed: {e}")

    async def _run_tick(self, tick: int) -> None:
        """Execute a single simulation tick.

        1. Build market state (price, scenario overlay).
        2. Gather LLM decisions for all agents concurrently.
        3. Submit orders to the order book.
        4. Compute new price.
        5. Update agent positions and accuracy.
        6. Record consensus and DuckDB tick data.
        """
        assert self._order_book is not None
        prev_price = self._order_book.price
        self._order_book.clear()

        # Build active market state
        market_state: dict = {
            "price": prev_price,
            "tick": tick,
            "scenario_active": False,
            "scenario_description": "",
            "price_shock_pct": 0.0,
            "volatility_multiplier": self.request.config.volatility_multiplier,
            "sentiment_shift": 0.0,
            "retail_panic_factor": 0.0,
        }
        scenario_text = ""
        if self._scenario_effect is not None and self._scenario_injection_tick >= 0:
            ticks_since = tick - self._scenario_injection_tick
            market_state = apply_scenario_to_state(market_state, self._scenario_effect, ticks_since)
            scenario_text = build_scenario_prompt(self._scenario_effect, ticks_since)
            # Apply immediate price shock on injection tick only
            if ticks_since == 0 and self._scenario_effect.price_shock_pct != 0:
                shock = self._scenario_effect.price_shock_pct / 100
                self._order_book.price = max(1.0, prev_price * (1 + shock))
                prev_price = self._order_book.price

        # Gather all agent decisions concurrently
        decision_tasks = [
            self._decide_agent(agent, prev_price, market_state, scenario_text, tick) for agent in self._agents
        ]
        try:
            decisions = await asyncio.wait_for(
                asyncio.gather(*decision_tasks, return_exceptions=True),
                timeout=30.0,
            )
        except TimeoutError:
            logger.warning("Tick %d: agent decisions timed out after 30s", tick)
            decisions = [{}] * len(self._agents)

        # Process decisions into order book
        tick_actions: list[dict] = []
        for agent, decision in zip(self._agents, decisions):
            if isinstance(decision, Exception) or not isinstance(decision, dict):
                continue
            action = decision.get("action", "HOLD").upper()
            lots = max(0, int(decision.get("lots", 0)))
            confidence = float(decision.get("confidence", 0.5))
            reasoning = str(decision.get("reasoning", ""))[:200]

            # Update agent state
            agent.last_action = action
            agent.last_reasoning = reasoning
            agent.confidence = min(1.0, max(0.0, confidence))

            # Append to circular memory
            agent.decision_memory.append(f"[T{tick}] {action}:{lots}L — {reasoning[:60]}")
            if len(agent.decision_memory) > 5:
                agent.decision_memory.pop(0)

            # Update position
            self._apply_trade_to_position(agent, action, lots, prev_price)

            # Submit order to book
            self._order_book.add_order(action, lots, confidence, agent.accuracy_score)

            if action not in ("HOLD",) and lots > 0:
                tick_actions.append(
                    {
                        "agent_id": agent.personality.id,
                        "action": action,
                        "lots": lots,
                        "confidence": confidence,
                    }
                )
                # Persist trade
                try:
                    await self.log.record_trade(
                        agent_id=agent.personality.id,
                        tick=tick,
                        action=action,
                        quantity=lots,
                        price=prev_price,
                        reasoning=reasoning,
                        confidence=confidence,
                    )
                except Exception as exc:
                    logger.debug("Trade record failed (non-fatal): %s", exc)

        # Compute new price
        new_price = self._order_book.compute_next_price()

        # Update agent PnL and accuracy
        for agent in self._agents:
            self._update_pnl(agent, new_price)
            predicted_up = agent.last_action == "BUY"
            predicted_down = agent.last_action in ("SELL", "CLOSE")
            price_went_up = new_price > prev_price
            if predicted_up and price_went_up:
                agent.update_accuracy(True)
            elif predicted_down and not price_went_up:
                agent.update_accuracy(True)
            elif agent.last_action not in ("HOLD",):
                agent.update_accuracy(False)

        # Compute consensus every 5 ticks
        if tick % 5 == 0:
            self._consensus = self._order_book.compute_consensus(self._agents)

        # Record tick to price path
        consensus_dir = self._consensus.direction if self._consensus else "NEUTRAL"
        self._price_path.append(
            {
                "tick": tick,
                "price": round(new_price, 2),
                "consensus": consensus_dir,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )

        # Async DuckDB write (non-blocking)
        try:
            await asyncio.to_thread(
                self._write_tick_to_duckdb,
                tick,
                new_price,
                consensus_dir,
                tick_actions,
            )
        except Exception as exc:
            logger.debug("DuckDB tick write failed (non-fatal): %s", exc)

    async def _decide_agent(
        self,
        agent: SimulationAgent,
        prev_price: float,
        market_state: dict,
        scenario_text: str,
        tick: int,
    ) -> dict:
        """Get a single agent's decision — LLM with rule-based fallback."""
        prompt = agent.build_decision_prompt(
            symbol=self.request.symbol,
            current_price=self._order_book.price if self._order_book else prev_price,
            prev_price=prev_price,
            tick=tick,
            scenario_text=scenario_text,
        )
        # Try LLM first; fall back to rules on any failure
        result = await _llm_decide(
            prompt=prompt,
            system_prompt=agent.personality.system_prompt,
            router=self._llm_router,
            provider=self.request.config.llm_provider,
        )
        if not result or "action" not in result:
            result = agent.apply_rule_based_decision(
                self._order_book.price if self._order_book else prev_price,
                prev_price,
                market_state,
            )
        return result

    def _apply_trade_to_position(
        self,
        agent: SimulationAgent,
        action: str,
        lots: int,
        price: float,
    ) -> None:
        """Update agent position based on action."""
        if action == "BUY":
            if agent.position_side == "FLAT":
                agent.position_side = "LONG"
                agent.position_size = lots
                agent.entry_price = price
            elif agent.position_side == "LONG":
                # Average up
                total = agent.position_size + lots
                agent.entry_price = (agent.entry_price * agent.position_size + price * lots) / total
                agent.position_size = total
        elif action == "SELL":
            if agent.position_side == "FLAT":
                agent.position_side = "SHORT"
                agent.position_size = lots
                agent.entry_price = price
            elif agent.position_side == "SHORT":
                total = agent.position_size + lots
                agent.entry_price = (agent.entry_price * agent.position_size + price * lots) / total
                agent.position_size = total
        elif action == "CLOSE":
            # Close all regardless of direction
            agent.position_side = "FLAT"
            agent.position_size = 0
            agent.entry_price = 0.0

    def _update_pnl(self, agent: SimulationAgent, current_price: float) -> None:
        """Recompute unrealised PnL for the agent."""
        if agent.position_side == "FLAT" or agent.entry_price == 0:
            return
        lot_value = 50  # standard NIFTY lot size approximation
        if agent.position_side == "LONG":
            agent.pnl = (current_price - agent.entry_price) * agent.position_size * lot_value
        elif agent.position_side == "SHORT":
            agent.pnl = (agent.entry_price - current_price) * agent.position_size * lot_value

    def _write_tick_to_duckdb(
        self,
        tick: int,
        price: float,
        consensus: str,
        tick_actions: list[dict],
    ) -> None:
        """Synchronous DuckDB tick write (called via asyncio.to_thread)."""
        try:
            import duckdb

            settings = get_settings()
            conn = duckdb.connect(settings.duckdb_path)

            bull = sum(1 for a in tick_actions if a["action"] == "BUY")
            bear = sum(1 for a in tick_actions if a["action"] in ("SELL", "CLOSE"))
            total = max(len(tick_actions), 1)
            conf_mean = sum(a["confidence"] for a in tick_actions) / total if tick_actions else 0.5

            conn.execute(
                """INSERT OR REPLACE INTO simulation_results
                   (run_id, tick, timestamp, simulated_price,
                    consensus_direction, bull_pct, bear_pct, neutral_pct,
                    confidence_mean, volume_simulated, agent_actions_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.run_id,
                    tick,
                    datetime.now(UTC).isoformat(),
                    price,
                    consensus,
                    bull / total,
                    bear / total,
                    1.0 - bull / total - bear / total,
                    conf_mean,
                    len(tick_actions),
                    json.dumps(tick_actions[:20]),  # Limit stored per tick
                ),
            )
            conn.close()
        except Exception as e:
            logger.debug("DuckDB write (non-fatal): %s", e)

    def inject_scenario(self, effect: ScenarioEffect) -> None:
        """Inject a live scenario mid-simulation.

        Can be called from the HTTP endpoint while simulation is running.
        """
        self._scenario_effect = effect
        self._scenario_injection_tick = self._current_tick
        logger.info(
            "Scenario injected in run %s at tick %d: %s",
            self.run_id,
            self._current_tick,
            effect.description,
        )

    def get_price_path(self) -> list[dict]:
        """Return the recorded tick price path."""
        return list(self._price_path)

    def get_current_agents(self) -> list[SimulationAgent]:
        """Return current agent states (snapshot)."""
        return list(self._agents)

    async def _should_stop(self) -> bool:
        """Check in-memory flag first, then Redis for a stop signal."""
        if self._stop_requested:
            return True
        if not self.redis:
            return False
        try:
            val = await self.redis.get(f"simulation:stop:{self.run_id}")
            return val == "1"
        except Exception:
            return False

    async def _publish_progress(self, message: str) -> None:
        """Publish progress update to Redis."""
        if not self.redis:
            return
        try:
            progress = json.dumps(
                {
                    "run_id": self.run_id,
                    "status": "running",
                    "tick": self._current_tick,
                    "total_ticks": self.request.config.ticks_per_run,
                    "price": self._order_book.price if self._order_book else 0,
                    "consensus": self._consensus.direction if self._consensus else "NEUTRAL",
                    "message": message,
                }
            )
            await self.redis.set(f"simulation:progress:{self.run_id}", progress, ex=86400)
        except Exception:
            pass

    @staticmethod
    def _default_price(symbol: str) -> float:
        """Return a plausible default price when no initial_price is set."""
        defaults = {
            "NIFTY": 22500.0,
            "BANKNIFTY": 48000.0,
            "FINNIFTY": 21000.0,
            "MIDCPNIFTY": 11000.0,
            "SENSEX": 74000.0,
        }
        return defaults.get(symbol.upper(), 22500.0)
