"""Tests for the generic OpenAI-compatible provider."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from api.services.llm.openai_compat import OpenAICompatConfig, OpenAICompatProvider


@pytest.mark.asyncio
async def test_provider_uses_given_name():
    config = OpenAICompatConfig(
        base_url="http://127.0.0.1:1234/v1",
        provider_name="lmstudio",
    )
    p = OpenAICompatProvider(config)
    assert p.name == "lmstudio"


@pytest.mark.asyncio
async def test_provider_available_when_base_url_set():
    config = OpenAICompatConfig(base_url="http://127.0.0.1:1234/v1")
    p = OpenAICompatProvider(config)
    assert p.is_available() is True


@pytest.mark.asyncio
async def test_provider_unavailable_when_no_base_url():
    config = OpenAICompatConfig(base_url="")
    p = OpenAICompatProvider(config)
    assert p.is_available() is False


@pytest.mark.asyncio
async def test_formats_system_prompt_first():
    config = OpenAICompatConfig(base_url="http://127.0.0.1:1234/v1")
    p = OpenAICompatProvider(config)
    msgs = [{"role": "user", "content": "hello"}]
    result = p._format_messages(msgs, system_prompt="You are a bot.")
    assert result[0]["role"] == "system"
    assert result[0]["content"] == "You are a bot."
    assert result[1]["role"] == "user"


@pytest.mark.asyncio
async def test_stream_yields_text():
    config = OpenAICompatConfig(base_url="http://127.0.0.1:1234/v1", provider_name="lmstudio")
    p = OpenAICompatProvider(config)

    mock_chunk = MagicMock()
    mock_chunk.choices = [MagicMock()]
    mock_chunk.choices[0].delta = MagicMock(content="Hello world", tool_calls=None)
    mock_chunk.choices[0].finish_reason = None

    mock_done = MagicMock()
    mock_done.choices = [MagicMock()]
    mock_done.choices[0].delta = MagicMock(content=None, tool_calls=None)
    mock_done.choices[0].finish_reason = "stop"
    mock_done.usage = None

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

    with patch.object(p._client.chat.completions, "create", new_callable=AsyncMock, return_value=MockStream()):
        chunks = []
        async for c in p.stream(messages=[{"role": "user", "content": "hi"}]):
            chunks.append(c)
        text = [c for c in chunks if c["type"] == "text"]
        assert text[0]["text"] == "Hello world"
        done = [c for c in chunks if c["type"] == "done"]
        assert len(done) == 1


@pytest.mark.asyncio
async def test_multiple_provider_names_from_same_class():
    """Verify the same class can represent openai, grok, ollama, etc."""
    for name in ["openai", "grok", "ollama", "openclaw", "nemoclaw"]:
        config = OpenAICompatConfig(
            base_url="http://example.com/v1",
            provider_name=name,
        )
        p = OpenAICompatProvider(config)
        assert p.name == name
