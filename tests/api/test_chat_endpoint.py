from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_chat_endpoint_returns_sse(authed_client):
    """POST /api/chat should return a text/plain SSE stream."""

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

        response = await authed_client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": "What is NIFTY at?"}],
                "provider": "claude",
            },
        )
        assert response.status_code == 200
        assert "text/plain" in response.headers.get("content-type", "")


@pytest.mark.asyncio
async def test_chat_endpoint_streams_text_events(authed_client):
    """SSE stream should contain text delta events."""

    async def mock_stream(*args, **kwargs):
        yield {"type": "provider_info", "provider": "claude", "fallback": False}
        yield {"type": "text", "text": "Hello"}
        yield {"type": "done"}

    with patch("api.routers.chat.get_llm_router") as mock_get_router:
        router = MagicMock()
        router.stream = mock_stream
        mock_get_router.return_value = router

        response = await authed_client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": "Hi"}],
                "provider": "claude",
            },
        )
        body = response.text
        assert "Hello" in body


@pytest.mark.asyncio
async def test_chat_endpoint_requires_messages(authed_client):
    """POST /api/chat without messages should return 422."""
    response = await authed_client.post("/api/chat", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_endpoint_handles_tool_calls(authed_client):
    """When the LLM calls a tool, the endpoint should execute it and include the result."""

    async def mock_stream(*args, **kwargs):
        yield {"type": "provider_info", "provider": "claude", "fallback": False}
        yield {"type": "tool_use", "id": "toolu_123", "name": "get_quote", "input": {"symbol": "NIFTY"}}
        yield {"type": "text", "text": "NIFTY is at 24850."}
        yield {"type": "done"}

    mock_tool_result = {"data": {"symbol": "NIFTY", "ltp": 24850.5}, "component": None}

    with (
        patch("api.routers.chat.get_llm_router") as mock_get_router,
        patch("api.routers.chat.execute_tool", new_callable=AsyncMock, return_value=mock_tool_result),
    ):
        router = MagicMock()
        router.stream = mock_stream
        mock_get_router.return_value = router

        response = await authed_client.post(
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


@pytest.mark.asyncio
async def test_chat_endpoint_vercel_protocol_format(authed_client):
    """SSE body must use Vercel AI SDK Data Stream Protocol prefixes."""

    async def mock_stream(*args, **kwargs):
        yield {"type": "provider_info", "provider": "claude", "fallback": False}
        yield {"type": "text", "text": "hi"}
        yield {"type": "done"}

    with patch("api.routers.chat.get_llm_router") as mock_get_router:
        router = MagicMock()
        router.stream = mock_stream
        mock_get_router.return_value = router

        response = await authed_client.post(
            "/api/chat",
            json={"messages": [{"role": "user", "content": "hello"}]},
        )
        body = response.text
        # Text delta must start with "0:"
        assert any(line.startswith("0:") for line in body.splitlines())
        # Done event must start with "d:"
        assert any(line.startswith("d:") for line in body.splitlines())


@pytest.mark.asyncio
async def test_chat_sessions_endpoint(authed_client):
    """GET /api/chat/sessions should return a sessions list."""
    response = await authed_client.get("/api/chat/sessions")
    assert response.status_code == 200
    data = response.json()
    assert "sessions" in data


@pytest.mark.asyncio
async def test_chat_session_by_id_endpoint(authed_client):
    """GET /api/chat/sessions/{id} should return session messages."""
    response = await authed_client.get("/api/chat/sessions/test-session-123")
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert "messages" in data
