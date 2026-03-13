# KalamIQ (களம் + IQ) — The Intelligent Trading Arena

**Repo:** https://github.com/navaneeshnagarajan/KalamIQ
**Status:** Week 1 complete — all infrastructure live across 3 machines
**Last updated:** 2026-03-13

Autonomous + manual Indian F&O trading platform built on OpenAlgo v2.
Four modules: **Strilox** (scalper) · **Zeptiq** (AI engine) · **ThetaKine** (strategies) · **Qarvest** (screener)
Multi-broker routing via AlgoMirror.

## Development Workflow

```
Windows (Acer Nitro) ──→ PRIMARY DEVELOPMENT
    │                     Claude Code + VS Code + Antigravity
    │                     Write all code here
    │
    ├─ git push ─────────→ GitHub (KalamIQ repo)
    │
Mac (MacBook M4) ────→ SECONDARY DEV + TRAVEL
    │                     Test, review, small fixes
    │                     Claude Code + VS Code + Antigravity
    │
    ├─ git push ─────────→ GitHub
    │
Ubuntu (Custom PC) ──→ DEPLOYMENT + PRODUCTION ONLY
                          git pull → deploy → monitor → fix live issues
                          Claude Code + VS Code + Antigravity for debugging only
                          ALL live trading happens here (SEBI static IP)
```

**Rules:**
- Develop on Windows/Mac → push to GitHub → pull on Ubuntu to deploy
- Ubuntu is NOT a development machine — it runs production services
- Only use Claude Code/Antigravity on Ubuntu for debugging live issues
- All broker orders originate from Ubuntu only (SEBI compliance)

## Architecture

```
KalamIQ/
├── openalgo/              # OpenAlgo v2 core (gunicorn, port 5000) — DO NOT MODIFY
├── algomirror/            # Multi-account router (Flask, port 8000)
├── strilox/               # Manual scalping terminal (Vite/React, port 3000)
│   └── src/
│       ├── charts/        # TradingView Lightweight Charts v5 + PineTS
│       ├── scalper/       # 3-chart CE/Spot/PE layout, keyboard trading
│       ├── optionchain/   # Live OC with Greeks, OI, IV
│       └── hooks/         # useOpenAlgoREST, useOpenAlgoWS, useChartSync
├── thetakine/             # Autonomous strategy engine
│   ├── base.py            # BaseStrategy abstract class
│   ├── straddle_v1.py     # ATM straddle with rolling adjustments
│   ├── strangle_oi.py     # OI-based strike selection strangle
│   ├── orb_scalp.py       # Opening Range Breakout scalper
│   └── regime_detector.py # VIX + ADX + PCR regime classification
├── qarvest/               # Screener & analytics
│   ├── greeks.py          # Black-76 Greeks (uses OpenAlgo API)
│   ├── iv_surface.py      # 3D IV surface via Plotly
│   ├── screener.py        # OI spurts, PCR extremes, IV rank
│   └── payoff.py          # Multi-leg strategy payoff diagrams
├── zeptiq/                # AI/ML engine
│   ├── features.py        # 50+ feature engineering pipeline
│   ├── lgbm_signal.py     # LightGBM direction probability
│   ├── rag_pipeline.py    # LlamaIndex + ChromaDB + LM Studio
│   └── finrl_agent.py     # RL position management (PPO)
├── data/                  # Market data layer
│   ├── dhan_downloader.py # Dhan Rolling Option API (5yr expired options)
│   ├── jugaad_fetcher.py  # NSE bhavcopies, live OC, FII/DII
│   └── historify/         # DuckDB historical data (Parquet import)
├── alerts/                # Monitoring and notifications
│   └── telegram_bot.py    # Trade alerts, /positions, /killswitch
├── infra/                 # Deployment and automation
│   ├── auto_login.py      # pyotp TOTP auto-login at 8:30 AM
│   ├── check_session.py   # Health check at 9:10 AM
│   └── deploy.sh          # Pull from GitHub + restart services on Ubuntu
├── docs/
│   ├── OPERATIONS_GUIDE.md
│   ├── Kalamiq_Master_Blueprint.md
│   ├── Autonomous_Indian_F_and_O_Platform__Enhancement_Blueprint.md
│   └── KalamIQ-machine-configs/
│       ├── CLAUDE_SERVER.md
│       ├── CLAUDE_DEV.md
│       └── CLAUDE_MAC.md
├── CLAUDE.md              # This file
├── AGENTS.md              # Codebase structure
├── DEVLOG.md              # Agent change log
└── README.md
```

## Brokers

| Role | Broker | Why |
|------|--------|-----|
| Primary (data + paper) | **Dhan** | 5yr expired options API, best WebSocket, Sandbox ₹1Cr |
| Execution (₹0 brokerage) | **Kotak Neo** | Zero API brokerage — not yet configured |
| Backup | **Upstox** | Contract-level expired options data — not yet configured |

## Three Machines

