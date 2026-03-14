"""
Configuration management for AlgoMirror.

Loads and saves account configurations from a JSON file.
Thread-safe read/write with a reentrant lock.
"""

import json
import logging
import os
import threading
from pathlib import Path
from typing import List, Optional

from .models import Account

logger = logging.getLogger("algomirror.config")

# Default path: algomirror/accounts.json (next to this file)
_DEFAULT_CONFIG_PATH = Path(__file__).parent / "accounts.json"

CONFIG_PATH = Path(os.environ.get("ALGOMIRROR_CONFIG", str(_DEFAULT_CONFIG_PATH)))
PORT = int(os.environ.get("ALGOMIRROR_PORT", "8000"))
# Delay in seconds between successive order placements to avoid broker rate limits
ORDER_DELAY = float(os.environ.get("ALGOMIRROR_ORDER_DELAY", "0.1"))
# Max parallel workers for mirror execution
MAX_WORKERS = int(os.environ.get("ALGOMIRROR_MAX_WORKERS", "4"))
# Retry count per account on order failure
RETRY_COUNT = int(os.environ.get("ALGOMIRROR_RETRY_COUNT", "1"))
# HTTP timeout for OpenAlgo API calls (seconds)
API_TIMEOUT = int(os.environ.get("ALGOMIRROR_API_TIMEOUT", "10"))


class AccountStore:
    """Thread-safe account store backed by a JSON file."""

    def __init__(self, config_path: Path = CONFIG_PATH):
        self._path = config_path
        self._lock = threading.RLock()
        self._accounts: List[Account] = []
        self._load()

    # ── persistence ──────────────────────────────────────────────

    def _load(self) -> None:
        """Load accounts from JSON file. Creates default if missing."""
        if not self._path.exists():
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._save()
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            self._accounts = [Account.from_dict(a) for a in raw.get("accounts", [])]
            logger.info("Loaded %d account(s) from %s", len(self._accounts), self._path)
        except (json.JSONDecodeError, KeyError) as exc:
            logger.error("Failed to load config from %s: %s", self._path, exc)
            self._accounts = []

    def _save(self) -> None:
        """Persist current accounts to JSON file."""
        payload = {"accounts": [a.to_dict() for a in self._accounts]}
        self._path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        logger.info("Saved %d account(s) to %s", len(self._accounts), self._path)

    def reload(self) -> None:
        """Re-read accounts from disk."""
        with self._lock:
            self._load()

    # ── queries ──────────────────────────────────────────────────

    def list_accounts(self) -> List[Account]:
        with self._lock:
            return list(self._accounts)

    def enabled_accounts(self) -> List[Account]:
        with self._lock:
            return [a for a in self._accounts if a.enabled]

    def get_account(self, account_id: str) -> Optional[Account]:
        with self._lock:
            for a in self._accounts:
                if a.id == account_id:
                    return a
            return None

    # ── mutations ────────────────────────────────────────────────

    def add_account(self, account: Account) -> Account:
        with self._lock:
            self._accounts.append(account)
            self._save()
            return account

    def update_account(self, account_id: str, updates: dict) -> Optional[Account]:
        with self._lock:
            for a in self._accounts:
                if a.id == account_id:
                    for key, value in updates.items():
                        if key == "id":
                            continue  # never overwrite id
                        if hasattr(a, key):
                            setattr(a, key, value)
                    self._save()
                    return a
            return None

    def remove_account(self, account_id: str) -> bool:
        with self._lock:
            before = len(self._accounts)
            self._accounts = [a for a in self._accounts if a.id != account_id]
            if len(self._accounts) < before:
                self._save()
                return True
            return False
