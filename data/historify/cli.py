"""
data/historify/cli.py — CLI Entry Point for Historify

Commands:
    import   — Import Parquet/CSV files into DuckDB
    export   — Export DuckDB data to Parquet
    query    — Run SQL queries against the database
    info     — Show database statistics
    partition — Repartition Parquet files

Usage:
    python -m data.historify.cli import --db db/historify.duckdb --input "data/options/**/*.parquet"
    python -m data.historify.cli export --db db/historify.duckdb --output exports/ --partition-by underlying,year,month
    python -m data.historify.cli query --db db/historify.duckdb --sql "SELECT * FROM market_data LIMIT 10"
    python -m data.historify.cli info --db db/historify.duckdb
    python -m data.historify.cli partition --input data/raw.parquet --output data/partitioned/
"""

import argparse
import json
import logging
import sys

import pandas as pd

from data.historify.db import HistorifyDB, DEFAULT_DB_PATH
from data.historify.partitioner import partition_parquet, merge_partitions, validate_schema

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("historify")


def cmd_import(args: argparse.Namespace) -> None:
    """Import Parquet or CSV files into the DuckDB database."""
    with HistorifyDB(args.db) as db:
        input_path = args.input

        if input_path.lower().endswith(".csv"):
            # CSV import via pandas
            logger.info("Reading CSV: %s", input_path)
            df = pd.read_csv(input_path, parse_dates=["timestamp"])
            rows = db.import_dataframe(df)
        else:
            # Parquet import (supports globs)
            rows = db.import_parquet(input_path)

        if args.validate:
            # Only validate single files, not globs
            if "*" not in input_path and not input_path.lower().endswith(".csv"):
                result = validate_schema(input_path)
                if not result["valid"]:
                    logger.warning(
                        "Schema validation warnings: missing required=%s",
                        result["missing_required"],
                    )
                if result["type_mismatches"]:
                    logger.warning("Type mismatches: %s", result["type_mismatches"])

        print(f"Imported {rows} rows into {args.db}")


def cmd_export(args: argparse.Namespace) -> None:
    """Export data from DuckDB to Parquet files."""
    with HistorifyDB(args.db) as db:
        partition_by = None
        if args.partition_by:
            partition_by = [c.strip() for c in args.partition_by.split(",")]

        source = args.table or args.sql or "market_data"

        db.export_parquet(
            query_or_table=source,
            output_path=args.output,
            partition_by=partition_by,
        )

        print(f"Exported to {args.output}")


def cmd_query(args: argparse.Namespace) -> None:
    """Run a SQL query and print results."""
    with HistorifyDB(args.db) as db:
        result = db.conn.execute(args.sql).fetchdf()

        if args.format == "json":
            print(result.to_json(orient="records", date_format="iso", indent=2))
        elif args.format == "csv":
            print(result.to_csv(index=False))
        else:
            # Table format
            pd.set_option("display.max_columns", None)
            pd.set_option("display.width", None)
            pd.set_option("display.max_rows", args.limit or 50)
            print(result.head(args.limit) if args.limit else result)

        print(f"\n({len(result)} rows)")


def cmd_info(args: argparse.Namespace) -> None:
    """Show database statistics."""
    with HistorifyDB(args.db) as db:
        info = db.info()
        print(json.dumps(info, indent=2, default=str))

        # Additional detail: symbols and underlyings
        symbols = db.get_symbols()
        underlyings = db.get_underlyings()

        print(f"\nSymbols ({len(symbols)}):")
        if symbols:
            # Show first 20
            for s in symbols[:20]:
                print(f"  {s}")
            if len(symbols) > 20:
                print(f"  ... and {len(symbols) - 20} more")

        print(f"\nUnderlyings ({len(underlyings)}):")
        for u in underlyings:
            expiries = db.get_expiries(u)
            print(f"  {u}: {len(expiries)} expiries")
            if expiries:
                print(f"    First: {expiries[0]}, Last: {expiries[-1]}")


def cmd_partition(args: argparse.Namespace) -> None:
    """Repartition or merge Parquet files."""
    if args.merge:
        rows = merge_partitions(args.input, args.output)
        print(f"Merged {rows} rows into {args.output}")
    else:
        partition_cols = None
        if args.partition_by:
            partition_cols = [c.strip() for c in args.partition_by.split(",")]

        rows = partition_parquet(args.input, args.output, partition_cols)
        print(f"Partitioned {rows} rows into {args.output}")

    if args.validate:
        # Validate the output
        import os
        target = args.output
        if os.path.isfile(target):
            result = validate_schema(target)
            print(f"Validation: {'PASS' if result['valid'] else 'FAIL'}")
            if not result["valid"]:
                print(f"  Missing required: {result['missing_required']}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="historify",
        description="DuckDB + Parquet historical data management for KalamIQ",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- import ---
    p_import = subparsers.add_parser("import", help="Import Parquet/CSV into DuckDB")
    p_import.add_argument("--db", default=DEFAULT_DB_PATH, help="DuckDB database path")
    p_import.add_argument("--input", required=True, help="Input file path or glob pattern")
    p_import.add_argument("--validate", action="store_true", help="Validate schema before import")
    p_import.set_defaults(func=cmd_import)

    # --- export ---
    p_export = subparsers.add_parser("export", help="Export DuckDB data to Parquet")
    p_export.add_argument("--db", default=DEFAULT_DB_PATH, help="DuckDB database path")
    p_export.add_argument("--output", required=True, help="Output file or directory path")
    p_export.add_argument("--table", help="Table name to export (default: market_data)")
    p_export.add_argument("--sql", help="SQL query to export (overrides --table)")
    p_export.add_argument(
        "--partition-by",
        help="Comma-separated columns for Hive partitioning (e.g. 'underlying,year,month')",
    )
    p_export.set_defaults(func=cmd_export)

    # --- query ---
    p_query = subparsers.add_parser("query", help="Run SQL queries")
    p_query.add_argument("--db", default=DEFAULT_DB_PATH, help="DuckDB database path")
    p_query.add_argument("--sql", required=True, help="SQL query to execute")
    p_query.add_argument("--format", choices=["table", "json", "csv"], default="table", help="Output format")
    p_query.add_argument("--limit", type=int, help="Limit output rows")
    p_query.set_defaults(func=cmd_query)

    # --- info ---
    p_info = subparsers.add_parser("info", help="Show database statistics")
    p_info.add_argument("--db", default=DEFAULT_DB_PATH, help="DuckDB database path")
    p_info.set_defaults(func=cmd_info)

    # --- partition ---
    p_part = subparsers.add_parser("partition", help="Repartition Parquet files")
    p_part.add_argument("--input", required=True, help="Input Parquet file or directory")
    p_part.add_argument("--output", required=True, help="Output directory (or file with --merge)")
    p_part.add_argument(
        "--partition-by",
        help="Comma-separated partition columns (default: underlying,year,month)",
    )
    p_part.add_argument("--merge", action="store_true", help="Merge partitions into single file")
    p_part.add_argument("--validate", action="store_true", help="Validate output after partitioning")
    p_part.set_defaults(func=cmd_partition)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
