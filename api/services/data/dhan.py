"""
Dhan Rolling Option API client.
Downloads 5yr expired options history to Parquet files.

Uses Dhan v2 API (Rolling Options endpoint) via async httpx.
Stores data as Parquet with Hive partitioning:
  data/options/{symbol}/year={YYYY}/month={MM}/data.parquet
"""

import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import httpx

logger = logging.getLogger("kalamiq.data.dhan")

DHAN_API_BASE = "https://api.dhan.co/v2"
DATA_DIR = Path("data/options")


def _get_token() -> str:
    """Get Dhan access token from settings or env."""
    token = os.environ.get("DHAN_ACCESS_TOKEN", "")
    if not token:
        try:
            import json

            import aiosqlite
            import asyncio

            async def _load():
                from api.core.database import get_db_path

                async with aiosqlite.connect(get_db_path()) as db:
                    db.row_factory = aiosqlite.Row
                    cursor = await db.execute(
                        "SELECT settings_json FROM user_settings WHERE user_id = 1"
                    )
                    row = await cursor.fetchone()
                    if row and row["settings_json"]:
                        data = json.loads(row["settings_json"])
                        return data.get("api_keys", {}).get("dhan_access_token", "")
                return ""

            token = asyncio.get_event_loop().run_until_complete(_load())
        except Exception:
            pass
    return token


async def download_expired_options(
    symbol: str, from_date: str, to_date: str
) -> Path:
    """Download expired options data from Dhan and save to Parquet.

    Args:
        symbol: e.g. "NIFTY", "BANKNIFTY"
        from_date: YYYY-MM-DD
        to_date: YYYY-MM-DD

    Returns:
        Path to the output directory.
    """
    token = _get_token()
    if not token:
        raise ValueError("DHAN_ACCESS_TOKEN not configured")

    output_dir = DATA_DIR / symbol
    output_dir.mkdir(parents=True, exist_ok=True)

    headers = {
        "access-token": token,
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(
        base_url=DHAN_API_BASE,
        timeout=httpx.Timeout(60.0),
        headers=headers,
    ) as client:
        # Dhan Rolling Option API endpoint
        resp = await client.post(
            "/charts/historical",
            json={
                "symbol": symbol,
                "exchangeSegment": "NSE_FNO",
                "instrument": "OPTIDX",
                "fromDate": from_date,
                "toDate": to_date,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    if not data:
        logger.warning(f"No data returned for {symbol} {from_date} to {to_date}")
        return output_dir

    # Convert to Parquet using pyarrow
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq

        if isinstance(data, list) and len(data) > 0:
            table = pa.Table.from_pylist(data)
            # Hive-partitioned by year/month from the first date
            dt = datetime.strptime(from_date, "%Y-%m-%d")
            part_dir = output_dir / f"year={dt.year}" / f"month={dt.month:02d}"
            part_dir.mkdir(parents=True, exist_ok=True)
            pq.write_table(table, part_dir / "data.parquet")
            logger.info(f"Wrote {len(data)} rows to {part_dir}/data.parquet")
    except ImportError:
        logger.error("pyarrow not installed, cannot write Parquet")

    return output_dir


async def get_available_expiries(symbol: str) -> list[str]:
    """List available expiry dates for a symbol from Dhan."""
    token = _get_token()
    if not token:
        return []

    headers = {"access-token": token, "Content-Type": "application/json"}
    async with httpx.AsyncClient(
        base_url=DHAN_API_BASE,
        timeout=httpx.Timeout(30.0),
        headers=headers,
    ) as client:
        resp = await client.get(f"/marketfeed/expiry/{symbol}")
        if resp.status_code == 200:
            data = resp.json()
            return data.get("data", [])
    return []


async def incremental_sync(symbol: str = "NIFTY") -> dict:
    """Download only data newer than the last sync.

    Checks existing Parquet files to find the latest date,
    then downloads from there to today.
    """
    output_dir = DATA_DIR / symbol
    latest_date = None

    if output_dir.exists():
        # Find the latest year/month directory
        year_dirs = sorted(output_dir.glob("year=*"), reverse=True)
        for yd in year_dirs:
            month_dirs = sorted(yd.glob("month=*"), reverse=True)
            for md in month_dirs:
                year = int(yd.name.split("=")[1])
                month = int(md.name.split("=")[1])
                latest_date = datetime(year, month, 1)
                break
            if latest_date:
                break

    if latest_date is None:
        # No existing data: download last 1 year
        from_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    else:
        from_date = latest_date.strftime("%Y-%m-%d")

    to_date = datetime.now().strftime("%Y-%m-%d")

    if from_date >= to_date:
        return {"status": "up_to_date", "symbol": symbol}

    await download_expired_options(symbol, from_date, to_date)
    return {"status": "synced", "symbol": symbol, "from": from_date, "to": to_date}
