# KalamIQ Nova -- The Intelligent Trading Arena

**Repo:** https://github.com/navaneeshnagarajan/KalamIQ
**Status:** Phases 1–9 complete (auth, market+trading, chat, strategies, analytics+backtest, AI/ML, MCP+settings, optimize+simulation, kill switch+WS reader+Telegram)
**Last updated:** 2026-04-23

AI-native Indian F&O trading cockpit built on OpenAlgo v2.
**Nova architecture:** FastAPI backend (`api/`) + React 19 frontend (`apps/nova/`) with cosmic dark-fusion theme.
Multi-broker routing via OpenAlgo. AI chat as the primary interface.

## Development Workflow

```
Windows (Acer Nitro) --> DEVELOPER
    |                     Claude Code + VS Code + Antigravity
    |                     Write all new code here
    |
    +-- git push ---------> GitHub (KalamIQ repo)
    |
Mac (MacBook M4) ------> TESTER + DEVELOPER
    |                     git pull -> test -> review -> fix -> small dev
    |                     Claude Code + VS Code + Antigravity
    |                     Must pass tests here BEFORE deploying to Ubuntu
    |
    +-- git push ---------> GitHub (tested + approved)
    |
Ubuntu (Custom PC) ----> LIVE SERVER + DEBUG
                          git pull (only after Mac testing passes)
                          Deploy -> monitor -> debug live issues only
                          ALL live trading happens here (SEBI static IP)
```

**Rules:**
- Nitro develops -> pushes -> Mac tests -> pushes fixes -> Ubuntu deploys
- NEVER pull untested code on Ubuntu -- Mac must verify first
- Ubuntu is for debugging live issues only, not new development
- All broker orders originate from Ubuntu only (SEBI compliance)
- Test against Ubuntu's OpenAlgo Sandbox via VPN (http://10.10.10.1:5000) from any machine

## Architecture

See [AGENTS.md](AGENTS.md) for the full per-file tree. High-level layout:

```
KalamIQ/
├── api/                    FastAPI backend (Uvicorn :8080, MCP server :8081)
│   ├── core/               config, database (SQLite+DuckDB), auth (JWT), redis, rate_limit, circuit_breaker, tasks
│   ├── routers/            12 routers: health, auth, market, trading, chat, strategies, analytics, backtest, ai, settings, optimize, simulation
│   ├── models/             Pydantic schemas (one file per router domain)
│   ├── services/
│   │   ├── llm/            Multi-provider routing: claude, openai_compat, gemini, lmstudio, openclaw, ollama — router.py picks based on complexity
│   │   ├── broker/         OpenAlgo REST + WS reader + option_chain (OpenAlgo → jugaad-data fallback) + idempotency + symbols (NSE option format)
│   │   ├── strategies/     base, manager, straddle, strangle, orb_scalp, regime
│   │   ├── analytics/      greeks, iv_surface, payoff, portfolio, screener
│   │   ├── ai/             LightGBM signal, Chronos forecast, FinRL RL agent, RAG, MiroFish simulation (scenarios + market_sim + report_agent)
│   │   ├── backtest/       engine + async ARQ worker
│   │   ├── data/           Dhan, jugaad-data, historify import
│   │   ├── alerts/         Telegram bot
│   │   └── chat_history.py SQLite chat persistence
│   └── mcp/                MCP server on 127.0.0.1:8081 (Phase 7)
│
├── apps/nova/              React 19 + Vite + TanStack Router (:3000)
│   └── src/
│       ├── app/            14 pages: login, setup, chat, dashboard, charts, positions, strategies, analytics, backtest, optimize, simulation, settings, index, __root
│       ├── components/     ui/ (shadcn), layout/, chat/, trading/, charts/, analytics/, backtest/, strategies/, settings/, ai/
│       ├── hooks/          use-chat, use-websocket, use-market-data, use-positions, use-chart-sync, use-keyboard
│       ├── stores/         10 Zustand stores: layout, settings, chat, trading, strategy, analytics, backtest, optimize, simulation, ai
│       ├── lib/            api-client, ws-client, types, constants, format (INR), cn, utils
│       └── styles/         globals.css (Tailwind v4 @theme), cosmos.css (starfield/nebula/aurora)
│
├── infra/                  auto_login.py (TOTP 8:30 AM), check_session.py (9:10 AM), deploy.sh
├── tests/api/              pytest — 33 test files, 364 tests (see Commands for filters)
├── docs/                   OPERATIONS_GUIDE, Kalamiq_Master_Blueprint, BOOKMARKED_REPOS, superpowers/{specs,plans}, KalamIQ-machine-configs/
├── algomirror/ thetakine/ qarvest/ zeptiq/ data/   Empty __pycache__ stubs from pre-Nova layout — safe to delete
├── SECURITY.md             Vulnerability reporting policy
└── CLAUDE.md AGENTS.md DEVLOG.md README.md .env.example
```

