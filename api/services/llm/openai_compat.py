"""
Generic OpenAI-compatible LLM provider.

One class that covers any API speaking the OpenAI chat-completions protocol:
- LM Studio  (http://127.0.0.1:1234/v1,  no key)
- Ollama     (http://127.0.0.1:11434/v1, no key)
- OpenAI     (https://api.openai.com/v1,  OPENAI_API_KEY)
- Grok/xAI   (https://api.x.ai/v1,        XAI_API_KEY)
- OpenClaw   (http://127.0.0.1:18789,     no key)
- NemoClaw   (configurable URL,            no key)

The provider identity (name) is passed as a constructor argument so the
router can register the same class under multiple names.
"""

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from openai import AsyncOpenAI


@dataclass
class OpenAICompatConfig:
    base_url: str = "http://127.0.0.1:1234/v1"
    api_key: str = "not-needed"  # some local servers ignore this
    model: str = "gpt-4o-mini"
    max_tokens: int = 2048
    temperature: float = 0.3
    provider_name: str = "openai_compat"  # used as .name on the instance


class OpenAICompatProvider:
    """Generic OpenAI-compatible provider.

    Works with any API that speaks the OpenAI chat-completions protocol.
    Availability: base_url must be non-empty; for cloud providers (OpenAI,
    Grok) the api_key must also be non-empty.
    """

    def __init__(self, config: OpenAICompatConfig):
        self.config = config
        self.name: str = config.provider_name
        self._client = AsyncOpenAI(
            base_url=config.base_url,
            api_key=config.api_key or "not-needed",
        )

    def is_available(self) -> bool:
        """Available when base_url is set.

        For providers that require an API key (openai, grok) the router
        config ensures api_key is populated; an empty key means not configured.
        """
        return bool(self.config.base_url)

    def _format_messages(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
    ) -> list[dict[str, Any]]:
        """Prepend system prompt then pass user/assistant messages through."""
        formatted: list[dict[str, Any]] = []
        if system_prompt:
            formatted.append({"role": "system", "content": system_prompt})
        for msg in messages:
            if msg["role"] == "system":
                continue  # already prepended above
            formatted.append({"role": msg["role"], "content": msg.get("content", "")})
        return formatted

    def _format_tools(self, tools: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
        if not tools:
            return None
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("input_schema", t.get("parameters", {})),
                },
            }
            for t in tools
        ]

    async def stream(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream a response using the OpenAI-compat chat completions API.

        Yields uniform chunk format (same as ClaudeProvider):
        - {"type": "text",     "text": "..."}
        - {"type": "tool_use", "id": "...", "name": "...", "input": {...}}
        - {"type": "usage",    "input_tokens": N, "output_tokens": N, "model": "..."}
        - {"type": "done"}
        """
        formatted_messages = self._format_messages(messages, system_prompt)
        formatted_tools = self._format_tools(tools)

        kwargs: dict[str, Any] = {
            "model": self.config.model,
            "messages": formatted_messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "stream": True,
        }
        if formatted_tools:
            kwargs["tools"] = formatted_tools

        # Accumulate streamed tool-call fragments across chunks
        tool_calls_in_progress: dict[int, dict[str, Any]] = {}

        response = await self._client.chat.completions.create(**kwargs)

        async for chunk in response:
            choice = chunk.choices[0] if chunk.choices else None
            if not choice:
                continue

            delta = choice.delta

            if delta.content:
                yield {"type": "text", "text": delta.content}

            if delta.tool_calls:
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_calls_in_progress:
                        tool_calls_in_progress[idx] = {
                            "id": tc.id or f"call_{idx}",
                            "name": "",
                            "arguments": "",
                        }
                    if tc.id:
                        tool_calls_in_progress[idx]["id"] = tc.id
                    if tc.function and tc.function.name:
                        tool_calls_in_progress[idx]["name"] = tc.function.name
                    if tc.function and tc.function.arguments:
                        tool_calls_in_progress[idx]["arguments"] += tc.function.arguments

            if choice.finish_reason:
                for tc_data in tool_calls_in_progress.values():
                    try:
                        tool_input = json.loads(tc_data["arguments"]) if tc_data["arguments"] else {}
                    except json.JSONDecodeError:
                        tool_input = {"_raw": tc_data["arguments"]}
                    yield {
                        "type": "tool_use",
                        "id": tc_data["id"],
                        "name": tc_data["name"],
                        "input": tool_input,
                    }

                if hasattr(chunk, "usage") and chunk.usage:
                    yield {
                        "type": "usage",
                        "input_tokens": chunk.usage.prompt_tokens,
                        "output_tokens": chunk.usage.completion_tokens,
                        "model": getattr(chunk, "model", self.config.model),
                    }

                yield {"type": "done"}
