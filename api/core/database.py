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
        # Phase 8A: Optimization tables
        await db.execute("""
            CREATE TABLE IF NOT EXISTS optimization_runs (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                program_text TEXT NOT NULL,
                strategy_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                from_date TEXT NOT NULL,
                to_date TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                mutation_mode TEXT DEFAULT 'llm',
                max_iterations INTEGER DEFAULT 50,
                concurrency INTEGER DEFAULT 4,
                total_experiments INTEGER DEFAULT 0,
                best_experiment_id TEXT,
                best_score REAL,
                goal_json TEXT DEFAULT '{}',
                baseline_config_json TEXT DEFAULT '{}',
                started_at TEXT,
                completed_at TEXT,
                error TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_opt_runs_user
            ON optimization_runs(user_id, created_at DESC)
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS optimization_experiments (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                iteration INTEGER NOT NULL,
                config_json TEXT NOT NULL,
                status TEXT DEFAULT 'queued',
                score REAL,
                stats_json TEXT DEFAULT '{}',
                mutation_source TEXT,
                mutation_reasoning TEXT,
                parent_experiment_id TEXT,
                backtest_job_id TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                completed_at TEXT
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_opt_experiments_run
            ON optimization_experiments(run_id, iteration, score DESC)
        """)
        # Phase 8B: Simulation tables
        await db.execute("""
            CREATE TABLE IF NOT EXISTS simulation_runs (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                agent_count INTEGER DEFAULT 50,
                scenario_text TEXT DEFAULT '',
                market_date TEXT NOT NULL,
                total_ticks INTEGER DEFAULT 0,
                consensus_direction TEXT,
                consensus_confidence REAL,
                consensus_price_target REAL,
                config_json TEXT DEFAULT '{}',
                report_markdown TEXT DEFAULT '',
                started_at TEXT,
                completed_at TEXT,
                error TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_sim_runs_user
            ON simulation_runs(user_id, created_at DESC)
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS simulation_agents (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                persona TEXT NOT NULL,
                name TEXT NOT NULL,
                personality_json TEXT DEFAULT '{}',
                position_side TEXT DEFAULT 'FLAT',
                position_size INTEGER DEFAULT 0,
                entry_price REAL DEFAULT 0,
                pnl REAL DEFAULT 0,
                confidence REAL DEFAULT 0.5,
                accuracy_score REAL DEFAULT 0.5,
                last_action TEXT DEFAULT 'HOLD',
                last_reasoning TEXT DEFAULT '',
                memory_json TEXT DEFAULT '[]',
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_sim_agents_run
            ON simulation_agents(run_id)
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS simulation_agent_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                action TEXT NOT NULL,
                quantity INTEGER DEFAULT 0,
                price REAL NOT NULL,
                reasoning TEXT DEFAULT '',
                confidence REAL DEFAULT 0.5,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_sim_trades_run
            ON simulation_agent_trades(run_id, tick)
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


async def init_duckdb_optimize_table(duckdb_path: str) -> None:
    """Initialize DuckDB optimization_results table for analytical storage.

    Called at FastAPI startup after DuckDB path is known.
    """
    try:
        import duckdb

        conn = duckdb.connect(duckdb_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS optimization_results (
                experiment_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                iteration INTEGER NOT NULL,
                config_json TEXT NOT NULL,
                stats_json TEXT NOT NULL,
                equity_curve_json TEXT DEFAULT '[]',
                score REAL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.close()
    except Exception as e:
        print(f"DuckDB optimize table init failed (non-fatal): {e}")


async def init_duckdb_simulation_table(duckdb_path: str) -> None:
    """Initialize DuckDB simulation_results table for tick-level analytical storage.

    Called at FastAPI startup after DuckDB path is known.
    """
    try:
        import duckdb

        conn = duckdb.connect(duckdb_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS simulation_results (
                run_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                simulated_price REAL NOT NULL,
                consensus_direction TEXT,
                bull_pct REAL,
                bear_pct REAL,
                neutral_pct REAL,
                confidence_mean REAL,
                volume_simulated INTEGER DEFAULT 0,
                agent_actions_json TEXT DEFAULT '[]',
                PRIMARY KEY (run_id, tick)
            )
        """)
        conn.close()
    except Exception as e:
        print(f"DuckDB simulation table init failed (non-fatal): {e}")


def override_db_path(path: str):
    """For testing — override the database path."""
    global _db_path
    _db_path = path
