"""
Tests for LLM auto-router (Phase 6 Task 17).
"""

from unittest.mock import AsyncMock, patch

import pytest

from api.services.llm.router import LLMRouter, LLMRouterConfig, classify_query

# ================================================================
# classify_query tests
# ================================================================


def test_simple_lookup_routes_to_lmstudio():
    result = classify_query("What is the price of NIFTY?")
    assert result == "lmstudio"


def test_simple_lookup_chart():
    result = classify_query("Show me the chart for BANKNIFTY")
    assert result == "lmstudio"


def test_simple_lookup_positions():
    result = classify_query("What are my positions?")
    assert result == "lmstudio"


def test_rag_query_straddle():
    result = classify_query("Explain the straddle strategy in detail")
    assert result == "rag_then_llm"


def test_rag_query_sebi():
    result = classify_query("What are the SEBI regulations for algo trading?")
    assert result == "rag_then_llm"


def test_complex_query_routes_to_claude():
    result = classify_query("Should I add to my position given current Greeks and market regime?")
    assert result == "claude"


def test_default_routes_to_claude():
    result = classify_query("Some completely unrelated random text xyz abc 123")
    assert result == "claude"


def test_rag_query_iv():
    result = classify_query("Explain implied volatility and how it affects options pricing")
    assert result == "rag_then_llm"


# ================================================================
# select_provider with auto-router
# ================================================================


def _make_router() -> LLMRouter:
    cfg = LLMRouterConfig(
        anthropic_api_key="test-key",
        lmstudio_base_url="http://127.0.0.1:1234/v1",
        lmstudio_model="qwen3-8b",
    )
    router = LLMRouter(cfg)

    # Mock availability
    for name, provider in router._providers.items():
        provider.is_available = lambda: True

    return router


def test_user_override_respected():
    """If user selects 'lmstudio', always use lmstudio regardless of query complexity."""
    router = _make_router()
    # Complex query but user forces lmstudio
    provider = router.select_provider("lmstudio", message="Should I close my straddle now?")
    assert provider is not None
    # Should be lmstudio provider
    assert router._providers["lmstudio"] is provider


@pytest.mark.asyncio
async def test_router_stats_incremented():
    """Redis counter incremented on auto-classification."""
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock()
    mock_redis.expire = AsyncMock()

    with patch("api.core.redis.get_redis", new=AsyncMock(return_value=mock_redis)):
        from api.services.llm.router import _increment_router_stat

        await _increment_router_stat("lmstudio")
        mock_redis.incr.assert_called_once()
        mock_redis.expire.assert_called_once()
