# KalamIQ Nova -- The Intelligent Trading Arena

**Repo:** https://github.com/navaneeshnagarajan/KalamIQ
**Status:** Nova Phase 1 complete -- foundation scaffold (FastAPI + React 19 + Cosmic theme)
**Last updated:** 2026-03-25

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

```
KalamIQ/
|-- api/                           # FastAPI backend (Uvicorn, port 8080)
|   |-- main.py                    # FastAPI app, CORS, lifespan, router includes
|   |-- core/
|   |   |-- config.py              # Pydantic BaseSettings (all env vars)
|   |   |-- database.py            # SQLite (aiosqlite) + Redis connections
|   |   |-- auth.py                # JWT create/verify, password hash (passlib+bcrypt)
|   |-- routers/
|   |   |-- health.py              # GET /api/health
|   |   |-- auth.py                # POST /api/auth/login, /register, /refresh, /me
|   |-- models/
|   |   |-- auth.py                # Pydantic schemas: User, LoginRequest, TokenResponse
|   |-- services/                  # Business logic (Phase 2+ migration targets)
|   |   |-- llm/                   # Multi-provider LLM routing (Claude, LM Studio, OpenClaw)
|   |   |-- broker/                # OpenAlgo REST client + WS proxy + AlgoMirror
|   |   |-- strategies/            # Migrated from old thetakine/ (straddle, strangle, ORB)
|   |   |-- analytics/             # Migrated from old qarvest/ (Greeks, IV, screener, payoff)
|   |   |-- ai/                    # Migrated from old zeptiq/ (LightGBM, FinRL, RAG)
|   |   |-- data/                  # Migrated from old data/ (Dhan, jugaad, historify)
|   |   |-- alerts/                # Migrated from old alerts/ (Telegram bot)
|   |-- mcp/                       # MCP server for external AI agents
|   |-- requirements.txt
|   |-- pyproject.toml
|
|-- apps/
|   |-- nova/                      # React 19 frontend (Vite, port 3000)
|       |-- src/
|       |   |-- app/               # TanStack Router pages (file-based routing)
|       |   |   |-- __root.tsx     # Root layout (cosmic bg, sidebar, app shell)
|       |   |   |-- login.tsx      # Auth page (starfield + nebula)
|       |   |   |-- chat.tsx       # AI chat (primary interface)
|       |   |   |-- dashboard.tsx  # Multi-panel trading grid
|       |   |   |-- charts.tsx     # Full-screen chart view
|       |   |   |-- positions.tsx  # Positions & P&L
|       |   |   |-- strategies.tsx # Strategy manager
|       |   |   |-- index.tsx      # Index redirect
|       |   |-- components/
|       |   |   |-- ui/            # shadcn/ui base (Button, Card, Dialog, etc.)
|       |   |   |-- layout/        # AppShell, Sidebar, Header, CommandPalette, Toast
|       |   |   |-- cosmos/        # Starfield, Nebula, Aurora, WarpTransition (Phase 2)
|       |   |-- hooks/             # useKeyboard, useTheme, useChat, useWebSocket (Phase 2)
|       |   |-- stores/            # Zustand: layout-store, settings-store
|       |   |-- lib/               # api-client, types, constants, format, cn
|       |   |-- styles/            # globals.css (Tailwind v4 theme), cosmos.css (animations)
|       |   |-- main.tsx           # React entry point
|       |-- vite.config.ts         # Vite + TanStack Router + Tailwind v4 + API proxy
|       |-- package.json
|
|-- infra/                         # Deployment and automation
|   |-- auto_login.py              # pyotp TOTP auto-login at 8:30 AM
|   |-- check_session.py           # Health check at 9:10 AM
|   |-- deploy.sh                  # Pull from GitHub + restart services on Ubuntu
|
|-- tests/
|   |-- api/                       # Python backend tests (pytest)
|       |-- conftest.py            # Test fixtures (async client, test DB)
|       |-- test_auth.py           # Auth endpoint tests (9 tests)
|       |-- test_health.py         # Health endpoint test
|
|-- docs/
|   |-- superpowers/
|   |   |-- specs/                 # Design specifications
|   |   |-- plans/                 # Implementation plans
|   |-- OPERATIONS_GUIDE.md
|   |-- Kalamiq_Master_Blueprint.md
|   |-- KalamIQ-machine-configs/   # Per-machine CLAUDE.md configs
|
|-- .env.example                   # Template env vars
|-- CLAUDE.md                      # This file
|-- AGENTS.md                      # Codebase structure for agents
|-- DEVLOG.md                      # Agent change log
|-- README.md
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

## Running Locally

### Backend (FastAPI)

```bash
cd ~/Documents/GitHub/KalamIQ
source ~/kalamiq-env/bin/activate
cp .env.example .env   # fill in values
pip install -r api/requirements.txt
uvicorn api.main:app --host 0.0.0.0 --port 8080 --reload
```

API available at http://localhost:8080. Auto-docs at http://localhost:8080/docs.

### Frontend (Nova)

```bash
cd ~/Documents/GitHub/KalamIQ/apps/nova
npm install
npm run dev
```

Nova available at http://localhost:3000. Vite proxies `/api` and `/ws` to FastAPI at :8080.

### Running Tests

```bash
cd ~/Documents/GitHub/KalamIQ
pytest tests/api/ -v
```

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

## Critical Rules

- NEVER commit .env, API keys, TOTP secrets, WireGuard keys, DDNS credentials
- NEVER modify OpenAlgo core -- extend via API
- Test ALL strategies in Sandbox mode before live
- Develop on Windows/Mac -> push -> pull on Ubuntu to deploy
- SEBI: static IP, audit logs (5yr), 10 OPS limit, kill switches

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

## Migration Status (Nova Phase 1 -> Phase 2+)

Old modules have been removed from the repo (tagged at `backup/pre-nova-rewrite`).
Their logic will be migrated into `api/services/` during Phase 2+:

| Old Module | New Location | Migration Status |
|------------|-------------|-----------------|
| strilox/ | apps/nova/ (full rewrite) | Phase 1: shell done, Phase 2: trading UI |
| thetakine/ | api/services/strategies/ | Phase 2: async strategies |
| qarvest/ | api/services/analytics/ | Phase 2: Greeks, screener, payoff |
| zeptiq/ | api/services/ai/ | Phase 3: LightGBM, FinRL, RAG |
| data/ | api/services/data/ | Phase 2: Dhan, jugaad, historify |
| algomirror/ | api/services/broker/ | Phase 2: multi-account routing |
| alerts/ | api/services/alerts/ | Phase 2: Telegram integration |

To recover old code for reference: `git show backup/pre-nova-rewrite:<path>`

## Bookmarked Repos

### Clone & Integrate (scheduled by week)

| When | Repo | Purpose |
|------|------|---------|
| Week 2 | [openchart](https://github.com/marketcalls/openchart) | Free NSE data library |
| Week 2 | [optionlab](https://github.com/rgaveiga/optionlab) | Options payoff calculator |
| Week 3 | [FinRL](https://github.com/AI4Finance-Foundation/FinRL) | RL trading framework |
| Week 3 | [agency-agents](https://github.com/msitarzewski/agency-agents) | Agent personalities for OpenClaw |
| Week 7 | [CLI-Anything](https://github.com/HKUDS/CLI-Anything) | Auto-generate CLI for OpenAlgo |
| Week 7 | [TradingAgents](https://github.com/TradingAgents-AI/TradingAgents) | Multi-agent LLM trading framework |
| Week 12 | [FinMem](https://github.com/pipiku915/FinMem-LLM-StockTrading) | LLM trading with layered memory |
| Week 12 | [LLM-TradeBot](https://github.com/EthanAlgoX/LLM-TradeBot) | Multi-agent LLM trading with dashboard |
| Week 12 | [PrimoGPT](https://github.com/ivebotunac/PrimoGPT) | LLM + RL + Unsloth QLoRA trading |
| Week 19 | [autoresearch](https://github.com/karpathy/autoresearch) | Overnight autonomous strategy optimization |
| Week 19 | [autoresearch-mlx](https://github.com/trevin-creator/autoresearch-mlx) | Apple Silicon MLX port of autoresearch (for Mac) |
| Week 19 | [unsloth](https://github.com/unslothai/unsloth) | QLoRA fine-tuning (WSL2 on Nitro) |

### OpenAlgo Ecosystem (marketcalls -- clone as needed)

| Repo | Purpose |
|------|---------|
| [openalgo](https://github.com/marketcalls/openalgo) | Core platform (already deployed) |
| [algomirror](https://github.com/marketcalls/algomirror) | Multi-account order router (Phase 2) |
| [fastscalper-tauri](https://github.com/marketcalls/fastscalper-tauri) | Rust desktop scalper (reference) |
| [openalgo-desktop](https://github.com/marketcalls/openalgo-desktop) | Tauri 2.0 native app |
| [historify](https://github.com/marketcalls/historify) | DuckDB historical data (built into OpenAlgo v2) |
| [openquest](https://github.com/marketcalls/openquest) | QuestDB tick aggregation |
| [openalgo-pinets](https://github.com/marketcalls/openalgo-pinets) | TradingView + PineTS indicators |
| [openalgo-python-library](https://github.com/marketcalls/openalgo-python-library) | Python SDK (pip install openalgo) |
| [openalgo-node](https://github.com/marketcalls/openalgo-node) | Node.js SDK |
| [openalgo-rust](https://github.com/marketcalls/openalgo-rust) | Rust SDK |
| [openalgo-mcp](https://github.com/marketcalls/openalgo-mcp) | MCP server for AI agents |
| [openalgo-chrome](https://github.com/marketcalls/openalgo-chrome) | Chrome extension |
| [OpenAlgo-Excel](https://github.com/marketcalls/OpenAlgo-Excel) | Excel add-in |
| [openalgo-mobile](https://github.com/marketcalls/openalgo-mobile) | Flutter mobile app |
| [openalgo-portfoliogreeks](https://github.com/marketcalls/openalgo-portfoliogreeks) | Portfolio Greeks calculator |
| [openengine](https://github.com/marketcalls/openengine) | Event-driven backtest engine |
| [OpenAlgoPlugin](https://github.com/marketcalls/OpenAlgoPlugin) | AmiBroker plugin |
| [openalgo-docs](https://github.com/marketcalls/openalgo-docs) | GitBook documentation |
| [openalgo-webpage](https://github.com/marketcalls/openalgo-webpage) | Next.js marketing site |

### Indian F&O Strategy References (study, don't clone)

| Repo | Purpose |
|------|---------|
| [algo_trading_strategies_india](https://github.com/buzzsubash/algo_trading_strategies_india) | NSE option selling strategies |
| [Banknifty-Straddle](https://github.com/umeshpalai/Algorithmic-Trading---Backtesting---Banknifty-Straddle) | Straddle backtest reference |
| [NSE-Option-Chain-Analyzer](https://github.com/VarunS2002/Python-NSE-Option-Chain-Analyzer) | OI analysis tool |
| [openalgo-backtrader](https://github.com/p2c2e/openalgo-backtrader) | Backtrader integration |
| [fully-automated-nifty-options-trading](https://github.com/srikar-kodakandla/fully-automated-nifty-options-trading) | Selenium-based Zerodha auto-trading |

### AI Trading Research (study, adapt patterns)

| Repo | Purpose |
|------|---------|
| [Stockagent](https://github.com/MingyuJ666/Stockagent) | LLM multi-agent stock trading simulation |
| [llm-rl-finance-trader](https://github.com/franjgs/llm-rl-finance-trader) | LLM sentiment + RL portfolio optimization |
| [Trading-Agent](https://github.com/MiChaelinzo/Trading-Agent-) | Deep Q-Learning trading agent |
| [FinRL-Trading](https://github.com/AI4Finance-Foundation/FinRL-Trading) | FinRL trading module |
| [FinRL_Contest_2025](https://github.com/Open-Finance-Lab/FinRL_Contest_2025) | FinRL competition reference |
| [Autonomous-Agents](https://github.com/tmgthb/Autonomous-Agents) | Curated list of autonomous agent architectures |

### Pip Install Libraries (already installed or install when needed)

| Package | Repo | Status |
|---------|------|--------|
| vectorbt | [polakowo/vectorbt](https://github.com/polakowo/vectorbt) | Installed all machines |
| jugaad-data | [jugaad-py/jugaad-data](https://github.com/jugaad-py/jugaad-data) | Installed all machines |
| lightweight-charts | [tradingview/lightweight-charts](https://github.com/tradingview/lightweight-charts) | npm installed (apps/nova/) |
| openalgo | [marketcalls/openalgo-python-library](https://github.com/marketcalls/openalgo-python-library) | Installed all machines |
| lightgbm | [microsoft/LightGBM](https://github.com/microsoft/LightGBM) | Installed all machines |
| scikit-learn | [scikit-learn](https://github.com/scikit-learn/scikit-learn) | Installed all machines |
| py_vollib | [vollib/py_vollib](https://github.com/vollib/py_vollib) | Installed Mac + Ubuntu |
| duckdb | [duckdb/duckdb](https://github.com/duckdb/duckdb) | Installed all machines |

### Curated Lists (reference)

| Repo | Purpose |
|------|---------|
| [awesome-systematic-trading](https://github.com/wangzhe3224/awesome-systematic-trading) | Quant tools master list |
| [awesome-quant](https://github.com/wilsonfreitas/awesome-quant) | Curated quant libraries |

### Broker APIs

| Repo | Purpose |
|------|---------|
| [kotak-neo-api](https://github.com/Kotak-Neo/kotak-neo-api) | Kotak Neo Python SDK (Rs.0 execution) |
| [kotak-neo-api-v2](https://github.com/Kotak-Neo/Kotak-neo-api-v2) | Kotak Neo v2 SDK |
