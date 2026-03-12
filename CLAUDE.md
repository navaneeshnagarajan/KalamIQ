# KalamIQ (களம் + IQ) — The Intelligent Trading Arena

**Repo:** https://github.com/navaneeshnagarajan/KalamIQ
**Status:** Week 1 complete — all infrastructure live across 3 machines
**Last updated:** 2026-03-13

Autonomous + manual Indian F&O trading platform built on OpenAlgo v2.
Four modules: **Strilox** (scalper) · **Zeptiq** (AI engine) · **ThetaKine** (strategies) · **Qarvest** (screener)
Multi-broker routing via AlgoMirror.

## Architecture

```
KalamIQ/
├── openalgo/              # OpenAlgo v2 core (gunicorn, port 5000) — DO NOT MODIFY, extend via API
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
│   └── check_session.py   # Health check at 9:10 AM
├── docs/                  # Documentation
│   ├── Kalamiq_Master_Blueprint.md
│   ├── Autonomous_Indian_F_and_O_Platform__Enhancement_Blueprint.md
│   ├── OPERATIONS_GUIDE.md
│   └── KalamIQ-machine-configs/
│       ├── CLAUDE_SERVER.md
│       ├── CLAUDE_DEV.md
│       └── CLAUDE_MAC.md
├── CLAUDE.md              # This file (project context for all agents)
├── AGENTS.md              # Codebase structure (GitNexus-generated)
├── DEVLOG.md              # Agent change log — READ before work, APPEND after
└── README.md
```

## Brokers

| Role | Broker | Why |
|------|--------|-----|
| Primary (data + paper) | **Dhan** | 5yr expired options API, best WebSocket, Sandbox mode ₹1Cr |
| Execution (₹0 brokerage) | **Kotak Neo** | Zero API brokerage — not yet configured |
| Backup | **Upstox** | Contract-level expired options data — not yet configured |

## Three Machines

| Machine | IP | OS | GPU | LLM Runtime | Primary Role |
|---------|-----|-----|-----|-------------|-------------|
| Custom PC | 192.168.8.50 / VPN 10.10.10.1 | Ubuntu 24.04 Desktop | RX 6600 XT 8GB (ROCm 6.4) | LM Studio GUI (GGUF) | 24/7 trading server |
| Acer Nitro | VPN 10.10.10.2 | Windows 11 | RTX 5050 8GB (CUDA 12.8) | LM Studio GUI (CUDA) | ML training + dev |
| MacBook M4 | VPN 10.10.10.3 | macOS 26.3.1 | M4 16GB (Metal/MLX) | LM Studio GUI (MLX) | Mobile dev + monitoring |

## Network

- **WAN1 (primary):** ACT Fibernet 500Mbps — 106.51.153.65
- **WAN2 (failover):** BSNL 200Mbps — 117.221.66.155
- **Router:** TP-Link ER605 (dual WAN, policy routing: server → ACT primary)
- **Mesh:** TP-Link Deco X60 ×3
- **VPN:** WireGuard (10.10.10.0/24, port 51820, auto-connect all devices)
- **DDNS:** kalamiq.ddns.net (No-IP, auto-updated every 10s from Ubuntu)
- **Port forwarding:** UDP 51820 on both WANs → 192.168.8.50

## LLM Inference (LM Studio on all machines, LM Link connected)

| Machine | Model | Quant | Context | Speed | Port |
|---------|-------|:-----:|:-------:|:-----:|:----:|
| Ubuntu | Qwen 3.5 9B | Q4_K_M GGUF | 32768 | 29.74 tk/s | 1234 |
| Nitro | Qwen 3.5 9B | Q4_K_M GGUF | 4096 | 37.37 tk/s | 1234 |
| Mac | Qwen3 8B | MLX 4-bit | 8192 | 21.18 tk/s | 1234 |

LM Link connects all three — any model accessible from any device, E2E encrypted.
Ollama has been completely removed from all machines.

## Services on Ubuntu (all auto-start on boot)

| Service | Port | Manager | Check command |
|---------|:----:|---------|--------------|
| OpenAlgo (gunicorn+eventlet) | 5000 | systemd `openalgo` | `sudo systemctl status openalgo` |
| OpenClaw gateway | 18789 | systemd user `openclaw-gateway` | `openclaw gateway status` |
| LM Studio server | 1234 | GUI app / `lms server start` | `curl http://127.0.0.1:1234/v1/models` |
| Cockpit | 9090 | systemd | Browser: http://127.0.0.1:9090 |
| WireGuard | 51820 | systemd `wg-quick@wg0` | `sudo wg show` |
| DDNS Watcher | — | systemd `ddns-watch` | `sudo journalctl -u ddns-watch -n 5` |
| Docker | — | systemd | `docker --version` |
| fail2ban | — | systemd | `sudo systemctl status fail2ban` |
| UFW | — | — | `sudo ufw status` |

## OpenClaw Configuration

- Config: ~/.openclaw/openclaw.json
- Model: lmstudio/qwen/qwen3.5-9b via openai-completions API
- Context: 32768 (OpenClaw needs minimum 16K for system prompt)
- Gateway: port 18789, bind=lan (0.0.0.0), auth=token
- Dashboard: http://192.168.8.50:18789/ (localhost) or SSH tunnel from remote
- Note: Control UI from Mac/Windows needs SSH tunnel due to WebCrypto browser limitation
- Workspace: ~/.openclaw/workspace/ (SOUL.md, AGENTS.md, HEARTBEAT.md — defaults, customize in Week 2)
- Hooks enabled: session-memory, command-logger, boot-md

