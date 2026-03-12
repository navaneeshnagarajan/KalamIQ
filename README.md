# KalamIQ (களம் + IQ)

**The Intelligent Trading Arena** — Autonomous + manual Indian F&O trading platform built on [OpenAlgo v2](https://github.com/marketcalls/openalgo).

## What is KalamIQ?

KalamIQ is a fully autonomous, institutional-grade algorithmic trading platform for Indian Futures & Options markets (NIFTY, BANKNIFTY, SENSEX, MCX). It combines manual scalping, automated strategy execution, AI-driven signals, and multi-broker routing into a unified system — all self-hosted on personal hardware for maximum privacy and SEBI compliance.

## Four Modules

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
└── docs/           ← Blueprints + machine configs
```

## Multi-Broker Setup

| Broker | Role |
|--------|------|
| **Dhan** | Primary — data, backtesting, paper trading (5yr expired options API) |
| **Kotak Neo** | Execution — ₹0 brokerage on all API orders |
| **Upstox** | Backup — contract-level expired options data |

## Infrastructure

Three machines connected via WireGuard VPN, LM Studio LM Link for shared AI inference:

| Machine | GPU | Role |
|---------|-----|------|
| Custom PC (Ubuntu 24.04) | RX 6600 XT 8GB (ROCm) | 24/7 trading server |
| Acer Nitro (Windows 11) | RTX 5050 8GB (CUDA) | ML training + development |
| MacBook Air M4 (macOS) | M4 16GB (Metal/MLX) | Mobile dev + monitoring |

## SEBI Compliance

Built for the April 2026 SEBI algo trading framework:
- Static IP mandate (dual WAN with DDNS failover)
- 10 OPS throttling with headroom
- 5-year audit log retention (5TB HDD)
- White-box algo registration via broker Algo IDs
- Kill switch via Telegram command + Cockpit web UI
- Daily session re-authentication via automated pyotp

## Tech Stack

**Backend:** Python 3.12, Flask (OpenAlgo), gunicorn + eventlet
**Frontend:** React 19, Vite, TradingView Lightweight Charts v5
**AI/ML:** LightGBM, Chronos-Bolt, Stable-Baselines3, LlamaIndex, ChromaDB
**Inference:** Ollama (ROCm), LM Studio (CUDA/MLX), Qwen 3.5 9B / Qwen3 8B
**Data:** DuckDB (Historify), Parquet, QuestDB, jugaad-data
**Infra:** WireGuard VPN, Docker, systemd, Cockpit, No-IP DDNS
**Dev Tools:** Claude Code, Claude Desktop, VS Code, Antigravity, GitHub Desktop

## Status

**Week 1 ✅ Complete** — All infrastructure operational:
- Ubuntu server: OpenAlgo (gunicorn, Dhan Sandbox ₹1Cr), OpenClaw, Ollama, LM Studio, WireGuard, DDNS, Cockpit
- All three machines: Claude Code, VS Code, Antigravity, LM Studio, WireGuard VPN
- Dual WAN with automatic DDNS failover (kalamiq.ddns.net)

**Week 2** — Data pipeline (Dhan expired options download) + first strategy backtest

## Documentation

- [Master Blueprint](docs/Kalamiq_Master_Blueprint.md) — complete system architecture
- [Enhancement Blueprint](docs/Autonomous_Indian_F_and_O_Platform__Enhancement_Blueprint.md) — additional capabilities
- [Machine Configs](docs/KalamIQ-machine-configs/) — per-machine CLAUDE.md files

## License

AGPL-3.0 (inherited from OpenAlgo)
