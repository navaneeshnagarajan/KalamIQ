import os

import aiosqlite

from api.core.config import get_settings

_db_path: str | None = None


def get_db_path() -> str:
    global _db_path
    if _db_path is None:
        settings = get_settings()
        _db_path = settings.sqlite_path
        os.makedirs(os.path.dirname(_db_path) or ".", exist_ok=True)
    return _db_path


async def get_db():
    db = await aiosqlite.connect(get_db_path())
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()


async def init_db():
    """Create tables if they don't exist."""
    async with aiosqlite.connect(get_db_path()) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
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
        await db.execute("""
            CREATE TABLE IF NOT EXISTS trade_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                symbol TEXT,
                side TEXT,
                quantity INTEGER,
                price REAL,
                order_id TEXT,
                source TEXT NOT NULL,
                idempotency_key TEXT,
                request_json TEXT,
                response_json TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        # Phase 4: Strategy tables
        await db.execute("""
            CREATE TABLE IF NOT EXISTS strategy_configs (
                strategy_id TEXT PRIMARY KEY,
                config_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS strategy_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                strategy_id TEXT NOT NULL,
                action TEXT NOT NULL,
                mode TEXT DEFAULT '',
                pnl REAL DEFAULT 0.0,
                trade_count INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_strategy_runs_sid
            ON strategy_runs(strategy_id, created_at DESC)
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS strategy_signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                strategy_id TEXT NOT NULL,
                action TEXT NOT NULL,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                confidence REAL DEFAULT 0.0,
                reasoning TEXT DEFAULT '',
                approved INTEGER DEFAULT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        # Phase 7: User settings table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY REFERENCES users(id),
                settings_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        # Phase 5: Backtest metadata table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS backtest_runs (
                id TEXT PRIMARY KEY,
                strategy_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                from_date TEXT NOT NULL,
                to_date TEXT NOT NULL,
                config_json TEXT DEFAULT '{}',
                status TEXT DEFAULT 'queued',
                error TEXT DEFAULT '',
                started_at TEXT DEFAULT (datetime('now')),
                completed_at TEXT
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_backtest_runs_status
            ON backtest_runs(status, started_at DESC)
        """)
        await db.commit()


async def init_duckdb_backtest_table(duckdb_path: str) -> None:
    """Initialize DuckDB backtest_results table for analytical result storage.

    Called at FastAPI startup after DuckDB path is known.
    """
    try:
        import duckdb

        conn = duckdb.connect(duckdb_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS backtest_results (
                run_id TEXT PRIMARY KEY,
                strategy_id TEXT NOT NULL,
                stats_json TEXT DEFAULT '{}',
                equity_curve_json TEXT DEFAULT '[]',
                trades_json TEXT DEFAULT '[]',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.close()
    except Exception as e:
        print(f"DuckDB backtest table init failed (non-fatal): {e}")


def override_db_path(path: str):
    """For testing — override the database path."""
    global _db_path
    _db_path = path
