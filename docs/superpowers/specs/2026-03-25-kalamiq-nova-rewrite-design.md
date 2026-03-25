# KalamIQ Nova — Full AI-Native Rewrite Design Spec

**Date:** 2026-03-25
**Status:** Reviewed — all critical/major findings addressed (see Section 16)
**Author:** Claude Code (brainstorming session with Navaneesh)
**Approach:** Nova — Full AI-Native Rewrite

---

## 1. Vision

KalamIQ Nova is a complete rewrite of the KalamIQ trading platform into an **AI-native trading cockpit**. The AI assistant IS the dashboard — a conversational interface that renders live, interactive trading components (charts, positions, option chains, backtests) inline within the chat. The platform supports full-auto, semi-auto, and manual trading modes for Indian F&O markets via OpenAlgo v2.

### Core Principles

1. **AI-First**: The chat interface is the primary way to interact. Every feature is accessible via conversation.
2. **Full Transparency**: Never blindly trust AI. Every AI decision shows its data sources, confidence scores, model used, and expandable reasoning chain.
3. **Cosmic Aesthetic**: Dark fusion theme — space-inspired with nebula gradients, starfield backgrounds, glassmorphism cards, aurora accents. Modern, futuristic, fun.
4. **Multi-Mode Trading**: Full auto (AI decides everything within guardrails), semi-auto (AI recommends, human approves), manual (traditional dashboard).
5. **Multi-Provider LLM**: Claude API (complex), LM Studio/Qwen3 (fast/local), OpenClaw (agent tasks). Intelligent routing based on query complexity.
6. **Future-Proof**: Auth system, clean API boundaries, and modular architecture ready for multi-user when needed.

---

## 2. Project Structure

