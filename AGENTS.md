# KalamIQ Nova -- Agents Context

All agents (Claude Code, Antigravity, VS Code) read this file before starting work.
For the big-picture project summary, workflow, and gotchas, see [CLAUDE.md](CLAUDE.md) first.

## Codebase Structure

```
KalamIQ/
|-- CLAUDE.md              # Project context, commands, gotchas -- READ FIRST
|-- AGENTS.md              # This file -- per-file structure
|-- DEVLOG.md              # Change log -- read before work, append after
|-- README.md              # Public readme
|-- SECURITY.md            # Vulnerability reporting policy
|-- LICENSE                # Proprietary
|-- .env.example           # Template environment variables
|-- .gitignore
|-- pyproject.toml         # Root Python project config
|
|-- api/                   # FastAPI backend (Uvicorn :8080, MCP server :8081)
|   |-- main.py            # App factory, lifespan (init_db, Redis, WS reader, strategy manager,
|   |                      #   DuckDB tables for backtest/optimize/simulation, MCP), middleware, router includes
|   |-- __init__.py
|   |-- core/
|   |   |-- config.py          # Pydantic BaseSettings (all env vars: JWT, OpenAlgo, 7 LLM providers,
|   |   |                      #   DuckDB, Redis, Dhan, Telegram, kill switch, AI/ML cache TTLs, CORS)
|   |   |-- database.py        # SQLite init (users, chat, audit, sim tables) + DuckDB table initializers
|   |   |-- auth.py            # JWT create/verify, password hash/verify (bcrypt)
|   |   |-- redis.py           # Async Redis lifecycle + pub/sub helpers
|   |   |-- rate_limit.py      # Per-user/IP rate limiting (Redis-backed)
|   |   |-- circuit_breaker.py # Broker outage detection + cooldown
|   |   |-- tasks.py           # ARQ background task scaffolding
|   |-- routers/           # 12 routers (all prefixed /api/*)
|   |   |-- health.py          # GET /api/health
|   |   |-- auth.py            # /api/auth: register, login, refresh, me, logout
|   |   |-- market.py          # /api/market: quotes, option chain, indices, depth, history
|   |   |-- trading.py         # /api/trading: orders, positions, funds (via OpenAlgo)
|   |   |-- chat.py            # /api/chat: SSE streaming multi-provider LLM chat + tool calls
|   |   |-- strategies.py      # /api/strategies: list, start, stop, pnl, status
|   |   |-- analytics.py       # /api/analytics: Greeks, IV surface, screener, payoff, portfolio
|   |   |-- backtest.py        # /api/backtest: run, results (async ARQ jobs, DuckDB results)
|   |   |-- ai.py              # /api/ai: LightGBM signal, Chronos forecast, FinRL RL, RAG query
|   |   |-- settings.py        # /api/settings: user prefs, risk params, provider keys
|   |   |-- optimize.py        # /api/optimize: parameter sweep jobs, results
|   |   |-- simulation.py      # /api/simulation: MiroFish multi-agent market sim (run, agents, predictions, inject, stop, report)
|   |-- models/            # Pydantic schemas (one per router domain)
|   |   |-- auth.py analytics.py ai.py backtest.py chat.py market.py
|   |   |-- optimize.py settings.py simulation.py simulation_bridge.py strategy.py trading.py
|   |-- services/
|   |   |-- llm/
|   |   |   |-- router.py          # Picks provider based on query complexity + availability
|   |   |   |-- claude.py          # Anthropic SDK
|   |   |   |-- openai_compat.py   # OpenAI + Grok + LM Studio + Ollama (OpenAI-compatible)
|   |   |   |-- gemini.py          # Google Gemini SDK
|   |   |   |-- lmstudio.py        # LM Studio local
|   |   |   |-- openclaw.py        # OpenClaw agent gateway
|   |   |   |-- prompts.py         # System prompts per role
|   |   |   |-- tools.py           # Tool-call definitions + dispatch
|   |   |-- broker/
|   |   |   |-- openalgo.py        # REST client (all broker ops proxy through here)
|   |   |   |-- websocket.py       # WS connection manager
|   |   |   |-- ws_reader.py       # OpenAlgo /ws/v1/marketdata reader -> Redis fan-out (Phase 9)
|   |   |   |-- option_chain.py    # OpenAlgo first, jugaad-data NSE fallback
|   |   |   |-- symbols.py         # NSE option symbol builder (NIFTY28MAR2624800CE) + ATM/expiry helpers
|   |   |   |-- idempotency.py     # Duplicate order prevention
|   |   |-- strategies/
|   |   |   |-- base.py            # Abstract strategy + common helpers (get_atm_strike, build_symbol)
|   |   |   |-- manager.py         # Lifecycle + kill-switch PnL monitor + Telegram alerts
|   |   |   |-- straddle.py strangle.py orb_scalp.py regime.py
|   |   |-- analytics/
|   |   |   |-- greeks.py iv_surface.py payoff.py portfolio.py screener.py
|   |   |-- ai/
|   |   |   |-- lgbm_signal.py features.py         # LightGBM direction signal
|   |   |   |-- chronos.py                         # Chronos/IBM-TTM forecasting
|   |   |   |-- finrl_agent.py                     # FinRL PPO RL agent
|   |   |   |-- rag.py                             # ChromaDB + LlamaIndex RAG pipeline
|   |   |   |-- auto_optimize.py experiment_log.py # Strategy auto-optimization
|   |   |   |-- market_sim.py scenarios.py         # MiroFish multi-agent simulation (Phase 8B)
|   |   |   |-- simulation_log.py simulation_bridge.py
|   |   |   |-- report_agent.py                    # Claude-powered sim report generator
|   |   |-- backtest/
|   |   |   |-- engine.py          # Strategy-aware backtest (straddle/strangle seller, ORB buyer, default equity)
|   |   |   |-- worker.py          # ARQ async worker
|   |   |-- data/          # Dhan, jugaad-data, historify import
|   |   |-- alerts/        # Telegram bot (strategy start/stop/error alerts)
|   |   |-- chat_history.py        # SQLite chat persistence
|   |-- mcp/
|   |   |-- server.py      # MCP server on 127.0.0.1:8081 (Phase 7)
|   |-- tests/             # Pytest fixtures shared with top-level tests/
|   |-- requirements.txt
|   |-- pyproject.toml     # [tool.pytest.ini_options] asyncio_mode = "auto"
|
|-- apps/
|   |-- nova/              # React 19 frontend (Vite :3000)
|       |-- src/
|       |   |-- app/       # 14 TanStack Router file-based pages
|       |   |   |-- __root.tsx     # Root layout (cosmic bg, sidebar, auth guard)
|       |   |   |-- index.tsx      # Redirect to /chat
|       |   |   |-- login.tsx      # Auth (starfield + nebula background)
|       |   |   |-- setup.tsx      # First-run setup wizard
|       |   |   |-- chat.tsx       # AI chat (primary interface)
|       |   |   |-- dashboard.tsx  # Multi-panel trading grid
|       |   |   |-- charts.tsx     # Full-screen chart view
|       |   |   |-- positions.tsx  # Positions & P&L
|       |   |   |-- strategies.tsx # Strategy manager
|       |   |   |-- analytics.tsx  # Greeks, IV surface, screener, payoff
|       |   |   |-- backtest.tsx   # Backtest job runner + results
|       |   |   |-- optimize.tsx   # Parameter sweep UI
|       |   |   |-- simulation.tsx # MiroFish simulation runner + agent views
|       |   |   |-- settings.tsx   # User prefs, API keys, risk params
|       |   |-- components/
|       |   |   |-- ui/            # shadcn/ui (Button, Card, Dialog, Input, etc.)
|       |   |   |-- layout/        # app-shell, sidebar, header, command-palette (Ctrl+K), toast-provider
|       |   |   |-- chat/          # chat-interface, message-bubble, reasoning-chain, confidence-meter,
|       |   |   |                  #   model-picker, thinking-indicator, tool-renderer, trade-confirmation
|       |   |   |-- trading/       # funds-bar, order-book, order-entry, position-table, watchlist
|       |   |   |-- charts/        # TradingView Lightweight Charts integration
|       |   |   |-- analytics/     # Greeks table, IV surface (Plotly), payoff chart, screener
|       |   |   |-- backtest/      # Job submit form, results viewer, equity curve
|       |   |   |-- strategies/    # Strategy cards, start/stop controls, PnL display
|       |   |   |-- settings/      # Forms for API keys, risk params, LLM routing
|       |   |   |-- ai/            # LGBM signal view, forecast chart, RL agent panel
|       |   |-- hooks/             # use-chat, use-websocket, use-market-data, use-positions,
|       |   |                      #   use-chart-sync, use-keyboard
|       |   |-- stores/            # 10 Zustand stores
|       |   |   |-- layout-store.ts    # Sidebar, theme, layout prefs
|       |   |   |-- settings-store.ts  # User prefs
|       |   |   |-- chat-store.ts      # Chat messages, streaming state
|       |   |   |-- trading-store.ts   # Orders, positions
|       |   |   |-- strategy-store.ts  # Active strategies, PnL
|       |   |   |-- analytics-store.ts # Greeks, IV, payoff state
|       |   |   |-- backtest-store.ts  # Job state
|       |   |   |-- optimize-store.ts  # Sweep job state
|       |   |   |-- simulation-store.ts # Sim state, agents, predictions
|       |   |   |-- ai-store.ts        # Signal/forecast/RL state
|       |   |-- lib/
|       |   |   |-- api-client.ts  # Typed fetch wrapper (cookie-based auth, /api prefix)
|       |   |   |-- ws-client.ts   # WebSocket client wrapper
|       |   |   |-- types.ts       # Shared TypeScript types
|       |   |   |-- constants.ts   # Symbols, timeframes, app constants
|       |   |   |-- format.ts      # INR price/number formatters
|       |   |   |-- cn.ts          # Tailwind class merge (clsx + twMerge)
|       |   |   |-- utils.ts
|       |   |-- styles/
|       |   |   |-- globals.css    # Tailwind v4 @theme + Nova Cosmos tokens (oklch)
|       |   |   |-- cosmos.css     # Starfield, nebula, aurora CSS animations
|       |   |-- main.tsx           # React entry, router + query providers
|       |   |-- App.tsx App.css index.css
|       |   |-- routeTree.gen.ts   # Auto-generated by TanStack Router plugin
|       |-- vite.config.ts         # Vite + TanStack Router + Tailwind v4 + proxy (/api, /ws to :8080)
|       |-- tsconfig.json          # Strict, path alias @/* -> src/*
|       |-- package.json           # scripts: dev, build, lint, format, format:check, preview
|       |-- index.html
|
|-- infra/                 # Deployment and automation
|   |-- auto_login.py      # pyotp TOTP auto-login (cron 8:30 AM)
|   |-- check_session.py   # Health check (cron 9:10 AM)
|   |-- deploy.sh          # Git pull + restart services on Ubuntu
|
|-- tests/
|   |-- api/               # 33 test files, 364 tests (pytest + httpx async)
|       |-- conftest.py    # Fixtures: test app, async client, temp DB
|       |-- test_auth.py test_health.py test_chat_endpoint.py test_chat_history.py
|       |-- test_market.py test_trading.py test_broker.py test_idempotency.py
|       |-- test_strategies.py test_circuit_breaker.py test_rate_limit.py
|       |-- test_analytics_endpoints.py test_greeks.py test_iv_surface.py test_payoff.py
|       |-- test_portfolio.py test_screener.py test_backtest.py
|       |-- test_llm_claude.py test_llm_gemini.py test_llm_lmstudio.py test_llm_openclaw.py
|       |-- test_llm_router.py test_openai_compat.py test_tools.py
|       |-- test_settings.py test_optimize.py test_simulation.py test_simulation_bridge.py
|       |-- test_data_import.py test_mcp.py test_phase9.py
|
|-- docs/
|   |-- BOOKMARKED_REPOS.md                     # External repos (was in CLAUDE.md)
|   |-- OPERATIONS_GUIDE.md
|   |-- Kalamiq_Master_Blueprint.md
|   |-- Autonomous_Indian_F_and_O_Platform__Enhancement_Blueprint.md
|   |-- The_Definitive_Master_Blueprint_for_Autonomous_Indian_F_and_O_Trading.md
|   |-- assets/
|   |-- superpowers/
|   |   |-- specs/         # Design specifications
|   |   |-- plans/         # Implementation plans
|   |-- KalamIQ-machine-configs/
|       |-- CLAUDE_SERVER.md CLAUDE_DEV.md CLAUDE_MAC.md
|
|-- algomirror/ thetakine/ qarvest/ zeptiq/ data/   # Empty __pycache__ stubs -- pre-Nova dirs, safe to delete
|
|-- .claude/                  # Claude Code configuration
    |-- skills/
        |-- gitnexus/         # Codebase navigation skills
```

