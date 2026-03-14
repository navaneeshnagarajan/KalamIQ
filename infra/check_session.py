#!/usr/bin/env python3
"""
KalamIQ — OpenAlgo Session Health Check

Runs daily at 9:10 AM IST via cron (5 min before market opens at 9:15).
Verifies OpenAlgo is running, API key is valid, and broker session is alive.
Optionally sends Telegram alerts on failure.

Cron entry (Ubuntu):
  10 9 * * 1-5 cd ~/KalamIQ && python3 infra/check_session.py >> /var/log/trading/session.log 2>&1

Required environment variables:
  OPENALGO_API_KEY    - OpenAlgo API key for authentication

Optional environment variables:
  OPENALGO_HOST       - OpenAlgo base URL (default: http://127.0.0.1:5000)
  TELEGRAM_BOT_TOKEN  - Telegram bot token for failure alerts
  TELEGRAM_CHAT_ID    - Telegram chat ID for failure alerts
"""

import os
import sys
import logging
from datetime import datetime, date
from zoneinfo import ZoneInfo

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

IST = ZoneInfo("Asia/Kolkata")

OPENALGO_HOST = os.environ.get("OPENALGO_HOST", "http://127.0.0.1:5000")
OPENALGO_API_KEY = os.environ.get("OPENALGO_API_KEY")

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

REQUEST_TIMEOUT = 15  # seconds

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
    stream=sys.stdout,
)
log = logging.getLogger("check_session")

# ---------------------------------------------------------------------------
# Holiday check (same pattern as auto_login.py)
# ---------------------------------------------------------------------------

def is_trading_day(today: date | None = None) -> bool:
    """Return False on weekends and NSE holidays (via jugaad-data)."""
    today = today or datetime.now(IST).date()

    # Weekend check
    if today.weekday() >= 5:
        log.info("Skipping — weekend (%s)", today.strftime("%A"))
        return False

    # NSE holiday check via jugaad-data
    try:
        from jugaad_data.nse import NSELive
        nse = NSELive()
        holidays_raw = nse.holiday_list()
        # holidays_raw is a dict with "CM" (capital market) key
        cm_holidays = holidays_raw.get("CM", [])
        holiday_dates = set()
        for h in cm_holidays:
            try:
                hd = datetime.strptime(h["tradingDate"], "%d-%b-%Y").date()
                holiday_dates.add(hd)
            except (KeyError, ValueError):
                continue
        if today in holiday_dates:
            desc = next(
                (h.get("description", "NSE Holiday") for h in cm_holidays
                 if datetime.strptime(h["tradingDate"], "%d-%b-%Y").date() == today),
                "NSE Holiday",
            )
            log.info("Skipping — NSE holiday: %s", desc)
            return False
    except ImportError:
        log.warning("jugaad-data not installed — skipping holiday check")
    except Exception as exc:
        log.warning("Holiday check failed (%s) — proceeding anyway", exc)

    return True

# ---------------------------------------------------------------------------
# Telegram alert
# ---------------------------------------------------------------------------

def send_telegram_alert(message: str) -> None:
    """Send a Telegram message if bot token and chat ID are configured."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        log.info("Telegram not configured — skipping alert")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
    }
    try:
        resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        log.info("Telegram alert sent successfully")
    except Exception as exc:
        log.error("Failed to send Telegram alert: %s", exc)

# ---------------------------------------------------------------------------
# Health checks
# ---------------------------------------------------------------------------

def check_openalgo_running() -> bool:
    """Check that OpenAlgo web server is reachable."""
    url = OPENALGO_HOST
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT)
        # Any HTTP response means the server is up (even redirects/login pages)
        log.info("OpenAlgo is running (HTTP %d)", resp.status_code)
        return True
    except requests.ConnectionError:
        log.error("OpenAlgo is NOT reachable at %s — connection refused", url)
        return False
    except requests.Timeout:
        log.error("OpenAlgo at %s — request timed out after %ds", url, REQUEST_TIMEOUT)
        return False
    except Exception as exc:
        log.error("OpenAlgo check failed: %s", exc)
        return False


def check_broker_session(api_key: str) -> bool:
    """Check that the broker session is alive by calling the funds endpoint."""
    url = f"{OPENALGO_HOST}/api/v1/funds"
    payload = {"apikey": api_key}
    try:
        resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        # Check for error status in response
        status = data.get("status")
        if status == "error":
            error_msg = data.get("message", "Unknown error")
            log.error("Broker session check failed — API returned error: %s", error_msg)
            return False

        # Valid response should have fund data
        if status == "success" or data.get("data"):
            log.info("Broker session is alive — funds data received")
            return True

        # Unexpected response shape
        log.warning("Unexpected funds response: %s", data)
        return False

    except requests.HTTPError as exc:
        log.error("Funds API returned HTTP %d: %s", exc.response.status_code, exc)
        return False
    except requests.ConnectionError:
        log.error("Funds API not reachable at %s", url)
        return False
    except requests.Timeout:
        log.error("Funds API timed out after %ds", REQUEST_TIMEOUT)
        return False
    except Exception as exc:
        log.error("Broker session check failed: %s", exc)
        return False

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    now = datetime.now(IST)
    log.info("=" * 60)
    log.info("KalamIQ Session Check — %s IST", now.strftime("%Y-%m-%d %H:%M:%S"))
    log.info("=" * 60)

    # Check trading day
    if not is_trading_day():
        return 0

    # Validate required env vars
    if not OPENALGO_API_KEY:
        log.error("Missing required environment variable: OPENALGO_API_KEY")
        return 1

    failures = []

    # Check 1: OpenAlgo server is running
    log.info("--- Check 1: OpenAlgo server reachability ---")
    if not check_openalgo_running():
        failures.append("OpenAlgo server is not reachable")

    # Check 2: API key is valid + broker session is alive
    if not failures:
        log.info("--- Check 2: Broker session (funds API) ---")
        if not check_broker_session(OPENALGO_API_KEY):
            failures.append("Broker session is dead or API key is invalid")

    # Report results
    if failures:
        summary = "; ".join(failures)
        log.error("SESSION CHECK FAILED: %s", summary)

        alert_msg = (
            f"<b>KalamIQ Session Check FAILED</b>\n"
            f"Time: {now.strftime('%Y-%m-%d %H:%M:%S')} IST\n"
            f"Host: {OPENALGO_HOST}\n"
            f"Issues: {summary}\n"
            f"\nMarket opens in 5 minutes — manual intervention required!"
        )
        send_telegram_alert(alert_msg)
        return 1

    log.info("All checks passed — session is healthy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
