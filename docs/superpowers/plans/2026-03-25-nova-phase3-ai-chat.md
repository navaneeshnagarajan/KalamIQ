# KalamIQ Nova -- Phase 3: AI Chat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Use all available skills: @vercel-ai-sdk, @fastapi-microservices-development, @python-testing, @react-tanstack-senior, @tailwind-v4-shadcn, @animation-designer, @zustand-patterns. Dispatch subagents for independent tasks. Use voltagent-lang:typescript-pro for frontend, voltagent-lang:python-pro for backend.

**Goal:** Build the complete AI chat system -- the HEART of the platform. Multi-provider LLM integration (Claude + LM Studio + OpenClaw), streaming SSE chat endpoint, Vercel AI SDK frontend, AI tool definitions that call into existing trading services, inline tool rendering (charts, positions, option chains rendered live inside chat), trust and transparency layer (confidence, reasoning chain, model indicator), and chat history persistence with SQLite + Redis hot cache.

**Architecture:** Phase 2 established the full trading backend (broker service, market data, WebSocket, order management) and interactive trading frontend (charts, dashboard, positions). Phase 3 adds: multi-provider LLM service with fallback chain, AI tool execution layer bridging LLM tool calls to existing broker/market services, SSE streaming endpoint, Vercel AI SDK useChat on frontend, inline component rendering for tool results, trust metadata on every AI response, and durable chat history.

**Tech Stack (additions to Phase 2):** anthropic SDK (Claude streaming + tool use), openai SDK (LM Studio + OpenClaw OpenAI-compat), @ai-sdk/react (useChat hook), @ai-sdk/ui-utils (streaming protocol), Zustand (chat store), Motion (thinking indicator animation)

**Spec:** `docs/superpowers/specs/2026-03-25-kalamiq-nova-rewrite-design.md` (Section 5: AI Chat System, Section 6.2: Chat page, Section 13 Phase 3, Section 16 fixes M1/M2/M3)

**Depends on:** Phase 2 complete (broker service, market data, trading endpoints, chart components, position table, all core trading UI)

---

## File Map

### Backend (`api/`)

| File | Responsibility |
|------|---------------|
| `api/services/llm/__init__.py` | Package init |
| `api/services/llm/claude.py` | Anthropic SDK provider: streaming, tool use, message formatting |
| `api/services/llm/lmstudio.py` | OpenAI-compat SDK provider for local Qwen3 via LM Studio |
| `api/services/llm/openclaw.py` | OpenAI-compat SDK provider for OpenClaw gateway |
| `api/services/llm/router.py` | Provider selection (user choice or auto) + fallback chain |
| `api/services/llm/tools.py` | AI tool definitions: JSON schema + executor functions |
| `api/services/llm/prompts.py` | System prompts for trading context |
| `api/models/chat.py` | Pydantic schemas: ChatRequest, ChatMessage, ToolCall, ToolResult, ChatSession |
| `api/routers/chat.py` | POST /api/chat (SSE streaming), GET /api/chat/sessions, GET /api/chat/sessions/{id} |
| `tests/api/test_llm_claude.py` | Claude provider unit tests (mocked Anthropic SDK) |
| `tests/api/test_llm_lmstudio.py` | LM Studio provider unit tests (mocked OpenAI SDK) |
| `tests/api/test_llm_router.py` | Router + fallback chain tests |
| `tests/api/test_tools.py` | Tool definition and execution tests |
| `tests/api/test_chat_endpoint.py` | Chat SSE endpoint integration tests |
| `tests/api/test_chat_history.py` | Chat history persistence tests (SQLite + Redis) |

### Frontend (`apps/nova/src/`)

| File | Responsibility |
|------|---------------|
| `hooks/use-chat.ts` | Vercel AI SDK useChat wrapper with KalamIQ SSE endpoint |
| `stores/chat-store.ts` | Chat sessions, active session, model picker state |
| `components/chat/chat-interface.tsx` | Main chat container: messages list + input + suggested prompts |
| `components/chat/message-bubble.tsx` | User/AI message rendering with cosmic styling |
| `components/chat/tool-renderer.tsx` | Maps tool call results to live React components inline |
| `components/chat/thinking-indicator.tsx` | Orbiting dots with aurora gradient animation |
| `components/chat/confidence-meter.tsx` | Trust score visual display (0-100%) |
| `components/chat/reasoning-chain.tsx` | Expandable "Why?" reasoning section |
| `components/chat/model-picker.tsx` | Provider selector: Claude / Local / Auto |
| `components/chat/trade-confirmation.tsx` | Order confirmation card (approve/modify/reject) |
| `app/chat.tsx` | Full chat page (replace Phase 1 placeholder) |
| `tests/nova/components/chat-interface.test.tsx` | Chat interface render + interaction tests |
| `tests/nova/components/tool-renderer.test.tsx` | Tool renderer mapping tests |
| `tests/nova/hooks/use-chat.test.ts` | useChat hook behavior tests |

---

## Task 0: Create LLM service directory

- [ ] **Step 1: Create the llm service package directory**

```bash
mkdir -p api/services/llm
touch api/services/llm/__init__.py
```

---

## Task 1: LLM Service -- Claude Provider (Anthropic SDK)

**Files:**
- Create: `api/services/llm/claude.py`
- Create: `tests/api/test_llm_claude.py`

The Claude provider is the primary LLM backend. It uses the Anthropic SDK with streaming and tool use support. Every response yields tokens via an async generator for SSE streaming to the frontend.

- [ ] **Step 1: Write Claude provider test (TDD)**

Create `tests/api/test_llm_claude.py`:
```python
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from api.services.llm.claude import ClaudeProvider, ClaudeConfig


@pytest.mark.asyncio
async def test_claude_provider_init():
    config = ClaudeConfig(api_key="test-key", model="claude-sonnet-4-20250514")
    provider = ClaudeProvider(config)
    assert provider.name == "claude"
    assert provider.config.model == "claude-sonnet-4-20250514"


@pytest.mark.asyncio
async def test_claude_provider_requires_api_key():
    config = ClaudeConfig(api_key="", model="claude-sonnet-4-20250514")
    provider = ClaudeProvider(config)
    assert provider.is_available() is False


@pytest.mark.asyncio
async def test_claude_provider_available_with_key():
    config = ClaudeConfig(api_key="sk-ant-test123", model="claude-sonnet-4-20250514")
    provider = ClaudeProvider(config)
    assert provider.is_available() is True


@pytest.mark.asyncio
async def test_claude_formats_messages():
    config = ClaudeConfig(api_key="test-key", model="claude-sonnet-4-20250514")
    provider = ClaudeProvider(config)
    messages = [
        {"role": "user", "content": "What is NIFTY at?"},
        {"role": "assistant", "content": "NIFTY is at 24850."},
        {"role": "user", "content": "Show me a chart"},
    ]
    formatted = provider._format_messages(messages)
    assert len(formatted) == 3
    assert formatted[0]["role"] == "user"
    assert formatted[2]["role"] == "user"


@pytest.mark.asyncio
async def test_claude_stream_yields_chunks():
    """Test that stream() yields text chunks from a mocked Anthropic stream."""
    config = ClaudeConfig(api_key="test-key", model="claude-sonnet-4-20250514")
    provider = ClaudeProvider(config)

    # Mock the Anthropic streaming response
    mock_event_text = MagicMock()
    mock_event_text.type = "content_block_delta"
    mock_event_text.delta = MagicMock(type="text_delta", text="Hello")

    mock_event_stop = MagicMock()
    mock_event_stop.type = "message_stop"

    mock_event_usage = MagicMock()
    mock_event_usage.type = "message_start"
    mock_event_usage.message = MagicMock(
        usage=MagicMock(input_tokens=10, output_tokens=5),
        model="claude-sonnet-4-20250514",
    )

    async def mock_stream(*args, **kwargs):
        class MockStream:
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            def __aiter__(self):
                return self
            async def __anext__(self):
                if not hasattr(self, '_events'):
                    self._events = iter([mock_event_usage, mock_event_text, mock_event_stop])
                try:
                    return next(self._events)
                except StopIteration:
                    raise StopAsyncIteration
        return MockStream()

    with patch.object(provider._client.messages, 'stream', side_effect=mock_stream):
        chunks = []
        async for chunk in provider.stream(
            messages=[{"role": "user", "content": "Hello"}],
            system_prompt="You are a trading assistant.",
        ):
            chunks.append(chunk)

        text_chunks = [c for c in chunks if c["type"] == "text"]
        assert len(text_chunks) >= 1
        assert text_chunks[0]["text"] == "Hello"


@pytest.mark.asyncio
async def test_claude_stream_with_tool_use():
    """Test that stream() yields tool_use chunks when the LLM calls a tool."""
    config = ClaudeConfig(api_key="test-key", model="claude-sonnet-4-20250514")
    provider = ClaudeProvider(config)

    mock_tool_start = MagicMock()
    mock_tool_start.type = "content_block_start"
    mock_tool_start.content_block = MagicMock(
        type="tool_use", id="toolu_123", name="get_quote"
    )

    mock_tool_delta = MagicMock()
    mock_tool_delta.type = "content_block_delta"
    mock_tool_delta.delta = MagicMock(
        type="input_json_delta", partial_json='{"symbol": "NIFTY"}'
    )

    mock_tool_stop = MagicMock()
    mock_tool_stop.type = "content_block_stop"

    mock_msg_stop = MagicMock()
    mock_msg_stop.type = "message_stop"

    mock_msg_start = MagicMock()
    mock_msg_start.type = "message_start"
    mock_msg_start.message = MagicMock(
        usage=MagicMock(input_tokens=20, output_tokens=15),
        model="claude-sonnet-4-20250514",
    )

    async def mock_stream(*args, **kwargs):
        class MockStream:
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            def __aiter__(self):
                return self
            async def __anext__(self):
                if not hasattr(self, '_events'):
                    self._events = iter([
                        mock_msg_start, mock_tool_start,
                        mock_tool_delta, mock_tool_stop, mock_msg_stop,
                    ])
                try:
                    return next(self._events)
                except StopIteration:
                    raise StopAsyncIteration
        return MockStream()

    tools = [{"name": "get_quote", "description": "Get a quote", "input_schema": {"type": "object", "properties": {"symbol": {"type": "string"}}}}]

    with patch.object(provider._client.messages, 'stream', side_effect=mock_stream):
        chunks = []
        async for chunk in provider.stream(
            messages=[{"role": "user", "content": "What is NIFTY at?"}],
            system_prompt="You are a trading assistant.",
            tools=tools,
        ):
            chunks.append(chunk)

        tool_chunks = [c for c in chunks if c["type"] == "tool_use"]
        assert len(tool_chunks) >= 1
        assert tool_chunks[0]["name"] == "get_quote"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_llm_claude.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 3: Write api/services/llm/__init__.py**

Create `api/services/llm/__init__.py`:
```python
"""
Multi-provider LLM service for KalamIQ Nova.

Providers:
- Claude (Anthropic SDK) — primary, best reasoning + tool use
- LM Studio (OpenAI-compat) — local Qwen3, fastest
- OpenClaw (OpenAI-compat) — local agent gateway, larger context

Spec ref: Section 5 (AI Chat System), Section 16 M1/M3 (router + fallback)
"""
```

- [ ] **Step 4: Write api/services/llm/claude.py**

Create `api/services/llm/claude.py`:
```python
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
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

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

    def _format_messages(
        self, messages: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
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
                formatted.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": msg.get("tool_call_id", ""),
                        "content": msg.get("content", ""),
                    }],
                })
            else:
                formatted.append({
                    "role": role,
                    "content": msg.get("content", ""),
                })
        return formatted

    def _format_tools(
        self, tools: list[dict[str, Any]] | None
    ) -> list[dict[str, Any]] | None:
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
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
pip install anthropic 2>/dev/null
python -m pytest tests/api/test_llm_claude.py -v
```

Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/llm/ tests/api/test_llm_claude.py
git commit -m "feat(llm): add Claude provider with streaming and tool use support"
```

---

## Task 2: LLM Service -- LM Studio Provider (OpenAI-Compat)

**Files:**
- Create: `api/services/llm/lmstudio.py`
- Create: `tests/api/test_llm_lmstudio.py`

LM Studio exposes an OpenAI-compatible API at `http://127.0.0.1:1234/v1`. This provider wraps the openai SDK pointed at the local endpoint. Used for fast, simple queries (price lookups, symbol info).

- [ ] **Step 1: Write LM Studio provider test (TDD)**