## Tech Stack

### Backend (`api/`)

| Category | Technology | Version |
|----------|-----------|---------|
| Framework | FastAPI | 0.115+ |
| Server | Uvicorn | 0.34+ |
| Validation | Pydantic v2 | 2.10+ |
| Auth | PyJWT + passlib (bcrypt) | latest |
| State DB | SQLite (aiosqlite) | latest |
| Cache | Redis | 7.x |
| HTTP Client | httpx | latest |
| Task Queue | ARQ | 0.26+ |

### Frontend (`apps/nova/`)

| Category | Technology | Version |
|----------|-----------|---------|
| Build | Vite | 8.x |
| Framework | React | 19.x |
| Language | TypeScript | 5.7+ |
| Routing | TanStack Router | 1.x |
| UI Components | shadcn/ui + Radix | latest |
| Styling | Tailwind CSS | 4.x |
| Client State | Zustand | 5.x |
| Server State | TanStack Query | 5.x |
| Animation | Motion (Framer Motion) | 12.x |
| Command Palette | cmdk | latest |
| Toasts | Sonner | latest |
| Icons | Lucide React | latest |

## Commands

First-time setup requires `.env` (copy from `.env.example`) with at minimum a 32+ char `JWT_SECRET` — startup raises if missing.
Generate one with: `python -c "import secrets; print(secrets.token_urlsafe(64))"`

```bash
# Backend — Windows (Nitro, primary dev)
python -m venv .venv
.venv\Scripts\activate
pip install -r api/requirements.txt
uvicorn api.main:app --host 0.0.0.0 --port 8080 --reload

# Backend — Mac/Ubuntu
python -m venv .venv && source .venv/bin/activate
pip install -r api/requirements.txt
uvicorn api.main:app --host 0.0.0.0 --port 8080 --reload

# Frontend
cd apps/nova && npm install
npm run dev                     # Vite dev on :3000, proxies /api and /ws to :8080
npm run build                   # tsc -b && vite build
npm run lint                    # eslint
npm run format                  # prettier --write src/
npm run format:check            # prettier --check src/

# Tests (backend)
pytest tests/api/ -v                                # all 364 tests
pytest tests/api/test_auth.py -v                    # single file
pytest tests/api/test_auth.py::test_login_success   # single test
pytest -k "kill_switch" -v                          # keyword filter
ruff check api/ tests/                              # backend lint
```

API docs auto-generated at http://localhost:8080/docs (FastAPI Swagger UI).
Nova dev server at http://localhost:3000.

## Brokers

| Role | Broker | Why |
|------|--------|-----|
| Primary (data + paper) | **Dhan** | 5yr expired options API, best WebSocket, Sandbox Rs.1Cr |
| Execution (Rs.0 brokerage) | **Kotak Neo** | Zero API brokerage -- not yet configured |
| Backup | **Upstox** | Contract-level expired options data -- not yet configured |

## Three Machines

| Machine | IP | OS | GPU | LLM | Role |
|---------|-----|-----|-----|-----|------|
| Acer Nitro | VPN 10.10.10.2 | Windows 11 | RTX 5050 8GB (CUDA 12.8) | LM Studio (GGUF, 37.37 tk/s) | **Developer** |
| MacBook M4 | VPN 10.10.10.3 | macOS 26.3.1 | M4 16GB (Metal/MLX) | LM Studio (MLX, 21.18 tk/s) | **Tester + Developer** |
| Custom PC | 192.168.8.50 / VPN 10.10.10.1 | Ubuntu 24.04 | RX 6600 XT 8GB (ROCm) | LM Studio (GGUF, 29.74 tk/s) | **Live server + Debug** |

## Network

