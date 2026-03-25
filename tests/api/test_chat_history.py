from unittest.mock import AsyncMock

import pytest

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

    cached = json.dumps(
        [
            {"role": "user", "content": "cached msg", "created_at": "2026-03-25T10:00:00"},
        ]
    )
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


@pytest.mark.asyncio
async def test_redis_failure_is_nonfatal(tmp_path):
    """Redis errors must not prevent SQLite persistence."""
    db_path = str(tmp_path / "test_nonfatal.db")

    broken_redis = AsyncMock()
    broken_redis.get = AsyncMock(side_effect=ConnectionError("Redis down"))
    broken_redis.set = AsyncMock(side_effect=ConnectionError("Redis down"))
    broken_redis.expire = AsyncMock(side_effect=ConnectionError("Redis down"))

    service = ChatHistoryService(db_path=db_path, redis=broken_redis)
    await service.init()

    # Should not raise even with broken Redis
    await service.save_message("sess-noredis", "user", "Test message")

    # Should still be retrievable from SQLite
    messages = await service.get_session_messages("sess-noredis")
    assert len(messages) == 1
    assert messages[0]["content"] == "Test message"


@pytest.mark.asyncio
async def test_title_truncated_at_60_chars(history_service):
    """Titles longer than 60 chars must be truncated."""
    long_msg = "A" * 100
    await history_service.init()
    await history_service.save_message("sess-long", "user", long_msg)

    sessions = await history_service.list_sessions()
    titled = [s for s in sessions if s["id"] == "sess-long"]
    assert titled[0]["title"].endswith("...")
    assert len(titled[0]["title"]) == 60
