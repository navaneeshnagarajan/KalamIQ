import os
import sys
import json
import logging
import argparse
from datetime import datetime, timedelta
import pandas as pd
import requests
import time

# Attempt to configure basic logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('DhanDownloader')

# Dhan API Endpoint for rolling options
DHAN_ROLLING_OPTION_API = "https://api.dhan.co/v2/charts/rollingoption"
MAX_REQUESTS_PER_DAY = 100000

class DhanOptionsDownloader:
    def __init__(self, output_dir, client_id=None, access_token=None):
        self.output_dir = output_dir
        self.client_id = client_id or os.environ.get("DHAN_CLIENT_ID")
        self.access_token = access_token or os.environ.get("DHAN_ACCESS_TOKEN")
        
        if not self.client_id or not self.access_token:
            logger.error("DHAN_CLIENT_ID and DHAN_ACCESS_TOKEN environment variables must be set.")
            sys.exit(1)

        self.headers = {
            "access-token": self.access_token,
            "client-id": self.client_id,
            "Content-Type": "application/json"
        }
        
        self.session = requests.Session()
        self.session.headers.update(self.headers)

        # Initialize checkpointing
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            
        self.checkpoint_file = os.path.join(self.output_dir, "checkpoints.json")
        self.checkpoints = self._load_checkpoints()
        self.requests_made_today = 0
        self.daily_reset_time = datetime.now() + timedelta(days=1)
        self.daily_reset_time = self.daily_reset_time.replace(hour=0, minute=0, second=0, microsecond=0)

    def _load_checkpoints(self):
        if os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load checkpoints: {e}")
        return []

    def _save_checkpoint(self, checkpoint_id):
        if checkpoint_id not in self.checkpoints:
            self.checkpoints.append(checkpoint_id)
            try:
                # Save atomically
                temp_file = self.checkpoint_file + ".tmp"
                with open(temp_file, 'w') as f:
                    json.dump(self.checkpoints, f)
                os.replace(temp_file, self.checkpoint_file)
            except Exception as e:
                logger.error(f"Failed to save checkpoint: {e}")

    def _wait_for_rate_limit(self):
        """Implement simple rate limit handling for 100K calls per day."""
        now = datetime.now()
        if now >= self.daily_reset_time:
            self.requests_made_today = 0
            self.daily_reset_time = now + timedelta(days=1)
            self.daily_reset_time = self.daily_reset_time.replace(hour=0, minute=0, second=0, microsecond=0)

        if self.requests_made_today >= MAX_REQUESTS_PER_DAY - 1000:
            sleep_seconds = (self.daily_reset_time - now).total_seconds() + 60
            logger.warning(f"Approaching daily rate limit of {MAX_REQUESTS_PER_DAY}. Sleeping for {sleep_seconds} seconds until reset.")
            time.sleep(max(0, sleep_seconds))
            self.requests_made_today = 0
            self.daily_reset_time = datetime.now() + timedelta(days=1)
            self.daily_reset_time = self.daily_reset_time.replace(hour=0, minute=0, second=0, microsecond=0)
            
        # Give a tiny buffer between requests to be nice to API
        time.sleep(0.05)
        self.requests_made_today += 1

    def fetch_data(self, security_id, expiry_flag, expiry_code, strike_offset, option_type, from_date, to_date):
        payload = {
            "exchangeSegment": "IDX_O",
            "securityId": security_id,
            "expiryFlag": expiry_flag,
            "expiryCode": expiry_code,
            "strike": strike_offset,
            "drvOptionType": option_type,
            "instrument": "OPTIDX",
            "requiredData": ["open", "high", "low", "close", "volume", "iv", "oi", "spot", "strike"],
            "fromDate": from_date.strftime("%Y-%m-%d"),
            "toDate": to_date.strftime("%Y-%m-%d"),
            "timeInterval": "1"
        }

        self._wait_for_rate_limit()
        
        try:
            response = self.session.post(DHAN_ROLLING_OPTION_API, json=payload)
            response.raise_for_status()
            data = response.json()
            
            if data and data.get('status') == 'success' and 'data' in data:
                return data['data']
            else:
                logger.warning(f"API returned no valid data format for payload: {payload}, Response: {data}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response details: {e.response.text}")
            # Small backoff on error
            time.sleep(2)
            return None

    def process_and_save(self, data, symbol_name, from_date, to_date):
        if not data or 'start_Time' not in data or not data['start_Time']:
            logger.debug("No OHLC timestamps in data.")
            return False

        try:
            # The structure returned by Dhan requires converting arrays into dataframe columns
            df = pd.DataFrame()
            
            # Epoch timestamps are in seconds or milliseconds. Dhan API usually returns seconds * 10 or similar but assuming standardized Unix seconds or needs conversion
            # Convert internal Dhan representation (typically integer seconds or similar format based on docs - here we assume seconds or string dates, mapping accordingly)
            df['timestamp'] = pd.to_datetime(data['start_Time'], unit='s' if isinstance(data['start_Time'][0], (int, float)) and data['start_Time'][0] > 100000000 else None)
            
            for key in ["open", "high", "low", "close", "volume", "iv", "oi", "spot", "strike"]:
                if key in data and data[key]:
                    df[key] = data[key]
                else:
                    df[key] = pd.NA

            # Add context columns for partition grouping
            df['symbol'] = symbol_name
            df['year'] = df['timestamp'].dt.year
            df['month'] = df['timestamp'].dt.month
            
            # Hive partition save
            for (year, month), partition_df in df.groupby(['year', 'month']):
                partition_dir = os.path.join(self.output_dir, f"symbol={symbol_name}", f"year={year}", f"month={month:02d}")
                os.makedirs(partition_dir, exist_ok=True)
                
                filename = f"rolling_{from_date.strftime('%Y%m%d')}_{to_date.strftime('%Y%m%d')}.parquet"
                file_path = os.path.join(partition_dir, filename)
                
                # ZSTD compression is good for duckdb
                partition_df.drop(columns=['year', 'month']).to_parquet(file_path, engine='pyarrow', compression='zstd', index=False)
                
            return True

        except Exception as e:
            logger.error(f"Failed to process data into Parquet: {e}")
            return False

    def run_download(self, security_id, symbol_name, years=5):
        logger.info(f"Starting download for {symbol_name} ({security_id}) for last {years} years.")
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=years*365)
        
        # Dhan Rolling Option parameters per Blueprint
        expiry_flags = ["WEEK", "MONTH"]
        expiry_codes = [1, 2, 3] # near, next, far
        option_types = ["CALL", "PUT"]
        strike_offsets = ["ATM"] + [f"ATM+{i}" for i in range(1, 11)] + [f"ATM-{i}" for i in range(1, 11)]

        # Chunk the 5 years into 30-day windows
        windows = []
        curr_date = start_date
        while curr_date < end_date:
            next_date = min(curr_date + timedelta(days=30), end_date)
            windows.append((curr_date, next_date))
            curr_date = next_date

        for from_date, to_date in windows:
            for flag in expiry_flags:
                for code in expiry_codes:
                    for opt_type in option_types:
                        for offset in strike_offsets:
                            
                            # Create a unique checkpoint string
                            checkpoint_id = f"{security_id}_{flag}_{code}_{opt_type}_{offset}_{from_date.strftime('%Y%m%d')}_{to_date.strftime('%Y%m%d')}"
                            
                            if checkpoint_id in self.checkpoints:
                                logger.debug(f"Skipping {checkpoint_id} (already downloaded).")
                                continue
                                
                            logger.info(f"Fetching {symbol_name} {flag} ({code}) {opt_type} {offset} from {from_date.date()} to {to_date.date()}")
                            
                            data = self.fetch_data(security_id, flag, code, offset, opt_type, from_date, to_date)
                            if data:
                                success = self.process_and_save(data, symbol_name, from_date, to_date)
                                if success:
                                    self._save_checkpoint(checkpoint_id)
                            else:
                                logger.debug(f"No data returned for window {checkpoint_id}")
                                # Mark as checkpoint anyways to avoid infinite retries on sparse data, but maybe log it differently
                                self._save_checkpoint(checkpoint_id)


def main():
    parser = argparse.ArgumentParser(description="Download 5 years of Dhan rolling expired options data.")
    parser.add_argument("--output", required=True, help="Output directory for Parquet files.")
    parser.add_argument("--years", type=int, default=5, help="Number of years to download (default 5).")
    
    args = parser.parse_args()

    downloader = DhanOptionsDownloader(output_dir=args.output)
    
    # 13 = NIFTY, 25 = BANKNIFTY
    targets = [
        ("13", "NIFTY"),
        ("25", "BANKNIFTY")
    ]
    
    for sec_id, name in targets:
        downloader.run_download(security_id=sec_id, symbol_name=name, years=args.years)
        
    logger.info(f"Download script completed successfully. Outputs saved to {args.output}")

if __name__ == "__main__":
    main()