- **WAN1 (primary):** ACT Fibernet 500Mbps -- 106.51.153.65
- **WAN2 (failover):** BSNL 200Mbps -- 117.221.66.155
- **Router:** TP-Link ER605 (dual WAN, policy routing: server -> ACT)
- **Mesh:** TP-Link Deco X60 x3
- **VPN:** WireGuard (10.10.10.0/24, port 51820, auto-connect all devices)
- **DDNS:** kalamiq.ddns.net (No-IP, auto-updated every 10s from Ubuntu)

## Services on Ubuntu (production -- all auto-start)

| Service | Port | Check |
|---------|:----:|-------|
| OpenAlgo (gunicorn+eventlet) | 5000 | `sudo systemctl status openalgo` |
| KalamIQ API (FastAPI+Uvicorn) | 8080 | `curl http://127.0.0.1:8080/api/health` |
| Nova frontend (nginx static) | 80/443 | `sudo systemctl status nginx` |
| Redis | 6379 | `redis-cli ping` |
| OpenClaw gateway | 18789 | `openclaw gateway status` |
| LM Studio server | 1234 | `curl http://127.0.0.1:1234/v1/models` |
| Cockpit | 9090 | Browser: http://10.10.10.1:9090 |
| WireGuard | 51820 | `sudo wg show` |
| DDNS Watcher | -- | `sudo systemctl status ddns-watch` |

## OpenClaw

- Config: ~/.openclaw/openclaw.json
- Model: lmstudio/qwen/qwen3.5-9b (openai-completions API)
- Context: 32768 (minimum 16K -- system prompt ~10K tokens)
- Load model: `lms load qwen/qwen3.5-9b --context-length 32768 --yes`
- LM Studio MUST be running before OpenClaw responds

## Deploy Workflow (Ubuntu)

```bash
cd ~/KalamIQ && git pull

# Backend
pip install -r api/requirements.txt
sudo systemctl restart kalamiq-api

# Frontend (rebuild static)
cd apps/nova && npm ci && npm run build
sudo systemctl restart nginx

# If OpenAlgo changed:
sudo systemctl restart openalgo

# If OpenClaw workspace changed:
openclaw gateway restart

# Check logs:
sudo journalctl -u kalamiq-api -f
sudo journalctl -u openalgo -f
```

## Testing via VPN (from Windows/Mac)

```
OpenAlgo Dashboard:  http://10.10.10.1:5000
OpenAlgo API:        http://10.10.10.1:5000/api/v1/
KalamIQ API:         http://10.10.10.1:8080/api/health
KalamIQ Nova:        http://10.10.10.1 (nginx)
Cockpit:             http://10.10.10.1:9090
OpenClaw:            SSH tunnel needed (ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1)
```

## LM Studio Settings

**Nitro (primary dev):** GPU=All layers, Shared GPU=OFF, Limit dedicated=ON, Flash Attention=ON, Context=4096, Batch=512, CPU threads=6
**Mac:** Engine=MLX, Flash Attention=ON, Context=8192, CPU threads=Auto
**Ubuntu:** Flash Attention=ON, Context=8192 (general) / 32768 (OpenClaw), CPU threads=4

## Key Patterns

- ALL broker calls through OpenAlgo REST API -- never direct
- Use `placesmartorder` over `placeorder` (position-aware)
- Option symbols: NIFTY28MAR26XXXXXCE (NSE format)
- Market hours: 9:15 AM - 3:30 PM IST
- SESSION_EXPIRY_TIME=08:00 -- auto-login at 8:30 AM via pyotp
- Frontend API calls go through `lib/api-client.ts` (cookie-based auth, typed responses)
- Backend auth uses httpOnly JWT cookies -- no localStorage tokens
- All API routes prefixed with `/api/` -- Vite proxies in dev, nginx in prod

## Phase Status

| Phase | Scope | State |
|-------|-------|:-----:|
| 1 | FastAPI scaffold, JWT auth (httpOnly cookies), health, Nova shell + cosmic theme | Done |
| 2 | Market data + trading endpoints (via OpenAlgo REST) | Done |
| 3 | AI chat — multi-provider LLM routing (Claude, OpenAI, Gemini, Grok, LM Studio, Ollama, OpenClaw) | Done |
| 4 | Strategies (straddle, strangle, ORB scalp, regime) + manager with start/stop/pnl | Done |
| 5 | Analytics (Greeks, IV surface, screener, payoff, portfolio) + async backtest engine | Done |
| 6 | AI/ML — LightGBM signal, Chronos forecast, FinRL RL agent, RAG pipeline | Done |
| 7 | Settings CRUD + MCP server (127.0.0.1:8081) for external AI agents | Done |
| 8A | Optimization — async background parameter-sweep jobs | Done |
| 8B | MiroFish multi-agent market simulation (5 personas, scenario injection) | Done |
| 9 | Kill switch PnL monitor, OpenAlgo WS reader → Redis fan-out, Telegram alerts | Done |

