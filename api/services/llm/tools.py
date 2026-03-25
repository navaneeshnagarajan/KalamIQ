"""
AI tool definitions and executors for KalamIQ Nova.

Each tool has:
1. A JSON schema definition (for LLM function calling)
2. An executor function (calls existing Phase 2 services)
3. An optional component mapping (for inline rendering in chat)

Spec ref: Section 5 (AI Tools / Function Calling)

Trade-sensitive tools (place_order, close_position, close_all_positions, kill_switch,
start_strategy, stop_strategy) return a confirmation payload instead of executing
immediately. The frontend shows a confirmation card; the user approves before execution.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ================================================================
# Tool definitions — JSON schemas for LLM function calling
# ================================================================

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    # --- Market data ---
    {
        "name": "get_quote",
        "description": "Get the latest quote for a symbol including LTP, change, volume, and OI.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Trading symbol (e.g., NIFTY, BANKNIFTY, RELIANCE)"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_chart",
        "description": "Get chart data for a symbol with optional indicators. Renders an interactive live chart inline.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Trading symbol"},
                "timeframe": {
                    "type": "string",
                    "description": "Chart timeframe",
                    "enum": ["1m", "3m", "5m", "15m", "30m", "1h", "1d"],
                    "default": "5m",
                },
                "indicators": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Technical indicators to overlay (e.g., sma20, bb, rsi, macd, vwap)",
                    "default": [],
                },
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_option_chain",
        "description": "Get the full option chain for a symbol and expiry. Renders an interactive OC grid inline.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Underlying symbol (e.g., NIFTY, BANKNIFTY)"},
                "expiry": {
                    "type": "string",
                    "description": "Expiry date in YYYY-MM-DD format. If omitted, uses nearest expiry.",
                    "default": "",
                },
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_market_regime",
        "description": "Get the current market regime classification based on VIX, ADX, and PCR.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    # --- Trading ---
    {
        "name": "place_order",
        "description": "Place a trading order. Shows a confirmation card for user approval before execution.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {
                    "type": "string",
                    "description": "Full option symbol (e.g., NIFTY28MAR26024800CE) or equity symbol",
                },
                "side": {"type": "string", "enum": ["BUY", "SELL"], "description": "Order side"},
                "quantity": {"type": "integer", "description": "Number of shares/lots"},
                "order_type": {"type": "string", "enum": ["MARKET", "LIMIT", "SL", "SL-M"], "default": "MARKET"},
                "price": {"type": "number", "description": "Limit price (required for LIMIT orders)", "default": 0},
            },
            "required": ["symbol", "side", "quantity"],
        },
    },
    {
        "name": "get_positions",
        "description": "Get all current open positions with P&L. Renders a positions table inline.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_orders",
        "description": "Get all open/recent orders.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_funds",
        "description": "Get available margin and fund details.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "close_position",
        "description": "Close a specific position. Shows confirmation card before execution.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol of the position to close"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "close_all_positions",
        "description": "Close ALL open positions. Requires explicit user confirmation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "confirm": {"type": "boolean", "description": "Must be true to proceed", "default": False},
            },
        },
    },
    {
        "name": "kill_switch",
        "description": "Emergency: close all positions and cancel all pending orders. Requires explicit confirmation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "confirm": {"type": "boolean", "description": "Must be true to activate kill switch", "default": False},
            },
        },
    },
    {
        "name": "basket_order",
        "description": "Place a basket order with multiple legs atomically. Critical for straddle/strangle CE+PE leg placement. Shows confirmation card.",
        "input_schema": {
            "type": "object",
            "properties": {
                "orders": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "symbol": {"type": "string", "description": "Trading symbol"},
                            "exchange": {"type": "string", "default": "NFO"},
                            "action": {"type": "string", "enum": ["BUY", "SELL"]},
                            "quantity": {"type": "integer"},
                            "pricetype": {"type": "string", "enum": ["MARKET", "LIMIT", "SL", "SL-M"], "default": "MARKET"},
                            "product": {"type": "string", "enum": ["MIS", "NRML", "CNC"], "default": "MIS"},
                            "price": {"type": "number", "default": 0},
                            "trigger_price": {"type": "number", "default": 0},
                        },
                        "required": ["symbol", "action", "quantity"],
                    },
                    "description": "List of order legs",
                },
            },
            "required": ["orders"],
        },
    },
    {
        "name": "modify_order",
        "description": "Modify an existing order's price, quantity, or type. Shows confirmation card.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID to modify"},
                "symbol": {"type": "string", "description": "Trading symbol"},
                "side": {"type": "string", "enum": ["BUY", "SELL"]},
                "quantity": {"type": "integer"},
                "price": {"type": "number", "description": "New price"},
                "order_type": {"type": "string", "enum": ["MARKET", "LIMIT", "SL", "SL-M"], "default": "LIMIT"},
            },
            "required": ["order_id", "symbol", "side", "quantity", "price"],
        },
    },
    {
        "name": "cancel_order",
        "description": "Cancel a specific pending order. Shows confirmation card.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID to cancel"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "get_order_status",
        "description": "Get the current status of a specific order by order ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID to check"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "get_depth",
        "description": "Get market depth (Level 2 order book) showing top 5 bids and asks for a symbol.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Trading symbol"},
                "exchange": {"type": "string", "default": "NSE", "description": "Exchange (NSE, NFO, BSE, etc.)"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_tradebook",
        "description": "Get all executed trades for the day.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_holdings",
        "description": "Get stock holdings (delivery positions).",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    # --- Analytics ---
    {
        "name": "get_greeks",
        "description": "Calculate option Greeks (delta, gamma, theta, vega, IV) for a specific option.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Underlying symbol"},
                "expiry": {"type": "string", "description": "Expiry date YYYY-MM-DD"},
                "strike": {"type": "number", "description": "Strike price"},
                "option_type": {"type": "string", "enum": ["CE", "PE"], "description": "Call (CE) or Put (PE)"},
            },
            "required": ["symbol", "expiry", "strike", "option_type"],
        },
    },
    {
        "name": "get_portfolio_greeks",
        "description": "Get aggregated Greeks for the entire portfolio. Renders a portfolio Greeks card inline.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_iv_surface",
        "description": "Get IV surface data for 3D visualization.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Underlying symbol"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_screener_signals",
        "description": "Get screener signals: OI spurts, PCR extremes, IV rank. Renders a screener grid inline.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_payoff_diagram",
        "description": "Generate a multi-leg strategy payoff diagram. Renders an interactive payoff chart inline.",
        "input_schema": {
            "type": "object",
            "properties": {
                "legs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "symbol": {"type": "string"},
                            "strike": {"type": "number"},
                            "option_type": {"type": "string", "enum": ["CE", "PE"]},
                            "side": {"type": "string", "enum": ["BUY", "SELL"]},
                            "quantity": {"type": "integer"},
                            "premium": {"type": "number"},
                        },
                        "required": ["strike", "option_type", "side", "quantity", "premium"],
                    },
                    "description": "List of option legs for the strategy",
                },
            },
            "required": ["legs"],
        },
    },
    # --- Strategies ---
    {
        "name": "start_strategy",
        "description": "Start an automated trading strategy. Shows confirmation card before activation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Strategy name (straddle, strangle, orb_scalp)"},
                "mode": {"type": "string", "enum": ["full_auto", "semi_auto"], "default": "semi_auto"},
                "params": {"type": "object", "description": "Strategy-specific parameters", "default": {}},
            },
            "required": ["name"],
        },
    },
    {
        "name": "stop_strategy",
        "description": "Stop a running strategy. Shows confirmation card before stopping.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Strategy name to stop"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "get_strategy_status",
        "description": "Get the status of a specific strategy or all strategies.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Strategy name. Omit for all strategies.", "default": ""},
            },
        },
    },
    {
        "name": "list_strategies",
        "description": "List all available strategies with their current status.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    # --- Backtesting ---
    {
        "name": "run_backtest",
        "description": "Run a strategy backtest on historical data. Returns a job ID for progress tracking.",
        "input_schema": {
            "type": "object",
            "properties": {
                "strategy": {"type": "string", "description": "Strategy name"},
                "params": {"type": "object", "description": "Strategy parameters", "default": {}},
                "start_date": {"type": "string", "description": "Start date YYYY-MM-DD"},
                "end_date": {"type": "string", "description": "End date YYYY-MM-DD"},
            },
            "required": ["strategy", "start_date", "end_date"],
        },
    },
    {
        "name": "get_backtest_results",
        "description": "Get results of a completed backtest by job ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string", "description": "Backtest job ID"},
            },
            "required": ["job_id"],
        },
    },
    # --- AI/ML ---
    {
        "name": "get_lgbm_signal",
        "description": "Get LightGBM direction prediction with probability and key features.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol to predict"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_forecast",
        "description": "Get time series forecast for a symbol using Chronos.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol to forecast"},
                "horizon": {"type": "integer", "description": "Forecast horizon in candles", "default": 12},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_rl_action",
        "description": "Get RL agent position action (hold/buy/sell) for a symbol. Placeholder for Phase 6.",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol for RL action"},
            },
            "required": ["symbol"],
        },
    },
    # --- Settings ---
    {
        "name": "get_risk_params",
        "description": "Get current risk management parameters.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "set_risk_params",
        "description": "Update risk management parameters.",
        "input_schema": {
            "type": "object",
            "properties": {
                "max_loss_per_day": {"type": "number", "description": "Maximum daily loss in INR"},
                "max_positions": {"type": "integer", "description": "Maximum simultaneous positions"},
                "max_lots": {"type": "integer", "description": "Maximum total lots"},
            },
        },
    },
]


# ================================================================
# Component mapping — which tools render inline UI components
# ================================================================

TOOL_COMPONENT_MAP: dict[str, str] = {
    "get_chart": "TradingChart",
    "get_option_chain": "OptionChain",
    "get_positions": "PositionTable",
    "get_orders": "OrderBook",
    "get_funds": "FundsBar",
    "get_portfolio_greeks": "PortfolioGreeks",
    "get_iv_surface": "IVSurface",
    "get_screener_signals": "ScreenerGrid",
    "get_payoff_diagram": "PayoffDiagram",
    "get_market_regime": "RegimeGauge",
    "get_strategy_status": "StrategyCard",
    "list_strategies": "StrategyCard",
    "place_order": "TradeConfirmation",
    "basket_order": "TradeConfirmation",
    "modify_order": "TradeConfirmation",
    "cancel_order": "TradeConfirmation",
    "get_order_status": "OrderBook",
    "get_depth": "DepthChart",
    "get_tradebook": "OrderBook",
    "get_holdings": "PositionTable",
    "close_position": "TradeConfirmation",
    "close_all_positions": "TradeConfirmation",
    "kill_switch": "TradeConfirmation",
    "start_strategy": "TradeConfirmation",
    "stop_strategy": "TradeConfirmation",
    "set_risk_params": "TradeConfirmation",
    # Phase 6: AI/ML inline components
    "get_lgbm_signal": "SignalCard",
    "get_forecast": "ForecastCard",
    "get_rl_action": "RLActionCard",
}

# Trade-sensitive tools that require user confirmation before execution
CONFIRMATION_REQUIRED_TOOLS = {
    "place_order",
    "basket_order",
    "modify_order",
    "cancel_order",
    "close_position",
    "close_all_positions",
    "kill_switch",
    "start_strategy",
    "stop_strategy",
    "set_risk_params",
}


def get_tool_definitions() -> list[dict[str, Any]]:
    """Return all tool definitions for LLM function calling."""
    return TOOL_DEFINITIONS


def get_tool_component_mapping() -> dict[str, str]:
    """Return the tool name -> React component name mapping."""
    return TOOL_COMPONENT_MAP


# ================================================================
# Tool executors — bridge tool calls to existing services
# ================================================================

# Internal implementation functions (separated for easy mocking in tests)


async def _get_quote_impl(symbol: str) -> dict[str, Any]:
    """Call the broker service to get a live quote."""
    from api.services.broker.openalgo import get_broker

    broker = get_broker()
    return await broker.get_quote(symbol)


async def _get_positions_impl() -> list[dict[str, Any]]:
    """Call the broker service to get open positions."""
    from api.services.broker.openalgo import get_broker

    broker = get_broker()
    return await broker.get_positions()


async def _get_orders_impl() -> list[dict[str, Any]]:
    """Call the broker service to get open orders."""
    from api.services.broker.openalgo import get_broker

    broker = get_broker()
    return await broker.get_orders()


async def _get_funds_impl() -> dict[str, Any]:
    """Call the broker service to get fund details."""
    from api.services.broker.openalgo import get_broker

    broker = get_broker()
    return await broker.get_funds()


async def execute_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool call and return the result.

    For trade-sensitive tools, returns a confirmation payload instead
    of executing immediately. The frontend shows a confirmation card.

    Returns:
        dict with tool result data. Always includes:
        - For data tools: the actual data
        - For trade tools: {"requires_confirmation": True, "order_details": {...}}
        - For errors: {"error": "description"}
        - Always includes "component" key if the tool has a UI mapping
    """
    component = TOOL_COMPONENT_MAP.get(name)

    # Trade-sensitive: return confirmation instead of executing
    if name in CONFIRMATION_REQUIRED_TOOLS:
        return {
            "requires_confirmation": True,
            "order_details": args,
            "tool_name": name,
            "component": component,
        }

    # Data tools: call the actual service
    try:
        if name == "get_quote":
            data = await _get_quote_impl(args.get("symbol", ""))
        elif name == "get_positions":
            data = await _get_positions_impl()
        elif name == "get_orders":
            data = await _get_orders_impl()
        elif name == "get_funds":
            data = await _get_funds_impl()
        elif name == "get_order_status":
            from api.services.broker.openalgo import get_broker

            b = get_broker()
            data = await b.get_order_status(args.get("order_id", ""))
        elif name == "get_depth":
            from api.services.broker.openalgo import get_broker

            b = get_broker()
            data = await b.get_depth(
                symbol=args.get("symbol", ""),
                exchange=args.get("exchange", "NSE"),
            )
        elif name == "get_tradebook":
            from api.services.broker.openalgo import get_broker

            b = get_broker()
            data = await b.get_tradebook()
        elif name == "get_holdings":
            from api.services.broker.openalgo import get_broker

            b = get_broker()
            data = await b.get_holdings()
        elif name == "get_chart":
            # Chart doesn't need server-side data — rendered live on frontend
            data = {
                "symbol": args.get("symbol", "NIFTY"),
                "timeframe": args.get("timeframe", "5m"),
                "indicators": args.get("indicators", []),
                "live": True,
            }
        elif name == "get_option_chain":
            data = {
                "symbol": args.get("symbol", "NIFTY"),
                "expiry": args.get("expiry", ""),
                "live": True,
            }
        elif name == "get_market_regime":
            # Placeholder until regime detector is built in Phase 4
            data = {
                "regime": "unknown",
                "vix": 0,
                "adx": 0,
                "pcr": 0,
                "confidence": 0,
                "message": "Regime detector not yet available (Phase 4)",
            }
        elif name == "get_greeks":
            data = {
                "symbol": args.get("symbol", ""),
                "expiry": args.get("expiry", ""),
                "strike": args.get("strike", 0),
                "option_type": args.get("option_type", "CE"),
                "message": "Greeks calculator not yet available (Phase 5)",
            }
        elif name == "get_portfolio_greeks":
            data = {"message": "Portfolio Greeks not yet available (Phase 5)"}
        elif name == "get_iv_surface":
            data = {"symbol": args.get("symbol", ""), "message": "IV Surface not yet available (Phase 5)"}
        elif name == "get_screener_signals":
            data = {"signals": [], "message": "Screener not yet available (Phase 5)"}
        elif name == "get_payoff_diagram":
            data = {"legs": args.get("legs", []), "message": "Payoff diagram not yet available (Phase 5)"}
        elif name == "get_strategy_status":
            data = {"strategies": [], "message": "Strategy engine not yet available (Phase 4)"}
        elif name == "list_strategies":
            data = {"strategies": [], "message": "Strategy engine not yet available (Phase 4)"}
        elif name == "run_backtest":
            data = {"message": "Backtest engine not yet available (Phase 5)"}
        elif name == "get_backtest_results":
            data = {"message": "Backtest engine not yet available (Phase 5)"}
        elif name == "get_lgbm_signal":
            try:
                from api.services.ai.lgbm_signal import get_lgbm_signal

                result = await get_lgbm_signal(args.get("symbol", "NIFTY"))
                data = result.model_dump()
            except Exception as e:
                data = {"message": f"LightGBM signal unavailable: {e}", "symbol": args.get("symbol")}
        elif name == "get_forecast":
            try:
                from api.services.ai.chronos import get_forecast

                result = await get_forecast(
                    symbol=args.get("symbol", "NIFTY"),
                    horizon=int(args.get("horizon", 12)),
                )
                data = result.model_dump()
            except Exception as e:
                data = {"message": f"Forecast unavailable: {e}", "symbol": args.get("symbol")}
        elif name == "get_rl_action":
            try:
                from api.services.ai.finrl_agent import get_rl_action

                result = await get_rl_action(args.get("symbol", "NIFTY"))
                data = result.model_dump()
            except Exception as e:
                data = {"message": f"RL agent unavailable: {e}", "symbol": args.get("symbol")}
        elif name == "get_risk_params":
            data = {"max_loss_per_day": 10000, "max_positions": 10, "max_lots": 20}
        elif name == "set_risk_params":
            data = {"message": "Risk params updated", **args}
        else:
            return {"error": f"Unknown tool: {name}"}

        result = {"data": data}
        if component:
            result["component"] = component
        return result

    except Exception as e:
        logger.error("Tool execution failed for '%s': %s", name, str(e))
        return {"error": f"Tool '{name}' failed: {str(e)}"}
