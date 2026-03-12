# KalamIQ (களம் + IQ) — The Intelligent Trading Arena

**Repo:** https://github.com/navaneeshnagarajan/KalamIQ
**Status:** Week 1 complete — infrastructure live, entering Week 2 (data pipeline)

Autonomous + manual Indian F&O trading platform built on OpenAlgo v2.
Four core modules: **Strilox** (scalper terminal) · **Zeptiq** (AI engine) · **ThetaKine** (strategies) · **Qarvest** (screener)
Multi-broker routing via AlgoMirror. AI inference via LM Studio + Ollama.

## Architecture

```
KalamIQ/
├── openalgo/              # OpenAlgo v2 core (gunicorn, port 5000) — DO NOT MODIFY, extend via API
├── algomirror/            # Multi-account router (Flask, port 8000)
├── strilox/               # Manual scalping terminal (Vite/React, port 3000)
├── thetakine/             # Autonomous strategy engine
├── qarvest/               # Screener & analytics engine
├── zeptiq/                # AI/ML engine (LightGBM, Chronos, RAG, RL)
├── data/                  # Market data layer (DuckDB, Parquet, jugaad-data)
├── alerts/                # Telegram bot + OI/PCR monitoring daemons
├── infra/                 # Auto-login (pyotp), cron jobs, deployment
└── docs/                  # Blueprints, machine configs
    └── KalamIQ-machine-configs/
        ├── CLAUDE_SERVER.md
        ├── CLAUDE_DEV.md
        └── CLAUDE_MAC.md
```

## Brokers

| Role | Broker | Why |
|------|--------|-----|
| Primary (data + paper) | **Dhan** | 5yr expired options API, best WebSocket, Sandbox mode |
| Execution (₹0 brokerage) | **Kotak Neo** | Zero API brokerage, SEBI compliant |
| Backup | **Upstox** | Contract-level expired options data |

## Three Machines

| Machine | IP | OS | GPU | Primary Role | LLM |
|---------|-----|-----|-----|-------------|-----|
| Custom PC | 192.168.8.50 / 10.10.10.1 (VPN) | Ubuntu 24.04 Desktop | RX 6600 XT 8GB (ROCm) | 24/7 trading server | Ollama + LM Studio GUI |
| Acer Nitro | 10.10.10.2 (VPN) | Windows 11 | RTX 5050 8GB (CUDA) | ML training + dev | LM Studio GUI |
| MacBook Air M4 | 10.10.10.3 (VPN) | macOS | M4 16GB (Metal/MLX) | Mobile dev | LM Studio GUI (MLX) |

## Network

- **WAN1:** ACT Fibernet 500Mbps — 106.51.153.65 (primary)
- **WAN2:** BSNL 200Mbps — 117.221.66.155 (failover)
- **Router:** TP-Link ER605 (dual WAN, load balancing)
- **Mesh:** TP-Link Deco X60 ×3
- **VPN:** WireGuard (10.10.10.0/24) — auto-connect on all devices
- **DDNS:** kalamiq.ddns.net (No-IP, auto-updated every 10s from Ubuntu)
- **Static IP:** Both WANs registered with Dhan for SEBI compliance

## LLM Inference

| Machine | Runtime | Model | Speed | API Port |
|---------|---------|-------|:-----:|:--------:|
| Ubuntu | Ollama (OpenClaw) + LM Studio | Qwen 3.5 9B Q4_K_M | 29.74 tk/s | 11434 + 1234 |
| Nitro | LM Studio | Qwen 3.5 9B Q4_K_M | 37.37 tk/s | 1234 |
| Mac | LM Studio (MLX) | Qwen3 8B MLX 4-bit | 21.18 tk/s | 1234 |

LM Link connects all three machines — any model accessible from any device, E2E encrypted.

## Services on Ubuntu (all auto-start on boot)

| Service | Port | Manager | Status |
|---------|:----:|---------|:------:|
| OpenAlgo (gunicorn+eventlet) | 5000 | systemd `openalgo` | ✅ |
| OpenClaw | 18789 | systemd (loopback) | ✅ |
| Ollama | 11434 | systemd `ollama` | ✅ |
| LM Studio | 1234 | GUI app | ✅ |
| Cockpit | 9090 | systemd | ✅ |
| WireGuard | 51820 | systemd `wg-quick@wg0` | ✅ |
| DDNS Watcher | — | systemd `ddns-watch` | ✅ |

## Development Tools

| Tool | Ubuntu | Mac | Windows |
|------|:------:|:---:|:-------:|
| Claude Code | ✅ CLI | ✅ CLI | ✅ CLI |
| Claude Desktop | ❌ N/A | ✅ | ✅ |
| VS Code | ✅ | ✅ | ✅ |
| Antigravity | ✅ | ✅ | ✅ |
| GitHub Desktop | ❌ (CLI git) | ✅ | ✅ |
| LM Studio | ✅ GUI | ✅ GUI (MLX) | ✅ GUI (CUDA) |

## Key Patterns

- ALL broker calls go through OpenAlgo REST API — never call broker APIs directly
- OpenAlgo runs via gunicorn (not `python app.py`) for production stability
- Use `placesmartorder` (position-aware) over `placeorder` for all execution
- Strategies implement `BaseStrategy` abstract class
- F&O lot sizes change periodically — always fetch dynamically
- Market hours: 9:15 AM - 3:30 PM IST; pre-open: 9:00-9:08 AM
- SESSION_EXPIRY_TIME=08:00 — auto-login at 8:30 AM via pyotp cron

## Critical Rules

- NEVER commit .env files, API keys, TOTP secrets, or WireGuard private keys
- NEVER modify OpenAlgo core — build extensions on top via API
- Always handle TOTP timing edge case (wait if <5 seconds remaining)
- Test all strategies in Analyze/Sandbox mode (₹1Cr virtual capital) before live
- SEBI compliance: static IP, audit logs (5yr retention on 5TB HDD), 10 OPS limit, kill switches

## Bookmarked for later integration

- [autoresearch](https://github.com/karpathy/autoresearch) — autonomous strategy optimization overnight
- [agency-agents](https://github.com/msitarzewski/agency-agents) — pre-built agent personalities for Claude Code/Antigravity/OpenClaw
- [CLI-Anything](https://github.com/HKUDS/CLI-Anything) — auto-generate CLI for OpenAlgo codebase
- [GitNexus](https://github.com/abhigyanpatwari/GitNexus) — codebase knowledge graph for Claude Code