Create `tests/api/test_llm_lmstudio.py`:
```python
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from api.services.llm.lmstudio import LMStudioProvider, LMStudioConfig


@pytest.mark.asyncio
async def test_lmstudio_provider_init():
    config = LMStudioConfig(base_url="http://127.0.0.1:1234/v1")
    provider = LMStudioProvider(config)
    assert provider.name == "lmstudio"


@pytest.mark.asyncio
async def test_lmstudio_provider_always_available():
    """LM Studio is available by default (local, no API key required)."""
    config = LMStudioConfig(base_url="http://127.0.0.1:1234/v1")
    provider = LMStudioProvider(config)
    assert provider.is_available() is True


@pytest.mark.asyncio
async def test_lmstudio_provider_unavailable_when_empty_url():
    config = LMStudioConfig(base_url="")
    provider = LMStudioProvider(config)
    assert provider.is_available() is False


@pytest.mark.asyncio
async def test_lmstudio_formats_messages_with_system():
    config = LMStudioConfig(base_url="http://127.0.0.1:1234/v1")
    provider = LMStudioProvider(config)
    messages = [
        {"role": "user", "content": "NIFTY price?"},
    ]
    formatted = provider._format_messages(messages, system_prompt="You are a trading bot.")
    assert formatted[0]["role"] == "system"
    assert formatted[0]["content"] == "You are a trading bot."
    assert formatted[1]["role"] == "user"


@pytest.mark.asyncio
async def test_lmstudio_stream_yields_text():
    """Test that stream yields text chunks from a mocked OpenAI stream."""
    config = LMStudioConfig(base_url="http://127.0.0.1:1234/v1")
    provider = LMStudioProvider(config)

    mock_chunk = MagicMock()
    mock_chunk.choices = [MagicMock()]
    mock_chunk.choices[0].delta = MagicMock(content="NIFTY is at 24850", tool_calls=None)
    mock_chunk.choices[0].finish_reason = None
    mock_chunk.model = "qwen3-8b"

    mock_done = MagicMock()
    mock_done.choices = [MagicMock()]
    mock_done.choices[0].delta = MagicMock(content=None, tool_calls=None)
    mock_done.choices[0].finish_reason = "stop"
    mock_done.model = "qwen3-8b"
    mock_done.usage = MagicMock(prompt_tokens=10, completion_tokens=8)

    async def mock_create(*args, **kwargs):
        class MockStream:
            def __aiter__(self):
                return self
            async def __anext__(self):
                if not hasattr(self, '_items'):
                    self._items = iter([mock_chunk, mock_done])
                try:
                    return next(self._items)
                except StopIteration:
                    raise StopAsyncIteration
        return MockStream()

    with patch.object(provider._client.chat.completions, 'create', side_effect=mock_create):
        chunks = []
        async for chunk in provider.stream(
            messages=[{"role": "user", "content": "NIFTY price?"}],
            system_prompt="Trading bot.",
        ):
            chunks.append(chunk)

        text_chunks = [c for c in chunks if c["type"] == "text"]
        assert len(text_chunks) >= 1
        assert "NIFTY" in text_chunks[0]["text"]
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_llm_lmstudio.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 3: Write api/services/llm/lmstudio.py**

Create `api/services/llm/lmstudio.py`:
```python
"""
LM Studio LLM provider using OpenAI-compatible SDK.

Connects to local LM Studio server (Qwen3 8B) via OpenAI SDK.
Fastest provider for simple lookups. No API key required.

Spec ref: Section 5 (LM Studio for simple queries)
"""
import json
from dataclasses import dataclass
from typing import Any, AsyncIterator

from openai import AsyncOpenAI


@dataclass
class LMStudioConfig:
    base_url: str = "http://127.0.0.1:1234/v1"
    model: str = "qwen3-8b"
    max_tokens: int = 2048
    temperature: float = 0.3


class LMStudioProvider:
    """LM Studio provider via OpenAI-compatible API."""

    name = "lmstudio"

    def __init__(self, config: LMStudioConfig):
        self.config = config
        self._client = AsyncOpenAI(
            base_url=config.base_url,
            api_key="lm-studio",  # LM Studio ignores API key but SDK requires one
        )

    def is_available(self) -> bool:
        return bool(self.config.base_url)

    def _format_messages(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str = "",
    ) -> list[dict[str, Any]]:
        """Format messages for OpenAI-compatible API (system + user/assistant)."""
        formatted = []
        if system_prompt:
            formatted.append({"role": "system", "content": system_prompt})
        for msg in messages:
            role = msg["role"]
            if role == "system":
                continue  # Already added above
            formatted.append({
                "role": role,
                "content": msg.get("content", ""),
            })
        return formatted

    def _format_tools(
        self, tools: list[dict[str, Any]] | None
    ) -> list[dict[str, Any]] | None:
        """Format tools for OpenAI-compatible function calling."""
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
        """Stream a response from LM Studio.

        Yields the same chunk format as ClaudeProvider for uniform handling:
        - {"type": "text", "text": "..."}
        - {"type": "tool_use", "id": "...", "name": "...", "input": {...}}
        - {"type": "usage", "input_tokens": N, "output_tokens": N, "model": "..."}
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

        # Track tool calls being assembled across chunks
        tool_calls_in_progress: dict[int, dict[str, Any]] = {}

        response = await self._client.chat.completions.create(**kwargs)

        async for chunk in response:
            choice = chunk.choices[0] if chunk.choices else None
            if not choice:
                continue

            delta = choice.delta

            # Text content
            if delta.content:
                yield {"type": "text", "text": delta.content}

            # Tool calls (streamed incrementally)
            if delta.tool_calls:
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_calls_in_progress:
                        tool_calls_in_progress[idx] = {
                            "id": tc.id or f"call_{idx}",
                            "name": tc.function.name or "",
                            "arguments": "",
                        }
                    if tc.function and tc.function.name:
                        tool_calls_in_progress[idx]["name"] = tc.function.name
                    if tc.id:
                        tool_calls_in_progress[idx]["id"] = tc.id
                    if tc.function and tc.function.arguments:
                        tool_calls_in_progress[idx]["arguments"] += tc.function.arguments

            # Finish
            if choice.finish_reason:
                # Emit any completed tool calls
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

                # Usage info (if available on final chunk)
                if hasattr(chunk, "usage") and chunk.usage:
                    yield {
                        "type": "usage",
                        "input_tokens": chunk.usage.prompt_tokens,
                        "output_tokens": chunk.usage.completion_tokens,
                        "model": getattr(chunk, "model", self.config.model),
                    }

                yield {"type": "done"}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
pip install openai 2>/dev/null
python -m pytest tests/api/test_llm_lmstudio.py -v
```

Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/llm/lmstudio.py tests/api/test_llm_lmstudio.py
git commit -m "feat(llm): add LM Studio provider with OpenAI-compat streaming"
```

---

## Task 3: LLM Service -- OpenClaw Provider

**Files:**
- Create: `api/services/llm/openclaw.py`
- Create: `tests/api/test_llm_openclaw.py`

OpenClaw is an agent gateway that exposes an OpenAI-compatible API at `http://127.0.0.1:18789`. Same SDK as LM Studio but different endpoint and model name. Used for agent tasks with larger context.

- [ ] **Step 1: Write OpenClaw provider test (TDD)**

Create `tests/api/test_llm_openclaw.py`:
```python
import pytest
from api.services.llm.openclaw import OpenClawProvider, OpenClawConfig


@pytest.mark.asyncio
async def test_openclaw_provider_init():
    config = OpenClawConfig(base_url="http://127.0.0.1:18789")
    provider = OpenClawProvider(config)
    assert provider.name == "openclaw"


@pytest.mark.asyncio
async def test_openclaw_provider_available():
    config = OpenClawConfig(base_url="http://127.0.0.1:18789")
    provider = OpenClawProvider(config)
    assert provider.is_available() is True


@pytest.mark.asyncio
async def test_openclaw_provider_unavailable_when_empty():
    config = OpenClawConfig(base_url="")
    provider = OpenClawProvider(config)
    assert provider.is_available() is False


@pytest.mark.asyncio
async def test_openclaw_uses_correct_model():
    config = OpenClawConfig(
        base_url="http://127.0.0.1:18789",
        model="lmstudio/qwen/qwen3.5-9b",
    )
    provider = OpenClawProvider(config)
    assert provider.config.model == "lmstudio/qwen/qwen3.5-9b"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_llm_openclaw.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 3: Write api/services/llm/openclaw.py**

Create `api/services/llm/openclaw.py`:
```python
"""
OpenClaw LLM provider using OpenAI-compatible SDK.

OpenClaw is a local agent gateway (port 18789) that routes to LM Studio models.
Same streaming interface as LMStudioProvider but different endpoint and model naming.
Used for agent tasks requiring larger context windows (32K).

Spec ref: CLAUDE.md (OpenClaw config), Section 5 (medium complexity queries)
"""
from dataclasses import dataclass
from typing import Any, AsyncIterator

from api.services.llm.lmstudio import LMStudioProvider, LMStudioConfig


@dataclass
class OpenClawConfig:
    base_url: str = "http://127.0.0.1:18789"
    model: str = "lmstudio/qwen/qwen3.5-9b"
    max_tokens: int = 4096
    temperature: float = 0.3


class OpenClawProvider(LMStudioProvider):
    """OpenClaw provider — reuses LM Studio's OpenAI-compat streaming.

    Only differences: endpoint URL, model name, and provider identity.
    """

    name = "openclaw"

    def __init__(self, config: OpenClawConfig):
        # Convert to LMStudioConfig for parent class
        lm_config = LMStudioConfig(
            base_url=config.base_url,
            model=config.model,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
        )
        super().__init__(lm_config)
        self.config = config  # Keep original config for identity
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_llm_openclaw.py -v
```

Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/llm/openclaw.py tests/api/test_llm_openclaw.py
git commit -m "feat(llm): add OpenClaw provider extending LM Studio base"
```

---

## Task 4: LLM Router (Provider Selection + Fallback Chain)

**Files:**
- Create: `api/services/llm/router.py`
- Create: `tests/api/test_llm_router.py`

The router selects a provider and implements the fallback chain from spec Section 16 M3:
1. User-selected or auto-routed provider
2. Fallback 1: Claude API
3. Fallback 2: LM Studio local
4. Fallback 3: Structured error with manual action buttons

Per spec Section 16 M1: Phase 3 launches with default-all-to-Claude. The model picker in the UI lets users override. Auto-router built later in Phase 6.

- [ ] **Step 1: Write router test (TDD)**

Create `tests/api/test_llm_router.py`:
```python
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from api.services.llm.router import LLMRouter, LLMRouterConfig


@pytest.mark.asyncio
async def test_router_default_provider_is_claude():
    router = LLMRouter(LLMRouterConfig(anthropic_api_key="sk-test"))
    assert router.default_provider == "claude"


@pytest.mark.asyncio
async def test_router_selects_user_chosen_provider():
    router = LLMRouter(LLMRouterConfig(anthropic_api_key="sk-test"))
    provider = router.select_provider(user_choice="lmstudio")
    assert provider.name == "lmstudio"


@pytest.mark.asyncio
async def test_router_falls_back_when_provider_unavailable():
    router = LLMRouter(LLMRouterConfig(
        anthropic_api_key="",  # Claude unavailable
        lmstudio_base_url="http://127.0.0.1:1234/v1",
    ))
    provider = router.select_provider(user_choice="claude")
    # Should fall back to lmstudio since Claude has no key
    assert provider.name == "lmstudio"


@pytest.mark.asyncio
async def test_router_returns_none_when_all_unavailable():
    router = LLMRouter(LLMRouterConfig(
        anthropic_api_key="",
        lmstudio_base_url="",
        openclaw_base_url="",
    ))
    provider = router.select_provider(user_choice="claude")
    assert provider is None


@pytest.mark.asyncio
async def test_router_auto_defaults_to_claude():
    router = LLMRouter(LLMRouterConfig(anthropic_api_key="sk-test"))
    provider = router.select_provider(user_choice="auto")
    assert provider.name == "claude"


@pytest.mark.asyncio
async def test_router_stream_with_fallback():
    """Test that stream() falls back on provider failure."""
    router = LLMRouter(LLMRouterConfig(
        anthropic_api_key="sk-test",
        lmstudio_base_url="http://127.0.0.1:1234/v1",
    ))

    # Make Claude provider's stream raise an error
    async def failing_stream(*args, **kwargs):
        raise ConnectionError("Claude API down")

    async def working_stream(*args, **kwargs):
        yield {"type": "text", "text": "Fallback response"}
        yield {"type": "done"}

    router._providers["claude"].stream = failing_stream
    router._providers["lmstudio"].stream = working_stream

    chunks = []
    async for chunk in router.stream(
        messages=[{"role": "user", "content": "test"}],
        system_prompt="",
        user_choice="claude",
    ):
        chunks.append(chunk)

    # Should get a fallback_notice + the working response
    text_chunks = [c for c in chunks if c["type"] == "text"]
    assert len(text_chunks) >= 1


@pytest.mark.asyncio
async def test_router_stream_records_provider_used():
    """The stream should yield a metadata chunk indicating which provider responded."""
    router = LLMRouter(LLMRouterConfig(anthropic_api_key="sk-test"))

    async def mock_stream(*args, **kwargs):
        yield {"type": "text", "text": "Hello"}
        yield {"type": "done"}

    router._providers["claude"].stream = mock_stream

    chunks = []
    async for chunk in router.stream(
        messages=[{"role": "user", "content": "hi"}],
        system_prompt="",
        user_choice="claude",
    ):
        chunks.append(chunk)

    meta_chunks = [c for c in chunks if c["type"] == "provider_info"]
    assert len(meta_chunks) == 1
    assert meta_chunks[0]["provider"] == "claude"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_llm_router.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 3: Write api/services/llm/router.py**

Create `api/services/llm/router.py`:
```python
"""
LLM Router — provider selection + fallback chain.

Phase 3 approach (spec Section 16 M1):
- Default all queries to Claude (it works, streams, handles tool use)
- User-selectable model picker: Claude / Local (LM Studio) / OpenClaw / Auto
- Auto-router with ML-based classification built later in Phase 6