| Machine | IP | OS | GPU | LLM | Role |
|---------|-----|-----|-----|-----|------|
| Acer Nitro | VPN 10.10.10.2 | Windows 11 | RTX 5050 8GB (CUDA 12.8) | LM Studio (GGUF, 37.37 tk/s) | **PRIMARY DEV** |
| MacBook M4 | VPN 10.10.10.3 | macOS 26.3.1 | M4 16GB (Metal/MLX) | LM Studio (MLX, 21.18 tk/s) | Secondary dev + travel |
| Custom PC | 192.168.8.50 / VPN 10.10.10.1 | Ubuntu 24.04 | RX 6600 XT 8GB (ROCm) | LM Studio (GGUF, 29.74 tk/s) | **DEPLOY + PRODUCTION** |

## Network

- **WAN1 (primary):** ACT Fibernet 500Mbps — 106.51.153.65
- **WAN2 (failover):** BSNL 200Mbps — 117.221.66.155
- **Router:** TP-Link ER605 (dual WAN, policy routing: server → ACT)
- **Mesh:** TP-Link Deco X60 ×3
- **VPN:** WireGuard (10.10.10.0/24, port 51820, auto-connect all devices)
- **DDNS:** kalamiq.ddns.net (No-IP, auto-updated every 10s from Ubuntu)

## Services on Ubuntu (production — all auto-start)

| Service | Port | Check |
|---------|:----:|-------|
| OpenAlgo (gunicorn+eventlet) | 5000 | `sudo systemctl status openalgo` |
| OpenClaw gateway | 18789 | `openclaw gateway status` |
| LM Studio server | 1234 | `curl http://127.0.0.1:1234/v1/models` |
| Cockpit | 9090 | Browser: http://10.10.10.1:9090 |
| WireGuard | 51820 | `sudo wg show` |
| DDNS Watcher | — | `sudo systemctl status ddns-watch` |

## OpenClaw

- Config: ~/.openclaw/openclaw.json
- Model: lmstudio/qwen/qwen3.5-9b (openai-completions API)
- Context: 32768 (minimum 16K — system prompt ~10K tokens)
- Load model: `lms load qwen/qwen3.5-9b --context-length 32768 --yes`
- LM Studio MUST be running before OpenClaw responds

## Deploy Workflow (Ubuntu)

```bash
cd ~/KalamIQ && git pull
# If strategy files changed:
sudo systemctl restart openalgo
# If OpenClaw workspace changed:
openclaw gateway restart
# Check logs:
sudo journalctl -u openalgo -f
```

## Testing via VPN (from Windows/Mac)

```
OpenAlgo Dashboard:  http://10.10.10.1:5000
OpenAlgo API:        http://10.10.10.1:5000/api/v1/
Cockpit:             http://10.10.10.1:9090
OpenClaw:            SSH tunnel needed (ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1)
```

## LM Studio Settings

**Nitro (primary dev):** GPU=All layers, Shared GPU=OFF, Limit dedicated=ON, Flash Attention=ON, Context=4096, Batch=512, CPU threads=6
**Mac:** Engine=MLX, Flash Attention=ON, Context=8192, CPU threads=Auto
**Ubuntu:** Flash Attention=ON, Context=8192 (general) / 32768 (OpenClaw), CPU threads=4

## Key Patterns

- ALL broker calls through OpenAlgo REST API — never direct
- Use `placesmartorder` over `placeorder` (position-aware)
- Option symbols: NIFTY28MAR26XXXXXCE (NSE format)
- Market hours: 9:15 AM - 3:30 PM IST
- SESSION_EXPIRY_TIME=08:00 — auto-login at 8:30 AM via pyotp

## Critical Rules

- NEVER commit .env, API keys, TOTP secrets, WireGuard keys, DDNS credentials
- NEVER modify OpenAlgo core — extend via API
- Test ALL strategies in Sandbox mode before live
- Develop on Windows/Mac → push → pull on Ubuntu to deploy
- SEBI: static IP, audit logs (5yr), 10 OPS limit, kill switches

## Agent Coordination

1. `git pull` before starting work
2. Read `DEVLOG.md` — what changed recently
3. Read this `CLAUDE.md` + `AGENTS.md`
4. Do the work
5. Append to `DEVLOG.md`
6. `git commit` + `git push`
7. On Ubuntu: `cd ~/KalamIQ && git pull` to deploy

## Bookmarked Repos

| When | Repo | Purpose |
|------|------|---------|
| Week 2 | [openchart](https://github.com/marketcalls/openchart) | Free NSE data |
| Week 2 | [optionlab](https://github.com/rgaveiga/optionlab) | Options payoff calculator |
| Week 3 | [FinRL](https://github.com/AI4Finance-Foundation/FinRL) | RL trading framework |
| Week 3 | [agency-agents](https://github.com/msitarzewski/agency-agents) | Agent personalities |
| Week 7 | [CLI-Anything](https://github.com/HKUDS/CLI-Anything) | CLI generator |
| Week 7 | [TradingAgents](https://github.com/TradingAgents-AI/TradingAgents) | Multi-agent trading |
| Week 19 | [autoresearch](https://github.com/karpathy/autoresearch) | Overnight optimization |
| Ref | [awesome-systematic-trading](https://github.com/wangzhe3224/awesome-systematic-trading) | Quant tools list |
