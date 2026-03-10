# Kalamiq (களம் + IQ) — The Intelligent Trading Arena

**Repo:** https://github.com/navaneeshnagarajan/KalamIQ

Autonomous + manual Indian F&O trading platform built on OpenAlgo v2.
Four core modules: **Strilox** (scalper) · **Zeptiq** (AI engine) · **ThetaKine** (strategies) · **Qarvest** (screener)
Multi-broker routing via AlgoMirror. Powered by Ollama + OpenClaw.

## Architecture

```
kalamiq/
├── openalgo/              # OpenAlgo v2 core (Flask, port 5000) — DO NOT MODIFY, extend via API
├── algomirror/            # Multi-account router (Flask, port 8000)
├── strilox/               # 🎯 STRILOX — Manual scalping terminal (Vite, port 3000)
│   └── src/
│       ├── charts/        # TradingView Lightweight Charts v5 + PineTS indicators
│       ├── scalper/       # 3-chart CE/Spot/PE layout, keyboard trading
│       ├── optionchain/   # Live OC with Greeks, OI, IV
│       ├── analytics/     # IV surface, payoff diagrams
│       └── hooks/         # useOpenAlgoREST, useOpenAlgoWS, useChartSync
├── thetakine/             # ⚡ THETAKINE — Autonomous strategy engine
│   ├── base.py            # BaseStrategy abstract class
│   ├── straddle_v1.py     # ATM straddle with rolling adjustments
│   ├── strangle_oi.py     # OI-based strike selection strangle
│   ├── orb_scalp.py       # Opening Range Breakout scalper
│   └── regime_detector.py # VIX + ADX + PCR market regime classification
├── qarvest/               # 🔍 QARVEST — Screener & analytics engine
│   ├── greeks.py          # Black-76 Greeks (uses OpenAlgo API)
│   ├── iv_surface.py      # 3D IV surface via Plotly
│   ├── screener.py        # OI spurts, PCR extremes, IV rank
│   ├── payoff.py          # Multi-leg strategy payoff diagrams
│   └── portfolio_greeks.py# Aggregate portfolio Greeks from positions
├── data/                  # Market data layer
│   ├── dhan_downloader.py # Dhan Rolling Option API (5yr expired options)
│   ├── upstox_downloader.py# Upstox contract-level expired data
│   ├── jugaad_fetcher.py  # NSE bhavcopies, live OC, FII/DII
│   ├── historify/         # DuckDB historical data (Parquet import)
│   └── openquest/         # QuestDB real-time tick aggregation
├── zeptiq/                # 🧠 ZEPTIQ — AI/ML engine
│   ├── features.py        # 50+ feature engineering pipeline
│   ├── lgbm_signal.py     # LightGBM direction probability
│   ├── chronos_forecast.py# Time series forecasting
│   ├── rag_pipeline.py    # LlamaIndex + ChromaDB + Ollama
│   ├── finrl_agent.py     # RL position management (PPO)
│   └── regime_ml.py       # ML-enhanced regime detection
├── alerts/                # Monitoring and notifications
│   ├── telegram_bot.py    # Trade alerts, /positions, /killswitch
│   ├── oi_monitor.py      # OI spurt detection daemon
│   └── pcr_alerts.py      # PCR extreme alerts
├── infra/                 # Deployment and automation
│   ├── auto_login.py      # pyotp-based daily broker login (8:30 AM cron)
│   ├── check_session.py   # Pre-market health check (9:10 AM cron)
│   ├── watchdog.py        # Independent safety watchdog process
│   ├── docker-compose.yml # Full stack orchestration
│   └── crontab.txt        # All scheduled jobs reference
├── backtest/              # Backtesting engine
│   ├── vectorbt_runner.py # VectorBT parameter sweeps
│   ├── backtrader_runner.py# Event-driven backtesting
│   └── monte_carlo.py     # Monte Carlo simulation
├── CLAUDE.md              # THIS FILE — project context for Claude Code
├── .env.example           # Template (NEVER commit .env)
└── README.md
```

## Broker Configuration

| Role | Broker | Purpose |
|------|--------|---------|
| Primary (data + paper) | Dhan | 5yr expired options API, richest WebSocket, sandbox |
| Execution (₹0 brokerage) | Kotak Neo | Zero brokerage on all API F&O orders |
| Backup (data + exec) | Upstox | Contract-level expired options, v3 API |
| Multi-account routing | AlgoMirror | Mirrors across Dhan + Kotak Neo + family accounts |

## Key APIs

