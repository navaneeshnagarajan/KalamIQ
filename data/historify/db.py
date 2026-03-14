"""
data/historify/db.py — Core DuckDB Historical Data Manager

Manages a DuckDB database for storing OHLCV + options data.
Supports Parquet import/export, DataFrame ingestion, and
optimised querying with predicate pushdown.
"""

import logging
import os
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

logger = logging.getLogger("historify")

# Default DB path relative to project root
DEFAULT_DB_PATH = os.path.join("db", "historify.duckdb")

# Schema version for migrations
SCHEMA_VERSION = 1

# DDL for core tables
_MARKET_DATA_DDL = """
CREATE TABLE IF NOT EXISTS market_data (
    timestamp   TIMESTAMP NOT NULL,
    symbol      VARCHAR NOT NULL,
    exchange    VARCHAR DEFAULT 'NSE',
    open        DOUBLE,
    high        DOUBLE,
    low         DOUBLE,
    close       DOUBLE,
    volume      BIGINT,
    oi          BIGINT,
    iv          DOUBLE,
    spot        DOUBLE,
    strike      DOUBLE,
    option_type VARCHAR,       -- 'CE', 'PE', or NULL for spot/futures
    underlying  VARCHAR,       -- e.g. 'NIFTY', 'BANKNIFTY'
    expiry      DATE
);
"""

