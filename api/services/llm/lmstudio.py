"""
Backwards-compat shim — LM Studio is now OpenAICompatProvider.

Kept so existing imports in tests and chat.py don't break.
"""

from dataclasses import dataclass

from api.services.llm.openai_compat import OpenAICompatConfig, OpenAICompatProvider


@dataclass
class LMStudioConfig:
    base_url: str = "http://127.0.0.1:1234/v1"
    model: str = "qwen3-8b"
    max_tokens: int = 2048
    temperature: float = 0.3


class LMStudioProvider(OpenAICompatProvider):
    """LM Studio provider — thin wrapper around OpenAICompatProvider."""

    name = "lmstudio"

    def __init__(self, config: LMStudioConfig):
        super().__init__(
            OpenAICompatConfig(
                base_url=config.base_url,
                api_key="lm-studio",
                model=config.model,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                provider_name="lmstudio",
            )
        )
        self.config = config
