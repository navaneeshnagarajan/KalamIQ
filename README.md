<div align="center">

# KalamIQ Nova

**The AI-Native Indian F&O Trading Cockpit**

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Node.js](https://img.shields.io/badge/Node.js-22+-339933?style=flat-square&logo=node.js&logoColor=white)](https://nodejs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev)
[![License](https://img.shields.io/badge/License-Proprietary-red?style=flat-square)](#license)

<br/>

*Where AI meets the trading arena. Conversational intelligence, cosmic aesthetics, total control.*

<!-- Screenshot placeholder: replace with actual Nova dashboard screenshot -->
<!-- ![KalamIQ Nova Dashboard](docs/assets/nova-screenshot.png) -->

</div>

---

## What is KalamIQ Nova?

KalamIQ Nova is an AI-native trading cockpit for Indian Futures & Options markets (NIFTY, BANKNIFTY, SENSEX, MCX). The AI assistant IS the dashboard -- a conversational interface that renders live, interactive trading components inline within the chat.

Built on [OpenAlgo v2](https://openalgo.in) for multi-broker routing. Self-hosted on personal hardware for maximum privacy and SEBI compliance.

## Features

- **AI-First Interface** -- Chat with your trading assistant. Every feature is accessible via conversation. Charts, option chains, positions, and backtests render inline.
- **Multi-Mode Trading** -- Full auto (AI decides within guardrails), semi-auto (AI recommends, you approve), and manual (traditional dashboard).
- **Multi-Provider LLM Routing** -- Claude API for complex analysis, LM Studio/Qwen3 for fast local inference, OpenClaw for agent tasks. Intelligent routing based on query complexity.
- **Cosmic Dark-Fusion Theme** -- Space-inspired UI with nebula gradients, starfield backgrounds, glassmorphism cards, and aurora accents. Performance mode available.
- **Full Transparency** -- Every AI decision shows data sources, confidence scores, model used, and expandable reasoning chain. Never blindly trust AI.
- **Live Trading Components** -- TradingView Lightweight Charts, synchronized CE/Spot/PE layout, live option chain with Greeks, real-time P&L tracking.
- **Autonomous Strategies** -- ATM straddle, OI-based strangle, opening range breakout, regime detection. Start, stop, and monitor from chat or dashboard.
- **Options Analytics** -- Black-76 Greeks, 3D IV surface, OI spurts screener, multi-leg payoff diagrams, portfolio risk scenarios.
- **AI/ML Engine** -- LightGBM direction signals, Chronos time-series forecasting, FinRL reinforcement learning, RAG pipeline for trading knowledge.
- **Multi-Broker Routing** -- Dhan (data + paper trading), Kotak Neo (zero-brokerage execution), Upstox (backup). All through OpenAlgo abstraction.
- **SEBI Compliant** -- Static IP, audit logs (5-year retention), 10 OPS throttling, kill switches, white-box algo registration.

## Tech Stack

| Layer | Technologies |
|-------|-------------|
| **Frontend** | React 19, Vite 6, TypeScript 5.7+, TanStack Router, Tailwind CSS 4, shadcn/ui, TradingView Lightweight Charts, Zustand, Vercel AI SDK |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, PyJWT, DuckDB, Redis, ARQ, httpx |
| **AI/ML** | Anthropic SDK (Claude), LM Studio, LightGBM, Chronos-Bolt, Stable-Baselines3, LlamaIndex, ChromaDB |
| **Broker** | OpenAlgo v2 (29 brokers), Dhan API, jugaad-data |
| **Infra** | Ubuntu 24.04, nginx, systemd, WireGuard VPN, Cockpit |

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 22+
- Redis 7+

### Backend (FastAPI)

```bash
git clone https://github.com/navaneeshnagarajan/KalamIQ.git
cd KalamIQ

python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows

cp .env.example .env             # Fill in your values
pip install -r api/requirements.txt
uvicorn api.main:app --host 0.0.0.0 --port 8080 --reload
```

API docs available at http://localhost:8080/docs

### Frontend (Nova)

```bash
cd apps/nova
npm install
npm run dev
```

Nova available at http://localhost:3000. Vite proxies `/api` and `/ws` to FastAPI at :8080.

### Running Tests

```bash
pytest tests/api/ -v
```

## Architecture

```
KalamIQ/
├── api/                    FastAPI backend (Uvicorn, port 8080)
│   ├── core/               Config, auth, database, WebSocket manager
│   ├── routers/            REST + WS endpoints (chat, market, trading, strategies, analytics)
│   ├── services/           Business logic (LLM routing, broker, strategies, analytics, AI/ML)
│   ├── models/             Pydantic schemas
│   └── mcp/                MCP server for external AI agents
│
├── apps/nova/              React 19 frontend (Vite, port 3000)
│   └── src/
│       ├── app/            TanStack Router pages (chat, dashboard, charts, positions, strategies)
│       ├── components/     UI, chat, charts, trading, analytics, cosmos theme, layout
│       ├── hooks/          useChat, useWebSocket, useMarketData, useKeyboard
│       ├── stores/         Zustand stores (trading, layout, settings, strategy)
│       └── lib/            API client, types, constants, utilities
│
├── infra/                  Deployment (auto-login, health checks, deploy script, nginx)
├── tests/                  pytest (API) + vitest (frontend)
└── docs/                   Design specs, operations guide, blueprints
```

## Proprietary Software

This is proprietary, closed-source software. All rights reserved. See [LICENSE](LICENSE) for details.

Unauthorized copying, modification, distribution, or use of this software is strictly prohibited.

## License

Copyright 2025-2026 Navaneesh Nagarajan. All rights reserved.

This software is proprietary and confidential. See [LICENSE](LICENSE) for the full license text.

---

<div align="center">
<sub>Built with precision for the Indian F&O markets.</sub>
<br/>
<sub>Copyright 2025-2026 Navaneesh Nagarajan</sub>
</div>