Fallback chain (spec Section 16 M3):
1. User-selected or auto-routed provider
2. Fallback 1: Claude API
3. Fallback 2: LM Studio local
4. Fallback 3: Structured error with manual tool buttons
"""
import logging
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

from api.services.llm.claude import ClaudeProvider, ClaudeConfig
from api.services.llm.lmstudio import LMStudioProvider, LMStudioConfig
from api.services.llm.openclaw import OpenClawProvider, OpenClawConfig

logger = logging.getLogger(__name__)

# Fallback order: try these providers in sequence if the chosen one fails
FALLBACK_ORDER = ["claude", "lmstudio", "openclaw"]


@dataclass
class LLMRouterConfig:
    # Claude
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-20250514"
    # LM Studio
    lmstudio_base_url: str = "http://127.0.0.1:1234/v1"
    lmstudio_model: str = "qwen3-8b"
    # OpenClaw
    openclaw_base_url: str = "http://127.0.0.1:18789"
    openclaw_model: str = "lmstudio/qwen/qwen3.5-9b"


class LLMRouter:
    """Routes LLM requests to the appropriate provider with fallback."""

    default_provider = "claude"

    def __init__(self, config: LLMRouterConfig):
        self.config = config
        self._providers: dict[str, Any] = {
            "claude": ClaudeProvider(ClaudeConfig(
                api_key=config.anthropic_api_key,
                model=config.claude_model,
            )),
            "lmstudio": LMStudioProvider(LMStudioConfig(
                base_url=config.lmstudio_base_url,
                model=config.lmstudio_model,
            )),
            "openclaw": OpenClawProvider(OpenClawConfig(
                base_url=config.openclaw_base_url,
                model=config.openclaw_model,
            )),
        }

    def select_provider(self, user_choice: str = "auto"):
        """Select a provider based on user choice, with fallback.

        Returns the provider instance, or None if no provider is available.
        """
        if user_choice == "auto":
            user_choice = self.default_provider

        # Try user's choice first
        if user_choice in self._providers:
            provider = self._providers[user_choice]
            if provider.is_available():
                return provider

        # Fall back through the chain
        for name in FALLBACK_ORDER:
            if name == user_choice:
                continue  # Already tried
            provider = self._providers.get(name)
            if provider and provider.is_available():
                logger.warning(
                    "Provider '%s' unavailable, falling back to '%s'",
                    user_choice, name,
                )
                return provider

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
        - {"type": "provider_info", "provider": "claude", "fallback": false}
        - {"type": "error", "message": "All providers failed", "fallback_exhausted": true}
        """
        if user_choice == "auto":
            user_choice = self.default_provider

        # Build ordered list of providers to try
        providers_to_try = []
        if user_choice in self._providers and self._providers[user_choice].is_available():
            providers_to_try.append(user_choice)
        for name in FALLBACK_ORDER:
            if name not in providers_to_try and name in self._providers:
                if self._providers[name].is_available():
                    providers_to_try.append(name)

        if not providers_to_try:
            yield {
                "type": "error",
                "message": "No LLM providers available. Configure at least one provider in settings.",
                "fallback_exhausted": True,
            }
            return

        last_error = None
        for i, provider_name in enumerate(providers_to_try):
            provider = self._providers[provider_name]
            is_fallback = i > 0

            try:
                # Emit provider info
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

                # If we get here, stream completed successfully
                return

            except Exception as e:
                last_error = e
                logger.error(
                    "Provider '%s' failed: %s. Trying next fallback...",
                    provider_name, str(e),
                )
                continue

        # All providers failed
        yield {
            "type": "error",
            "message": f"All LLM providers failed. Last error: {last_error}",
            "fallback_exhausted": True,
        }
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_llm_router.py -v
```

Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/llm/router.py tests/api/test_llm_router.py
git commit -m "feat(llm): add LLM router with provider selection and fallback chain"
```

---

## Task 5: AI Tool Definitions (Trading Tools)

**Files:**
- Create: `api/services/llm/tools.py`, `api/services/llm/prompts.py`
- Create: `tests/api/test_tools.py`

Defines all AI-callable tools from spec Section 5. Each tool has a JSON schema (for LLM function calling) and an executor function that calls into existing broker/market services from Phase 2. Also includes the system prompt that gives the AI trading context.

- [ ] **Step 1: Write tool definition and execution test (TDD)**

Create `tests/api/test_tools.py`:
```python
import pytest
from api.services.llm.tools import (
    get_tool_definitions,
    execute_tool,
    get_tool_component_mapping,
)


def test_tool_definitions_are_valid():
    """All tool definitions must have name, description, and input_schema."""
    tools = get_tool_definitions()
    assert len(tools) >= 10  # At least 10 tools from spec

    for tool in tools:
        assert "name" in tool, f"Tool missing 'name': {tool}"
        assert "description" in tool, f"Tool {tool['name']} missing 'description'"
        assert "input_schema" in tool, f"Tool {tool['name']} missing 'input_schema'"
        assert tool["input_schema"]["type"] == "object"


def test_tool_names_are_unique():
    tools = get_tool_definitions()
    names = [t["name"] for t in tools]
    assert len(names) == len(set(names)), f"Duplicate tool names: {names}"


def test_required_tools_present():
    """All tools from spec Section 5 must be defined."""
    tools = get_tool_definitions()
    names = {t["name"] for t in tools}

    required = {
        "get_quote", "get_chart", "get_option_chain", "get_market_regime",
        "place_order", "get_positions", "get_orders", "get_funds",
        "close_position", "close_all_positions", "kill_switch",
        "get_greeks", "get_portfolio_greeks",
        "get_screener_signals", "get_payoff_diagram",
        "start_strategy", "stop_strategy", "get_strategy_status",
        "list_strategies",
        "run_backtest", "get_backtest_results",
        "get_lgbm_signal", "get_forecast",
        "get_risk_params", "set_risk_params",
    }
    missing = required - names
    assert not missing, f"Missing required tools: {missing}"


def test_tool_component_mapping():
    """Tools that render UI components must map to a React component name."""
    mapping = get_tool_component_mapping()
    assert mapping["get_chart"] == "TradingChart"
    assert mapping["get_positions"] == "PositionTable"
    assert mapping["get_option_chain"] == "OptionChain"
    assert mapping["get_payoff_diagram"] == "PayoffDiagram"
    assert mapping["get_portfolio_greeks"] == "PortfolioGreeks"
    assert mapping["get_screener_signals"] == "ScreenerGrid"


@pytest.mark.asyncio
async def test_execute_tool_get_quote():
    """execute_tool should call the broker service and return structured data."""
    # This test uses mocked broker to avoid real API calls
    from unittest.mock import AsyncMock, patch

    mock_result = {
        "symbol": "NIFTY",
        "ltp": 24850.5,
        "change": 0.45,
        "volume": 1234567,
        "oi": 0,
    }

    with patch(
        "api.services.llm.tools._get_quote_impl",
        new_callable=AsyncMock,
        return_value=mock_result,
    ):
        result = await execute_tool("get_quote", {"symbol": "NIFTY"})
        assert result["symbol"] == "NIFTY"
        assert result["ltp"] == 24850.5


@pytest.mark.asyncio
async def test_execute_unknown_tool():
    """Executing an unknown tool should return an error dict."""
    result = await execute_tool("nonexistent_tool", {})
    assert "error" in result
    assert "unknown" in result["error"].lower() or "not found" in result["error"].lower()


@pytest.mark.asyncio
async def test_execute_tool_place_order_returns_confirmation():
    """Trade tools should return a confirmation card, not execute immediately."""
    result = await execute_tool("place_order", {
        "symbol": "NIFTY25MAR24800CE",
        "side": "BUY",
        "quantity": 75,
        "order_type": "MARKET",
    })
    # Orders require user confirmation — tool returns a confirmation payload
    assert result.get("requires_confirmation") is True
    assert "order_details" in result
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_tools.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 3: Write api/services/llm/prompts.py**

Create `api/services/llm/prompts.py`:
```python
"""
System prompts for the KalamIQ AI trading assistant.

The system prompt gives the LLM trading context: what tools are available,
market hours, risk rules, and behavioral guidelines.

Spec ref: Section 5 (AI Chat System)
"""

TRADING_SYSTEM_PROMPT = """You are KalamIQ Nova, an AI trading assistant for Indian F&O (Futures & Options) markets.

## Your capabilities
- Show live market data: quotes, charts, option chains
- Analyze market regime (VIX, ADX, PCR)
- Calculate Greeks and portfolio risk
- Place and manage trades via OpenAlgo
- Run and manage automated strategies
- Execute backtests on historical data
- Screen for trading signals (OI spurts, PCR extremes, IV rank)
- Generate payoff diagrams for multi-leg strategies

## Market context
- Exchange: NSE (National Stock Exchange of India)
- Market hours: 9:15 AM - 3:30 PM IST (Monday-Friday)
- Major indices: NIFTY (lot: 75), BANKNIFTY (lot: 30), FINNIFTY (lot: 65)
- Option symbol format: NIFTY28MAR26XXXXXCE (underlying + expiry + strike + type)
- All orders route through OpenAlgo v2 API

## Rules
1. NEVER place a trade without showing a confirmation card first (unless full-auto mode)
2. Always show your confidence level and reasoning for trade suggestions
3. Respect risk parameters: max loss/day, max positions, max lots
4. When showing data, prefer inline rendered components (charts, tables) over text dumps
5. Be concise but transparent. Show data sources for every claim.
6. For complex analysis, break down your reasoning step by step
7. If you are unsure about market data, say so. Never fabricate prices or signals.
8. Kill switch and close-all require explicit user confirmation

## Response style
- Use INR formatting for prices (e.g., 24,850.50)
- Use percentage for changes (e.g., +0.45%)
- Render charts, positions, and option chains as inline components when relevant
- Keep text responses focused and actionable
"""

TOOL_RESULT_PROMPT = """Based on the tool results above, provide a clear, concise analysis.
If showing market data, highlight what's notable or actionable.
If showing positions, summarize P&L and risk exposure.
Always relate the data back to the user's original question."""
```

- [ ] **Step 4: Write api/services/llm/tools.py**

Create `api/services/llm/tools.py`:
```python
"""
AI tool definitions and executors for KalamIQ Nova.

Each tool has:
1. A JSON schema definition (for LLM function calling)
2. An executor function (calls existing Phase 2 services)
3. An optional component mapping (for inline rendering in chat)

Spec ref: Section 5 (AI Tools / Function Calling)

Trade-sensitive tools (place_order, close_position, close_all_positions, kill_switch)
return a confirmation payload instead of executing immediately.
The frontend shows a confirmation card; the user approves before execution.
"""
import logging
from typing import Any

logger = logging.getLogger(__name__)

# ================================================================
# Tool definitions — JSON schemas for LLM function calling
# ================================================================

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    # --- Market data ---
    {
        "name": "get_quote",
        "description": "Get the latest quote for a symbol including LTP, change, volume, and OI.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Trading symbol (e.g., NIFTY, BANKNIFTY, RELIANCE)"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_chart",
        "description": "Get chart data for a symbol with optional indicators. Renders an interactive live chart inline.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Trading symbol"},
                "timeframe": {"type": "string", "description": "Chart timeframe", "enum": ["1m", "3m", "5m", "15m", "30m", "1h", "1d"], "default": "5m"},
                "indicators": {"type": "array", "items": {"type": "string"}, "description": "Technical indicators to overlay (e.g., sma20, bb, rsi, macd, vwap)", "default": []},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_option_chain",
        "description": "Get the full option chain for a symbol and expiry. Renders an interactive OC grid inline.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Underlying symbol (e.g., NIFTY, BANKNIFTY)"},
                "expiry": {"type": "string", "description": "Expiry date in YYYY-MM-DD format. If omitted, uses nearest expiry.", "default": ""},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_market_regime",
        "description": "Get the current market regime classification based on VIX, ADX, and PCR.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },

    # --- Trading ---
    {
        "name": "place_order",
        "description": "Place a trading order. Shows a confirmation card for user approval before execution.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Full option symbol (e.g., NIFTY28MAR26024800CE) or equity symbol"},
                "side": {"type": "string", "enum": ["BUY", "SELL"], "description": "Order side"},
                "quantity": {"type": "integer", "description": "Number of shares/lots"},
                "order_type": {"type": "string", "enum": ["MARKET", "LIMIT", "SL", "SL-M"], "default": "MARKET"},
                "price": {"type": "number", "description": "Limit price (required for LIMIT orders)", "default": 0},
            },
            "required": ["symbol", "side", "quantity"],
        },
    },
    {
        "name": "get_positions",
        "description": "Get all current open positions with P&L. Renders a positions table inline.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_orders",
        "description": "Get all open/recent orders.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_funds",
        "description": "Get available margin and fund details.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "close_position",
        "description": "Close a specific position. Shows confirmation card before execution.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol of the position to close"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "close_all_positions",
        "description": "Close ALL open positions. Requires explicit user confirmation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "confirm": {"type": "boolean", "description": "Must be true to proceed", "default": False},
            },
        },
    },
    {
        "name": "kill_switch",
        "description": "Emergency: close all positions and cancel all pending orders. Requires explicit confirmation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "confirm": {"type": "boolean", "description": "Must be true to activate kill switch", "default": False},
            },
        },
    },

    # --- Analytics ---
    {
        "name": "get_greeks",
        "description": "Calculate option Greeks (delta, gamma, theta, vega, IV) for a specific option.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Underlying symbol"},
                "expiry": {"type": "string", "description": "Expiry date YYYY-MM-DD"},
                "strike": {"type": "number", "description": "Strike price"},
                "option_type": {"type": "string", "enum": ["CE", "PE"], "description": "Call (CE) or Put (PE)"},
            },
            "required": ["symbol", "expiry", "strike", "option_type"],
        },
    },
    {
        "name": "get_portfolio_greeks",
        "description": "Get aggregated Greeks for the entire portfolio. Renders a portfolio Greeks card inline.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_iv_surface",
        "description": "Get IV surface data for 3D visualization.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Underlying symbol"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_screener_signals",
        "description": "Get screener signals: OI spurts, PCR extremes, IV rank. Renders a screener grid inline.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_payoff_diagram",
        "description": "Generate a multi-leg strategy payoff diagram. Renders an interactive payoff chart inline.",
        "input_schema": {
            "type": "object",
            "properties": {
                "legs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "symbol": {"type": "string"},
                            "strike": {"type": "number"},
                            "option_type": {"type": "string", "enum": ["CE", "PE"]},
                            "side": {"type": "string", "enum": ["BUY", "SELL"]},
                            "quantity": {"type": "integer"},
                            "premium": {"type": "number"},
                        },
                        "required": ["strike", "option_type", "side", "quantity", "premium"],
                    },
                    "description": "List of option legs for the strategy",
                },
            },
            "required": ["legs"],
        },
    },

    # --- Strategies ---
    {
        "name": "start_strategy",
        "description": "Start an automated trading strategy.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Strategy name (straddle, strangle, orb_scalp)"},
                "mode": {"type": "string", "enum": ["full_auto", "semi_auto"], "default": "semi_auto"},
                "params": {"type": "object", "description": "Strategy-specific parameters", "default": {}},
            },
            "required": ["name"],
        },
    },
    {
        "name": "stop_strategy",
        "description": "Stop a running strategy.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Strategy name to stop"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "get_strategy_status",
        "description": "Get the status of a specific strategy or all strategies.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Strategy name. Omit for all strategies.", "default": ""},
            },
        },
    },
    {
        "name": "list_strategies",
        "description": "List all available strategies with their current status.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },

    # --- Backtesting ---
    {
        "name": "run_backtest",
        "description": "Run a strategy backtest on historical data. Returns a job ID for progress tracking.",
        "input_schema": {
            "type": "object",
            "properties": {
                "strategy": {"type": "string", "description": "Strategy name"},
                "params": {"type": "object", "description": "Strategy parameters", "default": {}},
                "start_date": {"type": "string", "description": "Start date YYYY-MM-DD"},
                "end_date": {"type": "string", "description": "End date YYYY-MM-DD"},
            },
            "required": ["strategy", "start_date", "end_date"],
        },
    },
    {
        "name": "get_backtest_results",
        "description": "Get results of a completed backtest by job ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string", "description": "Backtest job ID"},
            },
            "required": ["job_id"],
        },
    },

    # --- AI/ML ---
    {
        "name": "get_lgbm_signal",
        "description": "Get LightGBM direction prediction with probability and key features.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol to predict"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_forecast",
        "description": "Get time series forecast for a symbol using Chronos.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol to forecast"},
                "horizon": {"type": "integer", "description": "Forecast horizon in candles", "default": 12},
            },
            "required": ["symbol"],
        },
    },

    # --- Settings ---
    {
        "name": "get_risk_params",
        "description": "Get current risk management parameters.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "set_risk_params",
        "description": "Update risk management parameters.",
        "input_schema": {
            "type": "object",
            "properties": {
                "max_loss_per_day": {"type": "number", "description": "Maximum daily loss in INR"},
                "max_positions": {"type": "integer", "description": "Maximum simultaneous positions"},
                "max_lots": {"type": "integer", "description": "Maximum total lots"},
            },
        },
    },
]


