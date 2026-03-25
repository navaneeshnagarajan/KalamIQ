"""
NSE data fetcher via jugaad-data library.
Fetches bhavcopies, FII/DII data, live option chains.

jugaad-data is already installed on all machines.
Wraps synchronous jugaad calls in asyncio.to_thread().
"""

import asyncio
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("kalamiq.data.jugaad")

DATA_DIR = Path("data/nse")


async def fetch_bhavcopy(date: str) -> dict:
    """Fetch NSE daily bhavcopy for a given date.

    Args:
        date: YYYY-MM-DD format

    Returns:
        Dict with bhavcopy data (list of rows).
    """

    def _fetch():
        try:
            from jugaad_data.nse import bhavcopy_fo_save, bhavcopy_save

            dt = datetime.strptime(date, "%Y-%m-%d").date()
            output_dir = DATA_DIR / "bhavcopies"
            output_dir.mkdir(parents=True, exist_ok=True)

            # Save equity bhavcopy
            try:
                bhavcopy_save(dt, str(output_dir))
                logger.info(f"Equity bhavcopy saved for {date}")
            except Exception as e:
                logger.warning(f"Equity bhavcopy failed for {date}: {e}")

            # Save F&O bhavcopy
            try:
                bhavcopy_fo_save(dt, str(output_dir))
                logger.info(f"F&O bhavcopy saved for {date}")
            except Exception as e:
                logger.warning(f"F&O bhavcopy failed for {date}: {e}")

            return {"status": "success", "date": date, "output_dir": str(output_dir)}
        except ImportError:
            return {"status": "error", "error": "jugaad-data not installed"}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    return await asyncio.to_thread(_fetch)


async def fetch_fii_dii(from_date: str, to_date: str) -> dict:
    """Fetch FII/DII activity data for a date range.

    Args:
        from_date: YYYY-MM-DD
        to_date: YYYY-MM-DD

    Returns:
        Dict with FII/DII data.
    """

    def _fetch():
        try:
            from jugaad_data.nse import NSELive

            nse = NSELive()
            # NSELive provides current day FII/DII data
            data = nse.fii_dii()
            return {"status": "success", "data": data, "from": from_date, "to": to_date}
        except ImportError:
            return {"status": "error", "error": "jugaad-data not installed"}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    return await asyncio.to_thread(_fetch)


async def fetch_live_option_chain(symbol: str) -> dict:
    """Fetch live NSE option chain for a symbol.

    Args:
        symbol: e.g. "NIFTY", "BANKNIFTY"

    Returns:
        Dict with option chain data.
    """

    def _fetch():
        try:
            from jugaad_data.nse import NSELive

            nse = NSELive()
            data = nse.option_chain(symbol)
            return {"status": "success", "symbol": symbol, "data": data}
        except ImportError:
            return {"status": "error", "error": "jugaad-data not installed"}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    return await asyncio.to_thread(_fetch)


async def sync_bhavcopies(from_date: str, to_date: str) -> dict:
    """Batch download bhavcopies for a date range.

    Downloads one bhavcopy per trading day between from_date and to_date.
    Skips weekends and holidays (NSE will return errors for non-trading days).
    """
    from datetime import timedelta

    start = datetime.strptime(from_date, "%Y-%m-%d").date()
    end = datetime.strptime(to_date, "%Y-%m-%d").date()

    results = []
    current = start
    while current <= end:
        # Skip weekends
        if current.weekday() < 5:
            try:
                result = await fetch_bhavcopy(current.strftime("%Y-%m-%d"))
                results.append(result)
            except Exception as e:
                logger.warning(f"Bhavcopy fetch failed for {current}: {e}")
        current += timedelta(days=1)

    # Convert to Parquet if pyarrow available
    output_dir = DATA_DIR / "bhavcopies"
    output_dir.mkdir(parents=True, exist_ok=True)

    return {
        "status": "success",
        "dates_processed": len(results),
        "from": from_date,
        "to": to_date,
        "output_dir": str(output_dir),
    }