## API Endpoints

All routes prefixed `/api/*`. JWT auth via httpOnly cookies (see [CLAUDE.md](CLAUDE.md) Commands for curl patterns).

### Health + Auth (Phase 1)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/health` | GET | App health check |
| `/api/auth/register` | POST | Create new user (`REGISTRATION_ENABLED=false` by default) |
| `/api/auth/login` | POST | Login, receive JWT in httpOnly cookie |
| `/api/auth/refresh` | POST | Refresh access token |
| `/api/auth/me` | GET | Get current authenticated user |
| `/api/auth/logout` | POST | Clear auth cookies |

### Market + Trading (Phase 2)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/market/quotes` | POST | Get quote for symbol(s) |
| `/api/market/optionchain` | POST | Option chain with Greeks |
| `/api/market/history` | POST | Historical OHLCV |
| `/api/market/depth` | POST | Market depth |
| `/api/trading/placeorder` | POST | Place order via OpenAlgo |
| `/api/trading/placesmartorder` | POST | Position-aware order (PREFERRED) |
| `/api/trading/positions` | GET | Open positions |
| `/api/trading/orderbook` | GET | All orders |
| `/api/trading/funds` | GET | Available funds |

### Chat + Strategies (Phase 3-4)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/chat/stream` | POST | SSE streaming chat with tool calls |
| `/api/chat/history` | GET | Chat history (SQLite) |
| `/api/strategies` | GET | List available strategies |
| `/api/strategies/{id}/start` | POST | Start strategy |
| `/api/strategies/{id}/stop` | POST | Stop strategy |
| `/api/strategies/{id}/pnl` | GET | Strategy PnL + trades |
| `/api/strategies/running` | GET | List running strategies |