```
kalamiq/
├── apps/
│   └── nova/                          # Frontend (Vite + React 19)
│       ├── public/
│       │   ├── fonts/                 # Inter, JetBrains Mono
│       │   └── favicon.svg
│       ├── src/
│       │   ├── app/                   # TanStack Router pages
│       │   │   ├── __root.tsx         # Root layout (cosmic bg, sidebar)
│       │   │   ├── login.tsx          # Auth page (starfield + nebula)
│       │   │   ├── chat.tsx           # AI chat (primary interface)
│       │   │   ├── dashboard.tsx      # Multi-panel trading grid
│       │   │   ├── charts.tsx         # Full-screen chart view
│       │   │   ├── positions.tsx      # Positions & P&L
│       │   │   ├── strategies.tsx     # Strategy manager
│       │   │   ├── backtest.tsx       # Backtesting lab
│       │   │   ├── analytics.tsx      # Screener, IV, OI, Greeks
│       │   │   └── settings.tsx       # Configuration
│       │   ├── components/
│       │   │   ├── ui/                # shadcn/ui base (Button, Card, Dialog, etc.)
│       │   │   ├── chat/              # Chat components
│       │   │   │   ├── chat-interface.tsx    # Main chat container
│       │   │   │   ├── message-bubble.tsx    # User/AI message rendering
│       │   │   │   ├── tool-renderer.tsx     # Renders AI tool calls as components
│       │   │   │   ├── thinking-indicator.tsx # Orbiting dots animation
│       │   │   │   ├── confidence-meter.tsx  # Trust score display
│       │   │   │   └── reasoning-chain.tsx   # Expandable "Why?" section
│       │   │   ├── charts/            # Financial chart components
│       │   │   │   ├── trading-chart.tsx     # TradingView LW Charts wrapper
│       │   │   │   ├── multi-chart.tsx       # CE|Spot|PE synchronized layout
│       │   │   │   ├── chart-controls.tsx    # Timeframe, indicators, drawing
│       │   │   │   └── ai-overlay.tsx        # AI predicted levels (purple dashed)
│       │   │   ├── trading/           # Trading components
│       │   │   │   ├── order-entry.tsx       # Floating order panel
│       │   │   │   ├── position-table.tsx    # Live positions with Greeks
│       │   │   │   ├── option-chain.tsx      # Full OC grid
│       │   │   │   ├── watchlist.tsx         # Symbol watchlist
│       │   │   │   ├── order-book.tsx        # Open orders
│       │   │   │   ├── trade-log.tsx         # Trade history
│       │   │   │   └── funds-bar.tsx         # Available margin display
│       │   │   ├── strategies/        # Strategy components
│       │   │   │   ├── strategy-card.tsx     # Individual strategy status
│       │   │   │   ├── strategy-config.tsx   # Parameters editor
│       │   │   │   ├── auto-mode.tsx         # Full auto controls
│       │   │   │   └── semi-auto.tsx         # Approve/reject panel
│       │   │   ├── analytics/         # Analytics components
│       │   │   │   ├── screener-grid.tsx     # OI spurts, PCR, IV rank
│       │   │   │   ├── iv-surface.tsx        # 3D Plotly surface
│       │   │   │   ├── payoff-diagram.tsx    # Multi-leg payoff
│       │   │   │   ├── portfolio-greeks.tsx  # Aggregated Greeks
│       │   │   │   ├── regime-gauge.tsx      # VIX/ADX/PCR gauges
│       │   │   │   └── pnl-heatmap.tsx       # P&L by strike/expiry
│       │   │   ├── backtest/          # Backtest components
│       │   │   │   ├── backtest-form.tsx     # Strategy + params + date range
│       │   │   │   ├── backtest-results.tsx  # Equity curve, stats, trades
│       │   │   │   └── backtest-compare.tsx  # Side-by-side runs
│       │   │   ├── cosmos/            # Cosmic theme components
│       │   │   │   ├── starfield.tsx         # CSS starfield background
│       │   │   │   ├── nebula.tsx            # Gradient nebula clouds
│       │   │   │   ├── aurora.tsx            # Animated gradient ribbon
│       │   │   │   ├── particles.tsx         # Celebration particles
│       │   │   │   └── warp-transition.tsx   # Page transition effect
│       │   │   └── layout/            # Layout components
│       │   │       ├── app-shell.tsx         # Root layout with sidebar
│       │   │       ├── sidebar.tsx           # Navigation sidebar
│       │   │       ├── command-palette.tsx   # Ctrl+K search (cmdk)
│       │   │       ├── panel-grid.tsx        # Resizable panels
│       │   │       ├── header.tsx            # Top bar with P&L, clock
│       │   │       └── toast-provider.tsx    # Sonner notifications
│       │   ├── hooks/
│       │   │   ├── use-chat.ts              # Vercel AI SDK useChat wrapper
│       │   │   ├── use-websocket.ts         # Market data WebSocket
│       │   │   ├── use-market-data.ts       # TanStack Query for market data
│       │   │   ├── use-positions.ts         # Live positions hook
│       │   │   ├── use-keyboard.ts          # Keyboard shortcuts
│       │   │   ├── use-chart-sync.ts        # Cross-chart crosshair sync
│       │   │   └── use-theme.ts             # Cosmic theme controls
│       │   ├── stores/
│       │   │   ├── trading-store.ts         # Active symbol, order state
│       │   │   ├── layout-store.ts          # Panel layout, sidebar state
│       │   │   ├── settings-store.ts        # User preferences
│       │   │   └── strategy-store.ts        # Strategy running states
│       │   ├── lib/
│       │   │   ├── api-client.ts            # Typed fetch wrapper for FastAPI
│       │   │   ├── ws-client.ts             # WebSocket connection manager
│       │   │   ├── types.ts                 # Shared TypeScript types
│       │   │   ├── constants.ts             # Symbols, timeframes, etc.
│       │   │   ├── format.ts                # Price/number formatting (INR)
│       │   │   └── cn.ts                    # Tailwind class merge utility
│       │   ├── styles/
│       │   │   ├── globals.css              # Tailwind imports + cosmic theme tokens
│       │   │   └── cosmos.css               # Starfield, nebula, aurora animations
│       │   └── main.tsx                     # App entry point
│       ├── index.html
│       ├── vite.config.ts
│       ├── tailwind.config.ts
│       ├── tsconfig.json
│       └── package.json
│
├── api/                               # Backend (FastAPI)
│   ├── main.py                        # FastAPI app entry, CORS, middleware, lifespan
│   ├── routers/
│   │   ├── chat.py                    # POST /api/chat — SSE AI chat streaming
│   │   ├── market.py                  # GET /api/market/* — quotes, OC, indices
│   │   │                              # WS /ws/market — live tick proxy
│   │   ├── trading.py                 # POST /api/trading/* — orders, positions, funds
│   │   ├── strategies.py              # CRUD /api/strategies/* — manage auto/semi strategies
│   │   ├── backtest.py                # POST /api/backtest/run — async backtest jobs
│   │   │                              # GET /api/backtest/results — fetch results
│   │   ├── analytics.py               # GET /api/analytics/* — greeks, screener, IV, payoff
│   │   ├── auth.py                    # POST /api/auth/login, /refresh, /register
│   │   └── settings.py                # GET/PUT /api/settings — user prefs, risk params
│   ├── services/
│   │   ├── llm/                       # Multi-provider LLM routing
│   │   │   ├── router.py              # Query classifier + provider selector
│   │   │   ├── claude.py              # Anthropic SDK (streaming, tool use)
│   │   │   ├── lmstudio.py            # OpenAI-compat SDK (local Qwen3)
│   │   │   ├── openclaw.py            # OpenClaw gateway integration
│   │   │   ├── tools.py               # AI function definitions (place_order, get_chart, etc.)
│   │   │   └── prompts.py             # System prompts for trading context
│   │   ├── broker/
│   │   │   ├── openalgo.py            # OpenAlgo REST client (async httpx)
│   │   │   ├── websocket.py           # OpenAlgo WS proxy + tick enrichment
│   │   │   └── symbols.py             # Symbol mapping, expiry utils
│   │   ├── strategies/                # Migrated + refactored from thetakine/
│   │   │   ├── base.py                # BaseStrategy with async support
│   │   │   ├── straddle.py            # ATM short straddle
│   │   │   ├── strangle.py            # OI-based strangle
│   │   │   ├── orb_scalp.py           # Opening range breakout
│   │   │   ├── regime.py              # VIX/ADX/PCR regime detector
│   │   │   └── manager.py             # Strategy lifecycle manager (start/stop/monitor)
│   │   ├── analytics/                 # Migrated from qarvest/
│   │   │   ├── greeks.py              # Black-76 Greeks
│   │   │   ├── iv_surface.py          # IV surface computation
│   │   │   ├── screener.py            # OI spurts, PCR, IV rank
│   │   │   ├── payoff.py              # Multi-leg payoff
│   │   │   └── portfolio.py           # Portfolio Greeks, VaR, scenarios
│   │   ├── ai/                        # Migrated from zeptiq/
│   │   │   ├── features.py            # 50+ feature engineering
│   │   │   ├── lgbm_signal.py         # LightGBM direction signals
│   │   │   ├── chronos.py             # TTM + Chronos forecasting
│   │   │   ├── finrl_agent.py         # RL position management (PPO)
│   │   │   └── rag.py                 # LlamaIndex + ChromaDB RAG
│   │   ├── data/                      # Migrated from data/
│   │   │   ├── dhan.py                # Dhan Rolling Option API
│   │   │   ├── jugaad.py              # NSE data fetcher
│   │   │   └── historify.py           # DuckDB historical data manager
│   │   └── alerts/
│   │       └── telegram.py            # Telegram bot (async)
│   ├── core/
│   │   ├── config.py                  # Pydantic BaseSettings (all env vars)
│   │   ├── auth.py                    # JWT creation/verification, password hashing
│   │   ├── database.py                # DuckDB connection pool, Redis client
│   │   ├── websocket.py               # WS connection manager (fan-out)
│   │   └── tasks.py                   # ARQ task definitions + worker config
│   ├── models/                        # Pydantic schemas
│   │   ├── chat.py                    # ChatMessage, ToolCall, ToolResult
│   │   ├── market.py                  # Quote, OptionChain, Tick
│   │   ├── trading.py                 # Order, Position, Fund
│   │   ├── strategy.py                # StrategyConfig, StrategyStatus
│   │   ├── backtest.py                # BacktestRequest, BacktestResult
│   │   ├── analytics.py               # Greeks, IVSurface, ScreenerSignal
│   │   ├── auth.py                    # User, Token, LoginRequest
│   │   └── settings.py                # UserSettings, RiskParams
│   ├── mcp/                           # MCP Server for external AI agents
│   │   ├── server.py                  # MCP server exposing KalamIQ tools
│   │   ├── tools.py                   # Tool definitions (place_order, get_positions, etc.)
│   │   └── resources.py               # MCP resources (market data, portfolio state)
│   ├── requirements.txt
│   └── pyproject.toml
│
├── infra/
│   ├── auto_login.py                  # TOTP auto-login at 8:30 AM (kept)
│   ├── check_session.py               # Health check at 9:10 AM (kept)
│   ├── deploy.sh                      # Updated deploy script
│   └── nginx.conf                     # Production nginx config
│
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-03-25-kalamiq-nova-rewrite-design.md  # This file
│
├── tests/
│   ├── api/                           # Python tests (pytest)
│   │   ├── test_chat.py
│   │   ├── test_trading.py
│   │   ├── test_strategies.py
│   │   ├── test_analytics.py
│   │   ├── test_backtest.py
│   │   └── test_auth.py
│   └── nova/                          # Frontend tests (vitest)
│       ├── components/
│       └── hooks/
│
├── .env.example                       # Template for env vars
├── .gitignore
├── CLAUDE.md                          # Updated for Nova architecture
├── AGENTS.md                          # Updated for Nova structure
├── DEVLOG.md                          # Preserved + continued
└── README.md                          # Updated with Nova branding
```

