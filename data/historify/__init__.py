"""
data/historify/ — DuckDB + Parquet Historical Data Management

Imports, stores, and queries historical options data from Dhan Parquet files
and other sources. Built on DuckDB with Hive-partitioned Parquet export.
"""

from data.historify.db import HistorifyDB

__all__ = ["HistorifyDB"]