### Analytics + Backtest (Phase 5)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/analytics/greeks` | POST | Black-76 Greeks |
| `/api/analytics/iv-surface` | POST | 3D IV surface data |
| `/api/analytics/payoff` | POST | Multi-leg payoff diagram |
| `/api/analytics/screener` | POST | OI spurt screener |
| `/api/analytics/portfolio` | POST | Portfolio risk scenarios |
| `/api/backtest/run` | POST | Start backtest (async ARQ job) |
| `/api/backtest/results/{job_id}` | GET | Backtest result (from DuckDB) |

### AI/ML + Settings + MCP (Phase 6-7)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/ai/signal` | POST | LightGBM direction signal |
| `/api/ai/forecast` | POST | Chronos/IBM-TTM time-series forecast |
| `/api/ai/rl` | POST | FinRL RL agent action |
| `/api/ai/rag/query` | POST | RAG knowledge query |
| `/api/settings/*` | GET/PUT | User prefs, risk params |
| MCP server | -- | 127.0.0.1:8081 (separate, not /api) |

### Optimization + Simulation (Phase 8)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/optimize/run` | POST | Start parameter sweep |
| `/api/optimize/results/{id}` | GET | Optimization results |
| `/api/simulation/run` | POST | Start MiroFish sim |
| `/api/simulation/{id}/agents` | GET | Live agent states |
| `/api/simulation/{id}/predictions` | GET | Consensus predictions |
| `/api/simulation/{id}/inject` | POST | Inject scenario live |
| `/api/simulation/{id}/stop` | POST | Stop sim |
| `/api/simulation/{id}/report` | GET | Claude-generated Markdown report |

