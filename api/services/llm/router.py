"""
LLM Router — provider selection + fallback chain.

Supported providers:
- claude    → ClaudeProvider (Anthropic SDK)
- openai    → OpenAICompatProvider(https://api.openai.com/v1)
- gemini    → GeminiProvider (Google GenAI SDK)
- grok      → OpenAICompatProvider(https://api.x.ai/v1)
- lmstudio  → OpenAICompatProvider(http://127.0.0.1:1234/v1)
- ollama    → OpenAICompatProvider(http://127.0.0.1:11434/v1)
- openclaw  → OpenAICompatProvider(configurable)
- nemoclaw  → OpenAICompatProvider(configurable)

Phase 3 default: Claude (spec Section 16 M1).
Fallback chain: claude → openai → gemini → lmstudio → ollama → openclaw → nemoclaw → grok
Local-first order keeps costs low when cloud is unavailable.
"""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from api.services.llm.claude import ClaudeConfig, ClaudeProvider
from api.services.llm.gemini import GeminiConfig, GeminiProvider
from api.services.llm.openai_compat import OpenAICompatConfig, OpenAICompatProvider

logger = logging.getLogger(__name__)

# Fallback order — cloud first, then local
FALLBACK_ORDER = [
    "claude",
    "openai",
    "gemini",
    "grok",
    "lmstudio",
    "ollama",
    "openclaw",
    "nemoclaw",
]


@dataclass
class LLMRouterConfig:
    # Anthropic
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-20250514"

    # OpenAI
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # Grok/xAI
    grok_api_key: str = ""
    grok_model: str = "grok-3-mini"

    # LM Studio
    lmstudio_base_url: str = "http://127.0.0.1:1234/v1"
    lmstudio_model: str = "qwen3-8b"

    # Ollama
    ollama_base_url: str = "http://127.0.0.1:11434/v1"
    ollama_model: str = "qwen3:8b"

    # OpenClaw
    openclaw_base_url: str = "http://127.0.0.1:18789"
    openclaw_model: str = "lmstudio/qwen/qwen3.5-9b"

    # NemoClaw
    nemoclaw_base_url: str = ""
    nemoclaw_model: str = ""


def _build_providers(config: LLMRouterConfig) -> dict[str, Any]:
    """Instantiate all provider objects from config."""
    providers: dict[str, Any] = {}

    providers["claude"] = ClaudeProvider(
        ClaudeConfig(
            api_key=config.anthropic_api_key,
            model=config.claude_model,
        )
    )

    providers["openai"] = OpenAICompatProvider(
        OpenAICompatConfig(
            base_url=config.openai_base_url,
            api_key=config.openai_api_key,
            model=config.openai_model,
            provider_name="openai",
        )
    )

    providers["gemini"] = GeminiProvider(
        GeminiConfig(
            api_key=config.gemini_api_key,
            model=config.gemini_model,
        )
    )

    providers["grok"] = OpenAICompatProvider(
        OpenAICompatConfig(
            base_url="https://api.x.ai/v1",
            api_key=config.grok_api_key,
            model=config.grok_model,
            provider_name="grok",
        )
    )

    providers["lmstudio"] = OpenAICompatProvider(
        OpenAICompatConfig(
            base_url=config.lmstudio_base_url,
            api_key="lm-studio",
            model=config.lmstudio_model,
            provider_name="lmstudio",
        )
    )

    providers["ollama"] = OpenAICompatProvider(
        OpenAICompatConfig(
            base_url=config.ollama_base_url,
            api_key="ollama",
            model=config.ollama_model,
            provider_name="ollama",
        )
    )

    providers["openclaw"] = OpenAICompatProvider(
        OpenAICompatConfig(
            base_url=config.openclaw_base_url,
            api_key="not-needed",
            model=config.openclaw_model,
            provider_name="openclaw",
        )
    )

    providers["nemoclaw"] = OpenAICompatProvider(
        OpenAICompatConfig(
            base_url=config.nemoclaw_base_url,
            api_key="not-needed",
            model=config.nemoclaw_model,
            provider_name="nemoclaw",
        )
    )

    return providers


class LLMRouter:
    """Routes LLM requests to the appropriate provider with fallback.

    Cloud providers (openai, grok) are treated as unavailable when their
    api_key is empty, even though base_url is set.
    """

    default_provider = "claude"

    def __init__(self, config: LLMRouterConfig):
        self.config = config
        self._providers: dict[str, Any] = _build_providers(config)

    def _is_available(self, name: str) -> bool:
        """Check availability, applying API-key requirement for cloud providers."""
        provider = self._providers.get(name)
        if provider is None:
            return False
        # Cloud providers with mandatory keys
        if name == "openai" and not self.config.openai_api_key:
            return False
        if name == "grok" and not self.config.grok_api_key:
            return False
        return provider.is_available()

    def select_provider(self, user_choice: str = "auto"):
        """Select a provider based on user choice, with fallback.

        Returns the provider instance, or None if no provider is available.
        """
        if user_choice == "auto":
            user_choice = self.default_provider

        if user_choice in self._providers and self._is_available(user_choice):
            return self._providers[user_choice]

        # Fall back through the chain
        for name in FALLBACK_ORDER:
            if name == user_choice:
                continue
            if self._is_available(name):
                logger.warning(
                    "Provider '%s' unavailable, falling back to '%s'",
                    user_choice,
                    name,
                )
                return self._providers[name]

        return None

    async def stream(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
        tools: list[dict[str, Any]] | None = None,
        user_choice: str = "auto",
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream a response, falling back on provider errors.

        Yields the same chunk types as individual providers, plus:
        - {"type": "provider_info", "provider": "...", "fallback": bool}
        - {"type": "error", "message": "...", "fallback_exhausted": true}
        """
        if user_choice == "auto":
            user_choice = self.default_provider

        # Build ordered try list: chosen provider first, then fallback chain
        providers_to_try: list[str] = []
        if self._is_available(user_choice):
            providers_to_try.append(user_choice)
        for name in FALLBACK_ORDER:
            if name not in providers_to_try and self._is_available(name):
                providers_to_try.append(name)

        if not providers_to_try:
            yield {
                "type": "error",
                "message": "No LLM providers available. Configure at least one provider.",
                "fallback_exhausted": True,
            }
            return

        last_error = None
        for i, provider_name in enumerate(providers_to_try):
            provider = self._providers[provider_name]
            is_fallback = i > 0

            try:
                yield {
                    "type": "provider_info",
                    "provider": provider_name,
                    "fallback": is_fallback,
                }

                if is_fallback:
                    yield {
                        "type": "text",
                        "text": f"\n\n*[Switched to {provider_name} — primary provider unavailable]*\n\n",
                    }

                async for chunk in provider.stream(
                    messages=messages,
                    system_prompt=system_prompt,
                    tools=tools,
                ):
                    yield chunk

                return  # success

            except Exception as e:
                last_error = e
                logger.error(
                    "Provider '%s' failed: %s. Trying next fallback...",
                    provider_name,
                    str(e),
                )
                continue

        yield {
            "type": "error",
            "message": f"All LLM providers failed. Last error: {last_error}",
            "fallback_exhausted": True,
        }