_SYMBOL_METADATA_DDL = """
CREATE TABLE IF NOT EXISTS symbol_metadata (
    symbol          VARCHAR PRIMARY KEY,
    underlying      VARCHAR,
    exchange        VARCHAR DEFAULT 'NSE',
    instrument_type VARCHAR,   -- 'OPTIDX', 'FUTIDX', 'INDEX', 'EQ'
    lot_size        INTEGER,
    tick_size       DOUBLE DEFAULT 0.05,
    first_date      DATE,
    last_date       DATE,
    row_count       BIGINT DEFAULT 0,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

_DOWNLOAD_JOBS_DDL = """
CREATE TABLE IF NOT EXISTS download_jobs (
    job_id      VARCHAR PRIMARY KEY,
    source      VARCHAR NOT NULL,    -- 'dhan', 'jugaad', 'manual'
    symbol      VARCHAR NOT NULL,
    start_date  DATE,
    end_date    DATE,
    status      VARCHAR DEFAULT 'pending',  -- 'pending', 'running', 'done', 'failed'
    rows_added  BIGINT DEFAULT 0,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP
);
"""

_SCHEMA_VERSION_DDL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version     INTEGER PRIMARY KEY,
    applied_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


class HistorifyDB:
    """DuckDB-based historical market data manager.

    Usage:
        db = HistorifyDB("db/historify.duckdb")
        db.import_parquet("data/options/**/*.parquet")
        df = db.query_ohlcv("NIFTY28MAR26CE", "2025-01-01", "2025-03-01")
        db.close()
    """

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        """Open or create a DuckDB database.

        Args:
            db_path: Path to the DuckDB file. Parent directories are created
                     automatically. Use ':memory:' for an in-memory database.
        """
        self.db_path = db_path

        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        self.conn = duckdb.connect(db_path)
        self.create_tables()
        logger.info("HistorifyDB opened: %s", db_path)

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def create_tables(self) -> None:
        """Create all tables if they do not exist, and apply indexes."""
        self.conn.execute(_SCHEMA_VERSION_DDL)
        self.conn.execute(_MARKET_DATA_DDL)
        self.conn.execute(_SYMBOL_METADATA_DDL)
        self.conn.execute(_DOWNLOAD_JOBS_DDL)

        # Indexes for common query patterns
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_md_symbol_ts "
            "ON market_data (symbol, timestamp)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_md_underlying_expiry "
            "ON market_data (underlying, expiry, strike, option_type)"
        )

        # Record schema version
        existing = self.conn.execute(
            "SELECT MAX(version) FROM schema_version"
        ).fetchone()[0]
        if existing is None or existing < SCHEMA_VERSION:
            self.conn.execute(
                "INSERT OR REPLACE INTO schema_version (version) VALUES (?)",
                [SCHEMA_VERSION],
            )

        logger.debug("Tables and indexes ensured (schema v%d)", SCHEMA_VERSION)

    # ------------------------------------------------------------------
    # Import
    # ------------------------------------------------------------------

    def import_parquet(self, path_or_glob: str) -> int:
        """Import data from Parquet file(s) into market_data.

        Supports single files and glob patterns (e.g. 'data/**/*.parquet').
        DuckDB's read_parquet handles Hive-partitioned directories natively.

        Args:
            path_or_glob: File path or glob pattern.

        Returns:
            Number of rows inserted.
        """
        # Normalise Windows backslashes for DuckDB
        safe_path = path_or_glob.replace("\\", "/")

        # Read parquet schema first to match columns
        try:
            parquet_cols = self.conn.execute(
                f"SELECT column_name FROM (DESCRIBE SELECT * FROM read_parquet('{safe_path}', hive_partitioning=true))"
            ).fetchall()
            parquet_col_names = {row[0].lower() for row in parquet_cols}
        except Exception as e:
            logger.error("Failed to read Parquet schema from '%s': %s", path_or_glob, e)
            raise

        # Target columns in market_data
        target_cols = [
            "timestamp", "symbol", "exchange", "open", "high", "low", "close",
            "volume", "oi", "iv", "spot", "strike", "option_type", "underlying",
            "expiry",
        ]

        # Build column mapping: use source col if it exists, NULL otherwise
        select_parts = []
        for col in target_cols:
            if col in parquet_col_names:
                select_parts.append(f'"{col}"')
            else:
                select_parts.append(f"NULL AS \"{col}\"")

        select_clause = ", ".join(select_parts)

        count_before = self._row_count("market_data")

        self.conn.execute(
            f"INSERT INTO market_data ({', '.join(target_cols)}) "
            f"SELECT {select_clause} FROM read_parquet('{safe_path}', hive_partitioning=true)"
        )

        count_after = self._row_count("market_data")
        inserted = count_after - count_before
        logger.info("Imported %d rows from '%s'", inserted, path_or_glob)
        return inserted

    def import_dataframe(self, df: pd.DataFrame) -> int:
        """Import data from a pandas DataFrame into market_data.

        The DataFrame should have columns matching market_data schema.
        Missing columns are filled with NULL. Extra columns are ignored.

        Args:
            df: pandas DataFrame with OHLCV + options data.

        Returns:
            Number of rows inserted.
        """
        if df.empty:
            logger.warning("Empty DataFrame, nothing to import.")
            return 0

        target_cols = [
            "timestamp", "symbol", "exchange", "open", "high", "low", "close",
            "volume", "oi", "iv", "spot", "strike", "option_type", "underlying",
            "expiry",
        ]

        # Ensure all target columns exist in the DataFrame (fill missing with None)
        import_df = pd.DataFrame()
        for col in target_cols:
            if col in df.columns:
                import_df[col] = df[col]
            else:
                import_df[col] = None

        count_before = self._row_count("market_data")

        self.conn.execute(
            "INSERT INTO market_data SELECT * FROM import_df"
        )

        count_after = self._row_count("market_data")
        inserted = count_after - count_before
        logger.info("Imported %d rows from DataFrame", inserted)
        return inserted

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    def query_ohlcv(
        self,
        symbol: str,
        start: str,
        end: str,
        interval: str = "1m",
    ) -> pd.DataFrame:
        """Get OHLCV data for a symbol within a date range.

        Args:
            symbol: Symbol string (e.g. 'NIFTY28MAR26CE').
            start: Start datetime as 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS'.
            end: End datetime as 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS'.
            interval: Candle interval. '1m' returns raw data. Other values
                      ('5m', '15m', '1h', '1d') aggregate using DuckDB
                      time_bucket.

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume, oi.
        """
        interval_map = {
            "1m": "1 MINUTE",
            "5m": "5 MINUTES",
            "15m": "15 MINUTES",
            "30m": "30 MINUTES",
            "1h": "1 HOUR",
            "1d": "1 DAY",
        }

        bucket = interval_map.get(interval)

        if interval == "1m" or bucket is None:
            # Return raw rows
            query = """
                SELECT timestamp, open, high, low, close, volume, oi
                FROM market_data
                WHERE symbol = ? AND timestamp >= ? AND timestamp <= ?
                ORDER BY timestamp
            """
            return self.conn.execute(query, [symbol, start, end]).fetchdf()

        # Aggregate into time buckets
        query = f"""
            SELECT
                time_bucket(INTERVAL '{bucket}', timestamp) AS timestamp,
                FIRST(open)  AS open,
                MAX(high)    AS high,
                MIN(low)     AS low,
                LAST(close)  AS close,
                SUM(volume)  AS volume,
                LAST(oi)     AS oi
            FROM market_data
            WHERE symbol = ? AND timestamp >= ? AND timestamp <= ?
            GROUP BY time_bucket(INTERVAL '{bucket}', timestamp)
            ORDER BY timestamp
        """
        return self.conn.execute(query, [symbol, start, end]).fetchdf()

    def query_options(
        self,
        underlying: str,
        expiry: str | None = None,
        strike: float | None = None,
        option_type: str | None = None,
        start: str | None = None,
        end: str | None = None,
    ) -> pd.DataFrame:
        """Query options data with flexible filters.

        Args:
            underlying: Underlying symbol (e.g. 'NIFTY').
            expiry: Expiry date as 'YYYY-MM-DD' (optional).
            strike: Strike price (optional).
            option_type: 'CE' or 'PE' (optional).
            start: Start datetime (optional).
            end: End datetime (optional).

        Returns:
            DataFrame with all market_data columns for matching rows.
        """
        conditions = ["underlying = ?"]
        params: list = [underlying]

        if expiry is not None:
            conditions.append("expiry = ?")
            params.append(expiry)
        if strike is not None:
            conditions.append("strike = ?")
            params.append(strike)
        if option_type is not None:
            conditions.append("option_type = ?")
            params.append(option_type.upper())
        if start is not None:
            conditions.append("timestamp >= ?")
            params.append(start)
        if end is not None:
            conditions.append("timestamp <= ?")
            params.append(end)

        where = " AND ".join(conditions)
        query = f"SELECT * FROM market_data WHERE {where} ORDER BY timestamp"
        return self.conn.execute(query, params).fetchdf()

    def query_chain(
        self,
        underlying: str,
        expiry: str,
        timestamp: str,
    ) -> pd.DataFrame:
        """Get full option chain snapshot at a specific point in time.

        Finds the closest available data point to the requested timestamp
        for each strike/option_type combination.

        Args:
            underlying: Underlying symbol (e.g. 'NIFTY').
            expiry: Expiry date as 'YYYY-MM-DD'.
            timestamp: Target timestamp as 'YYYY-MM-DD HH:MM:SS'.

        Returns:
            DataFrame with one row per strike/option_type, showing the
            nearest data to the requested timestamp.
        """
        query = """
            WITH ranked AS (
                SELECT *,
                    ROW_NUMBER() OVER (
                        PARTITION BY strike, option_type
                        ORDER BY ABS(EPOCH(timestamp - ?::TIMESTAMP))
                    ) AS rn
                FROM market_data
                WHERE underlying = ?
                  AND expiry = ?
                  AND timestamp BETWEEN ?::TIMESTAMP - INTERVAL '5 MINUTES'
                                    AND ?::TIMESTAMP + INTERVAL '5 MINUTES'
            )
            SELECT * EXCLUDE (rn)
            FROM ranked
            WHERE rn = 1
            ORDER BY strike, option_type
        """
        return self.conn.execute(
            query, [timestamp, underlying, expiry, timestamp, timestamp]
        ).fetchdf()

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def export_parquet(
        self,
        query_or_table: str,
        output_path: str,
        partition_by: list[str] | None = None,
    ) -> None:
        """Export query results or a table to Parquet file(s).

        Args:
            query_or_table: A SQL query string or table name. If it contains
                            a space it is treated as a query, otherwise as
                            a table name.
            output_path: Output file or directory path.
            partition_by: Optional list of columns for Hive-style partitioning
                          (e.g. ['underlying', 'year', 'month']).
        """
        safe_path = output_path.replace("\\", "/")

        if " " not in query_or_table:
            # It's a table name
            source = f"SELECT * FROM {query_or_table}"
        else:
            source = query_or_table

        if partition_by:
            cols = ", ".join(partition_by)
            self.conn.execute(
                f"COPY ({source}) TO '{safe_path}' "
                f"(FORMAT PARQUET, COMPRESSION ZSTD, "
                f"PARTITION_BY ({cols}), OVERWRITE_OR_IGNORE)"
            )
        else:
            self.conn.execute(
                f"COPY ({source}) TO '{safe_path}' "
                f"(FORMAT PARQUET, COMPRESSION ZSTD)"
            )

        logger.info("Exported to '%s' (partitioned by %s)", output_path, partition_by)

    # ------------------------------------------------------------------
    # Metadata queries
    # ------------------------------------------------------------------

    def get_symbols(self) -> list[str]:
        """List all unique symbols in market_data."""
        rows = self.conn.execute(
            "SELECT DISTINCT symbol FROM market_data ORDER BY symbol"
        ).fetchall()
        return [r[0] for r in rows]

    def get_underlyings(self) -> list[str]:
        """List unique underlying instruments."""
        rows = self.conn.execute(
            "SELECT DISTINCT underlying FROM market_data "
            "WHERE underlying IS NOT NULL ORDER BY underlying"
        ).fetchall()
        return [r[0] for r in rows]

    def get_expiries(self, underlying: str) -> list[str]:
        """List all expiry dates for an underlying, sorted ascending.

        Args:
            underlying: Underlying symbol (e.g. 'NIFTY').

        Returns:
            List of expiry dates as 'YYYY-MM-DD' strings.
        """
        rows = self.conn.execute(
            "SELECT DISTINCT expiry FROM market_data "
            "WHERE underlying = ? AND expiry IS NOT NULL "
            "ORDER BY expiry",
            [underlying],
        ).fetchall()
        return [str(r[0]) for r in rows]

    def info(self) -> dict:
        """Return database statistics.

        Returns:
            Dict with row_count, symbol_count, underlying_count,
            date_range, size_mb, and table details.
        """
        row_count = self._row_count("market_data")
        symbol_count = self.conn.execute(
            "SELECT COUNT(DISTINCT symbol) FROM market_data"
        ).fetchone()[0]
        underlying_count = self.conn.execute(
            "SELECT COUNT(DISTINCT underlying) FROM market_data "
            "WHERE underlying IS NOT NULL"
        ).fetchone()[0]

        date_range = self.conn.execute(
            "SELECT MIN(timestamp), MAX(timestamp) FROM market_data"
        ).fetchone()

        size_mb = 0.0
        if self.db_path != ":memory:" and os.path.exists(self.db_path):
            size_mb = round(os.path.getsize(self.db_path) / (1024 * 1024), 2)

        return {
            "db_path": self.db_path,
            "size_mb": size_mb,
            "schema_version": SCHEMA_VERSION,
            "row_count": row_count,
            "symbol_count": symbol_count,
            "underlying_count": underlying_count,
            "min_timestamp": str(date_range[0]) if date_range[0] else None,
            "max_timestamp": str(date_range[1]) if date_range[1] else None,
        }

    # ------------------------------------------------------------------
    # Maintenance
    # ------------------------------------------------------------------

    def vacuum(self) -> None:
        """Optimise the database by reclaiming space and updating statistics."""
        self.conn.execute("CHECKPOINT")
        # DuckDB VACUUM is implicit via CHECKPOINT; run ANALYZE for stats
        self.conn.execute("ANALYZE")
        logger.info("Database vacuumed and analysed.")

    def close(self) -> None:
        """Close the DuckDB connection."""
        if self.conn:
            self.conn.close()
            self.conn = None
            logger.info("HistorifyDB closed.")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _row_count(self, table: str) -> int:
        """Get row count for a table."""
        result = self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
        return result[0] if result else 0