## Gotchas

- **MCP server starts on :8081** (127.0.0.1-only) inside FastAPI lifespan — non-fatal if it fails, logs at startup
- **JWT_SECRET must be ≥32 chars** or `main.py` lifespan raises `RuntimeError`
- **`REGISTRATION_ENABLED=false` by default** (security audit C2) — flip to true to allow `/api/auth/register`
- **`MAX_ORDER_QUANTITY=5000`** is a per-order safety cap (security audit H6)
- **Kill switch**: `KILL_SWITCH_ENABLED=true` + `KILL_SWITCH_LOSS_INR=50000` auto-halts all strategies when daily PnL breaches the threshold (30s poll loop in strategy manager)
- **Empty `algomirror/` `thetakine/` `qarvest/` `zeptiq/` `data/` dirs** at repo root are leftover `__pycache__` stubs from the pre-Nova layout — logic already migrated to `api/services/*`
- **DuckDB tables** (`backtest_results`, `optimization_results`, `simulation_results`) auto-init on startup at `DUCKDB_PATH`
- **Option chain** fetches OpenAlgo first, falls back to jugaad-data public NSE chain silently
- **OpenAlgo WS reader** connects via `OPENALGO_API_KEY` — no-op if key is empty; auto-reconnects with exponential backoff
- **All broker calls go through OpenAlgo** — never call a broker SDK directly
- **Use `placesmartorder`, not `placeorder`** (position-aware, prevents duplicate legs)

## Critical Rules

- NEVER commit .env, API keys, TOTP secrets, WireGuard keys, DDNS credentials
- NEVER modify OpenAlgo core -- extend via API
- Test ALL strategies in Sandbox mode before live
- Develop on Windows/Mac -> push -> pull on Ubuntu to deploy
- SEBI: static IP, audit logs (5yr), 10 OPS limit, kill switches
- Report security issues via [SECURITY.md](SECURITY.md), not GitHub issues

## Agent Coordination

1. `git pull` before starting work
2. Read `DEVLOG.md` -- what changed recently
3. Read this `CLAUDE.md` + `AGENTS.md`
4. Do the work
5. Append to `DEVLOG.md` (see format below)
6. `git commit` + `git push`

**DEVLOG format -- agents MUST identify themselves:**
```
## YYYY-MM-DD HH:MM IST | Machine | Agent Name | Summary
```
Agent Name examples:
- `Claude Code` -- Claude Code CLI or VS Code extension
- `Antigravity/AgentName` -- Antigravity with specific agent name from Manager View
- `Claude.ai Chat` -- this chat interface
- `Manual` -- human direct edit

**Deploy flow:**
1. Nitro develops -> pushes
2. Mac pulls -> tests -> pushes fixes if any
3. Only after Mac confirms: Ubuntu `cd ~/KalamIQ && git pull` to deploy

## Migration (pre-Nova → Nova)

All logic from old top-level modules has been migrated into `api/services/`. The empty top-level dirs remain on disk as `__pycache__` stubs and are safe to delete once confirmed unreferenced. Full history preserved at tag `backup/pre-nova-rewrite`.

| Old Module | New Location |
|------------|-------------|
| strilox/ | apps/nova/ (full rewrite) |
| thetakine/ | api/services/strategies/ |
| qarvest/ | api/services/analytics/ |
| zeptiq/ | api/services/ai/ |
| data/ | api/services/data/ |
| algomirror/ | api/services/broker/ |
| alerts/ | api/services/alerts/ |

Recover old code for reference: `git show backup/pre-nova-rewrite:<path>`

## Bookmarked Repos

External repos used or planned for KalamIQ (integration schedule, OpenAlgo ecosystem, F&O strategy references, AI research, broker APIs, pip libs) are maintained in [docs/BOOKMARKED_REPOS.md](docs/BOOKMARKED_REPOS.md).
