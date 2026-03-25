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
from typing import Any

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
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_sessions_updated
                ON chat_sessions(updated_at DESC)
            """)
            await db.commit()

    async def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_calls: str | None = None,
        metadata: str | None = None,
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
        if self._redis is not None:
            try:
                cache_key = f"{REDIS_KEY_PREFIX}{session_id}"
                cached = await self._redis.get(cache_key)
                messages = json.loads(cached) if cached else []
                messages.append(
                    {
                        "role": role,
                        "content": content,
                        "tool_calls": tool_calls,
                        "metadata": metadata,
                        "created_at": "",  # Will be set by SQLite default
                    }
                )
                await self._redis.set(cache_key, json.dumps(messages))
                await self._redis.expire(cache_key, REDIS_SESSION_TTL)
            except Exception as e:
                # Redis failure is non-fatal — SQLite is the source of truth
                logger.warning("Redis cache update failed: %s", str(e))

    async def get_session_messages(self, session_id: str) -> list[dict[str, Any]]:
        """Get all messages for a session. Tries Redis first, falls back to SQLite."""
        # Try Redis cache first
        if self._redis is not None:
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
        if messages and self._redis is not None:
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
            title = title[: MAX_TITLE_LENGTH - 3] + "..."
        return title