## Development Tools (all machines)

| Tool | Ubuntu | Mac | Windows |
|------|:------:|:---:|:-------:|
| Claude Code | ✅ 2.1.72 | ✅ 2.1.71 | ✅ 2.1.73 |
| Claude Desktop | ❌ N/A | ✅ | ✅ |
| VS Code | ✅ | ✅ | ✅ |
| Antigravity | ✅ | ✅ | ✅ |
| GitHub Desktop | ❌ (CLI git) | ✅ | ✅ |
| LM Studio | ✅ GUI (.deb, --no-sandbox) | ✅ GUI (MLX) | ✅ GUI (CUDA) |
| GitNexus | ✅ Installed | Pull to get | Pull to get |

## LM Studio Optimized Settings

**Nitro (RTX 5050 8GB strict VRAM):**
GPU Offload=All, Shared GPU=OFF, Limit dedicated=ON, Flash Attention=ON, Context=4096, Batch=512, CPU threads=6, Temp=0.7, Top K=20, Top P=0.95, Repeat Penalty=1.1

**Ubuntu (RX 6600 XT 8GB, 32GB RAM spillover):**
GPU Offload=All, Flash Attention=ON, Context=8192 (general) / 32768 (OpenClaw), Batch=512, CPU threads=4, Temp=0.7

**Mac (M4 16GB unified, MLX engine):**
Engine=MLX, Flash Attention=ON, Context=8192, Batch=512, CPU threads=Auto, Temp=0.7

## Key Patterns

- ALL broker calls go through OpenAlgo REST API — never call broker APIs directly
- OpenAlgo runs via gunicorn+eventlet (not `python app.py`) — production-grade
- OpenAlgo bound to 0.0.0.0:5000 — accessible via VPN from all machines
- Use `placesmartorder` (position-aware) over `placeorder` for all execution
- Option symbols follow NSE format: NIFTY28MAR26XXXXXCE
- F&O lot sizes change periodically — always fetch dynamically via API
- Market hours: 9:15 AM - 3:30 PM IST; pre-open: 9:00-9:08 AM
- SESSION_EXPIRY_TIME=08:00 in .env — auto-login at 8:30 AM via pyotp cron (Week 2)
- First sandbox trade confirmed: NIFTY17MAR2623650CE, BUY, 65 qty, Order ID 26031228105022

## Critical Rules

- NEVER commit .env files, API keys, TOTP secrets, WireGuard private keys, or DDNS credentials
- NEVER modify OpenAlgo core — build extensions on top via API
- Always handle TOTP timing edge case (wait if <5 seconds remaining in period)
- Test all strategies in Analyze/Sandbox mode (₹1Cr virtual capital) before live
- SEBI compliance: static IP, audit logs (5yr on 5TB HDD), 10 OPS limit, kill switches
- LM Studio server MUST be running before OpenClaw can respond
- Load model with --context-length 32768 for OpenClaw: `lms load qwen/qwen3.5-9b --context-length 32768 --yes`

## Security

- UFW firewall: deny incoming, allow SSH/5000/9090/51820(udp)/8765, allow 10.10.10.0/24
- fail2ban: SSH protection (max 3 retries, 1hr ban)
- OpenClaw: token auth, LAN bind (VPN peers only)
- WireGuard: encrypted tunnel for all remote access
- No-IP DDNS credentials: ROTATE after setup (were exposed in setup chat)

## Agent Coordination Protocol

1. `git pull` before starting any work
2. Read `DEVLOG.md` — what changed recently
3. Read this `CLAUDE.md` — project context
4. Read `docs/OPERATIONS_GUIDE.md` — current tasks
5. Do the work
6. Append entry to `DEVLOG.md`
7. `git commit` + `git push`

One agent per module at a time. Check DEVLOG for what others are doing.

## Bookmarked Repos (install in order)

| When | Repo | Purpose |
|------|------|---------|
| Week 2 | [openchart](https://github.com/marketcalls/openchart) | Free NSE intraday/EOD data (by OpenAlgo creator) |
| Week 2 | [optionlab](https://github.com/rgaveiga/optionlab) | Options payoff + probability calculator |
| Week 3 | [FinRL](https://github.com/AI4Finance-Foundation/FinRL) | RL framework for trading agents |
| Week 3 | [agency-agents](https://github.com/msitarzewski/agency-agents) | Pre-built agent personalities for Claude Code/Antigravity/OpenClaw |
| Week 7 | [CLI-Anything](https://github.com/HKUDS/CLI-Anything) | Auto-generate CLI for OpenAlgo codebase |
| Week 7 | [TradingAgents](https://github.com/TradingAgents-AI/TradingAgents) | Multi-agent LLM trading framework blueprint |
| Week 12 | [FinMem](https://github.com/pipiku915/FinMem-LLM-StockTrading) | LLM trading with layered memory |
| Week 19 | [autoresearch](https://github.com/karpathy/autoresearch) | Autonomous overnight strategy optimization |
| Reference | [awesome-systematic-trading](https://github.com/wangzhe3224/awesome-systematic-trading) | Master list of quant tools |
| Reference | [awesome-quant](https://github.com/wilsonfreitas/awesome-quant) | Curated quant libraries |
