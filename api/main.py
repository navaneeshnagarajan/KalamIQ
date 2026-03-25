from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.core.config import get_settings
from api.core.database import init_db
from api.core.redis import redis_shutdown, redis_startup
from api.routers import auth, health


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    settings = get_settings()
    # Security: validate JWT secret at startup (audit C1)
    if not settings.jwt_secret or len(settings.jwt_secret) < 32:
        raise RuntimeError(
            "JWT_SECRET must be set and at least 32 characters. "
            'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(64))"'
        )
    print(f"Starting {settings.app_name}...")
    await init_db()
    try:
        await redis_startup()
        print("Redis connected.")
    except Exception as e:
        print(f"Redis connection failed (non-fatal): {e}")
    # Phase 4: Initialize strategy manager
    try:
        from api.services.strategies.manager import init_strategy_manager

        await init_strategy_manager()
        print("Strategy manager initialized.")
    except Exception as e:
        print(f"Strategy manager init failed (non-fatal): {e}")
    # Phase 5: Initialize DuckDB backtest_results table
    try:
        from api.core.database import init_duckdb_backtest_table

        await init_duckdb_backtest_table(settings.duckdb_path)
        print("DuckDB backtest table initialized.")
    except Exception as e:
        print(f"DuckDB backtest table init failed (non-fatal): {e}")
    yield
    # Shutdown — strategy manager FIRST (needs broker to close positions), then broker
    try:
        from api.services.strategies.manager import shutdown_strategy_manager

        await shutdown_strategy_manager()
    except Exception:
        pass
    try:
        from api.services.broker.openalgo import shutdown_broker

        await shutdown_broker()
    except Exception:
        pass
    await redis_shutdown()
    print("Shutting down...")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)

    # Phase 2: market data + trading
    from api.routers import market, trading

    app.include_router(market.router)
    app.include_router(trading.router)

    # Phase 3: AI chat
    from api.routers import chat

    app.include_router(chat.router)

    # Phase 4: Strategies & auto trading
    from api.routers import strategies

    app.include_router(strategies.router)

    # Phase 5: Analytics & backtesting
    from api.routers import analytics, backtest

    app.include_router(analytics.router)
    app.include_router(backtest.router)

    # Phase 6: AI/ML
    from api.routers import ai as ai_router

    app.include_router(ai_router.router, prefix="/api/ai", tags=["ai"])

    return app


app = create_app()
