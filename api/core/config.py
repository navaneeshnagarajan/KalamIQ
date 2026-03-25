from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_name: str = "KalamIQ Nova"
    debug: bool = False

    # Auth
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    # OpenAlgo
    openalgo_host: str = "http://127.0.0.1:5000"
    openalgo_api_key: str = ""

    # LLM
    anthropic_api_key: str = ""
    lmstudio_base_url: str = "http://127.0.0.1:1234/v1"
    openclaw_base_url: str = "http://127.0.0.1:18789"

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

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # RAG
    chromadb_path: str = "./data/chromadb"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
