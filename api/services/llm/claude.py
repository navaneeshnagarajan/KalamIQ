"""
Claude LLM provider using the Anthropic SDK.

Supports:
- Streaming text responses via async generator
- Tool use (function calling) with JSON schema definitions
- Message formatting (user/assistant/tool_result roles)
- Usage tracking (input/output tokens)

Spec ref: Section 5, Section 16 M1 (default all to Claude initially)
"""

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from anthropic import AsyncAnthropic


@dataclass
class ClaudeConfig:
    api_key: str = ""
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 4096
    temperature: float = 0.3


class ClaudeProvider:
    """Anthropic Claude provider with streaming and tool use."""

    name = "claude"

    def __init__(self, config: ClaudeConfig):
        self.config = config
        self._client = AsyncAnthropic(api_key=config.api_key)

    def is_available(self) -> bool:
        """Check if this provider is configured and ready."""
        return bool(self.config.api_key)

    def _format_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Format messages for the Anthropic API.

        Anthropic requires alternating user/assistant messages.
        System messages are passed separately via the system parameter.
        Tool results are sent as user messages with tool_result content.
        """
        formatted = []
        for msg in messages:
            role = msg["role"]
            if role == "system":
                continue  # System prompt handled separately
            if role == "tool":
                # Tool results go as user message with tool_result content blocks
                formatted.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": msg.get("tool_call_id", ""),
                                "content": msg.get("content", ""),
                            }
                        ],
                    }
                )
            else:
                formatted.append(
                    {
                        "role": role,
                        "content": msg.get("content", ""),
                    }
                )
        return formatted

    def _format_tools(self, tools: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
        """Format tool definitions for the Anthropic API."""
        if not tools:
            return None
        return [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "input_schema": t.get("input_schema", t.get("parameters", {})),
            }
            for t in tools
        ]

    async def stream(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream a response from Claude.

        Yields dicts with these types:
        - {"type": "text", "text": "..."} — streamed text token
        - {"type": "tool_use", "id": "...", "name": "...", "input": {...}} — tool call
        - {"type": "usage", "input_tokens": N, "output_tokens": N, "model": "..."}
        - {"type": "done"} — stream complete
        """
        formatted_messages = self._format_messages(messages)
        formatted_tools = self._format_tools(tools)

        kwargs: dict[str, Any] = {
            "model": self.config.model,
            "max_tokens": self.config.max_tokens,
            "messages": formatted_messages,
        }
        if system_prompt:
            kwargs["system"] = system_prompt
        if formatted_tools:
            kwargs["tools"] = formatted_tools
        if self.config.temperature is not None:
            kwargs["temperature"] = self.config.temperature

        # Track current tool use block being built
        current_tool: dict[str, Any] | None = None
        tool_json_parts: list[str] = []

        async with self._client.messages.stream(**kwargs) as stream:
            async for event in stream:
                if event.type == "message_start":
                    usage = event.message.usage
                    yield {
                        "type": "usage",
                        "input_tokens": usage.input_tokens,
                        "output_tokens": getattr(usage, "output_tokens", 0),
                        "model": event.message.model,
                    }

                elif event.type == "content_block_start":
                    block = event.content_block
                    if block.type == "tool_use":
                        current_tool = {
                            "id": block.id,
                            "name": block.name,
                        }
                        tool_json_parts = []

                elif event.type == "content_block_delta":
                    delta = event.delta
                    if delta.type == "text_delta":
                        yield {"type": "text", "text": delta.text}
                    elif delta.type == "input_json_delta":
                        tool_json_parts.append(delta.partial_json)

                elif event.type == "content_block_stop":
                    if current_tool:
                        # Parse accumulated JSON
                        raw_json = "".join(tool_json_parts)
                        try:
                            tool_input = json.loads(raw_json) if raw_json else {}
                        except json.JSONDecodeError:
                            tool_input = {"_raw": raw_json}

                        yield {
                            "type": "tool_use",
                            "id": current_tool["id"],
                            "name": current_tool["name"],
                            "input": tool_input,
                        }
                        current_tool = None
                        tool_json_parts = []

                elif event.type == "message_stop":
                    yield {"type": "done"}
