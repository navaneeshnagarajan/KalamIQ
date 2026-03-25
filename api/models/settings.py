"""Settings models -- user preferences, risk params, LLM config."""

from pydantic import BaseModel, Field


class RiskParams(BaseModel):
    """Risk management guardrails."""

    max_daily_loss_inr: float = Field(default=5000.0, description="Max loss per day in INR")
    max_positions: int = Field(default=10, description="Max open positions")
    max_lots_per_order: int = Field(default=5, description="Max lots per single order")
    kill_switch_loss_inr: float = Field(default=10000.0, description="Auto kill switch threshold")
    kill_switch_enabled: bool = Field(default=True)


class LLMConfig(BaseModel):
    """LLM provider configuration."""

    default_provider: str = Field(
        default="claude",
        description="claude|lmstudio|openclaw|openai|gemini|grok|ollama|auto",
    )
    claude_model: str = "claude-sonnet-4-20250514"
    lmstudio_endpoint: str = "http://127.0.0.1:1234/v1"
    lmstudio_model: str = "qwen3-8b"
    openclaw_endpoint: str = "http://127.0.0.1:18789"
    openai_model: str = "gpt-4o-mini"
    gemini_model: str = "gemini-2.0-flash"
    grok_model: str = "grok-3-mini"
    ollama_endpoint: str = "http://127.0.0.1:11434/v1"
    ollama_model: str = "qwen3:8b"
    auto_router_enabled: bool = False


class NotificationConfig(BaseModel):
    """Notification preferences."""

    telegram_enabled: bool = False
    browser_push_enabled: bool = False
    sound_enabled: bool = True
    trade_alerts: bool = True
    strategy_alerts: bool = True
    kill_switch_alerts: bool = True


class UIPreferences(BaseModel):
    """UI/visual preferences."""

    animation_intensity: str = Field(default="full", description="full|reduced|none")
    performance_mode: bool = False
    layout_preset: str = Field(default="default", description="default|compact|wide")
    chart_theme: str = "cosmic"


class ApiKeyConfig(BaseModel):
    """API key configuration (write-only for secrets, masked on read)."""

    openalgo_host: str = "http://127.0.0.1:5000"
    openalgo_api_key: str = ""
    dhan_access_token: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    grok_api_key: str = ""
    mcp_api_key: str = ""  # API key for MCP server auth (spec C4)


class UserSettings(BaseModel):
    """Complete user settings bundle."""

    risk: RiskParams = Field(default_factory=RiskParams)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    notifications: NotificationConfig = Field(default_factory=NotificationConfig)
    ui: UIPreferences = Field(default_factory=UIPreferences)
    api_keys: ApiKeyConfig = Field(default_factory=ApiKeyConfig)


class SettingsResponse(BaseModel):
    """Settings response -- API keys are masked."""

    risk: RiskParams
    llm: LLMConfig
    notifications: NotificationConfig
    ui: UIPreferences
    api_keys_configured: dict[str, bool]  # Which keys are set (no values)


class ConnectionTestRequest(BaseModel):
    """Request to test a provider connection."""

    provider: str = Field(description="openalgo|lmstudio|claude|openai|gemini|grok|ollama|openclaw")


class ConnectionTestResponse(BaseModel):
    """Result of a provider connection test."""

    ok: bool
    latency_ms: float = 0.0
    error: str = ""