### WebSocket

| Path | Purpose |
|------|---------|
| `/ws/market` | Live tick stream (OpenAlgo WS reader -> Redis pub/sub -> frontend) |

## OpenAlgo Upstream API (port 5000)

All broker operations proxy through `http://127.0.0.1:5000/api/v1/`:

| Endpoint | Purpose |
|----------|---------|
| `/placeorder` | Place a single order |
| `/placesmartorder` | Position-aware order (PREFERRED) |
| `/modifyorder`, `/cancelorder`, `/cancelallorder` | Order management |
| `/closeposition` | Square off a position |
| `/orderbook`, `/tradebook`, `/positionbook`, `/holdings`, `/funds` | Account state |
| `/quotes`, `/depth`, `/history` | Market data |
| `/optionchain`, `/optiongreeks`, `/optionsymbol` | Options |

All requests require `{"apikey": "YOUR_OPENALGO_API_KEY"}` in the body.

## External Services (Ubuntu server)

| Service | Port | Purpose |
|---------|:----:|---------|
| OpenAlgo | 5000 | Broker API + dashboard |
| KalamIQ API | 8080 | FastAPI backend |
| MCP server | 8081 | 127.0.0.1 only, AI agent integration |
| Nova (nginx) | 80/443 | Frontend static files |
| Redis | 6379 | Cache + pub/sub + rate limit |
| LM Studio | 1234 | LLM inference (OpenAI-compatible) |
| OpenClaw | 18789 | AI agent gateway |
| Cockpit | 9090 | Server management |
| WireGuard | 51820 | VPN server |