### Files to Delete (old structure)

All of these directories are replaced by the new structure:

- `strilox/` → replaced by `apps/nova/`
- `thetakine/` → migrated to `api/services/strategies/`
- `qarvest/` → migrated to `api/services/analytics/`
- `zeptiq/` → migrated to `api/services/ai/`
- `data/` → migrated to `api/services/data/`
- `algomirror/` → multi-account logic integrated into `api/services/broker/`
- `alerts/` → migrated to `api/services/alerts/`
- `tests/` (old) → replaced by new `tests/` structure

**NOT deleted:**
- `openalgo/` — DO NOT MODIFY (upstream OpenAlgo v2)
- `infra/` — kept and updated
- `docs/` — kept and expanded

---

## 3. Tech Stack

### Frontend (`apps/nova/`)

| Category | Technology | Version | Why |
|----------|-----------|---------|-----|
| Build | Vite | 6.x | Fastest dev server, no SSR needed (auth-gated SPA) |
| Framework | React | 19.x | Latest features, concurrent rendering |
| Language | TypeScript | 5.7+ | End-to-end type safety |
| Routing | TanStack Router | 1.x | File-based, type-safe routes, code splitting |
| UI Components | shadcn/ui + Radix | latest | Copy-paste ownership, accessible, dark-mode native |
| Styling | Tailwind CSS | 4.x | Rust compiler, CSS-first config, microsecond rebuilds |
| Financial Charts | TradingView Lightweight Charts | 5.x | 40KB, Canvas rendering, 100K+ candles |
| Analytics Charts | Recharts (via shadcn) | 2.x | Composable, shadcn-themed, dark-mode auto |
| 3D Charts | Plotly.js | 2.x | IV surface visualization |
| Client State | Zustand | 5.x | 1KB, no boilerplate, works outside React |
| Server State | TanStack Query | 5.x | Caching, background refetch, optimistic updates |
| AI Chat | Vercel AI SDK (@ai-sdk/react) | 6.x | useChat hook, streaming, tool rendering |
| Animation | Motion (Framer Motion) | 12.x | Layout animations, gestures, spring physics |
| Panels | react-resizable-panels | latest | Dashboard multi-panel grid |
| Command Palette | cmdk | latest | Ctrl+K fuzzy search |
| Forms | React Hook Form + Zod | latest | Validated, performant forms |
| Toasts | Sonner | latest | Beautiful notifications |
| Icons | Lucide React | latest | Consistent icon set |

