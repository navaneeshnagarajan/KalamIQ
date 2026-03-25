from unittest.mock import MagicMock, patch

import pytest

from api.services.llm.claude import ClaudeConfig, ClaudeProvider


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

    def mock_stream(*args, **kwargs):
        class MockStream:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            def __aiter__(self):
                return self

            async def __anext__(self):
                if not hasattr(self, "_events"):
                    self._events = iter([mock_event_usage, mock_event_text, mock_event_stop])
                try:
                    return next(self._events)
                except StopIteration:
                    raise StopAsyncIteration

        return MockStream()

    with patch.object(provider._client.messages, "stream", side_effect=mock_stream):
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

    mock_content_block = MagicMock()
    mock_content_block.type = "tool_use"
    mock_content_block.id = "toolu_123"
    mock_content_block.name = "get_quote"
    mock_tool_start = MagicMock()
    mock_tool_start.type = "content_block_start"
    mock_tool_start.content_block = mock_content_block

    mock_tool_delta = MagicMock()
    mock_tool_delta.type = "content_block_delta"
    mock_tool_delta.delta = MagicMock(type="input_json_delta", partial_json='{"symbol": "NIFTY"}')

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

    def mock_stream(*args, **kwargs):
        class MockStream:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            def __aiter__(self):
                return self

            async def __anext__(self):
                if not hasattr(self, "_events"):
                    self._events = iter(
                        [
                            mock_msg_start,
                            mock_tool_start,
                            mock_tool_delta,
                            mock_tool_stop,
                            mock_msg_stop,
                        ]
                    )
                try:
                    return next(self._events)
                except StopIteration:
                    raise StopAsyncIteration

        return MockStream()

    tools = [
        {
            "name": "get_quote",
            "description": "Get a quote",
            "input_schema": {"type": "object", "properties": {"symbol": {"type": "string"}}},
        }
    ]

    with patch.object(provider._client.messages, "stream", side_effect=mock_stream):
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
