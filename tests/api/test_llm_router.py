import pytest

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
    router = LLMRouter(
        LLMRouterConfig(
            anthropic_api_key="",  # Claude unavailable
            lmstudio_base_url="http://127.0.0.1:1234/v1",
        )
    )
    provider = router.select_provider(user_choice="claude")
    # Claude has no key — should fall back to first available provider
    assert provider is not None
    assert provider.name != "claude"


@pytest.mark.asyncio
async def test_router_returns_none_when_all_unavailable():
    router = LLMRouter(
        LLMRouterConfig(
            anthropic_api_key="",
            openai_api_key="",
            gemini_api_key="",
            grok_api_key="",
            lmstudio_base_url="",
            ollama_base_url="",
            openclaw_base_url="",
            nemoclaw_base_url="",
        )
    )
    provider = router.select_provider(user_choice="claude")
    assert provider is None


@pytest.mark.asyncio
async def test_router_auto_defaults_to_claude():
    router = LLMRouter(LLMRouterConfig(anthropic_api_key="sk-test"))
    provider = router.select_provider(user_choice="auto")
    assert provider.name == "claude"


@pytest.mark.asyncio
async def test_router_all_8_providers_registered():
    """Router must register all 8 providers."""
    router = LLMRouter(LLMRouterConfig(anthropic_api_key="sk-test"))
    expected = {"claude", "openai", "gemini", "grok", "lmstudio", "ollama", "openclaw", "nemoclaw"}
    assert set(router._providers.keys()) == expected


@pytest.mark.asyncio
async def test_router_openai_requires_api_key():
    """OpenAI provider should be unavailable when api_key is empty."""
    router = LLMRouter(LLMRouterConfig(openai_api_key=""))
    assert router._is_available("openai") is False


@pytest.mark.asyncio
async def test_router_openai_available_with_key():
    router = LLMRouter(LLMRouterConfig(openai_api_key="sk-openai-test"))
    assert router._is_available("openai") is True


@pytest.mark.asyncio
async def test_router_grok_requires_api_key():
    router = LLMRouter(LLMRouterConfig(grok_api_key=""))
    assert router._is_available("grok") is False


@pytest.mark.asyncio
async def test_router_grok_available_with_key():
    router = LLMRouter(LLMRouterConfig(grok_api_key="xai-test"))
    assert router._is_available("grok") is True


@pytest.mark.asyncio
async def test_router_lmstudio_available_without_key():
    router = LLMRouter(LLMRouterConfig(lmstudio_base_url="http://127.0.0.1:1234/v1"))
    assert router._is_available("lmstudio") is True


@pytest.mark.asyncio
async def test_router_ollama_provider():
    router = LLMRouter(LLMRouterConfig(ollama_base_url="http://127.0.0.1:11434/v1"))
    p = router.select_provider(user_choice="ollama")
    assert p is not None
    assert p.name == "ollama"


@pytest.mark.asyncio
async def test_router_nemoclaw_unavailable_when_no_url():
    router = LLMRouter(LLMRouterConfig(nemoclaw_base_url=""))
    assert router._is_available("nemoclaw") is False


@pytest.mark.asyncio
async def test_router_stream_with_fallback():
    """Test that stream() falls back on provider failure."""
    router = LLMRouter(
        LLMRouterConfig(
            anthropic_api_key="sk-test",
            lmstudio_base_url="http://127.0.0.1:1234/v1",
        )
    )

    async def failing_stream(*args, **kwargs):
        raise ConnectionError("Claude API down")
        yield  # make it a generator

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