### Backend (`api/`)

| Category | Technology | Version | Why |
|----------|-----------|---------|-----|
| Framework | FastAPI | 0.115+ | Async, WebSocket native, auto-docs, 2800+ req/s |
| Server | Uvicorn | 0.34+ | ASGI server, HTTP/2, WebSocket |
| Validation | Pydantic | 2.x | Zero-overhead schema validation |
| Auth | PyJWT + passlib | latest | JWT tokens, bcrypt hashing |
| HTTP Client | httpx | latest | Async HTTP for OpenAlgo API calls |
| Analytics DB | DuckDB | 1.x | Columnar, Parquet-native, 3.5x faster than TimescaleDB |
| Cache/PubSub | Redis | 7.x | Live tick cache, WS fan-out, task queue |
| Task Queue | ARQ | 0.26+ | Async Redis queue for background jobs |
| LLM (Cloud) | Anthropic SDK | latest | Claude API with streaming + tool use |
| LLM (Local) | OpenAI SDK | latest | LM Studio / OpenClaw (OpenAI-compatible) |
| RAG | LlamaIndex + ChromaDB | latest | Document retrieval for trading knowledge |
| ML | LightGBM | latest | Direction signal model |
| RL | Stable-Baselines3 | latest | PPO position management |
| Forecasting | Chronos-Bolt | latest | Time series forecasting |
| Broker | OpenAlgo Python SDK | latest | All broker calls through OpenAlgo |
| NSE Data | jugaad-data | latest | NSE bhavcopies, option chains, holidays |
| Options Data | Dhan API | v2 | 5-year expired options history |
| Telegram | python-telegram-bot | latest | Trade alerts and commands |

### Infrastructure

| Category | Technology | Why |
|----------|-----------|-----|
| Dev Proxy | Vite proxy config | Frontend → FastAPI → OpenAlgo in development |
| Production | nginx | Static files (Nova build) + reverse proxy (FastAPI) |
| Process Manager | systemd | FastAPI + Redis as Ubuntu services |
| MCP Server | FastAPI MCP | Expose KalamIQ tools to external AI agents |

---

## 4. Cosmic UI Theme — "Nova Cosmos"

### Color Tokens

```css
:root {
  /* Void — deepest space */
  --void: #030308;
  --nebula: #0a0a14;
  --stardust: #12121f;
  --cosmic-border: #1a1a2e;

  /* Accents */
  --nova-cyan: #06d6a0;
  --nova-purple: #a855f7;
  --nova-blue: #3b82f6;
  --supernova: #f59e0b;

  /* Semantic */
  --profit: #22c55e;
  --loss: #ef4444;

  /* Text */
  --star-white: #e2e8f0;
  --moonlight: #94a3b8;
  --dim: #475569;

  /* Aurora gradient */
  --aurora: linear-gradient(135deg, #06d6a0, #a855f7, #3b82f6);
}
```

### Background Layers (CSS-only, no Canvas/WebGL)

1. **Base void**: `background: var(--void)`
2. **Starfield**: CSS radial gradients generating star dots at varied sizes/opacities
3. **Nebula clouds**: Large soft radial gradients at corners (purple/blue/cyan, 5-10% opacity), 60s drift animation
4. **Aurora ribbon**: Animated gradient band across top viewport, subtle and slow

All animations respect `prefers-reduced-motion`. A "Performance Mode" toggle in settings disables all cosmic effects.

### Component Styling

**Cards/Panels:**
```css
.cosmic-card {
  background: rgba(10, 10, 20, 0.8);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(168, 85, 247, 0.1);
  border-radius: 12px;
  box-shadow: 0 0 20px rgba(6, 214, 160, 0.03);
}
```

**AI Chat Bubbles:** Purple aurora border glow, pulsing while streaming
**Profit/Loss cells:** Green/red text + subtle matching background tint
**Active elements:** Nova-cyan glow on focus/hover
**Loading:** Orbiting 3-dot animation with aurora gradient
**Skeletons:** Purple-to-cyan shimmer sweep

### Typography

- **UI text:** Inter (variable weight, WOFF2)
- **Numbers/prices:** JetBrains Mono (monospace for column alignment)
- **AI messages:** Inter, larger line-height (1.7)

### Micro-animations

| Event | Animation |
|-------|-----------|
| Login page | Full starfield + nebula + floating logo with aurora glow |
| Page transition | Smooth fade + slight scale (warp feel) |
| Profitable trade close | Star particle burst from P&L number |
| Kill switch activated | Screen edge red flash |
| Strategy goes live | Rocket launch micro-animation on status badge |
| Market close (P&L positive) | Northern lights sweep across header |
| Command palette open | "Warp speed" zoom, results materialize like stars |
| AI thinking | Orbiting dots with aurora gradient trail |
| Price tick update | Brief green/red flash on the cell |
| New position | Slide-in from right with glow |

---

## 5. AI Chat System

### Architecture

