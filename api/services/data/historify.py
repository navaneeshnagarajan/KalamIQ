"""
DuckDB historical data manager.
Reads Parquet files with Hive partitioning.
Provides query interface for backtest engine and analytics.
"""

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("kalamiq.data.historify")

_DATA_ROOT = Path("data")


def _get_duckdb_path() -> str:
    """Get DuckDB path from settings."""
    try:
        from api.core.config import get_settings

        return get_settings().duckdb_path
    except Exception:
        return str(_DATA_ROOT / "kalamiq.duckdb")


def register_parquet_directory(path: str, table_name: str) -> None:
    """Register a Parquet directory as a DuckDB view.

    Args:
        path: Path to Parquet directory (supports Hive partitioning)
        table_name: Name for the DuckDB view
    """
    import duckdb

    conn = duckdb.connect(_get_duckdb_path())
    try:
        conn.execute(f"""
            CREATE OR REPLACE VIEW {table_name} AS
            SELECT * FROM read_parquet('{path}/**/*.parquet', hive_partitioning=true)
        """)
        logger.info(f"Registered Parquet view: {table_name} -> {path}")
    finally:
        conn.close()


def query_ohlcv(
    symbol: str,
    from_date: str,
    to_date: str,
    timeframe: str = "1D",
) -> list[dict[str, Any]]:
    """Query OHLCV data from DuckDB.

    Args:
        symbol: Trading symbol
        from_date: YYYY-MM-DD
        to_date: YYYY-MM-DD
        timeframe: e.g. "1D", "5m", "15m"

    Returns:
        List of OHLCV dicts.
    """
    import duckdb

    conn = duckdb.connect(_get_duckdb_path(), read_only=True)
    try:
        # Try to query from options data first
        result = conn.execute(
            """
            SELECT * FROM read_parquet('data/options/{symbol}/**/*.parquet', hive_partitioning=true)
            WHERE date >= ? AND date <= ?
            ORDER BY date
            """.replace("{symbol}", symbol),
            [from_date, to_date],
        ).fetchall()

        columns = [desc[0] for desc in conn.description or []]
        return [dict(zip(columns, row)) for row in result]
    except Exception as e:
        logger.warning(f"OHLCV query failed for {symbol}: {e}")
        return []
    finally:
        conn.close()


def query_options(
    symbol: str,
    from_date: str,
    to_date: str,
) -> list[dict[str, Any]]:
    """Query options data from DuckDB.

    Args:
        symbol: Underlying symbol (e.g. "NIFTY")
        from_date: YYYY-MM-DD
        to_date: YYYY-MM-DD

    Returns:
        List of option data dicts.
    """
    import duckdb

    conn = duckdb.connect(_get_duckdb_path(), read_only=True)
    try:
        result = conn.execute(
            """
            SELECT * FROM read_parquet('data/options/{symbol}/**/*.parquet', hive_partitioning=true)
            WHERE date >= ? AND date <= ?
            ORDER BY date, strike
            """.replace("{symbol}", symbol),
            [from_date, to_date],
        ).fetchall()

        columns = [desc[0] for desc in conn.description or []]
        return [dict(zip(columns, row)) for row in result]
    except Exception as e:
        logger.warning(f"Options query failed for {symbol}: {e}")
        return []
    finally:
        conn.close()


def get_import_status() -> dict[str, Any]:
    """Get import status: last import timestamps, row counts."""
    options_dir = _DATA_ROOT / "options"
    nse_dir = _DATA_ROOT / "nse"

    result: dict[str, Any] = {
        "dhan_last_sync": None,
        "jugaad_last_sync": None,
        "dhan_rows": 0,
        "jugaad_rows": 0,
        "active_jobs": [],
    }

    # Count Dhan Parquet files
    if options_dir.exists():
        parquet_files = list(options_dir.glob("**/*.parquet"))
        result["dhan_rows"] = len(parquet_files)
        if parquet_files:
            latest = max(parquet_files, key=lambda p: p.stat().st_mtime)
            from datetime import datetime, UTC

            result["dhan_last_sync"] = datetime.fromtimestamp(
                latest.stat().st_mtime, tz=UTC
            ).isoformat()

    # Count jugaad/NSE files
    if nse_dir.exists():
        nse_files = list(nse_dir.glob("**/*"))
        nse_files = [f for f in nse_files if f.is_file()]
        result["jugaad_rows"] = len(nse_files)
        if nse_files:
            latest = max(nse_files, key=lambda p: p.stat().st_mtime)
            from datetime import datetime, UTC

            result["jugaad_last_sync"] = datetime.fromtimestamp(
                latest.stat().st_mtime, tz=UTC
            ).isoformat()

    return result
