<div align="center">
  <img src="docs/assets/logo.png" alt="KalamIQ Logo" width="300"/>
</div>

# KalamIQ (களம் + IQ)

**The Intelligent Trading Arena** — Autonomous + manual Indian F&O trading platform built on [OpenAlgo v2](https://github.com/marketcalls/openalgo).

## What is KalamIQ?

KalamIQ is a fully autonomous, institutional-grade algorithmic trading platform for Indian Futures & Options markets (NIFTY, BANKNIFTY, SENSEX, MCX). It combines manual scalping, automated strategy execution, AI-driven signals, and multi-broker routing into a unified system — all self-hosted on personal hardware for maximum privacy and SEBI compliance.

## Modules

| Module | Description |
|--------|-------------|
| **Strilox** | Manual scalping terminal — TradingView charts, keyboard trading, live option chain, CE/Spot/PE 3-chart layout |
| **Zeptiq** | AI/ML engine — LightGBM signals, time-series forecasting, RAG pipelines, RL position management |
| **ThetaKine** | Autonomous strategy engine — straddles, strangles, ORB scalping, regime detection, auto-adjustments |
| **Qarvest** | Screener & analytics — Greeks, IV surface, OI spurts, payoff diagrams, portfolio risk |

## Architecture

```
KalamIQ
├── openalgo/       ← OpenAlgo v2 core (broker abstraction, 29 brokers)
├── algomirror/     ← Multi-account routing (Dhan data → Kotak Neo execution)
├── strilox/        ← React scalping terminal (Vite, TradingView Lightweight Charts)
├── thetakine/      ← Python strategy engine (autonomous execution)
├── qarvest/        ← Options analytics + screener
├── zeptiq/         ← AI/ML pipeline (LightGBM, Chronos, RAG, FinRL)
├── data/           ← DuckDB + Parquet (5yr expired options from Dhan)
├── alerts/         ← Telegram bot + monitoring daemons
├── infra/          ← Auto-login (pyotp), cron jobs, deployment scripts
└── docs/           ← Blueprints + machine configs + operations guide
```

## Multi-Broker Setup

| Broker | Role |
|--------|------|
| **Dhan** | Primary — data, backtesting, paper trading (5yr expired options API, ₹1Cr sandbox) |
| **Kotak Neo** | Execution — ₹0 brokerage on all API orders |
| **Upstox** | Backup — contract-level expired options data |

## Infrastructure

Three machines connected via WireGuard VPN (10.10.10.0/24), LM Studio LM Link for shared AI inference:

| Machine | GPU | LLM | Role |
|---------|-----|-----|------|
| Acer Nitro (Windows 11) | RTX 5050 8GB (CUDA 12.8) | Qwen 3.5 9B (37.4 tk/s) | **Developer** |
| MacBook Air M4 (macOS) | M4 16GB (Metal/MLX) | Qwen3 8B MLX (21.2 tk/s) | **Tester + Developer** |
| Custom PC (Ubuntu 24.04) | RX 6600 XT 8GB (ROCm) | Qwen 3.5 9B (29.7 tk/s) | **Live server + Debug** |

**Workflow:** Nitro develops → Mac tests → Ubuntu deploys (only after Mac confirms).

**Network:** Dual WAN (ACT 500Mbps primary + BSNL 200Mbps failover), TP-Link ER605, DDNS auto-failover (kalamiq.ddns.net).

## SEBI Compliance

Built for the April 2026 SEBI algo trading framework:
- Static IP mandate (dual WAN with DDNS failover)
- 10 OPS throttling with headroom
- 5-year audit log retention (5TB HDD)
- White-box algo registration via broker Algo IDs
- Kill switch via Telegram + Cockpit web UI
- Daily session re-authentication via automated pyotp

## Tech Stack

**Backend:** Python 3.12, Flask (OpenAlgo), gunicorn + eventlet
**Frontend:** React 19, Vite, TradingView Lightweight Charts v5
**AI/ML:** LightGBM, Chronos-Bolt, Stable-Baselines3, LlamaIndex, ChromaDB
**Inference:** LM Studio (ROCm/CUDA/MLX), Qwen 3.5 9B / Qwen3 8B, LM Link mesh
**Agent:** OpenClaw 2026.3.8 (persistent memory, heartbeat, scheduled tasks)
**Data:** DuckDB (Historify), Parquet, QuestDB, jugaad-data, openchart
**Infra:** WireGuard VPN, Docker, systemd, Cockpit, No-IP DDNS, fail2ban, UFW
**Dev:** Claude Code, Claude Desktop, VS Code, Antigravity, GitHub Desktop, GitNexus

## Status

**Week 1 ✅** — Infrastructure: OpenAlgo, WireGuard VPN, LM Studio mesh, OpenClaw, dual WAN DDNS, fail2ban + UFW

**Week 2 ✅** — TOTP auto-login, Dhan data downloader, ThetaKine strategies (straddle, strangle, ORB, regime detector), Telegram bot, Qarvest analytics (Greeks, IV surface, screener, payoff), jugaad-data NSE fetcher

**Week 3 ✅** — Zeptiq AI/ML (LightGBM, Chronos, FinRL, RAG), Strilox React scalping terminal (51 files), AlgoMirror multi-account router, Historify DuckDB manager, Portfolio Greeks analyzer

**Platform is code-complete** — 35 Python modules + 47 TypeScript files across 8 packages. 23/24 modules import clean on Ubuntu (rag_pipeline blocked on llama_index install).

**Next:** Configure env vars + cron jobs, test strategies against Sandbox, Dhan data download to /data

## Documentation

- [Master Blueprint](docs/Kalamiq_Master_Blueprint.md) — complete system architecture
- [Enhancement Blueprint](docs/Autonomous_Indian_F_and_O_Platform__Enhancement_Blueprint.md) — additional capabilities
- [Operations Guide](docs/OPERATIONS_GUIDE.md) — Week 2+ step-by-step tasks
- [Machine Configs](docs/KalamIQ-machine-configs/) — per-machine CLAUDE.md files
- [Dev Log](DEVLOG.md) — agent change tracking

## License

AGPL-3.0 (inherited from OpenAlgo)
