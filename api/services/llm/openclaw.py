"""
Backwards-compat shim — OpenClaw is now OpenAICompatProvider.

Kept so existing imports in tests don't break.
"""

from dataclasses import dataclass

from api.services.llm.openai_compat import OpenAICompatConfig, OpenAICompatProvider


@dataclass
class OpenClawConfig:
    base_url: str = "http://127.0.0.1:18789"
    model: str = "lmstudio/qwen/qwen3.5-9b"
    max_tokens: int = 4096
    temperature: float = 0.3


class OpenClawProvider(OpenAICompatProvider):
    """OpenClaw provider — thin wrapper around OpenAICompatProvider."""

    name = "openclaw"

    def __init__(self, config: OpenClawConfig):
        super().__init__(
            OpenAICompatConfig(
                base_url=config.base_url,
                api_key="not-needed",
                model=config.model,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                provider_name="openclaw",
            )
        )
        self.config = config
