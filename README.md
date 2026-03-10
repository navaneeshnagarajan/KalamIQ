# KalamIQ (களம் + IQ)

### The Intelligent Trading Arena

Institutional-grade autonomous + manual F&O trading platform for Indian markets.
Built on [OpenAlgo v2](https://github.com/marketcalls/openalgo) · Powered by local AI via [Ollama](https://ollama.com) · Multi-broker routing via [AlgoMirror](https://github.com/marketcalls/algomirror)

---

## Modules

| Module | Description | Stack |
|--------|-------------|-------|
| **Strilox** | Manual scalping terminal — 3-chart CE/Spot/PE layout, keyboard execution, option chain | React 19 · TradingView Lightweight Charts v5 · Tailwind |
| **Zeptiq** | AI/ML engine — LLM analysis, signal generation, RAG knowledge base, RL position management | Ollama · LightGBM · Chronos · LlamaIndex · ChromaDB · FinRL |
| **ThetaKine** | Autonomous strategy engine — straddle, strangle, ORB, regime detection, PDEL cycle | Python · OpenAlgo SDK · pyotp · VectorBT |
| **Qarvest** | Screener & analytics — OI spurts, PCR alerts, IV rank, payoff diagrams, 3D IV surface | Python · Plotly · jugaad-data · OptionLab |

## Architecture

```
KalamIQ/
├── strilox/               # 🎯 Manual scalping terminal (React, port 3000)
├── zeptiq/                # 🧠 AI/ML engine (Python)
├── thetakine/             # ⚡ Autonomous strategy engine (Python)
├── qarvest/               # 🔍 Screener & analytics (Python)
├── packages/
│   ├── openalgo/          # OpenAlgo v2 core (Flask, port 5000) — upstream subtree
│   ├── algomirror/        # Multi-account routing (Flask, port 8000) — upstream subtree
│   └── openclaw/          # AI agent gateway (Node.js, port 18789)
├── data/                  # Market data pipeline (Dhan API, DuckDB, Parquet)
├── backtest/              # VectorBT + Backtrader engines
├── alerts/                # Telegram bot, OI monitor, PCR alerts
├── infra/                 # Docker, cron, auto-login, watchdog
├── CLAUDE.md              # Project context for Claude Code
└── docs/
    └── Kalamiq_Master_Blueprint.md  # Complete 800+ line blueprint
```

## Broker Configuration

| Role | Broker | Why |
|------|--------|-----|
| **Primary** (data + paper trading) | Dhan | 5-year expired options with IV+OI, richest WebSocket, sandbox |
| **Execution** (₹0 brokerage) | Kotak Neo | Zero brokerage + zero platform fee on all API orders |
| **Backup** (supplementary data) | Upstox | Contract-level expired options, mature v3 API |

## Hardware

| Machine | Role | GPU | OS |
|---------|------|-----|-----|
| Custom PC (i3-9350KF, 32GB) | 24/7 trading server | RX 6600 XT 8GB (ROCm) | Ubuntu Server 24.04 LTS |
| Acer Nitro (i5-13420H, 16GB) | Development + ML training | RTX 5050 8GB (CUDA) | Windows 11 + WSL2 Ubuntu |
| MacBook Air M4 (16GB) | Mobile command + monitoring | Apple M4 (Metal) | macOS Sequoia |

## Quick Start

```bash
# Clone
git clone https://github.com/navaneeshnagarajan/KalamIQ.git
cd KalamIQ

# Start OpenAlgo (configure .env first)
cd packages/openalgo && python app.py

# Start Strilox terminal
cd strilox && npm install && npm run dev

# Run a ThetaKine strategy (sandbox mode)
cd thetakine && python run.py --strategy straddle_v1 --mode sandbox

# Zeptiq: train signal model
cd zeptiq && python lgbm_signal.py --train --data ../data/features.parquet

# Qarvest: scan for OI spurts
cd qarvest && python screener.py --scan oi_spurts --index NIFTY
```

## Key Features

- **Fully autonomous F&O trading** — PDEL cycle (Perception → Decision → Execution → Learning)
- **Manual scalping** — Strilox terminal with keyboard shortcuts and 3-chart sync
- **Multi-broker routing** — AlgoMirror mirrors trades across Dhan + Kotak Neo + family accounts
- **5-layer safety architecture** — order validation → strategy controls → portfolio risk → system watchdog → human override
- **Local AI** — Ollama + Qwen3 8B on RX 6600 XT (zero cloud cost for runtime inference)
- **Real expired options data** — 5 years of minute-level OHLCV + IV + OI from Dhan Rolling API
- **SEBI compliant** — static IP, <10 OPS, daily session management, 5-year audit logs, kill switch

## SEBI Compliance

Designed for the April 1, 2026 regulatory deadline. Static IP via TP-Link ER605, daily automated broker login via pyotp at 8:30 AM IST, order rate throttled to 8/sec (below 10 OPS threshold), and 5-year audit log retention on 5TB HDD.

## Development

All three IDEs on all three machines: **VS Code** + **Google Antigravity** + **Claude Code**

| AI Tool | Plan | Use |
|---------|------|-----|
| Claude Code | Claude Max | Terminal agent, strategy coding, refactoring |
| Claude Desktop + MCP | Claude Max | Natural language trading via OpenAlgo MCP |
| Antigravity IDE | Gemini Pro | 1M token codebase review, Manager View parallel agents |
| Perplexity Pro | Perplexity Pro | Strategy research, API documentation analysis |

## License

Private repository. All rights reserved.

---

*களம் (kalam) — Tamil for arena, battlefield. The market is the arena. IQ is the intelligence we bring to it.*
