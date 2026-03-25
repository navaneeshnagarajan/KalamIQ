"""
MCP server exposing KalamIQ tools to external AI agents.

Security (spec C4):
- Bind to 127.0.0.1 only (no external access without SSH tunnel)
- Require API key in MCP auth headers (from user_settings.api_keys.mcp_api_key)
- kill_switch and close_all require a confirmation token
- All tool invocations logged to SQLite audit trail with agent identity

Runs as a separate uvicorn endpoint on port 8081.
"""

import asyncio
import json
import logging
from datetime import UTC, datetime

import aiosqlite

from api.core.database import get_db_path
from api.mcp.tools import register_tools
from api.mcp.resources import register_resources

logger = logging.getLogger("kalamiq.mcp")

_mcp_task: asyncio.Task | None = None


async def _get_mcp_api_key() -> str:
    """Load MCP API key from user_settings (user_id=1, the primary user)."""
    try:
        async with aiosqlite.connect(get_db_path()) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT settings_json FROM user_settings WHERE user_id = 1"
            )
            row = await cursor.fetchone()
            if row and row["settings_json"]:
                data = json.loads(row["settings_json"])
                return data.get("api_keys", {}).get("mcp_api_key", "")
    except Exception as e:
        logger.warning(f"Failed to load MCP API key: {e}")
    return ""


async def audit_log(
    action: str,
    agent_id: str = "unknown",
    request_data: dict | None = None,
    response_data: dict | None = None,
    symbol: str | None = None,
) -> None:
    """Write MCP tool invocation to trade_audit_log."""
    try:
        async with aiosqlite.connect(get_db_path()) as db:
            await db.execute(
                """INSERT INTO trade_audit_log (action, symbol, source, request_json, response_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    action,
                    symbol,
                    f"mcp:{agent_id}",
                    json.dumps(request_data) if request_data else None,
                    json.dumps(response_data) if response_data else None,
                    datetime.now(UTC).isoformat(),
                ),
            )
            await db.commit()
    except Exception as e:
        logger.error(f"MCP audit log failed: {e}")


async def start_mcp_server() -> None:
    """Start the MCP server on 127.0.0.1:8081 using the mcp SDK."""
    global _mcp_task

    try:
        from mcp.server.fastmcp import FastMCP

        mcp = FastMCP(
            "KalamIQ Trading",
            instructions=(
                "KalamIQ is an Indian F&O trading platform. "
                "Use these tools to manage trades, query market data, and control strategies. "
                "All orders go through OpenAlgo. Destructive actions (kill_switch) require confirmation tokens."
            ),
        )

        # Register all tools and resources
        register_tools(mcp)
        register_resources(mcp)

        # Run the MCP server via SSE transport on port 8081
        async def _run():
            try:
                await mcp.run_sse_async(host="127.0.0.1", port=8081)
            except Exception as e:
                logger.error(f"MCP server error: {e}")

        _mcp_task = asyncio.create_task(_run())
        logger.info("MCP server started on 127.0.0.1:8081")

    except ImportError as e:
        logger.warning(f"MCP SDK not available, skipping MCP server: {e}")
    except Exception as e:
        logger.error(f"MCP server startup failed: {e}")


async def shutdown_mcp_server() -> None:
    """Shut down the MCP server."""
    global _mcp_task
    if _mcp_task and not _mcp_task.done():
        _mcp_task.cancel()
        try:
            await _mcp_task
        except asyncio.CancelledError:
            pass
        _mcp_task = None
        logger.info("MCP server shut down")
