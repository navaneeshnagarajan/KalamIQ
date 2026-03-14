"""
KalamIQ — NSE Data Fetcher via jugaad-data

Provides live and historical NSE market data including option chains,
index quotes, F&O historical data, bhavcopies, FII/DII activity,
and trading holiday calendars.

Usage:
    python data/jugaad_fetcher.py --action option_chain --symbol NIFTY
    python data/jugaad_fetcher.py --action index_quote --symbol "NIFTY 50"
    python data/jugaad_fetcher.py --action historical_index --symbol "NIFTY 50" --start 2025-01-01 --end 2025-03-01
    python data/jugaad_fetcher.py --action historical_fno --symbol NIFTY --start 2025-01-01 --end 2025-03-01 --expiry 2025-01-30 --strike 23000 --option_type CE
    python data/jugaad_fetcher.py --action bhavcopy --date 2025-03-10 --output ./bhavcopies
    python data/jugaad_fetcher.py --action fii_dii --date 2025-03-10
    python data/jugaad_fetcher.py --action holidays --year 2026
"""

import os
import sys
import time
import logging
import argparse
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd

from jugaad_data.nse import (
    NSELive,
    stock_df,
    index_df,
    derivatives_df,
    bhavcopy_save,
    bhavcopy_fo_save,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("data.jugaad")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
NSE_RATE_LIMIT_SECONDS = 3  # NSE blocks aggressive requests
MAX_RETRIES = 3
RETRY_BACKOFF = 5  # seconds between retries


class NSEFetcher:
    """Unified NSE data fetcher built on top of jugaad-data.

    All live methods enforce a minimum 3-second gap between NSE requests
    to avoid IP-based rate limiting.
    """

    def __init__(self):
        self._nse_live: Optional[NSELive] = None
        self._last_request_time: float = 0.0

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _get_nse_live(self) -> NSELive:
        """Lazily initialise NSELive (creates a session + fetches cookies)."""
        if self._nse_live is None:
            logger.info("Initialising NSELive session (fetching cookies)...")
            self._nse_live = NSELive()
            self._last_request_time = time.time()
        return self._nse_live

    def _rate_limit(self) -> None:
        """Ensure at least NSE_RATE_LIMIT_SECONDS between live requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < NSE_RATE_LIMIT_SECONDS:
            wait = NSE_RATE_LIMIT_SECONDS - elapsed
            logger.debug("Rate-limiting: sleeping %.1f s", wait)
            time.sleep(wait)
        self._last_request_time = time.time()

    def _retry(self, func, *args, **kwargs):
        """Call *func* with retries and exponential back-off."""
        last_exc = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Attempt %d/%d failed for %s: %s",
                    attempt,
                    MAX_RETRIES,
                    func.__name__,
                    exc,
                )
                if attempt < MAX_RETRIES:
                    backoff = RETRY_BACKOFF * attempt
                    logger.info("Retrying in %d s ...", backoff)
                    time.sleep(backoff)
                    # Re-create session in case cookies expired
                    self._nse_live = None
        raise RuntimeError(
            f"All {MAX_RETRIES} attempts failed for {func.__name__}"
        ) from last_exc

    # ------------------------------------------------------------------
    # 1. Live option chain
    # ------------------------------------------------------------------
    def live_option_chain(self, symbol: str = "NIFTY") -> pd.DataFrame:
        """Fetch the live NSE option chain and flatten it into a DataFrame.

        Columns: strike, ce_ltp, ce_oi, ce_volume, ce_iv,
                 pe_ltp, pe_oi, pe_volume, pe_iv
        """
        nse = self._get_nse_live()
        self._rate_limit()

        def _fetch():
            return nse.index_option_chain(symbol)

        raw = self._retry(_fetch)
        records = raw.get("records", {}).get("data", [])
        if not records:
            logger.warning("No option chain records returned for %s", symbol)
            return pd.DataFrame()

        rows = []
        for rec in records:
            strike = rec.get("strikePrice")
            ce = rec.get("CE", {})
            pe = rec.get("PE", {})
            rows.append(
                {
                    "strike": strike,
                    "ce_ltp": ce.get("lastPrice"),
                    "ce_oi": ce.get("openInterest"),
                    "ce_volume": ce.get("totalTradedVolume"),
                    "ce_iv": ce.get("impliedVolatility"),
                    "pe_ltp": pe.get("lastPrice"),
                    "pe_oi": pe.get("openInterest"),
                    "pe_volume": pe.get("totalTradedVolume"),
                    "pe_iv": pe.get("impliedVolatility"),
                }
            )

        df = pd.DataFrame(rows)
        logger.info(
            "Option chain for %s: %d strikes fetched", symbol, len(df)
        )
        return df

    # ------------------------------------------------------------------
    # 2. Live index quote
    # ------------------------------------------------------------------
    def live_index_quote(self, symbol: str = "NIFTY 50") -> dict:
        """Return key fields for a live index quote.

        Keys: last, open, high, low, previousClose, change, pChange
        """
        nse = self._get_nse_live()
        self._rate_limit()

        def _fetch():
            return nse.live_index(symbol)

        raw = self._retry(_fetch)
        # The response nests the target index inside data[]
        data_list = raw.get("data", [])
        target = None
        for entry in data_list:
            if entry.get("index") == symbol:
                target = entry
                break
        if target is None and data_list:
            target = data_list[0]

        if target is None:
            logger.warning("No live data found for index %s", symbol)
            return {}

        result = {
            "last": target.get("last"),
            "open": target.get("open"),
            "high": target.get("high"),
            "low": target.get("low"),
            "previousClose": target.get("previousClose"),
            "change": target.get("change"),
            "pChange": target.get("pChange"),
        }
        logger.info("Live quote for %s: last=%s", symbol, result.get("last"))
        return result

    # ------------------------------------------------------------------
    # 3. Historical index data
    # ------------------------------------------------------------------
    def historical_index(
        self,
        symbol: str = "NIFTY 50",
        start_date: date = None,
        end_date: date = None,
    ) -> pd.DataFrame:
        """Return historical OHLC index data via jugaad_data.nse.index_df.

        Dates should be datetime.date objects. Defaults to last 30 days.
        """
        if end_date is None:
            end_date = date.today()
        if start_date is None:
            start_date = end_date - timedelta(days=30)

        logger.info(
            "Fetching historical index %s from %s to %s",
            symbol,
            start_date,
            end_date,
        )

        def _fetch():
            return index_df(symbol, start_date, end_date)

        df = self._retry(_fetch)
        logger.info("Historical index %s: %d rows", symbol, len(df))
        return df

    # ------------------------------------------------------------------
    # 4. Historical F&O data
    # ------------------------------------------------------------------
    def historical_fno(
        self,
        symbol: str = "NIFTY",
        start_date: date = None,
        end_date: date = None,
        instrument: str = "OPTIDX",
        option_type: str = "CE",
        strike: float = None,
        expiry_date: date = None,
    ) -> pd.DataFrame:
        """Return historical F&O data via jugaad_data.nse.derivatives_df.

        For OPTIDX / OPTSTK, strike and option_type are required.
        expiry_date is always required by the NSE API.
        """
        if end_date is None:
            end_date = date.today()
        if start_date is None:
            start_date = end_date - timedelta(days=30)
        if expiry_date is None:
            raise ValueError(
                "expiry_date is required for historical F&O queries"
            )

        logger.info(
            "Fetching historical F&O %s %s %s strike=%s expiry=%s (%s to %s)",
            symbol,
            instrument,
            option_type,
            strike,
            expiry_date,
            start_date,
            end_date,
        )

        def _fetch():
            return derivatives_df(
                symbol,
                start_date,
                end_date,
                expiry_date,
                instrument,
                strike_price=strike,
                option_type=option_type,
            )

        df = self._retry(_fetch)
        logger.info("Historical F&O %s: %d rows", symbol, len(df))
        return df

    # ------------------------------------------------------------------
    # 5. Download bhavcopy
    # ------------------------------------------------------------------
    def download_bhavcopy(
        self,
        dt: date,
        output_dir: str = ".",
        segment: str = "fno",
    ) -> Path:
        """Download NSE bhavcopy for equity or F&O and return saved path.

        segment: 'equity' or 'fno' (default).
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        logger.info(
            "Downloading %s bhavcopy for %s to %s", segment, dt, output_path
        )

        def _fetch():
            if segment == "fno":
                return bhavcopy_fo_save(dt, str(output_path))
            else:
                return bhavcopy_save(dt, str(output_path))

        saved = self._retry(_fetch)
        saved_path = Path(saved)
        logger.info("Bhavcopy saved: %s", saved_path)
        return saved_path

    # ------------------------------------------------------------------
    # 6. FII / DII activity
    # ------------------------------------------------------------------
    def fii_dii_activity(self, dt: date = None) -> dict:
        """Fetch FII/DII buy/sell data for a given date.

        Uses the NSELive all_indices endpoint to get the latest market
        snapshot. For historical FII/DII, bhavcopies or NSE reports are
        more reliable; this returns whatever NSELive exposes.
        """
        if dt is None:
            dt = date.today()

        nse = self._get_nse_live()
        self._rate_limit()

        logger.info("Fetching FII/DII activity for %s", dt)

        def _fetch():
            # NSE exposes market turnover which includes FII/DII breakdown
            return nse.market_turnover()

        try:
            raw = self._retry(_fetch)
        except Exception:
            logger.warning(
                "market_turnover failed; FII/DII data may not be available via live API"
            )
            return {"date": str(dt), "error": "FII/DII data unavailable via live API"}

        # Extract FII/DII relevant entries from turnover data
        result = {"date": str(dt), "raw_turnover": raw}

        # Attempt to parse if the response has structured data
        if isinstance(raw, dict):
            data = raw.get("data", [])
            fii_entries = [
                e for e in data
                if isinstance(e, dict) and "FII" in str(e.get("name", "")).upper()
            ]
            dii_entries = [
                e for e in data
                if isinstance(e, dict) and "DII" in str(e.get("name", "")).upper()
            ]
            if fii_entries:
                result["fii"] = fii_entries
            if dii_entries:
                result["dii"] = dii_entries

        return result

    # ------------------------------------------------------------------
    # 7. NSE trading holidays
    # ------------------------------------------------------------------
    def nse_holidays(self, year: int = None) -> list:
        """Return list of NSE trading holidays for the given year.

        Uses NSELive().holiday_list() and filters by year.
        Returns list of datetime.date objects.
        """
        if year is None:
            year = date.today().year

        nse = self._get_nse_live()
        self._rate_limit()

        logger.info("Fetching NSE holiday list for year %d", year)

        def _fetch():
            return nse.holiday_list()

        raw = self._retry(_fetch)

        holidays = []
        # The holiday API returns categories (CM, FO, etc.)
        # each containing a list of holidays with tradingDate field
        if isinstance(raw, dict):
            for category_list in raw.values():
                if not isinstance(category_list, list):
                    continue
                for entry in category_list:
                    if not isinstance(entry, dict):
                        continue
                    date_str = entry.get("tradingDate", "")
                    try:
                        dt = datetime.strptime(date_str, "%d-%b-%Y").date()
                        if dt.year == year:
                            holidays.append(dt)
                    except (ValueError, TypeError):
                        continue

        holidays = sorted(set(holidays))
        logger.info("Found %d trading holidays for %d", len(holidays), year)
        return holidays


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def _parse_date(s: str) -> date:
    """Parse YYYY-MM-DD string into a date object."""
    return datetime.strptime(s, "%Y-%m-%d").date()


def main():
    parser = argparse.ArgumentParser(
        description="KalamIQ — NSE Data Fetcher via jugaad-data"
    )
    parser.add_argument(
        "--action",
        required=True,
        choices=[
            "option_chain",
            "index_quote",
            "historical_index",
            "historical_fno",
            "bhavcopy",
            "fii_dii",
            "holidays",
        ],
        help="Action to perform",
    )
    parser.add_argument(
        "--symbol", default="NIFTY", help="Symbol (default: NIFTY)"
    )
    parser.add_argument("--start", type=_parse_date, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", type=_parse_date, help="End date (YYYY-MM-DD)")
    parser.add_argument("--date", type=_parse_date, help="Date for bhavcopy/fii_dii (YYYY-MM-DD)")
    parser.add_argument("--expiry", type=_parse_date, help="Expiry date for F&O (YYYY-MM-DD)")
    parser.add_argument("--strike", type=float, help="Strike price for options")
    parser.add_argument(
        "--option_type", default="CE", choices=["CE", "PE"], help="Option type"
    )
    parser.add_argument(
        "--instrument",
        default="OPTIDX",
        choices=["OPTIDX", "OPTSTK", "FUTIDX", "FUTSTK"],
        help="Instrument type",
    )
    parser.add_argument("--segment", default="fno", choices=["equity", "fno"])
    parser.add_argument("--output", default=".", help="Output directory for bhavcopy")
    parser.add_argument("--year", type=int, help="Year for holidays")

    args = parser.parse_args()
    fetcher = NSEFetcher()

    if args.action == "option_chain":
        df = fetcher.live_option_chain(symbol=args.symbol)
        if not df.empty:
            print(df.to_string(index=False))
        else:
            print("No data returned.")

    elif args.action == "index_quote":
        symbol = args.symbol if " " in args.symbol else "NIFTY 50"
        quote = fetcher.live_index_quote(symbol=symbol)
        for k, v in quote.items():
            print(f"  {k}: {v}")

    elif args.action == "historical_index":
        symbol = args.symbol if " " in args.symbol else "NIFTY 50"
        df = fetcher.historical_index(
            symbol=symbol,
            start_date=args.start,
            end_date=args.end,
        )
        print(df.to_string())

    elif args.action == "historical_fno":
        if args.expiry is None:
            print("ERROR: --expiry is required for historical_fno", file=sys.stderr)
            sys.exit(1)
        df = fetcher.historical_fno(
            symbol=args.symbol,
            start_date=args.start,
            end_date=args.end,
            instrument=args.instrument,
            option_type=args.option_type,
            strike=args.strike,
            expiry_date=args.expiry,
        )
        print(df.to_string())

    elif args.action == "bhavcopy":
        dt = args.date or date.today()
        path = fetcher.download_bhavcopy(
            dt=dt, output_dir=args.output, segment=args.segment
        )
        print(f"Saved: {path}")

    elif args.action == "fii_dii":
        dt = args.date or date.today()
        data = fetcher.fii_dii_activity(dt=dt)
        import json
        print(json.dumps(data, indent=2, default=str))

    elif args.action == "holidays":
        year = args.year or date.today().year
        holidays = fetcher.nse_holidays(year=year)
        for h in holidays:
            print(h.strftime("%Y-%m-%d  %A"))

    logger.info("Done.")


if __name__ == "__main__":
    main()
