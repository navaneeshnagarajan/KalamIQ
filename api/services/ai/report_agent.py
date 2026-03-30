"""
Report generator for MiroFish market simulation (Phase 8B).

Uses Claude to generate a natural language market outlook from simulation data.
Falls back to a template-based report when Claude is unavailable.
"""

from __future__ import annotations

import logging
from collections import defaultdict

from api.models.simulation import AgentState, ConsensusPrediction

logger = logging.getLogger("kalamiq.simulation.report")


def _build_report_prompt(
    symbol: str,
    market_date: str,
    consensus: ConsensusPrediction,
    agent_states: list[AgentState],
    price_path: list[dict],
    scenario_text: str,
) -> tuple[str, str]:
    """Build the system and user prompts for Claude report generation.

    Returns:
        Tuple of (system_prompt, user_prompt).
    """
    # Summarise price path
    prices = [p["price"] for p in price_path if "price" in p]
    price_summary = ""
    if prices:
        start_p = prices[0]
        end_p = prices[-1]
        high_p = max(prices)
        low_p = min(prices)
        change_pct = ((end_p - start_p) / max(start_p, 1)) * 100
        price_summary = (
            f"Price range: {low_p:.1f} – {high_p:.1f}. " f"Start: {start_p:.1f}, End: {end_p:.1f} ({change_pct:+.2f}%)."
        )

    # Group agents by persona
    by_persona: dict[str, list[AgentState]] = defaultdict(list)
    for agent in agent_states:
        by_persona[agent.persona.value].append(agent)

    persona_summaries: list[str] = []
    for persona_val, agents in by_persona.items():
        long_count = sum(1 for a in agents if a.position_side == "LONG")
        short_count = sum(1 for a in agents if a.position_side == "SHORT")
        flat_count = sum(1 for a in agents if a.position_side == "FLAT")
        avg_pnl = sum(a.pnl for a in agents) / max(len(agents), 1)
        avg_conf = sum(a.confidence for a in agents) / max(len(agents), 1)
        persona_summaries.append(
            f"  {persona_val} ({len(agents)} agents): "
            f"LONG={long_count}, SHORT={short_count}, FLAT={flat_count}, "
            f"avg PnL=Rs.{avg_pnl:+.0f}, avg confidence={avg_conf:.2f}"
        )

    # Extract sample bull/bear reasoning
    bull_reasons = [
        f"- {a.name}: {a.last_reasoning}" for a in agent_states if a.last_action == "BUY" and a.last_reasoning
    ][:3]
    bear_reasons = [
        f"- {a.name}: {a.last_reasoning}"
        for a in agent_states
        if a.last_action in ("SELL", "CLOSE") and a.last_reasoning
    ][:3]

    # Identify minority voices (disagree with consensus, high confidence)
    minority_voices: list[str] = []
    for agent in agent_states:
        if consensus.direction in ("BULLISH", "MILDLY_BULLISH") and agent.last_action in ("SELL", "CLOSE"):
            if agent.confidence >= 0.65:
                minority_voices.append(f"- {agent.name} ({agent.persona.value}): {agent.last_reasoning}")
        elif consensus.direction in ("BEARISH", "MILDLY_BEARISH") and agent.last_action == "BUY":
            if agent.confidence >= 0.65:
                minority_voices.append(f"- {agent.name} ({agent.persona.value}): {agent.last_reasoning}")
        if len(minority_voices) >= 3:
            break

    scenario_part = f"\nActive scenario: {scenario_text}" if scenario_text else ""

    system_prompt = (
        "You are KalamIQ's market simulation analyst. "
        "You synthesize multi-agent simulation results into clear, actionable market outlooks. "
        "Write in professional trading desk style. "
        "Be specific about price levels, confidence, and key risks. "
        "Format output as clean Markdown with clear section headers."
    )

    user_prompt = f"""Analyse this MiroFish simulation and write a structured market outlook report.

## Simulation Details
Symbol: {symbol}
Date: {market_date}
Agents: {len(agent_states)}
{price_summary}{scenario_part}

## Consensus
Direction: {consensus.direction}
Confidence: {consensus.confidence:.1%}
Price Target: {consensus.price_target:.1f} (range: {consensus.price_target_low:.1f} – {consensus.price_target_high:.1f})
Bull %: {consensus.bull_pct:.1%} | Bear %: {consensus.bear_pct:.1%} | Neutral %: {consensus.neutral_pct:.1%}

## Agent Activity by Persona
{chr(10).join(persona_summaries)}

## Bull Arguments (sample)
{chr(10).join(bull_reasons) if bull_reasons else "None recorded"}

## Bear Arguments (sample)
{chr(10).join(bear_reasons) if bear_reasons else "None recorded"}

## Minority (contrarian) Voices
{chr(10).join(minority_voices) if minority_voices else "None"}

---

Write a Markdown report with these exact sections:
1. ## Executive Summary
2. ## Bull Case
3. ## Bear Case
4. ## Minority Report
5. ## Agent Activity
6. ## Scenario Impact (only if a scenario was active, else omit)
7. ## Risk Factors
8. ## Trading Implications

Keep the report under 600 words. Be direct and specific."""

    return system_prompt, user_prompt