# ================================================================
# Component mapping — which tools render inline UI components
# ================================================================

TOOL_COMPONENT_MAP: dict[str, str] = {
    "get_chart": "TradingChart",
    "get_option_chain": "OptionChain",
    "get_positions": "PositionTable",
    "get_orders": "OrderBook",
    "get_funds": "FundsBar",
    "get_portfolio_greeks": "PortfolioGreeks",
    "get_iv_surface": "IVSurface",
    "get_screener_signals": "ScreenerGrid",
    "get_payoff_diagram": "PayoffDiagram",
    "get_market_regime": "RegimeGauge",
    "get_strategy_status": "StrategyCard",
    "list_strategies": "StrategyCard",
    "place_order": "TradeConfirmation",
    "close_position": "TradeConfirmation",
    "close_all_positions": "TradeConfirmation",
    "kill_switch": "TradeConfirmation",
}

# Trade-sensitive tools that require user confirmation before execution
CONFIRMATION_REQUIRED_TOOLS = {
    "place_order", "close_position", "close_all_positions", "kill_switch",
}


def get_tool_definitions() -> list[dict[str, Any]]:
    """Return all tool definitions for LLM function calling."""
    return TOOL_DEFINITIONS


def get_tool_component_mapping() -> dict[str, str]:
    """Return the tool name -> React component name mapping."""
    return TOOL_COMPONENT_MAP


# ================================================================
# Tool executors — bridge tool calls to existing services
# ================================================================

# Internal implementation functions (separated for easy mocking in tests)

async def _get_quote_impl(symbol: str) -> dict[str, Any]:
    """Call the broker service to get a live quote."""
    from api.services.broker.openalgo import get_broker
    broker = get_broker()
    return await broker.get_quote(symbol)


async def _get_positions_impl() -> list[dict[str, Any]]:
    """Call the broker service to get open positions."""
    from api.services.broker.openalgo import get_broker
    broker = get_broker()
    return await broker.get_positions()


async def _get_orders_impl() -> list[dict[str, Any]]:
    """Call the broker service to get open orders."""
    from api.services.broker.openalgo import get_broker
    broker = get_broker()
    return await broker.get_orders()


async def _get_funds_impl() -> dict[str, Any]:
    """Call the broker service to get fund details."""
    from api.services.broker.openalgo import get_broker
    broker = get_broker()
    return await broker.get_funds()


async def execute_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool call and return the result.

    For trade-sensitive tools, returns a confirmation payload instead
    of executing immediately. The frontend shows a confirmation card.

    Returns:
        dict with tool result data. Always includes:
        - For data tools: the actual data
        - For trade tools: {"requires_confirmation": True, "order_details": {...}}
        - For errors: {"error": "description"}
        - Always includes "component" key if the tool has a UI mapping
    """
    component = TOOL_COMPONENT_MAP.get(name)

    # Trade-sensitive: return confirmation instead of executing
    if name in CONFIRMATION_REQUIRED_TOOLS:
        return {
            "requires_confirmation": True,
            "order_details": args,
            "tool_name": name,
            "component": component,
        }

    # Data tools: call the actual service
    try:
        if name == "get_quote":
            data = await _get_quote_impl(args.get("symbol", ""))
        elif name == "get_positions":
            data = await _get_positions_impl()
        elif name == "get_orders":
            data = await _get_orders_impl()
        elif name == "get_funds":
            data = await _get_funds_impl()
        elif name == "get_chart":
            # Chart doesn't need server-side data — rendered live on frontend
            data = {
                "symbol": args.get("symbol", "NIFTY"),
                "timeframe": args.get("timeframe", "5m"),
                "indicators": args.get("indicators", []),
                "live": True,
            }
        elif name == "get_option_chain":
            data = {
                "symbol": args.get("symbol", "NIFTY"),
                "expiry": args.get("expiry", ""),
                "live": True,
            }
        elif name == "get_market_regime":
            # Placeholder until regime detector is built in Phase 4
            data = {
                "regime": "unknown",
                "vix": 0,
                "adx": 0,
                "pcr": 0,
                "confidence": 0,
                "message": "Regime detector not yet available (Phase 4)",
            }
        elif name == "get_greeks":
            data = {
                "symbol": args.get("symbol", ""),
                "expiry": args.get("expiry", ""),
                "strike": args.get("strike", 0),
                "option_type": args.get("option_type", "CE"),
                "message": "Greeks calculator not yet available (Phase 5)",
            }
        elif name == "get_portfolio_greeks":
            data = {"message": "Portfolio Greeks not yet available (Phase 5)"}
        elif name == "get_iv_surface":
            data = {"symbol": args.get("symbol", ""), "message": "IV Surface not yet available (Phase 5)"}
        elif name == "get_screener_signals":
            data = {"signals": [], "message": "Screener not yet available (Phase 5)"}
        elif name == "get_payoff_diagram":
            data = {"legs": args.get("legs", []), "message": "Payoff diagram not yet available (Phase 5)"}
        elif name == "start_strategy":
            data = {"message": "Strategy engine not yet available (Phase 4)"}
        elif name == "stop_strategy":
            data = {"message": "Strategy engine not yet available (Phase 4)"}
        elif name == "get_strategy_status":
            data = {"strategies": [], "message": "Strategy engine not yet available (Phase 4)"}
        elif name == "list_strategies":
            data = {"strategies": [], "message": "Strategy engine not yet available (Phase 4)"}
        elif name == "run_backtest":
            data = {"message": "Backtest engine not yet available (Phase 5)"}
        elif name == "get_backtest_results":
            data = {"message": "Backtest engine not yet available (Phase 5)"}
        elif name == "get_lgbm_signal":
            data = {"message": "LightGBM signal not yet available (Phase 6)"}
        elif name == "get_forecast":
            data = {"message": "Forecast not yet available (Phase 6)"}
        elif name == "get_risk_params":
            data = {"max_loss_per_day": 10000, "max_positions": 10, "max_lots": 20}
        elif name == "set_risk_params":
            data = {"message": "Risk params updated", **args}
        else:
            return {"error": f"Unknown tool: {name}"}

        result = {"data": data}
        if component:
            result["component"] = component
        return result

    except Exception as e:
        logger.error("Tool execution failed for '%s': %s", name, str(e))
        return {"error": f"Tool '{name}' failed: {str(e)}"}
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_tools.py -v
```

Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/services/llm/tools.py api/services/llm/prompts.py tests/api/test_tools.py
git commit -m "feat(llm): add AI tool definitions with executors and system prompts"
```

---

## Task 6: Chat SSE Endpoint (POST /api/chat)

**Files:**
- Create: `api/models/chat.py`, `api/routers/chat.py`
- Modify: `api/main.py` (add chat router)
- Create: `tests/api/test_chat_endpoint.py`

The chat endpoint accepts a message + conversation history, streams the LLM response as SSE (Server-Sent Events), executes tool calls mid-stream, and returns tool results for the LLM to incorporate. Follows Vercel AI SDK streaming protocol for frontend compatibility.

- [ ] **Step 1: Write chat Pydantic models**

Create `api/models/chat.py`:
```python
"""
Pydantic models for the AI chat system.

Spec ref: Section 5 (AI Chat System), Section 16 M2 (chat history)
"""
from pydantic import BaseModel, Field
from typing import Any, Optional
from enum import Enum


class LLMProvider(str, Enum):
    CLAUDE = "claude"
    LMSTUDIO = "lmstudio"
    OPENCLAW = "openclaw"
    AUTO = "auto"


class ChatMessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class ChatMessageInput(BaseModel):
    """A single message in the conversation history (from frontend)."""
    role: ChatMessageRole
    content: str
    tool_call_id: Optional[str] = None


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""
    messages: list[ChatMessageInput]
    session_id: str = Field(default="", description="Chat session ID for history persistence")
    provider: LLMProvider = LLMProvider.AUTO
    tools_enabled: bool = True


class ToolCallResult(BaseModel):
    """Result of executing an AI tool call."""
    tool_call_id: str
    tool_name: str
    result: dict[str, Any]
    component: Optional[str] = None
    requires_confirmation: bool = False


class ChatMetadata(BaseModel):
    """Metadata for an AI response (trust & transparency)."""
    provider: str = ""
    model: str = ""
    confidence: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    is_fallback: bool = False


class ChatSessionSummary(BaseModel):
    """Summary of a chat session for the session list."""
    id: str
    title: str = ""
    message_count: int = 0
    last_message: str = ""
    provider: str = ""
    created_at: str = ""
    updated_at: str = ""
```

- [ ] **Step 2: Write chat endpoint test (TDD)**

Create `tests/api/test_chat_endpoint.py`:
```python
import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.mark.asyncio
async def test_chat_endpoint_returns_sse(client):
    """POST /api/chat should return an SSE stream."""
    # Mock the LLM router to return a simple text stream
    async def mock_stream(*args, **kwargs):
        yield {"type": "provider_info", "provider": "claude", "fallback": False}
        yield {"type": "text", "text": "Hello! "}
        yield {"type": "text", "text": "NIFTY is at 24850."}
        yield {"type": "usage", "input_tokens": 10, "output_tokens": 8, "model": "claude-sonnet-4-20250514"}
        yield {"type": "done"}

    with patch("api.routers.chat.get_llm_router") as mock_get_router:
        router = MagicMock()
        router.stream = mock_stream
        mock_get_router.return_value = router

        response = await client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": "What is NIFTY at?"}],
                "provider": "claude",
            },
        )
        assert response.status_code == 200
        assert "text/plain" in response.headers.get("content-type", "")


@pytest.mark.asyncio
async def test_chat_endpoint_streams_text_events(client):
    """SSE stream should contain text delta events."""
    async def mock_stream(*args, **kwargs):
        yield {"type": "provider_info", "provider": "claude", "fallback": False}
        yield {"type": "text", "text": "Hello"}
        yield {"type": "done"}

    with patch("api.routers.chat.get_llm_router") as mock_get_router:
        router = MagicMock()
        router.stream = mock_stream
        mock_get_router.return_value = router

        response = await client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": "Hi"}],
                "provider": "claude",
            },
        )
        body = response.text
        assert "Hello" in body


@pytest.mark.asyncio
async def test_chat_endpoint_requires_messages(client):
    """POST /api/chat without messages should return 422."""
    response = await client.post("/api/chat", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_endpoint_handles_tool_calls(client):
    """When the LLM calls a tool, the endpoint should execute it and include the result."""
    async def mock_stream(*args, **kwargs):
        yield {"type": "provider_info", "provider": "claude", "fallback": False}
        yield {"type": "tool_use", "id": "toolu_123", "name": "get_quote", "input": {"symbol": "NIFTY"}}
        yield {"type": "text", "text": "NIFTY is at 24850."}
        yield {"type": "done"}

    mock_tool_result = {"data": {"symbol": "NIFTY", "ltp": 24850.5}, "component": None}

    with patch("api.routers.chat.get_llm_router") as mock_get_router, \
         patch("api.routers.chat.execute_tool", new_callable=AsyncMock, return_value=mock_tool_result):
        router = MagicMock()
        router.stream = mock_stream
        mock_get_router.return_value = router

        response = await client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": "NIFTY price?"}],
                "provider": "claude",
                "tools_enabled": True,
            },
        )
        assert response.status_code == 200
        body = response.text
        # Should contain both the tool result and the text
        assert "NIFTY" in body
```

- [ ] **Step 3: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_chat_endpoint.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 4: Write api/routers/chat.py**

Create `api/routers/chat.py`:
```python
"""
Chat SSE endpoint — POST /api/chat

