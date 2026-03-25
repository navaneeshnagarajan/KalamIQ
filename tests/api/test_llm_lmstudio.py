from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from api.services.llm.lmstudio import LMStudioConfig, LMStudioProvider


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

    class MockStream:
        def __aiter__(self):
            return self

        async def __anext__(self):
            if not hasattr(self, "_items"):
                self._items = iter([mock_chunk, mock_done])
            try:
                return next(self._items)
            except StopIteration:
                raise StopAsyncIteration

    with patch.object(provider._client.chat.completions, "create", new_callable=AsyncMock, return_value=MockStream()):
        chunks = []
        async for chunk in provider.stream(
            messages=[{"role": "user", "content": "NIFTY price?"}],
            system_prompt="Trading bot.",
        ):
            chunks.append(chunk)

        text_chunks = [c for c in chunks if c["type"] == "text"]
        assert len(text_chunks) >= 1
        assert "NIFTY" in text_chunks[0]["text"]