```
User message
    ↓
Frontend (useChat hook) → SSE POST /api/chat
    ↓
FastAPI chat router
    ↓
LLM Router (classify complexity)
    ├── Simple → LM Studio (Qwen3 local, ~20ms)
    ├── Medium → OpenClaw (local, larger context)
    ├── Complex → Claude API (streaming, best reasoning)
    └── RAG needed → LlamaIndex retrieval → LLM
    ↓
LLM processes with tool definitions
    ↓
If tool call → execute tool (get_chart, place_order, etc.)
    ↓ return tool result
LLM generates final response with tool results
    ↓
SSE stream tokens → Frontend renders text + tool components
```

### AI Tools (Function Calling)

The AI has access to these tools via function calling:

```python
TOOLS = [
    # Market data
    "get_quote(symbol) → {ltp, change, volume, oi}",
    "get_chart(symbol, timeframe, indicators[]) → chart_data",
    "get_option_chain(symbol, expiry) → option_chain",
    "get_market_regime() → {regime, vix, adx, pcr, confidence}",

    # Trading
    "place_order(symbol, side, qty, order_type, price?) → order_result",
    "get_positions() → positions[]",
    "get_orders() → orders[]",
    "get_funds() → {available, used, total}",
    "close_position(symbol) → result",
    "close_all_positions() → result",
    "kill_switch(confirm=True) → result",

    # Analytics
    "get_greeks(symbol, expiry, strike, option_type) → greeks",
    "get_portfolio_greeks() → portfolio_greeks",
    "get_iv_surface(symbol) → iv_surface_data",
    "get_screener_signals() → signals[]",
    "get_payoff_diagram(legs[]) → payoff_data",

    # Strategies
    "start_strategy(name, mode, params) → status",
    "stop_strategy(name) → status",
    "get_strategy_status(name?) → status[]",
    "list_strategies() → strategies[]",

    # Backtesting
    "run_backtest(strategy, params, start_date, end_date) → job_id",
    "get_backtest_results(job_id) → results",

    # AI/ML
    "get_lgbm_signal(symbol) → {direction, probability, features}",
    "get_forecast(symbol, horizon) → forecast",
    "get_rl_action(state) → {action, confidence}",

    # Settings
    "get_risk_params() → risk_params",
    "set_risk_params(params) → updated_params",
]
```

### Tool Rendering

When the AI calls a tool, the response includes a `tool_render` field:

```json
{
  "type": "tool_render",
  "tool": "get_chart",
  "component": "TradingChart",
  "props": {
    "symbol": "NIFTY",
    "timeframe": "5m",
    "indicators": ["sma20", "bb"],
    "live": true
  }
}
```

The frontend `<ToolRenderer>` component maps this to the actual React component and renders it inline in the chat. The chart stays live (WebSocket-connected) — it's not a static image.

### Trust & Transparency

Every AI response includes expandable metadata:

- **Confidence score** (0-100%): visual meter
- **Model used**: which LLM (Claude/Qwen3/OpenClaw)
- **Data sources**: list of APIs/data that fed the decision
- **Reasoning chain**: expandable step-by-step logic
- **Historical accuracy**: "This signal type: 73% over 30 days"

For trade actions, a confirmation card appears with:
- Order details (symbol, qty, price, type)
- Risk impact (how this changes portfolio Greeks, max loss)
- Approve / Modify / Reject buttons
- Full auto mode skips confirmation (within guardrails)

### LLM Router Logic

```python
def classify_query(message: str) -> str:
    """Classify query complexity for provider routing."""
    # Simple: price checks, symbol info, basic calculations
    if is_simple_lookup(message):
        return "lmstudio"  # Qwen3 local, fastest

    # Medium: option chain analysis, basic strategy questions
    if is_medium_analysis(message):
        return "openclaw"  # Local, larger context window

    # Complex: trade rationale, portfolio review, multi-step
    if is_complex_reasoning(message):
        return "claude"  # Best reasoning, streaming

    # RAG: needs document retrieval (strategy docs, SEBI rules)
    if needs_retrieval(message):
        return "rag_then_llm"

    return "claude"  # Default to best quality
```

---

## 6. Pages & Features

### 6.1 Login (`/login`)

Full cosmic experience: starfield background, nebula clouds, floating KalamIQ logo with aurora gradient glow. Simple email/password form (glassmorphism card). JWT token stored in httpOnly cookie.

### 6.2 Chat (`/chat`) — Primary Interface

- Full-width AI conversation
- Messages render both text AND live components inline
- Suggested prompts for new users: "Show me NIFTY chart", "What are my positions?", "Run straddle backtest"
- Persistent conversation history (stored in Redis)
- File/image upload (future: upload trade screenshots for analysis)
- Voice input (future)

### 6.3 Dashboard (`/dashboard`)

Multi-panel resizable grid (react-resizable-panels):

```
┌─────────────────────┬──────────────┐
│                     │  Watchlist    │
│   Main Chart        │  + Signals   │
│   (TradingView)     │              │
│                     ├──────────────┤
│                     │  AI Mini     │
├─────────────────────┤  Chat        │
│  Positions & P&L    │              │
│  (tabbed: pos/orders/trades)       │
└─────────────────────┴──────────────┘
```

- All panels resizable, layout saved to localStorage
- Keyboard shortcuts for all actions
- Real-time updates via WebSocket

### 6.4 Charts (`/charts`)

- Layout modes: 1 chart, 2 side-by-side, 3 CE|Spot|PE, 4-grid
- TradingView Lightweight Charts v5
- Crosshair sync across all charts
- AI overlay: purple dashed lines for predicted support/resistance
- Indicator panel: SMA, EMA, Bollinger, RSI, MACD, VWAP (via PineTS)
- Drawing tools (trend lines, horizontals, fib retracement)