Streams AI responses as Server-Sent Events (SSE) for real-time rendering.
Uses the Vercel AI SDK streaming data protocol for frontend compatibility.

SSE event types:
- 0: text delta (streamed token)
- 2: data (metadata, tool results)
- 9: tool call
- d: done
- e: error

Spec ref: Section 5 (AI Chat System), Section 13 Phase 3
"""
import json
import logging
import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from api.core.config import get_settings
from api.models.chat import ChatRequest, ChatMetadata
from api.services.llm.router import LLMRouter, LLMRouterConfig
from api.services.llm.tools import (
    execute_tool,
    get_tool_definitions,
    get_tool_component_mapping,
    CONFIRMATION_REQUIRED_TOOLS,
)
from api.services.llm.prompts import TRADING_SYSTEM_PROMPT

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])

_llm_router: LLMRouter | None = None


def get_llm_router() -> LLMRouter:
    """Get or create the LLM router singleton."""
    global _llm_router
    if _llm_router is None:
        settings = get_settings()
        _llm_router = LLMRouter(LLMRouterConfig(
            anthropic_api_key=settings.anthropic_api_key,
            lmstudio_base_url=settings.lmstudio_base_url,
            openclaw_base_url=settings.openclaw_base_url,
        ))
    return _llm_router


def _sse_event(event_type: str, data: Any) -> str:
    """Format a Server-Sent Event."""
    payload = json.dumps(data) if not isinstance(data, str) else data
    return f"event: {event_type}\ndata: {payload}\n\n"


def _sse_text(text: str) -> str:
    """SSE text delta event (Vercel AI SDK protocol)."""
    return f"0:{json.dumps(text)}\n"


def _sse_data(data: Any) -> str:
    """SSE data event for metadata/tool results."""
    return f"2:{json.dumps([data])}\n"


def _sse_tool_call(tool_call: dict) -> str:
    """SSE tool call event."""
    return f"9:{json.dumps(tool_call)}\n"


def _sse_done() -> str:
    """SSE done event."""
    return f"d:{json.dumps({'finishReason': 'stop'})}\n"


def _sse_error(message: str) -> str:
    """SSE error event."""
    return f"e:{json.dumps({'message': message})}\n"


@router.post("/chat")
async def chat_stream(request: ChatRequest):
    """Stream an AI chat response as SSE.

    The endpoint:
    1. Sends conversation to the LLM router (with provider selection)
    2. Streams text tokens as SSE events
    3. When the LLM calls a tool, executes it and streams the result
    4. Emits metadata (provider, tokens, latency) at the end
    """
    start_time = time.monotonic()
    llm_router = get_llm_router()

    # Convert request messages to dict format for the LLM
    messages = [
        {"role": msg.role.value, "content": msg.content}
        for msg in request.messages
    ]

    # Get tool definitions if enabled
    tools = get_tool_definitions() if request.tools_enabled else None
    component_map = get_tool_component_mapping()

    # Generate session ID if not provided
    session_id = request.session_id or str(uuid.uuid4())

    async def event_generator():
        metadata = ChatMetadata()
        metadata_dict: dict[str, Any] = {}

        try:
            async for chunk in llm_router.stream(
                messages=messages,
                system_prompt=TRADING_SYSTEM_PROMPT,
                tools=tools,
                user_choice=request.provider.value,
            ):
                chunk_type = chunk.get("type", "")

                if chunk_type == "text":
                    yield _sse_text(chunk["text"])

                elif chunk_type == "tool_use":
                    tool_name = chunk["name"]
                    tool_id = chunk.get("id", str(uuid.uuid4()))
                    tool_input = chunk.get("input", {})

                    # Emit tool call event
                    yield _sse_tool_call({
                        "toolCallId": tool_id,
                        "toolName": tool_name,
                        "args": tool_input,
                    })

                    # Execute the tool
                    tool_result = await execute_tool(tool_name, tool_input)

                    # Add component info if available
                    component = component_map.get(tool_name)
                    if component:
                        tool_result["component"] = component

                    # Emit tool result as data event
                    yield _sse_data({
                        "type": "tool_result",
                        "toolCallId": tool_id,
                        "toolName": tool_name,
                        "result": tool_result,
                        "component": component,
                        "requiresConfirmation": tool_name in CONFIRMATION_REQUIRED_TOOLS,
                    })

                elif chunk_type == "usage":
                    metadata.input_tokens = chunk.get("input_tokens", 0)
                    metadata.output_tokens = chunk.get("output_tokens", 0)
                    metadata.model = chunk.get("model", "")

                elif chunk_type == "provider_info":
                    metadata.provider = chunk.get("provider", "")
                    metadata.is_fallback = chunk.get("fallback", False)

                elif chunk_type == "error":
                    yield _sse_error(chunk.get("message", "Unknown error"))
                    return

                elif chunk_type == "done":
                    pass  # Will emit done after metadata

            # Emit metadata
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            metadata.latency_ms = elapsed_ms

            yield _sse_data({
                "type": "metadata",
                "provider": metadata.provider,
                "model": metadata.model,
                "inputTokens": metadata.input_tokens,
                "outputTokens": metadata.output_tokens,
                "latencyMs": metadata.latency_ms,
                "isFallback": metadata.is_fallback,
                "sessionId": session_id,
            })

            yield _sse_done()

        except Exception as e:
            logger.error("Chat stream error: %s", str(e))
            yield _sse_error(f"Chat error: {str(e)}")

    # IMPORTANT: Vercel AI SDK Data Stream Protocol uses text/plain, NOT text/event-stream.
    # The numeric prefixes (0:, 2:, 9:, d:, e:) are raw line-delimited, not SSE event: framing.
    # See: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol
    # If useChat doesn't parse correctly, try switching media_type to "text/plain".
    # Test against the actual installed @ai-sdk/react version at implementation time.
    return StreamingResponse(
        event_generator(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/chat/sessions")
async def list_sessions():
    """List all chat sessions (from SQLite).

    Placeholder — full implementation in Task 7 (chat history).
    """
    return {"sessions": []}


@router.get("/chat/sessions/{session_id}")
async def get_session(session_id: str):
    """Get a specific chat session with messages.

    Placeholder — full implementation in Task 7 (chat history).
    """
    return {"id": session_id, "messages": []}
```

- [ ] **Step 5: Update api/main.py to include chat router**

Edit `api/main.py` -- add chat router import and include:

After the existing Phase 2 router includes, add:
```python
    # Phase 3: AI chat
    from api.routers import chat
    app.include_router(chat.router)
```

- [ ] **Step 6: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_chat_endpoint.py -v
```

Expected: ALL PASS

- [ ] **Step 7: Verify SSE endpoint works manually**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m uvicorn api.main:app --port 8080 &
sleep 2
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Hello"}], "provider": "lmstudio"}' \
  --no-buffer 2>/dev/null | head -20
kill %1 2>/dev/null
```

Expected: SSE events streamed (or error if no LLM running, which is fine)

- [ ] **Step 8: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/models/chat.py api/routers/chat.py api/main.py tests/api/test_chat_endpoint.py
git commit -m "feat(chat): add SSE streaming chat endpoint with tool execution"
```

---

## Task 7: Chat History Persistence (SQLite + Redis Hot Cache)

**Files:**
- Modify: `api/core/database.py` (add chat_sessions table, indexes)
- Create: `api/services/chat_history.py`
- Modify: `api/routers/chat.py` (wire in persistence)
- Create: `tests/api/test_chat_history.py`

Per spec Section 16 M2:
- Current session messages cached in Redis for fast reads
- Async write-behind persists every message to SQLite `chat_messages` table
- On session resume, hydrate Redis from SQLite
- Conversation history survives Redis restarts

- [ ] **Step 1: Write chat history test (TDD)**

Create `tests/api/test_chat_history.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from api.services.chat_history import ChatHistoryService


@pytest.fixture
def history_service(tmp_path):
    """Create a ChatHistoryService with a temp SQLite DB and mocked Redis."""
    db_path = str(tmp_path / "test_chat.db")

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)
    mock_redis.set = AsyncMock()
    mock_redis.delete = AsyncMock()
    mock_redis.expire = AsyncMock()

    return ChatHistoryService(db_path=db_path, redis=mock_redis)


@pytest.mark.asyncio
async def test_save_message(history_service):
    await history_service.init()
    await history_service.save_message(
        session_id="sess-001",
        role="user",
        content="What is NIFTY at?",
    )
    # Verify Redis was called to cache the message
    history_service._redis.set.assert_called()


@pytest.mark.asyncio
async def test_get_session_messages_from_sqlite(history_service):
    await history_service.init()
    await history_service.save_message("sess-001", "user", "Hello")
    await history_service.save_message("sess-001", "assistant", "Hi there!")

    messages = await history_service.get_session_messages("sess-001")
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[1]["role"] == "assistant"


@pytest.mark.asyncio
async def test_get_session_messages_from_redis_cache(history_service):
    """If Redis has the session cached, read from Redis instead of SQLite."""
    import json
    cached = json.dumps([
        {"role": "user", "content": "cached msg", "created_at": "2026-03-25T10:00:00"},
    ])
    history_service._redis.get = AsyncMock(return_value=cached)

    await history_service.init()
    messages = await history_service.get_session_messages("sess-cached")
    assert len(messages) == 1
    assert messages[0]["content"] == "cached msg"


@pytest.mark.asyncio
async def test_list_sessions(history_service):
    await history_service.init()
    await history_service.save_message("sess-001", "user", "First session")
    await history_service.save_message("sess-002", "user", "Second session")

    sessions = await history_service.list_sessions()
    assert len(sessions) >= 2
    session_ids = [s["id"] for s in sessions]
    assert "sess-001" in session_ids
    assert "sess-002" in session_ids


@pytest.mark.asyncio
async def test_auto_title_from_first_message(history_service):
    await history_service.init()
    await history_service.save_message("sess-title", "user", "Show me NIFTY 5m chart with Bollinger Bands")

    sessions = await history_service.list_sessions()
    titled = [s for s in sessions if s["id"] == "sess-title"]
    assert len(titled) == 1
    # Title should be derived from first user message (truncated)
    assert len(titled[0]["title"]) <= 60
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_chat_history.py -v
```

Expected: FAIL (module does not exist)

- [ ] **Step 3: Update database.py — add chat_sessions table and indexes**

Edit `api/core/database.py` — add after the existing `chat_messages` CREATE TABLE:
```python
        await db.execute("""
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id TEXT PRIMARY KEY,
                title TEXT DEFAULT '',
                message_count INTEGER DEFAULT 0,
                last_message TEXT DEFAULT '',
                provider TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_chat_messages_session
            ON chat_messages(session_id, created_at)
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_chat_sessions_updated
            ON chat_sessions(updated_at DESC)
        """)
```

- [ ] **Step 4: Write api/services/chat_history.py**

Create `api/services/chat_history.py`:
```python
"""
Chat history persistence — SQLite + Redis hot cache.

