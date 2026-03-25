import pytest

from api.services.llm.tools import (
    execute_tool,
    get_tool_component_mapping,
    get_tool_definitions,
)


def test_tool_definitions_are_valid():
    """All tool definitions must have name, description, and input_schema."""
    tools = get_tool_definitions()
    assert len(tools) >= 10  # At least 10 tools from spec

    for tool in tools:
        assert "name" in tool, f"Tool missing 'name': {tool}"
        assert "description" in tool, f"Tool {tool['name']} missing 'description'"
        assert "input_schema" in tool, f"Tool {tool['name']} missing 'input_schema'"
        assert tool["input_schema"]["type"] == "object"


def test_tool_names_are_unique():
    tools = get_tool_definitions()
    names = [t["name"] for t in tools]
    assert len(names) == len(set(names)), f"Duplicate tool names: {names}"


def test_required_tools_present():
    """All tools from spec Section 5 must be defined."""
    tools = get_tool_definitions()
    names = {t["name"] for t in tools}

    required = {
        "get_quote",
        "get_chart",
        "get_option_chain",
        "get_market_regime",
        "place_order",
        "get_positions",
        "get_orders",
        "get_funds",
        "close_position",
        "close_all_positions",
        "kill_switch",
        "get_greeks",
        "get_portfolio_greeks",
        "get_screener_signals",
        "get_payoff_diagram",
        "start_strategy",
        "stop_strategy",
        "get_strategy_status",
        "list_strategies",
        "run_backtest",
        "get_backtest_results",
        "get_lgbm_signal",
        "get_forecast",
        "get_risk_params",
        "set_risk_params",
    }
    missing = required - names
    assert not missing, f"Missing required tools: {missing}"


def test_tool_component_mapping():
    """Tools that render UI components must map to a React component name."""
    mapping = get_tool_component_mapping()
    assert mapping["get_chart"] == "TradingChart"
    assert mapping["get_positions"] == "PositionTable"
    assert mapping["get_option_chain"] == "OptionChain"
    assert mapping["get_payoff_diagram"] == "PayoffDiagram"
    assert mapping["get_portfolio_greeks"] == "PortfolioGreeks"
    assert mapping["get_screener_signals"] == "ScreenerGrid"


@pytest.mark.asyncio
async def test_execute_tool_get_quote():
    """execute_tool should call the broker service and return structured data."""
    from unittest.mock import AsyncMock, patch

    mock_result = {
        "symbol": "NIFTY",
        "ltp": 24850.5,
        "change": 0.45,
        "volume": 1234567,
        "oi": 0,
    }

    with patch(
        "api.services.llm.tools._get_quote_impl",
        new_callable=AsyncMock,
        return_value=mock_result,
    ):
        result = await execute_tool("get_quote", {"symbol": "NIFTY"})
        assert result["data"]["symbol"] == "NIFTY"
        assert result["data"]["ltp"] == 24850.5


@pytest.mark.asyncio
async def test_execute_unknown_tool():
    """Executing an unknown tool should return an error dict."""
    result = await execute_tool("nonexistent_tool", {})
    assert "error" in result
    assert "unknown" in result["error"].lower() or "not found" in result["error"].lower()


@pytest.mark.asyncio
async def test_execute_tool_place_order_returns_confirmation():
    """Trade tools should return a confirmation card, not execute immediately."""
    result = await execute_tool(
        "place_order",
        {
            "symbol": "NIFTY25MAR24800CE",
            "side": "BUY",
            "quantity": 75,
            "order_type": "MARKET",
        },
    )
    # Orders require user confirmation — tool returns a confirmation payload
    assert result.get("requires_confirmation") is True
    assert "order_details" in result


@pytest.mark.asyncio
async def test_start_strategy_requires_confirmation():
    """start_strategy must require confirmation (not execute immediately)."""
    result = await execute_tool("start_strategy", {"name": "straddle"})
    assert result.get("requires_confirmation") is True


@pytest.mark.asyncio
async def test_stop_strategy_requires_confirmation():
    """stop_strategy must require confirmation (not execute immediately)."""
    result = await execute_tool("stop_strategy", {"name": "straddle"})
    assert result.get("requires_confirmation") is True