def _template_report(
    symbol: str,
    market_date: str,
    consensus: ConsensusPrediction,
    agent_states: list[AgentState],
    price_path: list[dict],
    scenario_text: str,
) -> str:
    """Generate a simple template-based report when Claude is unavailable."""
    prices = [p["price"] for p in price_path if "price" in p]
    price_change = ""
    if len(prices) >= 2:
        change_pct = ((prices[-1] - prices[0]) / max(prices[0], 1)) * 100
        price_change = f" ({change_pct:+.2f}% simulated)"

    long_count = sum(1 for a in agent_states if a.position_side == "LONG")
    short_count = sum(1 for a in agent_states if a.position_side == "SHORT")
    flat_count = sum(1 for a in agent_states if a.position_side == "FLAT")

    bull_arg = consensus.strongest_bull_argument or "No clear bull argument recorded."
    bear_arg = consensus.strongest_bear_argument or "No clear bear argument recorded."
    minority = consensus.minority_report or "No contrarian signals identified."

    scenario_section = ""
    if scenario_text:
        scenario_section = f"""
## Scenario Impact

Active scenario: **{scenario_text}**

The injected scenario influenced agent sentiment and price dynamics during the simulation run.
"""

    return f"""## Executive Summary

MiroFish simulation for **{symbol}** on {market_date} completed with a **{consensus.direction}** consensus
at {consensus.confidence:.1%} confidence. Simulated price ended at {prices[-1]:.1f if prices else 0}{price_change}.
Price target: **{consensus.price_target:.1f}** (range: {consensus.price_target_low:.1f} – {consensus.price_target_high:.1f}).

## Bull Case

Bull agents: {long_count} of {len(agent_states)} ({consensus.bull_pct:.1%})

{bull_arg}

## Bear Case

Bear agents: {short_count} of {len(agent_states)} ({consensus.bear_pct:.1%})

{bear_arg}

## Minority Report

{minority}

## Agent Activity

- **LONG positions**: {long_count} agents ({consensus.bull_pct:.1%})
- **SHORT positions**: {short_count} agents ({consensus.bear_pct:.1%})
- **FLAT / waiting**: {flat_count} agents ({consensus.neutral_pct:.1%})
{scenario_section}
## Risk Factors

- Simulation based on rule-based and LLM agent heuristics — not a guarantee of actual market behaviour.
- Confidence level {consensus.confidence:.1%} suggests {'high conviction' if consensus.confidence > 0.65 else 'moderate conviction' if consensus.confidence > 0.5 else 'low conviction'}.

## Trading Implications

Based on the simulation consensus of **{consensus.direction}**, consider the following:
- Price target range: {consensus.price_target_low:.1f} – {consensus.price_target_high:.1f}
- Always validate with live market data before placing any orders.
- Use position sizing appropriate for your risk tolerance.

*Report generated by KalamIQ template engine (Claude unavailable).*
"""


async def generate_simulation_report(
    run_id: str,
    symbol: str,
    market_date: str,
    consensus: ConsensusPrediction,
    agent_states: list[AgentState],
    price_path: list[dict],
    scenario_text: str = "",
) -> tuple[str, str]:
    """Generate a markdown simulation report using Claude.

    Attempts Claude first, falls back to a template-based report if
    Claude is unavailable or errors.

    Args:
        run_id: Simulation run identifier (for logging).
        symbol: Traded symbol (e.g. NIFTY).
        market_date: Simulation date (YYYY-MM-DD).
        consensus: Final consensus prediction from simulation.
        agent_states: List of final agent states.
        price_path: List of tick price records.
        scenario_text: Active scenario description if any.

    Returns:
        Tuple of (report_markdown, provider_used).
    """
    system_prompt, user_prompt = _build_report_prompt(
        symbol=symbol,
        market_date=market_date,
        consensus=consensus,
        agent_states=agent_states,
        price_path=price_path,
        scenario_text=scenario_text,
    )

    try:
        from api.core.config import get_settings
        from api.services.llm.router import LLMRouter, LLMRouterConfig

        settings = get_settings()
        router_config = LLMRouterConfig(
            anthropic_api_key=settings.anthropic_api_key,
            claude_model=settings.claude_model,
            openai_api_key=settings.openai_api_key,
            openai_model=settings.openai_model,
            gemini_api_key=settings.gemini_api_key,
            lmstudio_base_url=settings.lmstudio_base_url,
            lmstudio_model=settings.lmstudio_model,
        )
        router = LLMRouter(router_config)

        full_text = ""
        provider_used = "unknown"
        async for chunk in router.stream(
            messages=[{"role": "user", "content": user_prompt}],
            system_prompt=system_prompt,
            user_choice="claude",
        ):
            if chunk.get("type") == "provider_info":
                provider_used = chunk.get("provider", "claude")
            elif chunk.get("type") == "text":
                full_text += chunk["text"]
            elif chunk.get("type") == "error":
                raise RuntimeError(chunk.get("message", "LLM error"))

        if full_text.strip():
            logger.info("Report generated for run %s by %s", run_id, provider_used)
            return full_text.strip(), provider_used

    except Exception as e:
        logger.warning("Claude report generation failed for run %s: %s — using template", run_id, e)

    # Template fallback
    report = _template_report(
        symbol=symbol,
        market_date=market_date,
        consensus=consensus,
        agent_states=agent_states,
        price_path=price_path,
        scenario_text=scenario_text,
    )
    return report, "template"