### 6.5 Strategies (`/strategies`)

Card-based strategy manager:

- Each strategy shows: name, status (Idle/Running/Armed), live P&L, trade count
- **Full Auto mode**: one-click start, AI manages everything within risk guardrails
- **Semi-Auto mode**: AI generates signals, sends to Telegram/browser for approval
- Per-strategy config panel: entry/exit times, lot size, max loss, risk params
- Strategy creation wizard (future: AI helps design custom strategies)

### 6.6 Backtest Lab (`/backtest`)

- Strategy selector + parameter editor
- Date range picker (DuckDB historical data from Dhan)
- Real-time progress bar (ARQ background job)
- Results dashboard: equity curve, drawdown chart, trade log table
- Statistics: Sharpe, max drawdown, win rate, profit factor, avg trade
- Compare multiple runs side-by-side
- AI commentary on results ("This strategy struggles in volatile regimes...")

### 6.7 Analytics (`/analytics`)

Tabbed view:

- **Screener**: OI spurts, PCR extremes, IV rank — auto-refresh every 30s
- **IV Surface**: 3D Plotly interactive visualization
- **Payoff Builder**: Multi-leg payoff diagram with drag-to-adjust strikes
- **Portfolio Greeks**: Aggregated delta/gamma/theta/vega + VaR + scenarios
- **Market Regime**: VIX + ADX + PCR gauge dashboard with historical context

### 6.8 Positions (`/positions`)

- Live positions table with all Greeks (delta, gamma, theta, vega)
- P&L heatmap by strike/expiry
- One-click close, bulk close, square-off all
- Trade history with date/symbol/strategy filtering
- Export to CSV

### 6.9 Settings (`/settings`)

Tabbed settings page:

- **API Keys**: OpenAlgo host/key, Dhan token, Telegram bot token, Claude API key
- **Risk Management**: Max loss/day (INR), max positions, max lots, kill switch thresholds
- **LLM Configuration**: Provider priority, model selection, local endpoint URLs
- **Strategy Defaults**: Default entry/exit times, lot sizes, symbols
- **UI Preferences**: Animation intensity (Full/Reduced/None), theme tweaks, layout presets
- **Notifications**: Telegram alerts, browser push, sound effects
- **Account**: Email, password change (future: multi-user management)

---

## 7. MCP Server

KalamIQ exposes an MCP (Model Context Protocol) server so external AI agents (Claude Desktop, OpenClaw, custom agents) can interact with the trading platform.

### MCP Tools Exposed

```python
# Trading tools
place_order(symbol, side, qty, order_type, price?)
get_positions()
get_funds()
close_position(symbol)
kill_switch()

# Market data
get_quote(symbol)
get_option_chain(symbol, expiry)
get_market_regime()

# Analytics
get_portfolio_greeks()
get_screener_signals()

# Strategy
start_strategy(name, mode, params)
stop_strategy(name)
```

### MCP Resources

```python
# Live data resources
market://positions — current positions
market://funds — available margin
market://regime — current market regime
market://watchlist — tracked symbols
```

This allows Claude Desktop (or any MCP-compatible agent) to manage trades, query positions, and control strategies directly.

---

## 8. WebSocket Architecture

### Market Data Flow

```
OpenAlgo WS (ws://127.0.0.1:5000/ws)
    ↓ raw ticks
FastAPI WS Proxy (api/services/broker/websocket.py)
    ├── Enrich: add computed Greeks, signals, alerts
    ├── Cache: write latest tick to Redis
    ├── Broadcast: fan-out to all connected frontend clients
    ↓
Frontend WS Client (apps/nova/src/hooks/use-websocket.ts)
    ├── Update Zustand stores (trading-store, prices)
    ├── Update TanStack Query cache (invalidate stale queries)
    └── Trigger chart updates (TradingView via ref callback)
```

### Subscription Model

```json
// Client → Server: subscribe
{"action": "subscribe", "symbols": ["NIFTY", "BANKNIFTY"], "types": ["tick", "depth"]}

// Server → Client: tick update
{"type": "tick", "symbol": "NIFTY", "ltp": 24850.50, "change": 0.45, "volume": 1234567, "oi": 9876543, "timestamp": "2026-03-25T10:30:00+05:30"}

// Server → Client: enriched tick (with computed data)
{"type": "enriched_tick", "symbol": "NIFTY25MAR24800CE", "ltp": 120.5, "greeks": {"delta": 0.55, "gamma": 0.003, "theta": -5.2, "vega": 12.1}, "iv": 14.2}
```

---

## 9. Authentication & Authorization

### Single-User (Now) + Multi-User Ready (Future)

- JWT tokens in httpOnly cookies (no localStorage — XSS safe)
- Access token: 15min expiry
- Refresh token: 7-day expiry
- Password hashed with bcrypt via passlib
- User model in a simple JSON file (now) → PostgreSQL (when multi-user)

### API Security

- All API routes behind JWT auth middleware (except `/api/auth/login`)
- Rate limiting on auth endpoints (5 attempts/minute)
- CORS restricted to frontend origin
- WebSocket connections require valid JWT in first message

---

## 10. Background Jobs (ARQ + Redis)

