#!/usr/bin/env python3
"""
KalamIQ — Dhan Broker Auto-Login via TOTP

Runs daily at 8:30 AM IST via cron (after OpenAlgo SESSION_EXPIRY_TIME=08:00).
Generates a fresh Dhan access token using pyotp, updates OpenAlgo's .env,
and restarts the OpenAlgo service.

Cron entry (Ubuntu):
  30 8 * * 1-5 cd ~/KalamIQ && python3 infra/auto_login.py >> /var/log/trading/login.log 2>&1

Required environment variables:
  DHAN_TOTP_SECRET    - Base32 TOTP secret from Dhan 2FA QR code
  DHAN_CLIENT_ID      - Dhan client ID (e.g., "1100012345")
  DHAN_PIN            - Dhan 6-digit login PIN
  OPENALGO_ENV_PATH   - Path to OpenAlgo .env file (default: ~/openalgo/.env)
"""

import os
import sys
import time
import logging
import subprocess
from datetime import datetime, date
from pathlib import Path

import pyotp
import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DHAN_AUTH_URL = "https://auth.dhan.co/app/generateAccessToken"
MAX_RETRIES = 3
RETRY_INTERVAL_SEC = 30
TOTP_SAFETY_MARGIN_SEC = 5  # Wait for next code if <5s left in period

OPENALGO_ENV_PATH = os.environ.get(
    "OPENALGO_ENV_PATH",
    str(Path.home() / "openalgo" / ".env"),
)
OPENALGO_SERVICE_NAME = os.environ.get("OPENALGO_SERVICE_NAME", "openalgo")

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
    stream=sys.stdout,
)
log = logging.getLogger("auto_login")

# ---------------------------------------------------------------------------
# Holiday check
# ---------------------------------------------------------------------------

def is_trading_day(today: date | None = None) -> bool:
    """Return False on weekends and NSE holidays (via jugaad-data)."""
    today = today or date.today()

    # Weekend check
    if today.weekday() >= 5:
        log.info("Skipping — weekend (%s)", today.strftime("%A"))
        return False

    # NSE holiday check via jugaad-data
    try:
        from jugaad_data.nse import NSELive
        nse = NSELive()
        holidays_raw = nse.holidays()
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
# TOTP generation with timing safety
# ---------------------------------------------------------------------------

def generate_totp(secret: str) -> str:
    """Generate a TOTP code, waiting if too close to period boundary."""
    totp = pyotp.TOTP(secret)
    remaining = totp.interval - (time.time() % totp.interval)

    if remaining < TOTP_SAFETY_MARGIN_SEC:
        wait = remaining + 1  # wait into next period
        log.info(
            "TOTP period expires in %.1fs — waiting %.1fs for fresh code",
            remaining, wait,
        )
        time.sleep(wait)

    code = totp.now()
    log.info("TOTP code generated successfully")
    return code

# ---------------------------------------------------------------------------
# Dhan token generation
# ---------------------------------------------------------------------------

def fetch_dhan_token(client_id: str, pin: str, totp_code: str) -> str:
    """Call Dhan's generateAccessToken API. Returns access token string."""
    payload = {
        "client_id": client_id,
        "pin": pin,
        "totp": totp_code,
    }
    resp = requests.post(DHAN_AUTH_URL, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    # Dhan returns {"accessToken": "...", ...} on success
    token = data.get("accessToken") or data.get("access_token")
    if not token:
        raise ValueError(f"No access token in response: {data}")

    log.info("Dhan access token obtained (length=%d)", len(token))
    return token

# ---------------------------------------------------------------------------
# OpenAlgo .env update
# ---------------------------------------------------------------------------

def update_openalgo_env(client_id: str, access_token: str) -> None:
    """Update BROKER_API_KEY in OpenAlgo's .env file.

    OpenAlgo Dhan format: BROKER_API_KEY = 'clientid:::apikey'
    """
    env_path = Path(OPENALGO_ENV_PATH)
    if not env_path.exists():
        raise FileNotFoundError(f"OpenAlgo .env not found: {env_path}")

    content = env_path.read_text()
    new_value = f"BROKER_API_KEY = '{client_id}:::{access_token}'"

    lines = content.splitlines()
    updated = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("BROKER_API_KEY"):
            old_line = line
            lines[i] = new_value
            updated = True
            log.info("Updated BROKER_API_KEY in %s", env_path)
            break

    if not updated:
        # Append if not found
        lines.append(new_value)
        log.info("Added BROKER_API_KEY to %s", env_path)

    env_path.write_text("\n".join(lines) + "\n")

# ---------------------------------------------------------------------------
# OpenAlgo service restart
# ---------------------------------------------------------------------------

def restart_openalgo() -> None:
    """Restart OpenAlgo systemd service."""
    cmd = ["sudo", "systemctl", "restart", OPENALGO_SERVICE_NAME]
    log.info("Restarting OpenAlgo service: %s", " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(
            f"Failed to restart OpenAlgo: {result.stderr.strip()}"
        )
    log.info("OpenAlgo service restarted successfully")

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    log.info("=" * 60)
    log.info("KalamIQ Auto-Login — %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S IST"))
    log.info("=" * 60)

    # Check trading day
    if not is_trading_day():
        return 0

    # Load credentials from environment
    totp_secret = os.environ.get("DHAN_TOTP_SECRET")
    client_id = os.environ.get("DHAN_CLIENT_ID")
    pin = os.environ.get("DHAN_PIN")

    missing = []
    if not totp_secret:
        missing.append("DHAN_TOTP_SECRET")
    if not client_id:
        missing.append("DHAN_CLIENT_ID")
    if not pin:
        missing.append("DHAN_PIN")
    if missing:
        log.error("Missing environment variables: %s", ", ".join(missing))
        return 1

    # Retry loop
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            log.info("Attempt %d/%d", attempt, MAX_RETRIES)

            # Step 1: Generate TOTP
            totp_code = generate_totp(totp_secret)

            # Step 2: Get Dhan access token
            access_token = fetch_dhan_token(client_id, pin, totp_code)

            # Step 3: Update OpenAlgo .env
            update_openalgo_env(client_id, access_token)

            # Step 4: Restart OpenAlgo
            restart_openalgo()

            log.info("Login successful on attempt %d", attempt)
            return 0

        except Exception as exc:
            log.error("Attempt %d failed: %s", attempt, exc)
            if attempt < MAX_RETRIES:
                log.info("Retrying in %ds...", RETRY_INTERVAL_SEC)
                time.sleep(RETRY_INTERVAL_SEC)

    log.error("All %d attempts failed — manual intervention required", MAX_RETRIES)
    return 1


if __name__ == "__main__":
    sys.exit(main())
