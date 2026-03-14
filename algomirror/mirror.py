"""
Core mirroring engine for AlgoMirror.

Takes a MirrorSignal, applies per-account multipliers, and forwards
orders to each enabled account's OpenAlgo instance via placesmartorder.
"""

import logging
import math
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List
from urllib.parse import urlparse

import requests

from .config import AccountStore, ORDER_DELAY, MAX_WORKERS, RETRY_COUNT, API_TIMEOUT
from .models import Account, MirrorSignal, MirrorResult

logger = logging.getLogger("algomirror.mirror")


class MirrorEngine:
    """
    Thread-safe engine that mirrors a trade signal to all enabled accounts.

    Uses ThreadPoolExecutor for parallel order placement with an optional
    stagger delay to avoid overwhelming broker rate limits.
    """

    def __init__(self, store: AccountStore):
        self._store = store
        self._executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)
        self._order_lock = threading.Lock()
        self._last_order_time: float = 0.0

    # ── public API ───────────────────────────────────────────────

    def mirror_order(self, signal: MirrorSignal) -> List[MirrorResult]:
        """
        Mirror a trade signal to all enabled accounts.

        Applies each account's multiplier to the base quantity, skips
        accounts whose host matches signal.source_host (self-mirror guard),
        and returns per-account results.
        """
        accounts = self._store.enabled_accounts()
        if not accounts:
            logger.warning("No enabled accounts — nothing to mirror")
            return []

        source_netloc = self._normalise_host(signal.source_host)
        targets = []
        for acct in accounts:
            acct_netloc = self._normalise_host(acct.openalgo_host)
            if source_netloc and acct_netloc == source_netloc:
                logger.info(
                    "Skipping account %s (%s) — matches source host",
                    acct.name,
                    acct.openalgo_host,
                )
                continue
            targets.append(acct)

        if not targets:
            logger.warning("All accounts filtered (self-mirror guard) — nothing sent")
            return []

        logger.info(
            "Mirroring %s %s %s to %d account(s)",
            signal.action,
            signal.symbol,
            signal.exchange,
            len(targets),
        )

        futures = {}
        for acct in targets:
            future = self._executor.submit(self._send_to_account, acct, signal)
            futures[future] = acct

        results: List[MirrorResult] = []
        for future in as_completed(futures):
            results.append(future.result())

        successes = sum(1 for r in results if r.success)
        logger.info(
            "Mirror complete: %d/%d succeeded for %s %s",
            successes,
            len(results),
            signal.action,
            signal.symbol,
        )
        return results

    def close_all(self) -> List[MirrorResult]:
        """
        Send closeposition to all enabled accounts for all open positions.

        Uses OpenAlgo's closeposition endpoint with product="all".
        """
        accounts = self._store.enabled_accounts()
        if not accounts:
            return []

        futures = {}
        for acct in accounts:
            future = self._executor.submit(self._close_positions, acct)
            futures[future] = acct

        results: List[MirrorResult] = []
        for future in as_completed(futures):
            results.append(future.result())
        return results

    def get_positions(self) -> dict:
        """
        Fetch positions from all enabled accounts and aggregate.

        Returns a dict keyed by account name, each containing the
        positions response from that account's OpenAlgo instance.
        """
        accounts = self._store.enabled_accounts()
        if not accounts:
            return {}

        futures = {}
        for acct in accounts:
            future = self._executor.submit(self._fetch_positions, acct)
            futures[future] = acct

        aggregated = {}
        for future in as_completed(futures):
            acct = futures[future]
            aggregated[acct.name] = future.result()
        return aggregated

    # ── internal helpers ─────────────────────────────────────────

    def _send_to_account(self, account: Account, signal: MirrorSignal) -> MirrorResult:
        """Send a placesmartorder to a single account, with retry logic."""
        adjusted_qty = self._apply_multiplier(signal.quantity, account.multiplier)

        payload = {
            "apikey": account.openalgo_api_key,
            "strategy": signal.strategy,
            "symbol": signal.symbol,
            "action": signal.action,
            "exchange": signal.exchange,
            "pricetype": signal.price_type,
            "product": signal.product,
            "quantity": str(adjusted_qty),
            "position_size": str(signal.position_size),
            "price": str(signal.price),
            "trigger_price": str(signal.trigger_price),
            "disclosed_quantity": str(signal.disclosed_quantity),
        }

        url = f"{account.openalgo_host}/api/v1/placesmartorder"
        attempts = 1 + RETRY_COUNT  # initial + retries

        for attempt in range(1, attempts + 1):
            self._rate_limit_wait()
            try:
                logger.info(
                    "[%s] Attempt %d/%d — %s %s x%d (qty=%d)",
                    account.name,
                    attempt,
                    attempts,
                    signal.action,
                    signal.symbol,
                    account.multiplier,
                    adjusted_qty,
                )
                resp = requests.post(url, json=payload, timeout=API_TIMEOUT)
                data = resp.json()

                if resp.status_code == 200 and data.get("status") == "success":
                    order_id = str(data.get("orderid", data.get("order_id", "")))
                    logger.info("[%s] Order placed — id=%s", account.name, order_id)
                    return MirrorResult(
                        account_name=account.name,
                        account_id=account.id,
                        success=True,
                        order_id=order_id,
                    )

                error_msg = data.get("message", data.get("error", resp.text))
                logger.warning("[%s] API error (attempt %d): %s", account.name, attempt, error_msg)

            except requests.RequestException as exc:
                error_msg = str(exc)
                logger.warning("[%s] Request failed (attempt %d): %s", account.name, attempt, error_msg)

        return MirrorResult(
            account_name=account.name,
            account_id=account.id,
            success=False,
            error=error_msg,
        )

    def _close_positions(self, account: Account) -> MirrorResult:
        """Close all positions on a single account."""
        url = f"{account.openalgo_host}/api/v1/closeposition"
        payload = {
            "apikey": account.openalgo_api_key,
            "strategy": "AlgoMirror",
        }
        try:
            self._rate_limit_wait()
            resp = requests.post(url, json=payload, timeout=API_TIMEOUT)
            data = resp.json()
            if resp.status_code == 200 and data.get("status") == "success":
                logger.info("[%s] All positions closed", account.name)
                return MirrorResult(
                    account_name=account.name,
                    account_id=account.id,
                    success=True,
                )
            error_msg = data.get("message", data.get("error", resp.text))
            return MirrorResult(
                account_name=account.name,
                account_id=account.id,
                success=False,
                error=error_msg,
            )
        except requests.RequestException as exc:
            return MirrorResult(
                account_name=account.name,
                account_id=account.id,
                success=False,
                error=str(exc),
            )

    def _fetch_positions(self, account: Account) -> dict:
        """Fetch open positions from a single account."""
        url = f"{account.openalgo_host}/api/v1/positionbook"
        payload = {"apikey": account.openalgo_api_key}
        try:
            resp = requests.post(url, json=payload, timeout=API_TIMEOUT)
            return resp.json()
        except requests.RequestException as exc:
            logger.error("[%s] Failed to fetch positions: %s", account.name, exc)
            return {"status": "error", "error": str(exc)}

    def _rate_limit_wait(self) -> None:
        """Enforce minimum delay between consecutive order submissions."""
        if ORDER_DELAY <= 0:
            return
        with self._order_lock:
            now = time.monotonic()
            elapsed = now - self._last_order_time
            if elapsed < ORDER_DELAY:
                time.sleep(ORDER_DELAY - elapsed)
            self._last_order_time = time.monotonic()

    @staticmethod
    def _apply_multiplier(base_qty: int, multiplier: float) -> int:
        """
        Scale quantity by multiplier, rounding to nearest lot.

        Ensures result is always >= 1 if base_qty > 0.
        """
        if base_qty <= 0:
            return 0
        adjusted = base_qty * multiplier
        result = max(1, int(math.floor(adjusted + 0.5)))
        return result

    @staticmethod
    def _normalise_host(host_str: str) -> str:
        """Normalise a host string to netloc for comparison."""
        if not host_str:
            return ""
        if "://" not in host_str:
            host_str = f"http://{host_str}"
        parsed = urlparse(host_str)
        return parsed.netloc.lower()
