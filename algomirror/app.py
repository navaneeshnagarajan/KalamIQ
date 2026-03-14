"""
AlgoMirror Flask application — multi-account order mirroring service.

Endpoints:
    POST /mirror/order       — Mirror a trade signal to all enabled accounts
    POST /mirror/closeall    — Close all positions across all accounts
    GET  /mirror/status      — Health check + account summary
    GET  /mirror/positions   — Aggregated positions from all accounts
    POST /mirror/accounts    — Add / update / remove accounts

Run directly:
    python -m algomirror.app

Or:
    ALGOMIRROR_PORT=8000 python algomirror/app.py
"""

import logging
import os
import sys

from flask import Flask, request, jsonify

from .config import AccountStore, PORT
from .mirror import MirrorEngine
from .models import Account, MirrorSignal

# ── logging ──────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("algomirror.app")

# ── app bootstrap ────────────────────────────────────────────────

app = Flask(__name__)
store = AccountStore()
engine = MirrorEngine(store)


# ── helpers ──────────────────────────────────────────────────────

def _error(msg: str, status: int = 400):
    return jsonify({"status": "error", "message": msg}), status


def _ok(data: dict):
    return jsonify({"status": "success", **data})


# ── routes ───────────────────────────────────────────────────────

@app.route("/mirror/order", methods=["POST"])
def mirror_order():
    """
    Mirror a trade signal to all enabled accounts.

    Expects JSON body with at least: symbol, action, exchange, product, quantity.
    Optional: strategy, position_size, price_type, price, trigger_price,
              disclosed_quantity, source_host.
    """
    data = request.get_json(silent=True)
    if not data:
        return _error("Request body must be JSON")

    required = ("symbol", "action", "exchange", "product", "quantity")
    missing = [f for f in required if f not in data]
    if missing:
        return _error(f"Missing required fields: {', '.join(missing)}")

    try:
        signal = MirrorSignal.from_dict(data)
    except (KeyError, ValueError, TypeError) as exc:
        return _error(f"Invalid signal data: {exc}")

    results = engine.mirror_order(signal)

    return _ok({
        "total": len(results),
        "succeeded": sum(1 for r in results if r.success),
        "failed": sum(1 for r in results if not r.success),
        "results": [r.to_dict() for r in results],
    })


@app.route("/mirror/closeall", methods=["POST"])
def mirror_closeall():
    """Close all positions across all enabled accounts."""
    results = engine.close_all()
    return _ok({
        "total": len(results),
        "succeeded": sum(1 for r in results if r.success),
        "failed": sum(1 for r in results if not r.success),
        "results": [r.to_dict() for r in results],
    })


@app.route("/mirror/status", methods=["GET"])
def mirror_status():
    """Health check and account summary."""
    accounts = store.list_accounts()
    return _ok({
        "service": "AlgoMirror",
        "version": "0.1.0",
        "port": PORT,
        "accounts_total": len(accounts),
        "accounts_enabled": sum(1 for a in accounts if a.enabled),
        "accounts": [
            {
                "id": a.id,
                "name": a.name,
                "host": a.openalgo_host,
                "multiplier": a.multiplier,
                "enabled": a.enabled,
            }
            for a in accounts
        ],
    })


@app.route("/mirror/positions", methods=["GET"])
def mirror_positions():
    """Fetch and aggregate positions from all enabled accounts."""
    positions = engine.get_positions()
    return _ok({"positions": positions})


@app.route("/mirror/accounts", methods=["POST"])
def manage_accounts():
    """
    Add, update, or remove accounts.

    JSON body must include an "operation" field:
        - "add":    requires name, openalgo_host, openalgo_api_key;
                    optional multiplier (default 1.0), enabled (default true)
        - "update": requires id; optional fields to update
        - "remove": requires id
        - "reload": re-read accounts.json from disk
    """
    data = request.get_json(silent=True)
    if not data:
        return _error("Request body must be JSON")

    operation = data.get("operation", "").lower()

    if operation == "add":
        required = ("name", "openalgo_host", "openalgo_api_key")
        missing = [f for f in required if f not in data]
        if missing:
            return _error(f"Missing fields for add: {', '.join(missing)}")
        account = Account.from_dict(data)
        store.add_account(account)
        logger.info("Account added: %s (%s)", account.name, account.id)
        return _ok({"account": account.to_dict()})

    elif operation == "update":
        account_id = data.get("id")
        if not account_id:
            return _error("'id' is required for update")
        updates = {k: v for k, v in data.items() if k not in ("operation", "id")}
        account = store.update_account(account_id, updates)
        if account is None:
            return _error(f"Account {account_id} not found", 404)
        logger.info("Account updated: %s (%s)", account.name, account.id)
        return _ok({"account": account.to_dict()})

    elif operation == "remove":
        account_id = data.get("id")
        if not account_id:
            return _error("'id' is required for remove")
        removed = store.remove_account(account_id)
        if not removed:
            return _error(f"Account {account_id} not found", 404)
        logger.info("Account removed: %s", account_id)
        return _ok({"removed": account_id})

    elif operation == "reload":
        store.reload()
        return _ok({"message": "Accounts reloaded from disk"})

    else:
        return _error(
            "Invalid operation. Use 'add', 'update', 'remove', or 'reload'."
        )


# ── main ─────────────────────────────────────────────────────────

def main():
    logger.info("Starting AlgoMirror on port %d", PORT)
    app.run(host="0.0.0.0", port=PORT, debug=False)


if __name__ == "__main__":
    main()
