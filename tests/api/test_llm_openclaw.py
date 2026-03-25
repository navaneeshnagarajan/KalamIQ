import pytest

from api.services.llm.openclaw import OpenClawConfig, OpenClawProvider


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
