"""Tests for the Google Gemini provider."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from api.services.llm.gemini import GeminiConfig, GeminiProvider


@pytest.mark.asyncio
async def test_gemini_provider_init():
    config = GeminiConfig(api_key="test-key", model="gemini-2.0-flash")
    p = GeminiProvider(config)
    assert p.name == "gemini"
    assert p.config.model == "gemini-2.0-flash"


@pytest.mark.asyncio
async def test_gemini_available_with_key():
    config = GeminiConfig(api_key="AIza-test")
    p = GeminiProvider(config)
    assert p.is_available() is True


@pytest.mark.asyncio
async def test_gemini_unavailable_without_key():
    config = GeminiConfig(api_key="")
    p = GeminiProvider(config)
    assert p.is_available() is False


@pytest.mark.asyncio
async def test_gemini_formats_messages():
    config = GeminiConfig(api_key="test")
    p = GeminiProvider(config)
    messages = [
        {"role": "user", "content": "What is NIFTY?"},
        {"role": "assistant", "content": "NIFTY is at 24850."},
        {"role": "user", "content": "Show chart"},
    ]
    contents = p._format_contents(messages)
    assert len(contents) == 3
    assert contents[0].role == "user"
    assert contents[1].role == "model"  # assistant → model
    assert contents[2].role == "user"


@pytest.mark.asyncio
async def test_gemini_skips_system_in_contents():
    """System messages should not appear in contents (handled via system_instruction)."""
    config = GeminiConfig(api_key="test")
    p = GeminiProvider(config)
    messages = [
        {"role": "system", "content": "You are a trading bot."},
        {"role": "user", "content": "Hello"},
    ]
    contents = p._format_contents(messages)
    assert len(contents) == 1
    assert contents[0].role == "user"


@pytest.mark.asyncio
async def test_gemini_unavailable_returns_error_chunk():
    """When api_key is empty, stream() yields an error chunk instead of raising."""
    config = GeminiConfig(api_key="")
    p = GeminiProvider(config)
    chunks = []
    async for c in p.stream(messages=[{"role": "user", "content": "hi"}]):
        chunks.append(c)
    assert chunks[0]["type"] == "error"
    assert "key" in chunks[0]["message"].lower()


@pytest.mark.asyncio
async def test_gemini_stream_yields_text():
    """Mocked Gemini stream should yield text chunks."""
    config = GeminiConfig(api_key="test-key")
    p = GeminiProvider(config)

    mock_chunk = MagicMock()
    mock_chunk.text = "NIFTY is bullish"
    mock_chunk.candidates = []
    mock_chunk.usage_metadata = None

    mock_final = MagicMock()
    mock_final.text = None
    mock_final.candidates = []
    mock_final.usage_metadata = MagicMock()
    mock_final.usage_metadata.prompt_token_count = 10
    mock_final.usage_metadata.candidates_token_count = 5

    async def mock_stream_gen(*args, **kwargs):
        for item in [mock_chunk, mock_final]:
            yield item

    with patch.object(
        p._client.aio.models, "generate_content_stream", new_callable=AsyncMock, return_value=mock_stream_gen()
    ):
        chunks = []
        async for c in p.stream(messages=[{"role": "user", "content": "NIFTY?"}]):
            chunks.append(c)

    text_chunks = [c for c in chunks if c["type"] == "text"]
    assert len(text_chunks) >= 1
    assert text_chunks[0]["text"] == "NIFTY is bullish"
    done_chunks = [c for c in chunks if c["type"] == "done"]
    assert len(done_chunks) == 1