| Job | Trigger | Duration |
|-----|---------|----------|
| Backtest execution | User/AI request | 10s - 5min |
| Feature engineering | Strategy startup | 2-10s |
| IV surface computation | Analytics page load | 3-5s |
| DuckDB data import | Scheduled (post-market) | 1-30min |
| Telegram alert dispatch | Trade event | <1s |
| LightGBM model retrain | Scheduled (weekly) | 5-30min |
| Strategy health check | Every 60s during market hours | <1s |

---

## 11. Data Architecture

### DuckDB (Historical/Analytics)

- **market_data**: OHLCV candles (5min, 15min, 1hr, 1day)
- **options_data**: Expired options history from Dhan (5yr)
- **backtest_results**: Strategy backtest runs
- **trade_log**: All executed trades (audit trail for SEBI)

Storage: Parquet files with Hive partitioning (date/symbol).

### Redis (Real-time)

- **ticks:{symbol}**: Latest tick data (SET with TTL)
- **positions**: Current positions cache
- **orders**: Open orders cache
- **ws:subscriptions**: WebSocket subscription tracking
- **chat:{session_id}**: Conversation history
- **tasks:***: ARQ job queue

---

## 12. Development & Deployment

### Development (Mac/Nitro)

```bash
# Terminal 1: Frontend
cd apps/nova && npm run dev  # Vite on :3000

# Terminal 2: Backend
cd api && uvicorn main:app --reload --port 8080

# Terminal 3: Redis
redis-server

# Vite proxies /api/* and /ws/* to FastAPI :8080
# FastAPI proxies broker calls to OpenAlgo :5000 (via VPN)
```

### Production (Ubuntu)

```
nginx (port 80/443)
├── / → static files (apps/nova/dist/)
├── /api/* → reverse proxy → FastAPI (uvicorn :8080)
└── /ws/* → WebSocket proxy → FastAPI (uvicorn :8080)

systemd services:
├── kalamiq-api.service (FastAPI + uvicorn)
├── kalamiq-redis.service (Redis)
├── kalamiq-worker.service (ARQ worker)
├── openalgo.service (existing, port 5000)
└── kalamiq-telegram.service (Telegram bot)
```

### Environment Variables

```bash
# OpenAlgo
OPENALGO_HOST=http://127.0.0.1:5000
OPENALGO_API_KEY=xxx

# Auth
JWT_SECRET=xxx
JWT_ALGORITHM=HS256

# LLM Providers
ANTHROPIC_API_KEY=xxx
LMSTUDIO_BASE_URL=http://127.0.0.1:1234/v1
OPENCLAW_BASE_URL=http://127.0.0.1:18789

# Data
DHAN_ACCESS_TOKEN=xxx
DUCKDB_PATH=./data/kalamiq.duckdb
REDIS_URL=redis://localhost:6379

# Alerts
TELEGRAM_BOT_TOKEN=xxx
TELEGRAM_CHAT_ID=xxx

# RAG
CHROMADB_PATH=./data/chromadb
```

---

## 13. Implementation Phases

### Phase 1: Foundation (API + Auth + Shell)
- FastAPI project scaffold with routers/services structure
- JWT auth system
- Nova frontend scaffold (Vite + React + TanStack Router + shadcn)
- Cosmic theme (starfield, nebula, color tokens)
- App shell (sidebar, header, command palette)
- Login page

### Phase 2: Core Trading
- OpenAlgo broker service (REST + WebSocket proxy)
- Market data endpoints + WebSocket
- Positions, orders, funds endpoints
- Trading chart component (TradingView LW Charts)
- Dashboard page with resizable panels
- Watchlist, position table, order entry
- Keyboard shortcuts

### Phase 3: AI Chat
- LLM router (Claude + LM Studio + OpenClaw)
- Chat SSE endpoint
- Vercel AI SDK integration (useChat)
- AI tool definitions and execution
- Tool renderer (inline chart, positions, OC in chat)
- Trust & transparency layer (confidence, reasoning)
- Chat page as primary interface

### Phase 4: Strategies & Auto Trading
- Strategy service (base + all 4 strategies migrated)
- Strategy manager (start/stop/monitor lifecycle)
- Strategies page (cards, config, auto/semi-auto modes)
- Regime detector integration
- Telegram alerts for semi-auto approvals

### Phase 5: Analytics & Backtesting
- Analytics service (Greeks, IV surface, screener, payoff, portfolio)
- Analytics page (tabbed: screener, IV, payoff, Greeks, regime)
- Backtest service (ARQ jobs + DuckDB queries)
- Backtest page (form, progress, results, compare)

### Phase 6: AI/ML & RAG
- Feature engineering pipeline
- LightGBM signal service
- Chronos forecasting service
- FinRL agent service
- RAG pipeline (LlamaIndex + ChromaDB)
- AI overlays on charts (predicted levels, signals)

### Phase 7: MCP + Polish
- MCP server for external AI agents
- Data import pipeline (Dhan + jugaad)
- Settings page
- nginx production config
- Deploy script updates
- Performance optimization
- CLAUDE.md, AGENTS.md, README.md updates

---

## 14. Testing Strategy

### Backend (pytest + pytest-asyncio)
- Unit tests for each service module
- Integration tests for API endpoints
- WebSocket tests for market data proxy
- Strategy backtest validation tests

### Frontend (Vitest + Testing Library)
- Component render tests
- Hook behavior tests
- Integration tests for chat flow
- Accessibility tests (axe-core)

---

## 15. Success Criteria

