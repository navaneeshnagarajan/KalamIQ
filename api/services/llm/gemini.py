"""
Google Gemini LLM provider using the google-genai SDK.

Supports:
- Streaming text responses via async generator
- Tool use (function calling) with JSON schema definitions
- Message formatting (user/model roles — Gemini uses "model" not "assistant")
- Usage tracking (prompt/candidates token counts)

Install: pip install google-genai

Spec ref: Section 5 (AI Chat System) — Gemini provider
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types as genai_types


@dataclass
class GeminiConfig:
    api_key: str = ""
    model: str = "gemini-2.0-flash"
    max_tokens: int = 4096
    temperature: float = 0.3


class GeminiProvider:
    """Google Gemini provider with streaming and tool use."""

    name = "gemini"

    def __init__(self, config: GeminiConfig):
        self.config = config
        self._client = genai.Client(api_key=config.api_key) if config.api_key else None

    def is_available(self) -> bool:
        return bool(self.config.api_key)

    def _format_contents(
        self,
        messages: list[dict[str, Any]],
    ) -> list[genai_types.Content]:
        """Convert OpenAI-style messages to Gemini Content objects.

        Gemini uses "user"/"model" roles (not "assistant").
        System messages are passed via system_instruction, not in contents.
        """
        contents = []
        for msg in messages:
            role = msg["role"]
            if role == "system":
                continue  # handled via system_instruction
            # Gemini uses "model" for assistant turns
            gemini_role = "model" if role == "assistant" else "user"
            contents.append(
                genai_types.Content(
                    role=gemini_role,
                    parts=[genai_types.Part(text=msg.get("content", ""))],
                )
            )
        return contents

    def _format_tools(self, tools: list[dict[str, Any]] | None) -> list[genai_types.Tool] | None:
        """Convert OpenAI-style tool definitions to Gemini Tool objects."""
        if not tools:
            return None
        function_declarations = []
        for t in tools:
            schema = t.get("input_schema", t.get("parameters", {}))
            function_declarations.append(
                genai_types.FunctionDeclaration(
                    name=t["name"],
                    description=t.get("description", ""),
                    parameters=schema,
                )
            )
        return [genai_types.Tool(function_declarations=function_declarations)]

    async def stream(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream a response from Gemini.

        Yields uniform chunk format (same as ClaudeProvider):
        - {"type": "text",     "text": "..."}
        - {"type": "tool_use", "id": "...", "name": "...", "input": {...}}
        - {"type": "usage",    "input_tokens": N, "output_tokens": N, "model": "..."}
        - {"type": "done"}
        """
        if self._client is None:
            yield {"type": "error", "message": "Gemini API key not configured"}
            return

        contents = self._format_contents(messages)
        gemini_tools = self._format_tools(tools)

        config_kwargs: dict[str, Any] = {
            "temperature": self.config.temperature,
            "max_output_tokens": self.config.max_tokens,
        }
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt
        if gemini_tools:
            config_kwargs["tools"] = gemini_tools

        generate_config = genai_types.GenerateContentConfig(**config_kwargs)

        # Gemini async streaming
        async for chunk in await self._client.aio.models.generate_content_stream(
            model=self.config.model,
            contents=contents,
            config=generate_config,
        ):
            # Text parts
            if chunk.text:
                yield {"type": "text", "text": chunk.text}

            # Function call parts
            if chunk.candidates:
                for candidate in chunk.candidates:
                    if candidate.content and candidate.content.parts:
                        for part in candidate.content.parts:
                            if hasattr(part, "function_call") and part.function_call:
                                fc = part.function_call
                                # Convert Gemini MapComposite args to plain dict
                                try:
                                    tool_input = dict(fc.args) if fc.args else {}
                                except Exception:
                                    tool_input = {}
                                yield {
                                    "type": "tool_use",
                                    "id": f"gemini_{fc.name}",
                                    "name": fc.name,
                                    "input": tool_input,
                                }

            # Usage metadata (present on the final chunk)
            if chunk.usage_metadata:
                yield {
                    "type": "usage",
                    "input_tokens": getattr(chunk.usage_metadata, "prompt_token_count", 0) or 0,
                    "output_tokens": getattr(chunk.usage_metadata, "candidates_token_count", 0) or 0,
                    "model": self.config.model,
                }

        yield {"type": "done"}
