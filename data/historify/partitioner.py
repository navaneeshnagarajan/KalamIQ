"""
data/historify/partitioner.py — Parquet Partitioning Utilities

Repartitions, merges, and validates Parquet files using PyArrow.
Uses ZSTD compression and sorts by timestamp within each file.
"""

import logging
import os
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

logger = logging.getLogger("historify")

# Expected schema for market_data Parquet files
EXPECTED_FIELDS = {
    "timestamp": pa.timestamp("us"),
    "symbol": pa.string(),
    "exchange": pa.string(),
    "open": pa.float64(),
    "high": pa.float64(),
    "low": pa.float64(),
    "close": pa.float64(),
    "volume": pa.int64(),
    "oi": pa.int64(),
    "iv": pa.float64(),
    "spot": pa.float64(),
    "strike": pa.float64(),
    "option_type": pa.string(),
    "underlying": pa.string(),
    "expiry": pa.date32(),
}

# Minimum required columns for a valid import
REQUIRED_COLUMNS = {"timestamp", "open", "high", "low", "close"}


def partition_parquet(
    input_path: str,
    output_dir: str,
    partition_cols: list[str] | None = None,
) -> int:
    """Repartition a Parquet file/directory into Hive-style partitioned layout.

    Reads the input, adds year/month columns derived from timestamp if needed,
    sorts by timestamp within each partition, and writes with ZSTD compression.

    Args:
        input_path: Path to a single Parquet file or directory of Parquet files.
        output_dir: Output directory for partitioned files.
        partition_cols: Columns to partition by. Defaults to
                        ['underlying', 'year', 'month'].

    Returns:
        Total number of rows written.
    """
    if partition_cols is None:
        partition_cols = ["underlying", "year", "month"]

    input_path_obj = Path(input_path)

    # Read input
    if input_path_obj.is_dir():
        table = pq.read_table(str(input_path_obj), use_pandas_metadata=True)
    else:
        table = pq.read_table(str(input_path_obj))

    if table.num_rows == 0:
        logger.warning("Input has zero rows: %s", input_path)
        return 0

    # Add year/month columns from timestamp if not present
    if "timestamp" in table.column_names:
        import pyarrow.compute as pc

        ts_col = table.column("timestamp")

        if "year" in partition_cols and "year" not in table.column_names:
            years = pc.year(ts_col)
            table = table.append_column("year", years)

        if "month" in partition_cols and "month" not in table.column_names:
            months = pc.month(ts_col)
            table = table.append_column("month", months)

    # Sort by timestamp before writing
    if "timestamp" in table.column_names:
        import pyarrow.compute as pc
        sort_indices = pc.sort_indices(table, sort_keys=[("timestamp", "ascending")])
        table = table.take(sort_indices)

    # Ensure output directory exists
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Filter partition_cols to only those present in the table
    available_partition_cols = [c for c in partition_cols if c in table.column_names]

    if not available_partition_cols:
        # No partition columns available, write as a single file
        output_file = os.path.join(output_dir, "data.parquet")
        pq.write_table(
            table,
            output_file,
            compression="zstd",
            use_dictionary=True,
            write_statistics=True,
        )
        logger.info("Wrote %d rows to %s (no partitioning)", table.num_rows, output_file)
    else:
        pq.write_to_dataset(
            table,
            root_path=output_dir,
            partition_cols=available_partition_cols,
            compression="zstd",
            use_dictionary=True,
            existing_data_behavior="overwrite_or_ignore",
        )
        logger.info(
            "Partitioned %d rows into %s by %s",
            table.num_rows, output_dir, available_partition_cols,
        )

    return table.num_rows