All broker interaction goes through OpenAlgo REST API on port 5000:
```
POST /api/v1/placeorder         — Single order
POST /api/v1/placesmartorder    — Position-aware (ALWAYS prefer this)
POST /api/v1/optionsorder       — Options with ATM offset
POST /api/v1/optionsmultiorder  — Multi-leg (spreads, condors)
POST /api/v1/basketorder        — Multiple orders atomically
POST /api/v1/splitorder         — Tranche execution for large orders
POST /api/v1/closeposition      — Square off all positions
POST /api/v1/cancelallorder     — Cancel all pending
POST /api/v1/quotes             — Real-time LTP
POST /api/v1/depth              — L5 order book
POST /api/v1/history            — OHLCV candles
POST /api/v1/optionchain        — Full chain with OI
POST /api/v1/optiongreeks       — Black-76 Greeks (Delta/Gamma/Theta/Vega/Rho/IV)
POST /api/v1/expiry             — Available expiry dates
POST /api/v1/funds              — Account balance and margin
POST /api/v1/positionbook       — All open positions
POST /api/v1/orderbook          — All orders
POST /api/v1/tradebook          — Executed trades
POST /api/v1/analyzer/toggle    — Toggle sandbox mode
WebSocket ws://host:8765        — LTP(mode=1), Quote(mode=2), Depth(mode=3)
```

## Commands

```bash
# Core services
cd openalgo && python app.py                              # OpenAlgo (port 5000)
cd algomirror && gunicorn -w 1 -k gthread app:app -b 0.0.0.0:8000  # AlgoMirror
cd strilox && npm run dev                                  # Strilox scalper (port 3000)

# ThetaKine strategies
cd thetakine && python run.py --strategy straddle_v1 --mode sandbox
cd thetakine && python run.py --strategy straddle_v1 --mode live

# Data pipeline
python data/dhan_downloader.py --underlying NIFTY --years 5    # Download expired options
python data/jugaad_fetcher.py --bhavcopies --from 2015-01-01   # NSE EOD data

# Backtesting
python backtest/vectorbt_runner.py --strategy straddle --param-sweep
python backtest/backtrader_runner.py --strategy strangle_oi --walkforward

# Zeptiq AI/ML training (run on Acer Nitro with RTX 5050)
python zeptiq/features.py --build --output data/features.parquet
python zeptiq/lgbm_signal.py --train --data data/features.parquet

# Qarvest screener
python qarvest/screener.py --scan oi_spurts --index NIFTY
python qarvest/iv_surface.py --underlying NIFTY --expiry weekly

# Tests
python -m pytest tests/ -v
python -m pytest tests/test_safety.py -v  # Safety layers specifically

# Docker full stack
docker-compose up -d
```

## Critical Patterns

- ALL broker calls go through OpenAlgo API — NEVER call broker APIs directly
- Use `placesmartorder` (position-aware) over `placeorder` for ALL execution
- Option symbols: NSE format `NIFTY28MAR2620800CE`
- Lot sizes change periodically — ALWAYS fetch dynamically via API
- Market hours: 9:15 AM–3:30 PM IST; pre-open: 9:00–9:08 AM
- Session login at 8:30 AM via pyotp cron (NOT 3 AM)
- OpenAlgo `SESSION_EXPIRY_TIME=08:00` in .env

## Safety Architecture (5 Layers)

1. **Order validation**: Price ±5% LTP sanity, qty limits, symbol check, fat-finger protection
2. **Strategy controls**: Per-strategy drawdown, max concurrent positions, OPS throttle <10/sec
3. **Portfolio risk**: Daily P&L limit (3% loss = pause), max margin 60%, Greeks exposure caps
4. **System watchdog**: Independent process monitors services, triggers graceful shutdown
5. **Human override**: Telegram `/killswitch`, Cockpit web UI, ER605 network kill

## SEBI Compliance (April 1, 2026 deadline)

- Static IP via ER605 WAN1 — registered with Dhan and Kotak Neo
- Stay below 10 OPS — throttle to 8/sec with headroom
- Daily session logout + re-auth at 8:30 AM (pyotp automated)
- 5-year audit logs on 5TB HDD (DuckDB + logrotate)
- Kill switch mandatory — implemented at Telegram + web + network levels

## Development Rules

- NEVER commit .env files, API keys, TOTP secrets, or broker credentials
- NEVER modify openalgo/ core — build extensions on top via API
- ALWAYS test in Dhan Sandbox (`analyzer/toggle`) before live deployment
- ALWAYS handle TOTP timing edge case (wait if <5 sec remaining in 30-sec period)
- STT rates change April 1, 2026 — verify charge calculations after that date
- Use Ruff for Python linting, ESLint + Prettier for TypeScript/React
- Git commit messages: `[module] description` (e.g., `[strategies] add iron condor v1`)