## Dependencies

**Python (api/):** fastapi, uvicorn, pydantic, pydantic-settings, PyJWT, bcrypt, email-validator, aiosqlite, redis, httpx, arq, anthropic, openai, google-genai, py_vollib, numpy, duckdb, lightgbm, scikit-learn, stable-baselines3, gymnasium, chronos-forecasting, llama-index-core, llama-index-vector-stores-chroma, llama-index-llms-openai-like, llama-index-embeddings-openai, chromadb, mcp, jugaad-data, pyarrow, pytest, pytest-asyncio

**Python (infra/):** pyotp, requests, openalgo (python SDK)

**Node.js (apps/nova/):** react 19, react-dom 19, @tanstack/react-router, @tanstack/react-query, zustand, motion, cmdk, sonner, lucide-react, clsx, tailwind-merge, react-resizable-panels, react-hook-form, zod, @hookform/resolvers, @base-ui/react, class-variance-authority, tw-animate-css, tailwindcss v4, @tailwindcss/vite, lightweight-charts, plotly.js, react-plotly.js, recharts, @ai-sdk/react, @ai-sdk/ui-utils, shadcn

**System (Ubuntu):** Docker, WireGuard, fail2ban, UFW, Cockpit, nginx, Redis

## Conventions

- Option symbols: `NIFTY28MAR2624800CE` (NSE format — `UNDERLYING + DDMMYY + STRIKE + CE/PE`)
- Use `symbols.build_option_symbol(underlying, strike, option_type, expiry, weekly)` — never hand-build
- Timestamps: IST (Asia/Kolkata) always
- All money in INR
- Lot sizes: NIFTY 75, BANKNIFTY 30, FINNIFTY 75, MIDCPNIFTY 120, SENSEX 10 (change periodically — fetch dynamically where possible)
- Strike intervals: NIFTY 50, BANKNIFTY 100, FINNIFTY 50, SENSEX 100, MIDCPNIFTY 25
- Use `placesmartorder` over `placeorder` (position-aware, prevents duplicate legs)
- Frontend: TypeScript strict mode, path alias `@/*` for `src/*`
- Backend: async everywhere, Pydantic v2 schemas, httpOnly cookie auth
- CSS: Tailwind v4 with `@theme` block, oklch color space
- Component library: shadcn/ui (copy-paste, not imported from node_modules)
- SQLite for app state (`SQLITE_PATH`), DuckDB for analytical results (`DUCKDB_PATH`), Redis for cache/pubsub/rate-limit

## DEVLOG Convention

Agents MUST identify themselves in DEVLOG entries:
```
## YYYY-MM-DD HH:MM IST | Machine | AgentName | Summary
```
- Machine: `Nitro`, `Mac`, `Ubuntu`
- AgentName: `Claude Code`, `Antigravity/AgentName`, `Claude.ai Chat`, `Manual`

## Machine Roles

| Machine | Role | Does | Does NOT |
|---------|------|------|----------|
| Nitro (Windows) | Developer | Write all new code | Deploy to production |
| Mac (macOS) | Tester + Developer | Test, review, fix, develop | Deploy untested code |
| Ubuntu | Live server + Debug | Deploy tested code, run production | New development |

**Flow:** Nitro develops -> pushes -> Mac tests -> pushes fixes -> Ubuntu deploys

## Build Status

All Phases 1-9 complete. See [CLAUDE.md](CLAUDE.md#phase-status) for the phase table.
See [DEVLOG.md](DEVLOG.md) for the detailed change history.

## Migration Reference

Old code is preserved at tag `backup/pre-nova-rewrite`. To view any old file:

```bash
git show backup/pre-nova-rewrite:thetakine/straddle_v1.py
git show backup/pre-nova-rewrite:qarvest/greeks.py
git show backup/pre-nova-rewrite:zeptiq/features.py
git show backup/pre-nova-rewrite:data/dhan_downloader.py
git show backup/pre-nova-rewrite:algomirror/app.py
git show backup/pre-nova-rewrite:alerts/telegram_bot.py
git show backup/pre-nova-rewrite:strilox/src/App.tsx
```

The empty `algomirror/ thetakine/ qarvest/ zeptiq/ data/` dirs at repo root are leftover `__pycache__` stubs and can be deleted once confirmed unreferenced.