1. AI chat can render live charts, positions, and option chains inline
2. Full auto mode runs strategies within risk guardrails without human intervention
3. Semi-auto mode sends trade suggestions via chat + Telegram for approval
4. Backtest lab produces results with equity curves on 5yr historical data
5. All cosmic UI animations run at 60fps on Mac M4
6. WebSocket market data updates in <100ms end-to-end
7. Login → first chart render in <2 seconds
8. MCP server accessible from Claude Desktop
9. All existing strategy logic preserved (straddle, strangle, ORB, regime)
10. SEBI compliance: audit trail, kill switches, static IP routing

---

## 16. Architecture Review Findings & Fixes

Spec reviewed by Software Architect subagent. All findings addressed below.

### Critical Fixes (Applied to design)

**C1. DuckDB Concurrent Access → SQLite for State + DuckDB for Analytics**

DuckDB is single-writer. With FastAPI workers + ARQ + Telegram bot all writing, we'd get lock errors. Fix:
- **SQLite (WAL mode)** for: user accounts, trade audit log, chat history, strategy state, settings
- **DuckDB (read-only analytics)** for: historical market data, backtest queries, screener scans
- DuckDB reads from Parquet files. Only the post-market data import job writes Parquet. No concurrent write conflicts.
- Add `api/core/database.py` with both `get_sqlite()` and `get_duckdb()` connection managers.

**C2. User Credentials → SQLite from Day One**

No JSON file for credentials. User model lives in SQLite with:
- `users` table: id, email, password_hash, created_at, updated_at
- Atomic writes, WAL mode, trivial migration path to PostgreSQL later

**C3. Order Idempotency Layer**

Every order request requires a `client_idempotency_key` (UUID):
- AI tool calls: key = `{chat_message_id}_{tool_call_index}`
- UI orders: key = `{session_id}_{timestamp_ms}`
- MCP orders: key = `{agent_id}_{request_id}`
- Redis caches `idempotency:{key} → order_result` with 5-minute TTL
- Broker service checks Redis before forwarding to OpenAlgo

**C4. MCP Server Security**

- Bind to `127.0.0.1` only (no external access without SSH tunnel)
- Require API key in MCP auth headers (stored in settings)
- `kill_switch` and `close_all_positions` require a confirmation token
- All MCP tool invocations logged to SQLite audit trail with agent identity

### Major Fixes (Applied to design)

**M1. LLM Router → Start Simple, Iterate Later**

Phase 3 launches with:
1. Default all queries to Claude API (it works, streams, handles tool use)
2. User-selectable model picker in chat UI (Claude / Local / Auto)
3. Auto-router built in Phase 6 with real usage data to train against

**M2. Chat History → SQLite with Redis Hot Cache**

- Current session messages cached in Redis for fast reads
- Async write-behind task persists every message to SQLite `chat_messages` table
- On session resume, hydrate Redis from SQLite
- Conversation history survives Redis restarts

**M3. LLM Provider Fallback Chain**

```
Primary: user-selected or auto-routed provider
  → Fail? Fallback 1: Claude API
  → Fail? Fallback 2: LM Studio local
  → Fail? Fallback 3: Structured error with manual tool buttons
```
Each fallback logs the failure. Chat UI shows which provider responded.

**M4. WebSocket Backpressure Handling**

- Decouple proxy from enrichment: forward raw ticks immediately, enrich async
- Tick throttle: max 4 ticks/second per option symbol (charts don't need sub-250ms)
- Use Redis pub/sub for fan-out (works across multiple uvicorn workers)
- Enriched ticks sent on a separate `enriched_tick` channel

**M5. OpenAlgo Circuit Breaker**

- `GET /api/health` checks OpenAlgo connectivity
- After 3 consecutive OpenAlgo failures within 10s → circuit opens for 30s
- Frontend header shows broker connection indicator (green/yellow/red)
- Strategy manager auto-pauses strategies when circuit is open

**M6. AlgoMirror → Deferred to Phase 8**

Multi-account order routing is NOT part of the initial rewrite. It requires its own design (per-account OpenAlgo instances, split logic, per-account P&L). Add Phase 8:

### Phase 8: Multi-Account (AlgoMirror v2)
- Multi-account broker configuration
- Per-account order routing and P&L tracking
- Account management UI in settings

**M7. Trading Rate Limits**

- `place_order`: max 10/minute (matches SEBI 10 OPS limit)
- `close_all_positions` / `kill_switch`: max 1/minute
- Strategy start/stop: max 5/minute
- All AI tool calls collectively: max 30/minute
- Rate limits enforced in FastAPI middleware using Redis counters

### Minor Fixes (Applied to design)

- **m1**: Use Tailwind v4 but verify shadcn compatibility during Phase 1 scaffold. Fall back to v3 if needed.
- **m2**: Chronos-Bolt tiny (8M params) for Mac testing. Note model size requirements.
- **m3**: Add `CORS_ORIGINS` to env vars: `http://localhost:3000,http://10.10.10.1`
- **m4**: Pin Vercel AI SDK to actual latest version at implementation time (not aspirational v6).
- **m5**: Add React error boundaries around: charts, analytics (Plotly), AI chat (tool renderer), each dashboard panel.
- **m6**: Configure TanStack Query with `staleTime: 30000, gcTime: 300000` for market data. Show "Last updated Xs ago" on stale data. Global connection status banner.
- **m7**: Status updated to "Reviewed" (see header).
