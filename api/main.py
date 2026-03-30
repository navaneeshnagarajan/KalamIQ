import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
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
    # Phase 9C: Start OpenAlgo WS reader (ticks -> MarketDataProxy -> Redis -> frontend)
    try:
        from api.services.broker.ws_reader import start_ws_reader

        await start_ws_reader()
        print("OpenAlgo WS reader started.")
    except Exception as e:
        print(f"WS reader start failed (non-fatal): {e}")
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
    # Phase 8A: Initialize DuckDB optimization_results table
    try:
        from api.core.database import init_duckdb_optimize_table

        await init_duckdb_optimize_table(settings.duckdb_path)
        print("DuckDB optimize table initialized.")
    except Exception as e:
        print(f"DuckDB optimize table init failed (non-fatal): {e}")
    # Phase 8B: Initialize DuckDB simulation_results table
    try:
        from api.core.database import init_duckdb_simulation_table

        await init_duckdb_simulation_table(settings.duckdb_path)
        print("DuckDB simulation table initialized.")
    except Exception as e:
        print(f"DuckDB simulation table init failed (non-fatal): {e}")
    # Phase 7: Start MCP server (separate port 8081, 127.0.0.1 only)
    try:
        from api.mcp.server import start_mcp_server

        await start_mcp_server()
        print("MCP server started on 127.0.0.1:8081")
    except Exception as e:
        print(f"MCP server start failed (non-fatal): {e}")
    yield
    # Shutdown — optimization tasks, MCP, strategy manager, broker
    try:
        from api.routers.optimize import _bg_tasks as opt_tasks

        for task in opt_tasks:
            task.cancel()
        await asyncio.gather(*opt_tasks, return_exceptions=True)
    except Exception:
        pass
    try:
        from api.routers.simulation import _bg_tasks as sim_tasks

        for task in sim_tasks:
            task.cancel()
        await asyncio.gather(*sim_tasks, return_exceptions=True)
    except Exception:
        pass
    try:
        from api.mcp.server import shutdown_mcp_server

        await shutdown_mcp_server()
    except Exception:
        pass
    try:
        from api.services.strategies.manager import shutdown_strategy_manager

        await shutdown_strategy_manager()
    except Exception:
        pass
    # Phase 9C: Stop WS reader after strategies but before broker
    try:
        from api.services.broker.ws_reader import stop_ws_reader

        await stop_ws_reader()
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

    # Phase 7: Response timing middleware
    @app.middleware("http")
    async def timing_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = (time.perf_counter() - start) * 1000
        response.headers["X-Response-Time"] = f"{elapsed:.1f}ms"
        return response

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

    # Phase 7: Settings
    from api.routers import settings

    app.include_router(settings.router)

    # Phase 8A: Optimization
    from api.routers import optimize

    app.include_router(optimize.router)

    # Phase 8B: Simulation
    from api.routers import simulation

    app.include_router(simulation.router)

    return app


app = create_app()