def merge_partitions(input_dir: str, output_path: str) -> int:
    """Merge multiple Parquet files (possibly Hive-partitioned) into one file.

    Reads the entire dataset, sorts by timestamp, and writes a single
    Parquet file with ZSTD compression.

    Args:
        input_dir: Directory containing Parquet files (Hive-partitioned OK).
        output_path: Path for the output merged Parquet file.

    Returns:
        Total number of rows in the merged file.
    """
    dataset = pq.ParquetDataset(input_dir, use_legacy_dataset=False)
    table = dataset.read()

    if table.num_rows == 0:
        logger.warning("No rows found in %s", input_dir)
        return 0

    # Sort by timestamp if available
    if "timestamp" in table.column_names:
        import pyarrow.compute as pc
        sort_indices = pc.sort_indices(table, sort_keys=[("timestamp", "ascending")])
        table = table.take(sort_indices)

    # Ensure parent directory exists
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    pq.write_table(
        table,
        output_path,
        compression="zstd",
        use_dictionary=True,
        write_statistics=True,
    )

    logger.info("Merged %d rows from %s into %s", table.num_rows, input_dir, output_path)
    return table.num_rows


def validate_schema(path: str) -> dict:
    """Check if a Parquet file matches the expected market_data schema.

    Args:
        path: Path to a Parquet file.

    Returns:
        Dict with:
            - valid (bool): True if all required columns are present.
            - missing_required (list): Required columns not found.
            - missing_optional (list): Optional columns not found.
            - extra_columns (list): Columns not in expected schema.
            - type_mismatches (list): Columns with unexpected types.
            - row_count (int): Number of rows.
            - schema (dict): Detected column name -> type mapping.
    """
    try:
        parquet_file = pq.ParquetFile(path)
    except Exception as e:
        return {
            "valid": False,
            "error": f"Cannot read Parquet file: {e}",
            "missing_required": list(REQUIRED_COLUMNS),
            "missing_optional": [],
            "extra_columns": [],
            "type_mismatches": [],
            "row_count": 0,
            "schema": {},
        }

    schema = parquet_file.schema_arrow
    col_names = set(schema.names)
    detected = {name: str(schema.field(name).type) for name in schema.names}

    missing_required = sorted(REQUIRED_COLUMNS - col_names)
    optional_cols = set(EXPECTED_FIELDS.keys()) - REQUIRED_COLUMNS
    missing_optional = sorted(optional_cols - col_names)
    extra_columns = sorted(col_names - set(EXPECTED_FIELDS.keys()))

    # Check type compatibility (loose check: numeric -> numeric is OK)
    type_mismatches = []
    for col_name, expected_type in EXPECTED_FIELDS.items():
        if col_name not in col_names:
            continue
        actual_type = schema.field(col_name).type
        # Allow compatible numeric types
        if _is_numeric(expected_type) and _is_numeric(actual_type):
            continue
        if _is_string(expected_type) and _is_string(actual_type):
            continue
        if _is_temporal(expected_type) and _is_temporal(actual_type):
            continue
        if actual_type != expected_type:
            type_mismatches.append({
                "column": col_name,
                "expected": str(expected_type),
                "actual": str(actual_type),
            })

    is_valid = len(missing_required) == 0

    return {
        "valid": is_valid,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
        "extra_columns": extra_columns,
        "type_mismatches": type_mismatches,
        "row_count": parquet_file.metadata.num_rows,
        "schema": detected,
    }


def _is_numeric(t: pa.DataType) -> bool:
    """Check if a PyArrow type is numeric."""
    return (
        pa.types.is_integer(t)
        or pa.types.is_floating(t)
        or pa.types.is_decimal(t)
    )


def _is_string(t: pa.DataType) -> bool:
    """Check if a PyArrow type is string-like."""
    return pa.types.is_string(t) or pa.types.is_large_string(t) or pa.types.is_utf8(t)


def _is_temporal(t: pa.DataType) -> bool:
    """Check if a PyArrow type is temporal (date/time/timestamp)."""
    return (
        pa.types.is_timestamp(t)
        or pa.types.is_date(t)
        or pa.types.is_time(t)
    )
