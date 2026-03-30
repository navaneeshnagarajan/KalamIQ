from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # App
    app_name: str = "KalamIQ Nova"
    debug: bool = False

    # Auth
    jwt_secret: str = ""  # REQUIRED — no default (security audit C1)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7
    registration_enabled: bool = False  # Disabled by default (security audit C2)
    cookie_secure: bool = False  # True in production with HTTPS (security audit H1)
    max_order_quantity: int = 5000  # Per-order safety limit (security audit H6)

    # OpenAlgo
    openalgo_host: str = "http://127.0.0.1:5000"
    openalgo_api_key: str = ""

    # LLM — Anthropic Claude
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-20250514"

    # LLM — OpenAI
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    # LLM — Google Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # LLM — Grok/xAI (OpenAI-compat)
    grok_api_key: str = ""
    grok_model: str = "grok-3-mini"

    # LLM — Local providers
    lmstudio_base_url: str = "http://127.0.0.1:1234/v1"
    lmstudio_model: str = "qwen3-8b"
    ollama_base_url: str = "http://127.0.0.1:11434/v1"
    ollama_model: str = "qwen3:8b"
    openclaw_base_url: str = "http://127.0.0.1:18789"
    openclaw_model: str = "lmstudio/qwen/qwen3.5-9b"
    nemoclaw_base_url: str = ""
    nemoclaw_model: str = ""

    # Data
    dhan_access_token: str = ""
    duckdb_path: str = "./data/kalamiq.duckdb"
    redis_url: str = "redis://localhost:6379"
    redis_max_connections: int = 20
    redis_decode_responses: bool = True
    sqlite_path: str = "./data/kalamiq.db"

    # Alerts
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Kill switch (Task 2)
    kill_switch_enabled: bool = False
    kill_switch_loss_inr: float = 50000.0

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # RAG
    chromadb_path: str = "./data/chromadb"

    # AI/ML (Phase 6)
    lgbm_model_path: str = "./data/models/lgbm_signal.txt"
    chronos_backend: str = "ibm_ttm"  # "ibm_ttm" or "chronos"
    chronos_model: str = ""  # empty = use default per backend
    chronos_device: str = "cpu"  # "cpu", "cuda", "mps"
    chronos_context_length: int = 64
    chronos_prediction_length: int = 12
    finrl_model_path: str = "./data/models/finrl_ppo"
    ai_cache_ttl_signal: int = 300  # 5 minutes
    ai_cache_ttl_forecast: int = 60  # 1 minute
    ai_cache_ttl_rl: int = 60  # 1 minute

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