Design (spec Section 16 M2):
- Current session messages cached in Redis (key: chat:{session_id})
- Async write-behind persists every message to SQLite chat_messages table
- On session resume, hydrate Redis from SQLite if cache miss
- Conversation history survives Redis restarts
- Redis TTL: 1 hour per session (refreshed on each message)
"""
import json
import logging
from typing import Any, Optional

import aiosqlite

logger = logging.getLogger(__name__)

REDIS_SESSION_TTL = 3600  # 1 hour
REDIS_KEY_PREFIX = "chat:"
MAX_TITLE_LENGTH = 60


class ChatHistoryService:
    """Manages chat history with SQLite persistence and Redis caching."""

    def __init__(self, db_path: str, redis: Any):
        self._db_path = db_path
        self._redis = redis

    async def init(self):
        """Initialize the SQLite tables if they don't exist."""
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_calls TEXT,
                    metadata TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT DEFAULT '',
                    message_count INTEGER DEFAULT 0,
                    last_message TEXT DEFAULT '',
                    provider TEXT DEFAULT '',
                    created_at TEXT DEFAULT (datetime('now')),
                    updated_at TEXT DEFAULT (datetime('now'))
                )
            """)
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_messages_session
                ON chat_messages(session_id, created_at)
            """)
            await db.commit()

    async def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_calls: Optional[str] = None,
        metadata: Optional[str] = None,
    ) -> None:
        """Save a message to both SQLite and Redis cache."""
        # Write to SQLite
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                """INSERT INTO chat_messages (session_id, role, content, tool_calls, metadata)
                   VALUES (?, ?, ?, ?, ?)""",
                (session_id, role, content, tool_calls, metadata),
            )

            # Upsert session record
            title = self._derive_title(content) if role == "user" else None
            await db.execute(
                """INSERT INTO chat_sessions (id, title, message_count, last_message, updated_at)
                   VALUES (?, ?, 1, ?, datetime('now'))
                   ON CONFLICT(id) DO UPDATE SET
                     message_count = message_count + 1,
                     last_message = ?,
                     title = CASE WHEN chat_sessions.title = '' AND ? != '' THEN ? ELSE chat_sessions.title END,
                     updated_at = datetime('now')""",
                (session_id, title or "", content[:200], content[:200], title or "", title or ""),
            )
            await db.commit()

        # Update Redis cache
        try:
            cache_key = f"{REDIS_KEY_PREFIX}{session_id}"
            cached = await self._redis.get(cache_key)
            messages = json.loads(cached) if cached else []
            messages.append({
                "role": role,
                "content": content,
                "tool_calls": tool_calls,
                "metadata": metadata,
                "created_at": "",  # Will be set by SQLite default
            })
            await self._redis.set(cache_key, json.dumps(messages))
            await self._redis.expire(cache_key, REDIS_SESSION_TTL)
        except Exception as e:
            # Redis failure is non-fatal — SQLite is the source of truth
            logger.warning("Redis cache update failed: %s", str(e))

    async def get_session_messages(self, session_id: str) -> list[dict[str, Any]]:
        """Get all messages for a session. Tries Redis first, falls back to SQLite."""
        # Try Redis cache first
        try:
            cache_key = f"{REDIS_KEY_PREFIX}{session_id}"
            cached = await self._redis.get(cache_key)
            if cached:
                return json.loads(cached)
        except Exception as e:
            logger.warning("Redis cache read failed: %s", str(e))

        # Fall back to SQLite
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT role, content, tool_calls, metadata, created_at
                   FROM chat_messages
                   WHERE session_id = ?
                   ORDER BY created_at ASC""",
                (session_id,),
            )
            rows = await cursor.fetchall()
            messages = [
                {
                    "role": row["role"],
                    "content": row["content"],
                    "tool_calls": row["tool_calls"],
                    "metadata": row["metadata"],
                    "created_at": row["created_at"],
                }
                for row in rows
            ]

        # Hydrate Redis cache from SQLite
        if messages:
            try:
                cache_key = f"{REDIS_KEY_PREFIX}{session_id}"
                await self._redis.set(cache_key, json.dumps(messages))
                await self._redis.expire(cache_key, REDIS_SESSION_TTL)
            except Exception:
                pass

        return messages

    async def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        """List recent chat sessions ordered by last activity."""
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT id, title, message_count, last_message, provider, created_at, updated_at
                   FROM chat_sessions
                   ORDER BY updated_at DESC
                   LIMIT ?""",
                (limit,),
            )
            rows = await cursor.fetchall()
            return [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "message_count": row["message_count"],
                    "last_message": row["last_message"],
                    "provider": row["provider"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]

    def _derive_title(self, content: str) -> str:
        """Derive a session title from the first user message."""
        title = content.strip()
        if len(title) > MAX_TITLE_LENGTH:
            title = title[:MAX_TITLE_LENGTH - 3] + "..."
        return title
```

- [ ] **Step 5: Wire chat history into the chat router**

Edit `api/routers/chat.py` — update the `list_sessions` and `get_session` endpoints to use `ChatHistoryService`, and add message persistence to `chat_stream`. Add the service initialization to the module:

Add import at top:
```python
from api.services.chat_history import ChatHistoryService
from api.core.redis import get_redis_pool
```

Replace the placeholder session endpoints:
```python
def _get_history_service() -> ChatHistoryService:
    settings = get_settings()
    try:
        redis = get_redis_pool()
    except RuntimeError:
        redis = None
    return ChatHistoryService(db_path=settings.sqlite_path, redis=redis)


@router.get("/chat/sessions")
async def list_sessions():
    service = _get_history_service()
    await service.init()
    sessions = await service.list_sessions()
    return {"sessions": sessions}


@router.get("/chat/sessions/{session_id}")
async def get_session(session_id: str):
    service = _get_history_service()
    await service.init()
    messages = await service.get_session_messages(session_id)
    return {"id": session_id, "messages": messages}
```

In the `event_generator` inside `chat_stream`, add persistence calls:
- After the user message is received, save it: `await history_service.save_message(session_id, "user", last_user_content)`
- After the assistant response completes, save it: `await history_service.save_message(session_id, "assistant", full_text)`

- [ ] **Step 6: Run tests to verify they pass**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/test_chat_history.py -v
```

Expected: ALL PASS

- [ ] **Step 7: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add api/core/database.py api/services/chat_history.py api/routers/chat.py tests/api/test_chat_history.py
git commit -m "feat(chat): add chat history persistence with SQLite + Redis hot cache"
```

---

## Task 8: Frontend -- Chat Page with Vercel AI SDK useChat

**Files:**
- Modify: `apps/nova/package.json` (add @ai-sdk/react, @ai-sdk/ui-utils)
- Create: `apps/nova/src/hooks/use-chat.ts`
- Create: `apps/nova/src/stores/chat-store.ts`
- Modify: `apps/nova/src/app/chat.tsx` (replace placeholder)

This task connects the frontend to the SSE chat endpoint using the Vercel AI SDK `useChat` hook, with a Zustand store for session management and model picker state.

- [ ] **Step 1: Install Vercel AI SDK dependencies**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npm install ai @ai-sdk/react
```

Note: Pin to the latest stable version available at implementation time (spec fix m4).

- [ ] **Step 2: Write chat Zustand store**

Create `apps/nova/src/stores/chat-store.ts`:
```typescript
/**
 * Chat session state — Zustand store.
 *
 * Manages: active session, session list, model picker, chat metadata.
 * The actual message state is managed by useChat (Vercel AI SDK).
 */
import { create } from "zustand";

export type LLMProvider = "claude" | "lmstudio" | "openclaw" | "auto";

interface ChatMetadata {
  provider: string;
  model: string;
  inputTokens: number;
  outputTokens: number;
  latencyMs: number;
  isFallback: boolean;
}

interface ChatSession {
  id: string;
  title: string;
  messageCount: number;
  lastMessage: string;
  provider: string;
  createdAt: string;
  updatedAt: string;
}

interface ChatStore {
  // Session state
  activeSessionId: string;
  sessions: ChatSession[];
  setActiveSession: (id: string) => void;
  setSessions: (sessions: ChatSession[]) => void;

  // Model picker
  selectedProvider: LLMProvider;
  setProvider: (provider: LLMProvider) => void;

  // Metadata from last response
  lastMetadata: ChatMetadata | null;
  setLastMetadata: (meta: ChatMetadata) => void;

  // UI state
  isThinking: boolean;
  setIsThinking: (thinking: boolean) => void;
}

export const useChatStore = create<ChatStore>((set) => ({
  // Session state
  activeSessionId: "",
  sessions: [],
  setActiveSession: (id) => set({ activeSessionId: id }),
  setSessions: (sessions) => set({ sessions }),

  // Model picker
  selectedProvider: "auto",
  setProvider: (provider) => set({ selectedProvider: provider }),

  // Metadata
  lastMetadata: null,
  setLastMetadata: (meta) => set({ lastMetadata: meta }),

  // UI state
  isThinking: false,
  setIsThinking: (thinking) => set({ isThinking: thinking }),
}));
```

- [ ] **Step 3: Write useChat wrapper hook**

Create `apps/nova/src/hooks/use-chat.ts`:
```typescript
/**
 * KalamIQ useChat hook — wraps Vercel AI SDK's useChat.
 *
 * Adds:
 * - Provider selection from chat store
 * - Session ID management
 * - Metadata extraction from SSE stream
 * - Tool result parsing
 * - Thinking state management
 *
 * Spec ref: Section 5 (Vercel AI SDK integration)
 */
import { useChat as useAIChat, type Message } from "@ai-sdk/react";
import { useCallback, useEffect, useRef } from "react";
import { useChatStore } from "../stores/chat-store";

interface UseKalamIQChatOptions {
  sessionId?: string;
}

export interface ToolResult {
  toolCallId: string;
  toolName: string;
  result: Record<string, unknown>;
  component?: string;
  requiresConfirmation?: boolean;
}

export function useKalamIQChat(options: UseKalamIQChatOptions = {}) {
  const { selectedProvider, setIsThinking, setLastMetadata, activeSessionId } =
    useChatStore();

  const sessionId = options.sessionId || activeSessionId;
  const toolResultsRef = useRef<ToolResult[]>([]);

  const chat = useAIChat({
    api: "/api/chat",
    body: {
      provider: selectedProvider,
      session_id: sessionId,
      tools_enabled: true,
    },
    onResponse: () => {
      setIsThinking(true);
      toolResultsRef.current = [];
    },
    onFinish: () => {
      setIsThinking(false);
    },
    onError: () => {
      setIsThinking(false);
    },
  });

  // Parse tool results and metadata from the streamed data
  useEffect(() => {
    const lastMessage = chat.messages[chat.messages.length - 1];
    if (!lastMessage || lastMessage.role !== "assistant") return;

    // Tool results and metadata come through the data channel
    const data = chat.data as unknown[];
    if (!data || data.length === 0) return;

    for (const item of data) {
      const parsed = item as Record<string, unknown>;
      if (parsed.type === "tool_result") {
        const toolResult: ToolResult = {
          toolCallId: parsed.toolCallId as string,
          toolName: parsed.toolName as string,
          result: parsed.result as Record<string, unknown>,
          component: parsed.component as string | undefined,
          requiresConfirmation: parsed.requiresConfirmation as boolean,
        };
        // Avoid duplicates
        if (
          !toolResultsRef.current.find(
            (t) => t.toolCallId === toolResult.toolCallId
          )
        ) {
          toolResultsRef.current.push(toolResult);
        }
      } else if (parsed.type === "metadata") {
        setLastMetadata({
          provider: parsed.provider as string,
          model: parsed.model as string,
          inputTokens: parsed.inputTokens as number,
          outputTokens: parsed.outputTokens as number,
          latencyMs: parsed.latencyMs as number,
          isFallback: parsed.isFallback as boolean,
        });
      }
    }
  }, [chat.messages, chat.data, setLastMetadata]);

  const sendMessage = useCallback(
    (content: string) => {
      chat.append({ role: "user", content });
    },
    [chat]
  );

  return {
    messages: chat.messages,
    isLoading: chat.isLoading,
    error: chat.error,
    sendMessage,
    input: chat.input,
    setInput: chat.setInput,
    handleSubmit: chat.handleSubmit,
    handleInputChange: chat.handleInputChange,
    toolResults: toolResultsRef.current,
    stop: chat.stop,
    reload: chat.reload,
  };
}
```

- [ ] **Step 4: Rewrite chat.tsx — full chat page replacing placeholder**

Replace `apps/nova/src/app/chat.tsx` with the full chat interface:
```tsx
import { createFileRoute } from "@tanstack/react-router";
import { ChatInterface } from "../components/chat/chat-interface";

export const Route = createFileRoute("/chat")({
  component: ChatPage,
});

function ChatPage() {
  return (
    <div className="h-full flex flex-col">
      <ChatInterface />
    </div>
  );
}
```

- [ ] **Step 5: Verify frontend compiles**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npx tsc --noEmit 2>&1 | head -30
```

Expected: No TypeScript errors (or only pre-existing ones unrelated to chat)

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/package.json apps/nova/package-lock.json apps/nova/src/hooks/use-chat.ts apps/nova/src/stores/chat-store.ts apps/nova/src/app/chat.tsx
git commit -m "feat(nova): add useChat hook with Vercel AI SDK and chat store"
```

---

## Task 9: Frontend -- Message Bubbles (User/AI with Cosmic Styling)

**Files:**
- Create: `apps/nova/src/components/chat/message-bubble.tsx`
- Create: `apps/nova/src/components/chat/chat-interface.tsx`

Message bubbles render user and AI messages with cosmic styling. AI messages have aurora border glow that pulses while streaming. User messages are right-aligned. Both use Inter font with generous line height.

- [ ] **Step 1: Write message-bubble.tsx**

Create `apps/nova/src/components/chat/message-bubble.tsx`:
```tsx
/**
 * Chat message bubble — renders user or AI messages with cosmic styling.
 *
 * User messages: right-aligned, subtle background
 * AI messages: left-aligned, aurora border glow (pulses while streaming)
 * Tool results: rendered inline via ToolRenderer (Task 10)
 *
 * Spec ref: Section 4 (AI Chat Bubbles), Section 5 (Chat)
 */
import { motion } from "motion/react";
import { Bot, User } from "lucide-react";
import type { Message } from "@ai-sdk/react";
import { cn } from "../../lib/cn";

interface MessageBubbleProps {
  message: Message;
  isStreaming?: boolean;
  children?: React.ReactNode; // For inline tool renders
}

export function MessageBubble({
  message,
  isStreaming = false,
  children,
}: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: "easeOut" }}
      className={cn("flex gap-3 max-w-[85%]", isUser ? "ml-auto" : "mr-auto")}
    >
      {/* Avatar */}
      {!isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-lg bg-linear-to-br from-nova-cyan to-nova-purple flex items-center justify-center mt-1">
          <Bot size={16} className="text-void" />
        </div>
      )}

      {/* Message content */}
      <div
        className={cn(
          "rounded-xl px-4 py-3 text-[15px] leading-[1.7]",
          isUser
            ? "bg-stardust border border-cosmic-border text-star-white"
            : "bg-nebula/80 border border-nova-purple/10 text-star-white",
          isStreaming && !isUser && "ai-glow-pulse"
        )}
      >
        {/* Text content */}
        {message.content && (
          <div className="prose prose-invert prose-sm max-w-none">
            {message.content}
          </div>
        )}

        {/* Inline tool renders */}
        {children}
      </div>

      {/* User avatar */}
      {isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-lg bg-stardust border border-cosmic-border flex items-center justify-center mt-1">
          <User size={16} className="text-moonlight" />
        </div>
      )}
    </motion.div>
  );
}
```

- [ ] **Step 2: Write chat-interface.tsx**

Create `apps/nova/src/components/chat/chat-interface.tsx`:
```tsx
/**
 * Main chat interface container.
 *
 * Layout: messages list (scrollable) + input bar (fixed bottom).
 * Shows suggested prompts when conversation is empty.
 * Integrates: MessageBubble, ThinkingIndicator, ToolRenderer, ModelPicker.
 *
 * Spec ref: Section 6.2 (Chat page)
 */
import { useRef, useEffect } from "react";
import { Send, Square, MessageSquare } from "lucide-react";
import { useKalamIQChat } from "../../hooks/use-chat";
import { useChatStore } from "../../stores/chat-store";
import { MessageBubble } from "./message-bubble";
import { ThinkingIndicator } from "./thinking-indicator";
import { Button } from "../ui/button";
import { cn } from "../../lib/cn";

const SUGGESTED_PROMPTS = [
  "Show me NIFTY chart",
  "What are my positions?",
  "Market regime today",
  "Run a NIFTY straddle backtest",
  "IV rank for NIFTY",
  "Place a paper trade",
] as const;

export function ChatInterface() {
  const {
    messages,
    isLoading,
    input,
    handleSubmit,
    handleInputChange,
    sendMessage,
    stop,
  } = useKalamIQChat();

  const { isThinking } = useChatStore();
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, isThinking]);

  // Focus input on mount
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const isEmpty = messages.length === 0;

  return (
    <div className="flex flex-col h-full max-w-4xl mx-auto">
      {/* Messages area */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-6 space-y-4">
        {isEmpty && (
          <div className="flex flex-col items-center justify-center h-full">
            {/* Welcome card */}
            <div className="text-center">
              <div className="w-14 h-14 mx-auto rounded-2xl bg-linear-to-br from-nova-cyan to-nova-purple flex items-center justify-center text-void ai-glow-pulse mb-5">
                <MessageSquare size={26} className="text-void" />
              </div>
              <h1 className="text-3xl font-bold bg-linear-to-r from-nova-cyan via-nova-purple to-nova-blue bg-clip-text text-transparent">
                KalamIQ Nova
              </h1>
              <p className="mt-3 text-moonlight text-lg">
                What would you like to trade today?
              </p>
              <p className="mt-1 text-dim text-sm">
                Ask me anything — charts, positions, strategies, Greeks,
                backtests.
              </p>

              {/* Suggested prompts */}
              <div className="mt-7 flex gap-2.5 justify-center flex-wrap">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    onClick={() => sendMessage(prompt)}
                    className="px-4 py-2 rounded-lg border border-cosmic-border text-sm text-moonlight hover:text-star-white hover:border-nova-purple/30 hover:bg-stardust transition-all duration-150"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Message list */}
        {messages.map((message) => (
          <MessageBubble
            key={message.id}
            message={message}
            isStreaming={
              isLoading &&
              message.id === messages[messages.length - 1]?.id &&
              message.role === "assistant"
            }
          />
        ))}

        {/* Thinking indicator */}
        {isThinking && messages[messages.length - 1]?.role === "user" && (
          <ThinkingIndicator />
        )}
      </div>

      {/* Input bar */}
      <div className="border-t border-cosmic-border px-4 py-3 bg-nebula/50 backdrop-blur-sm">
        <form
          onSubmit={handleSubmit}
          className="flex items-end gap-3 max-w-4xl mx-auto"
        >
          <textarea
            ref={inputRef}
            value={input}
            onChange={handleInputChange}
            placeholder="Ask anything about markets, positions, strategies..."
            rows={1}
            className={cn(
              "flex-1 resize-none bg-stardust border border-cosmic-border rounded-xl px-4 py-3",
              "text-star-white placeholder:text-dim text-[15px]",
              "focus:outline-none focus:border-nova-purple/30 focus:ring-1 focus:ring-nova-purple/20",
              "transition-all duration-150"
            )}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSubmit(e as unknown as React.FormEvent);
              }
            }}
          />

          {isLoading ? (
            <Button
              type="button"
              onClick={stop}
              variant="ghost"
              size="icon"
              className="rounded-xl h-11 w-11 text-loss hover:text-loss/80"
            >
              <Square size={18} />
            </Button>
          ) : (
            <Button
              type="submit"
              disabled={!input.trim()}
              variant="ghost"
              size="icon"
              className="rounded-xl h-11 w-11 text-nova-cyan hover:text-nova-cyan/80 disabled:text-dim"
            >
              <Send size={18} />
            </Button>
          )}
        </form>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Verify frontend compiles**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npx tsc --noEmit 2>&1 | head -30
```

Expected: No new TypeScript errors

- [ ] **Step 4: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/components/chat/message-bubble.tsx apps/nova/src/components/chat/chat-interface.tsx
git commit -m "feat(nova): add message bubbles and chat interface with cosmic styling"
```

---

## Task 10: Frontend -- Tool Renderer (Inline Components in Chat)

**Files:**
- Create: `apps/nova/src/components/chat/tool-renderer.tsx`
- Create: `apps/nova/src/components/chat/trade-confirmation.tsx`
- Modify: `apps/nova/src/components/chat/message-bubble.tsx` (integrate ToolRenderer)

The ToolRenderer maps tool call results to live React components and renders them inline in the chat. When the AI calls `get_chart`, a real TradingChart renders inside the message. When it calls `place_order`, a confirmation card appears.

- [ ] **Step 1: Write tool-renderer.tsx**

Create `apps/nova/src/components/chat/tool-renderer.tsx`:
```tsx
/**
 * Tool Renderer — maps AI tool call results to live React components.
 *
 * When the AI calls a tool (e.g., get_chart), the backend returns:
 * { component: "TradingChart", result: { symbol: "NIFTY", ... } }
 *
 * This component renders the actual React component inline in the chat.
 * Charts stay live (WebSocket-connected) — they're not static images.
 *
 * Spec ref: Section 5 (Tool Rendering)
 */
import { lazy, Suspense } from "react";
import type { ToolResult } from "../../hooks/use-chat";

// Lazy-load heavy components to keep initial chat bundle small
const TradingChart = lazy(() =>
  import("../charts/trading-chart").then((m) => ({ default: m.TradingChart }))
);
const PositionTable = lazy(() =>
  import("../trading/position-table").then((m) => ({
    default: m.PositionTable,
  }))
);
const OrderBook = lazy(() =>
  import("../trading/order-book").then((m) => ({ default: m.OrderBook }))
);
const FundsBar = lazy(() =>
  import("../trading/funds-bar").then((m) => ({ default: m.FundsBar }))
);
const Watchlist = lazy(() =>
  import("../trading/watchlist").then((m) => ({ default: m.Watchlist }))
);

// Component registry — maps backend component names to React components
const COMPONENT_REGISTRY: Record<
  string,
  React.LazyExoticComponent<React.ComponentType<any>> | React.ComponentType<any>
> = {
  TradingChart,
  PositionTable,
  OrderBook,
  FundsBar,
  Watchlist,
  // Placeholder components for Phase 4+ features
  // OptionChain, PortfolioGreeks, IVSurface, ScreenerGrid,
  // PayoffDiagram, RegimeGauge, StrategyCard
};

interface ToolRendererProps {
  toolResult: ToolResult;
  onConfirm?: (toolResult: ToolResult) => void;
  onReject?: (toolResult: ToolResult) => void;
}

export function ToolRenderer({
  toolResult,
  onConfirm,
  onReject,
}: ToolRendererProps) {
  const { component, result, requiresConfirmation, toolName } = toolResult;

  // Trade confirmation card
  if (requiresConfirmation) {
    const TradeConfirmation = lazy(() =>
      import("./trade-confirmation").then((m) => ({
        default: m.TradeConfirmation,
      }))
    );
    return (
      <Suspense fallback={<ToolSkeleton />}>
        <TradeConfirmation
          toolResult={toolResult}
          onConfirm={() => onConfirm?.(toolResult)}
          onReject={() => onReject?.(toolResult)}
        />
      </Suspense>
    );
  }

  // No component mapping — render raw data as formatted JSON
  if (!component || !COMPONENT_REGISTRY[component]) {
    return <RawToolResult toolName={toolName} result={result} />;
  }

  const Component = COMPONENT_REGISTRY[component];
  const props = result.data || result;

  return (
    <div className="mt-3 rounded-lg border border-cosmic-border overflow-hidden">
      <Suspense fallback={<ToolSkeleton />}>
        <Component {...props} />
      </Suspense>
    </div>
  );
}

function ToolSkeleton() {
  return (
    <div className="h-48 rounded-lg bg-stardust animate-pulse flex items-center justify-center">
      <span className="text-dim text-sm">Loading component...</span>
    </div>
  );
}

function RawToolResult({
  toolName,
  result,
}: {
  toolName: string;
  result: Record<string, unknown>;
}) {
  const data = result.data || result;
  const message = (data as Record<string, unknown>).message;

  if (message && typeof message === "string") {
    return (
      <div className="mt-2 px-3 py-2 rounded-lg bg-stardust/50 border border-cosmic-border text-sm text-moonlight">
        {message}
      </div>
    );
  }

  return (
    <div className="mt-2 px-3 py-2 rounded-lg bg-stardust/50 border border-cosmic-border">
      <div className="text-xs text-dim mb-1 font-mono">{toolName}</div>
      <pre className="text-xs text-moonlight overflow-x-auto font-mono">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
```

- [ ] **Step 2: Write trade-confirmation.tsx**

Create `apps/nova/src/components/chat/trade-confirmation.tsx`:
```tsx
/**
 * Trade confirmation card — shown when the AI calls a trade tool.
 *
 * Displays order details and Approve / Modify / Reject buttons.
 * In full-auto mode, this is skipped (within guardrails).
 *
 * Spec ref: Section 5 (Trust & Transparency — trade confirmation)
 */
import { motion } from "motion/react";
import { Check, X, Edit3, AlertTriangle } from "lucide-react";
import { Button } from "../ui/button";
import type { ToolResult } from "../../hooks/use-chat";

interface TradeConfirmationProps {
  toolResult: ToolResult;
  onConfirm: () => void;
  onReject: () => void;
}

export function TradeConfirmation({
  toolResult,
  onConfirm,
  onReject,
}: TradeConfirmationProps) {
  const details = toolResult.result.order_details as Record<string, unknown>;
  const toolName = toolResult.toolName;

  const isDestructive =
    toolName === "kill_switch" || toolName === "close_all_positions";

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      className="mt-3 rounded-xl border border-supernova/30 bg-stardust/80 p-4"
    >
      {/* Header */}
      <div className="flex items-center gap-2 mb-3">
        <AlertTriangle
          size={16}
          className={isDestructive ? "text-loss" : "text-supernova"}
        />
        <span className="text-sm font-medium text-star-white">
          {isDestructive ? "Confirm Dangerous Action" : "Confirm Order"}
        </span>
      </div>

      {/* Order details */}
      <div className="grid grid-cols-2 gap-2 text-sm mb-4">
        {details.symbol && (
          <Detail label="Symbol" value={String(details.symbol)} />
        )}
        {details.side && (
          <Detail
            label="Side"
            value={String(details.side)}
            className={
              details.side === "BUY" ? "text-profit" : "text-loss"
            }
          />
        )}
        {details.quantity && (
          <Detail label="Qty" value={String(details.quantity)} />
        )}
        {details.order_type && (
          <Detail label="Type" value={String(details.order_type)} />
        )}
        {details.price && Number(details.price) > 0 && (
          <Detail label="Price" value={String(details.price)} />
        )}
      </div>

      {/* Action buttons */}
      <div className="flex gap-2">
        <Button
          onClick={onConfirm}
          size="sm"
          className={
            isDestructive
              ? "bg-loss/20 text-loss hover:bg-loss/30 border border-loss/30"
              : "bg-profit/20 text-profit hover:bg-profit/30 border border-profit/30"
          }
        >
          <Check size={14} className="mr-1" />
          {isDestructive ? "Confirm" : "Approve"}
        </Button>
        <Button
          onClick={onReject}
          size="sm"
          variant="ghost"
          className="text-moonlight hover:text-star-white"
        >
          <X size={14} className="mr-1" />
          Reject
        </Button>
      </div>
    </motion.div>
  );
}

function Detail({
  label,
  value,
  className = "text-star-white",
}: {
  label: string;
  value: string;
  className?: string;
}) {
  return (
    <div>
      <span className="text-dim">{label}: </span>
      <span className={className}>{value}</span>
    </div>
  );
}
```

- [ ] **Step 3: Update message-bubble.tsx to integrate ToolRenderer**

Edit `apps/nova/src/components/chat/message-bubble.tsx` — add a `toolResults` prop and render ToolRenderer for each tool result within the bubble.

Add import:
```typescript
import { ToolRenderer } from "./tool-renderer";
import type { ToolResult } from "../../hooks/use-chat";
```

Add to MessageBubbleProps:
```typescript
  toolResults?: ToolResult[];
  onToolConfirm?: (toolResult: ToolResult) => void;
  onToolReject?: (toolResult: ToolResult) => void;
```

After the `{children}` render, add:
```tsx
        {/* Tool results rendered inline */}
        {toolResults?.map((tr) => (
          <ToolRenderer
            key={tr.toolCallId}
            toolResult={tr}
            onConfirm={onToolConfirm}
            onReject={onToolReject}
          />
        ))}
```

- [ ] **Step 4: Update chat-interface.tsx to pass tool results to message bubbles**

Edit `apps/nova/src/components/chat/chat-interface.tsx` — pass `toolResults` from the `useKalamIQChat` hook to the appropriate `MessageBubble`.

- [ ] **Step 5: Verify frontend compiles**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npx tsc --noEmit 2>&1 | head -30
```

Expected: No new TypeScript errors

- [ ] **Step 6: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/components/chat/tool-renderer.tsx apps/nova/src/components/chat/trade-confirmation.tsx apps/nova/src/components/chat/message-bubble.tsx apps/nova/src/components/chat/chat-interface.tsx
git commit -m "feat(nova): add tool renderer with inline components and trade confirmation"
```

---

## Task 11: Frontend -- Trust Layer (Confidence, Reasoning, Model Indicator)

**Files:**
- Create: `apps/nova/src/components/chat/confidence-meter.tsx`
- Create: `apps/nova/src/components/chat/reasoning-chain.tsx`
- Create: `apps/nova/src/components/chat/model-picker.tsx`
- Modify: `apps/nova/src/components/chat/message-bubble.tsx` (add trust metadata footer)

Per spec Section 5 (Trust & Transparency), every AI response shows:
- Confidence score (0-100%) with visual meter
- Model used (Claude / Qwen3 / OpenClaw) as a badge
- Expandable reasoning chain ("Why?")
- Data sources used

- [ ] **Step 1: Write confidence-meter.tsx**

Create `apps/nova/src/components/chat/confidence-meter.tsx`:
```tsx
/**
 * Confidence meter — visual trust score display.
 *
 * Shows a 0-100% confidence bar with color coding:
 * - 80-100%: Green (high confidence)
 * - 50-79%: Yellow (moderate)
 * - 0-49%: Red (low confidence)
 *
 * Spec ref: Section 5 (Trust & Transparency)
 */
import { cn } from "../../lib/cn";

interface ConfidenceMeterProps {
  confidence: number; // 0-100
  compact?: boolean;
}

export function ConfidenceMeter({
  confidence,
  compact = false,
}: ConfidenceMeterProps) {
  const clampedConfidence = Math.max(0, Math.min(100, confidence));

  const color =
    clampedConfidence >= 80
      ? "bg-profit"
      : clampedConfidence >= 50
        ? "bg-supernova"
        : "bg-loss";

  const textColor =
    clampedConfidence >= 80
      ? "text-profit"
      : clampedConfidence >= 50
        ? "text-supernova"
        : "text-loss";

  if (compact) {
    return (
      <span className={cn("text-xs font-mono", textColor)}>
        {clampedConfidence}%
      </span>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 bg-stardust rounded-full overflow-hidden max-w-[60px]">
        <div
          className={cn("h-full rounded-full transition-all duration-500", color)}
          style={{ width: `${clampedConfidence}%` }}
        />
      </div>
      <span className={cn("text-xs font-mono", textColor)}>
        {clampedConfidence}%
      </span>
    </div>
  );
}
```

- [ ] **Step 2: Write reasoning-chain.tsx**

Create `apps/nova/src/components/chat/reasoning-chain.tsx`:
```tsx
/**
 * Reasoning chain — expandable "Why?" section.
 *
 * Shows the AI's step-by-step logic behind a response or recommendation.
 * Collapsed by default, expands on click.
 *
 * Spec ref: Section 5 (Trust & Transparency — reasoning chain)
 */
import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { ChevronDown, Brain } from "lucide-react";
import { cn } from "../../lib/cn";

interface ReasoningChainProps {
  reasoning: string;
  dataSources?: string[];
}

export function ReasoningChain({
  reasoning,
  dataSources,
}: ReasoningChainProps) {
  const [isOpen, setIsOpen] = useState(false);

  if (!reasoning) return null;

  return (
    <div className="mt-2 border-t border-cosmic-border/50 pt-2">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-1.5 text-xs text-dim hover:text-moonlight transition-colors"
      >
        <Brain size={12} />
        <span>Why?</span>
        <ChevronDown
          size={12}
          className={cn(
            "transition-transform duration-200",
            isOpen && "rotate-180"
          )}
        />
      </button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="mt-2 text-xs text-moonlight leading-relaxed space-y-1">
              {reasoning.split("\n").map((line, i) => (
                <p key={i}>{line}</p>
              ))}
            </div>

            {dataSources && dataSources.length > 0 && (
              <div className="mt-2 flex gap-1.5 flex-wrap">
                <span className="text-xs text-dim">Sources:</span>
                {dataSources.map((source) => (
                  <span
                    key={source}
                    className="text-xs px-1.5 py-0.5 rounded bg-stardust text-dim border border-cosmic-border"
                  >
                    {source}
                  </span>
                ))}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
```

- [ ] **Step 3: Write model-picker.tsx**

Create `apps/nova/src/components/chat/model-picker.tsx`:
```tsx
/**
 * Model picker — provider selector for the chat.
 *
 * Allows user to choose: Auto / Claude / Local (LM Studio) / OpenClaw.
 * Displayed in the chat header or input bar area.
 *
 * Spec ref: Section 16 M1 (user-selectable model picker)
 */
import { Cpu, Cloud, Bot, Sparkles } from "lucide-react";
import { useChatStore, type LLMProvider } from "../../stores/chat-store";
import { cn } from "../../lib/cn";

const PROVIDERS: Array<{
  id: LLMProvider;
  label: string;
  icon: React.ElementType;
  description: string;
}> = [
  {
    id: "auto",
    label: "Auto",
    icon: Sparkles,
    description: "Intelligent routing",
  },
  {
    id: "claude",
    label: "Claude",
    icon: Cloud,
    description: "Best reasoning",
  },
  {
    id: "lmstudio",
    label: "Local",
    icon: Cpu,
    description: "Fast, private",
  },
  {
    id: "openclaw",
    label: "OpenClaw",
    icon: Bot,
    description: "Agent tasks",
  },
];

export function ModelPicker() {
  const { selectedProvider, setProvider } = useChatStore();

  return (
    <div className="flex items-center gap-1">
      {PROVIDERS.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          onClick={() => setProvider(id)}
          title={label}
          className={cn(
            "flex items-center gap-1 px-2 py-1 rounded-md text-xs transition-all duration-150",
            selectedProvider === id
              ? "bg-nova-purple/20 text-nova-purple border border-nova-purple/30"
              : "text-dim hover:text-moonlight hover:bg-stardust"
          )}
        >
          <Icon size={12} />
          <span>{label}</span>
        </button>
      ))}
    </div>
  );
}

/**
 * Model badge — shows which provider responded, inline in message metadata.
 */
export function ModelBadge({ provider }: { provider: string }) {
  const config = PROVIDERS.find((p) => p.id === provider);
  const Icon = config?.icon || Cloud;
  const label = config?.label || provider;

  return (
    <span className="inline-flex items-center gap-1 text-xs text-dim">
      <Icon size={10} />
      <span>{label}</span>
    </span>
  );
}
```

- [ ] **Step 4: Add trust metadata footer to message-bubble.tsx**

Edit `apps/nova/src/components/chat/message-bubble.tsx` — add a metadata footer to AI messages showing confidence, model badge, and reasoning chain.

Import the new components:
```typescript
import { ConfidenceMeter } from "./confidence-meter";
import { ReasoningChain } from "./reasoning-chain";
import { ModelBadge } from "./model-picker";
```

Add a `metadata` prop to MessageBubbleProps:
```typescript
  metadata?: {
    provider?: string;
    confidence?: number;
    reasoning?: string;
    latencyMs?: number;
    inputTokens?: number;
    outputTokens?: number;
  };
```

After the tool results render, add for AI messages:
```tsx
        {/* Trust metadata footer (AI messages only) */}
        {!isUser && metadata && (
          <div className="mt-3 flex items-center gap-3 text-xs text-dim">
            {metadata.provider && <ModelBadge provider={metadata.provider} />}
            {metadata.confidence != null && metadata.confidence > 0 && (
              <ConfidenceMeter confidence={metadata.confidence} compact />
            )}
            {metadata.latencyMs != null && (
              <span className="font-mono">{metadata.latencyMs}ms</span>
            )}
            {metadata.reasoning && (
              <ReasoningChain reasoning={metadata.reasoning} />
            )}
          </div>
        )}
```

- [ ] **Step 5: Integrate ModelPicker into chat-interface.tsx**

Edit `apps/nova/src/components/chat/chat-interface.tsx` — add the ModelPicker to the input bar area:

Import:
```typescript
import { ModelPicker } from "./model-picker";
```

Add above the form in the input bar:
```tsx
        <div className="flex items-center justify-between mb-2">
          <ModelPicker />
          {useChatStore.getState().lastMetadata && (
            <span className="text-xs text-dim font-mono">
              {useChatStore.getState().lastMetadata?.outputTokens} tokens ·{" "}
              {useChatStore.getState().lastMetadata?.latencyMs}ms
            </span>
          )}
        </div>
```

- [ ] **Step 6: Verify frontend compiles**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npx tsc --noEmit 2>&1 | head -30
```

Expected: No new TypeScript errors

- [ ] **Step 7: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/components/chat/confidence-meter.tsx apps/nova/src/components/chat/reasoning-chain.tsx apps/nova/src/components/chat/model-picker.tsx apps/nova/src/components/chat/message-bubble.tsx apps/nova/src/components/chat/chat-interface.tsx
git commit -m "feat(nova): add trust layer — confidence meter, reasoning chain, model picker"
```

---

## Task 12: Frontend -- Thinking Indicator (Orbiting Dots with Aurora Gradient)

**Files:**
- Create: `apps/nova/src/components/chat/thinking-indicator.tsx`

Per spec Section 4 (Micro-animations): "AI thinking — Orbiting dots with aurora gradient trail." Three dots orbit in a circle with the aurora gradient (cyan -> purple -> blue), shown while waiting for the AI response.

- [ ] **Step 1: Write thinking-indicator.tsx**

Create `apps/nova/src/components/chat/thinking-indicator.tsx`:
```tsx
/**
 * AI thinking indicator — orbiting dots with aurora gradient.
 *
 * Three dots orbit in a circle while the AI is processing.
 * Uses CSS animations for performance (no JS animation loop).
 * Respects prefers-reduced-motion.
 *
 * Spec ref: Section 4 (AI thinking micro-animation)
 */
import { motion } from "motion/react";
import { Bot } from "lucide-react";

export function ThinkingIndicator() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="flex gap-3 mr-auto max-w-[85%]"
    >
      {/* AI avatar */}
      <div className="flex-shrink-0 w-8 h-8 rounded-lg bg-linear-to-br from-nova-cyan to-nova-purple flex items-center justify-center ai-glow-pulse">
        <Bot size={16} className="text-void" />
      </div>

      {/* Orbiting dots container */}
      <div className="rounded-xl px-4 py-3 bg-nebula/80 border border-nova-purple/10">
        <div className="flex items-center gap-1.5">
          <OrbitingDots />
          <span className="text-xs text-dim ml-2">Thinking...</span>
        </div>
      </div>
    </motion.div>
  );
}

function OrbitingDots() {
  return (
    <div className="relative w-6 h-6">
      {[0, 1, 2].map((i) => (
        <motion.div
          key={i}
          className="absolute w-1.5 h-1.5 rounded-full"
          style={{
            background:
              i === 0
                ? "var(--nova-cyan)"
                : i === 1
                  ? "var(--nova-purple)"
                  : "var(--nova-blue)",
            top: "50%",
            left: "50%",
            marginTop: "-3px",
            marginLeft: "-3px",
          }}
          animate={{
            x: [
              Math.cos((i * 2 * Math.PI) / 3) * 8,
              Math.cos((i * 2 * Math.PI) / 3 + (2 * Math.PI) / 3) * 8,
              Math.cos((i * 2 * Math.PI) / 3 + (4 * Math.PI) / 3) * 8,
              Math.cos((i * 2 * Math.PI) / 3) * 8,
            ],
            y: [
              Math.sin((i * 2 * Math.PI) / 3) * 8,
              Math.sin((i * 2 * Math.PI) / 3 + (2 * Math.PI) / 3) * 8,
              Math.sin((i * 2 * Math.PI) / 3 + (4 * Math.PI) / 3) * 8,
              Math.sin((i * 2 * Math.PI) / 3) * 8,
            ],
            scale: [1, 1.2, 1, 0.8, 1],
          }}
          transition={{
            duration: 1.5,
            repeat: Infinity,
            ease: "linear",
          }}
        />
      ))}
    </div>
  );
}
```

- [ ] **Step 2: Verify the import in chat-interface.tsx already exists**

The import `import { ThinkingIndicator } from "./thinking-indicator"` was already added in Task 9. Verify it is present.

- [ ] **Step 3: Verify frontend compiles**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npx tsc --noEmit 2>&1 | head -30
```

Expected: No new TypeScript errors

- [ ] **Step 4: Visual verification**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova && npm run dev &
sleep 3
echo "Open http://localhost:5173/chat and verify:"
echo "1. Welcome screen with suggested prompts renders"
echo "2. Clicking a prompt sends a message"
echo "3. Thinking indicator appears with orbiting dots"
echo "4. Model picker shows Auto/Claude/Local/OpenClaw"
echo "5. Messages render with cosmic styling"
kill %1 2>/dev/null
```

- [ ] **Step 5: Commit**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add apps/nova/src/components/chat/thinking-indicator.tsx
git commit -m "feat(nova): add thinking indicator with orbiting aurora dots animation"
```

---

## Integration Verification

After all 12 tasks are complete, verify the full stack works end-to-end:

- [ ] **Step 1: Run all backend tests**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
python -m pytest tests/api/ -v --tb=short
```

Expected: ALL PASS

- [ ] **Step 2: Run frontend type check**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ/apps/nova
npx tsc --noEmit
```

Expected: No errors

- [ ] **Step 3: Full stack smoke test**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
# Start backend
python -m uvicorn api.main:app --port 8080 &
sleep 2
# Start frontend
cd apps/nova && npm run dev &
sleep 3

echo "Manual verification checklist:"
echo "1. http://localhost:5173/chat loads the chat page"
echo "2. Welcome screen shows suggested prompts"
echo "3. Model picker visible with 4 options"
echo "4. Typing a message and sending triggers SSE stream"
echo "5. AI response renders in a message bubble"
echo "6. Thinking indicator shows while AI is processing"
echo "7. If Claude API key is set, full conversation works"
echo "8. If not, fallback notice appears"

kill %1 %2 2>/dev/null
```

- [ ] **Step 4: Final commit — Phase 3 complete**

```bash
cd /Users/navaneesh/Documents/GitHub/KalamIQ
git add -A
git commit -m "feat: Phase 3 complete — AI Chat system with multi-provider LLM, tool execution, and cosmic UI"
```
