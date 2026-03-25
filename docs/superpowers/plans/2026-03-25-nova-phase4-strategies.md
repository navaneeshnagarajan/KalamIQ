# KalamIQ Nova -- Phase 4: Strategies & Auto Trading Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Use all available skills: @fastapi-microservices-development, @python-testing, @react-tanstack-senior, @tailwind-v4-shadcn, @zustand-patterns, @animation-designer. Dispatch subagents for independent tasks. Use voltagent-lang:typescript-pro for frontend, voltagent-lang:python-pro for backend.

**Goal:** Migrate all 4 ThetaKine strategies (straddle, strangle, ORB scalp, regime detector) into the Nova async architecture, build the strategy lifecycle manager (start/stop/monitor via ARQ background tasks), create REST endpoints for CRUD + control, build the frontend strategies page with cosmic-themed cards, config panels, full-auto and semi-auto modes, and wire Telegram alerts for semi-auto signal approvals.

**Architecture:** Phase 3 established the AI chat system with multi-provider LLM, streaming SSE, and tool execution. Phase 4 adds: async strategy base class (replacing the old synchronous `thetakine/base.py`), all 4 migrated strategies using the async `OpenAlgoBroker` from Phase 2, a `StrategyManager` singleton that manages strategy lifecycle via asyncio tasks, SQLite persistence for strategy state and config, Redis pub/sub for real-time status updates to the frontend, REST endpoints for CRUD operations and start/stop control, and a Zustand-powered frontend with strategy cards, config panels, and auto/semi-auto mode controls.

**Tech Stack (additions to Phase 3):** python-telegram-bot (async Telegram alerts), ARQ (background tasks -- already in deps), numpy + pandas (strategy calculations -- already installed)

**Spec:** `docs/superpowers/specs/2026-03-25-kalamiq-nova-rewrite-design.md` (Section 6.5: Strategies page, Section 13 Phase 4, Section 7: MCP strategy tools)

**Depends on:** Phase 2 complete (broker service, market data, trading endpoints), Phase 3 complete (AI chat, tool execution)

**Old code reference:** `git show backup/pre-nova-rewrite:thetakine/<file>.py` -- strategies preserved at git tag

---

## File Map

### Backend (`api/`)

| File | Responsibility |
|------|---------------|
| `api/services/strategies/__init__.py` | Package init, exports |
| `api/services/strategies/base.py` | Async BaseStrategy abstract class (replaces old thetakine/base.py) |
| `api/services/strategies/straddle.py` | ATM short straddle with rolling adjustments (async) |
| `api/services/strategies/strangle.py` | OI-based strangle with premium-doubling adjustments (async) |
| `api/services/strategies/orb_scalp.py` | Opening range breakout scalper (async) |
| `api/services/strategies/regime.py` | VIX/ADX/PCR regime detector (async) |
| `api/services/strategies/manager.py` | Strategy lifecycle manager (start/stop/monitor, asyncio tasks) |
| `api/services/alerts/__init__.py` | Package init |
| `api/services/alerts/telegram.py` | Async Telegram bot for semi-auto signal approvals |
| `api/models/strategy.py` | Pydantic schemas: StrategyConfig, StrategyStatus, StrategySignal |
| `api/routers/strategies.py` | CRUD /api/strategies/*, start, stop, status endpoints |
| `tests/api/test_strategies.py` | Strategy service + endpoint tests |
| `tests/api/test_regime.py` | Regime detector unit tests |
| `tests/api/test_strategy_manager.py` | Strategy manager lifecycle tests |

### Frontend (`apps/nova/src/`)

| File | Responsibility |
|------|---------------|
| `stores/strategy-store.ts` | Strategy list, status, config, polling state |
| `components/strategies/strategy-card.tsx` | Individual strategy card with status, P&L, controls |
| `components/strategies/strategy-config.tsx` | Parameters editor dialog |
| `components/strategies/auto-mode.tsx` | Full auto controls (start with guardrails) |
| `components/strategies/semi-auto.tsx` | Signal approval/reject panel |
| `app/strategies.tsx` | Full strategies page (replace placeholder) |

---

## Task 0: Create strategy service directory

- [ ] **Step 1: Create the strategies service package**

```bash
mkdir -p api/services/strategies
touch api/services/strategies/__init__.py
mkdir -p api/services/alerts
touch api/services/alerts/__init__.py
```

---

## Task 1: Strategy Pydantic Models

**Files:**
- Create: `api/models/strategy.py`

Strategy models define the API contract for strategy configuration, status, and signals.

- [ ] **Step 1: Create strategy models**

Models needed:
- `StrategyId` — enum of available strategies (straddle, strangle, orb_scalp)
- `TradingMode` — enum (full_auto, semi_auto, manual)
- `StrategyState` — enum (idle, running, armed, paused, error)
- `RiskParams` — max loss/day, max loss/trade, max position value, trailing SL
- `StrategyConfigBase` — symbol, exchange, product_type, lot_size, max_rolls, entry/exit times, risk params
- `StraddleConfig` — extends base with roll_threshold_pct
- `StrangleConfig` — extends base with premium_double_factor, max_adjustments
- `ORBScalpConfig` — extends base with orb_start/end, target_pct, stoploss_pct
- `StrategyStatusResponse` — id, name, display_name, state, mode, pnl, trades, started_at, config
- `StrategySignalResponse` — strategy_id, action, symbol, side, quantity, confidence, reasoning
- `CreateStrategyRequest` / `UpdateStrategyRequest` — for CRUD
- `StartStrategyRequest` — mode + optional config overrides
- `RegimeResponse` — regime, vix, adx, pcr, confidence

---

## Task 2: Async Strategy Base Class

**Files:**
- Create: `api/services/strategies/base.py`
- Create: `tests/api/test_strategies.py` (TDD)

The async base class replaces `thetakine/base.py`. Key changes from old code:
1. Uses async/await throughout (async entry, adjust, exit)
2. Uses the Phase 2 `OpenAlgoBroker` (async httpx) instead of synchronous openalgo SDK
3. Strategy loop runs as an asyncio task managed by StrategyManager
4. Emits status updates via Redis pub/sub
5. Persists state to SQLite

- [ ] **Step 1: Write base strategy tests (TDD)**
- [ ] **Step 2: Implement async BaseStrategy**

Key methods:
- `async entry(dt, spot, chain)` — abstract
- `async adjust(dt, spot, chain)` — abstract
- `async exit(dt, spot, chain)` — abstract
- `async run_session()` — main loop (replaces old `run_live()`)
- `async place_order(symbol, action, qty, position_size)` — via OpenAlgoBroker
- `async close_all()` — via OpenAlgoBroker
- `async get_spot_price()` — via OpenAlgoBroker
- `get_atm_strike(spot)` — pure computation, stays sync
- `is_trading_day(d)` — stays sync with NSE holiday cache

---

## Task 3: Migrate Straddle Strategy

**Files:**
- Create: `api/services/strategies/straddle.py`

Port `thetakine/straddle_v1.py` (373 lines) to async. Core logic stays identical:
- Sell ATM CE + PE at entry time
- Roll when spot moves +/-0.4% from entry
- Max 3 rolls/day, forced exit at 3:15 PM

Changes: all `self.place_order()` and `self.get_spot_price()` calls become `await`.

- [ ] **Step 1: Write straddle tests**
- [ ] **Step 2: Implement async StraddleStrategy**

---

## Task 4: Migrate Strangle Strategy

**Files:**
- Create: `api/services/strategies/strangle.py`

Port `thetakine/strangle_oi.py` (539 lines) to async. Core logic stays identical:
- Sell OTM CE + PE selected by highest OI
- Adjust when premium doubles (2x entry)
- Max 2 adjustments/day, forced exit at 3:20 PM

- [ ] **Step 1: Write strangle tests**
- [ ] **Step 2: Implement async StrangleStrategy**

---

## Task 5: Migrate ORB Scalp Strategy

**Files:**
- Create: `api/services/strategies/orb_scalp.py`

Port `thetakine/orb_scalp.py` (449 lines) to async. Core logic:
- Capture ORB range 9:15-9:30
- First breakout: buy ATM CE (up) or PE (down)
- Target: 50% of ORB range, SL: 30% premium drop
- Forced exit at 2:30 PM, one trade per day

- [ ] **Step 1: Write ORB scalp tests**
- [ ] **Step 2: Implement async ORBScalpStrategy**

---

## Task 6: Regime Detector Service

**Files:**
- Create: `api/services/strategies/regime.py`
- Create: `tests/api/test_regime.py`

Port `thetakine/regime_detector.py` to async. This is a classifier, not a strategy:
- Fetches VIX, PCR from OpenAlgo
- Computes ADX from OHLCV data
- Classifies: TRENDING_UP, TRENDING_DOWN, RANGEBOUND, VOLATILE
- Strategies consult regime before entry decisions

- [ ] **Step 1: Write regime detector tests**
- [ ] **Step 2: Implement async RegimeDetector**

---

## Task 7: Strategy Manager

**Files:**
- Create: `api/services/strategies/manager.py`
- Create: `tests/api/test_strategy_manager.py`

The StrategyManager is a singleton that manages all strategy lifecycles:
- Registry of available strategies (straddle, strangle, orb_scalp)
- `start(strategy_id, mode, config)` — creates asyncio task, stores in registry
- `stop(strategy_id)` — cancels task, closes positions, updates state
- `get_status(strategy_id?)` — returns current state of one or all strategies
- `pause(strategy_id)` / `resume(strategy_id)` — for circuit breaker integration
- Persists state to SQLite (survives restarts)
- Publishes status changes to Redis pub/sub channel `strategy:status`
- Semi-auto mode: generates signals, sends to Telegram, waits for approval

- [ ] **Step 1: Write manager tests (TDD)**
- [ ] **Step 2: Implement StrategyManager**

---

## Task 8: Telegram Alert Service

**Files:**
- Create: `api/services/alerts/telegram.py`

Async Telegram bot for semi-auto mode signal approvals:
- Send signal alerts with approve/reject inline keyboard
- Callback handler for approval responses
- Strategy manager integration (resume execution on approval)
- Daily P&L summary messages
- Kill switch command (/killswitch)

- [ ] **Step 1: Implement Telegram alert service**

---

## Task 9: Strategy REST Endpoints

**Files:**
- Create: `api/routers/strategies.py`

Endpoints (all auth-protected):
- `GET /api/strategies` — list all strategies with current status
- `GET /api/strategies/{id}` — get specific strategy status + config
- `POST /api/strategies/{id}/start` — start strategy (mode + config)
- `POST /api/strategies/{id}/stop` — stop strategy
- `PUT /api/strategies/{id}/config` — update strategy config
- `GET /api/strategies/regime` — get current market regime
- Rate limit: start/stop max 5/minute

- [ ] **Step 1: Write endpoint tests (TDD)**
- [ ] **Step 2: Implement strategy router**

---

## Task 10: Database Schema Updates

**Files:**
- Modify: `api/core/database.py`

Add strategy tables:
- `strategy_configs` — persisted config for each strategy
- `strategy_runs` — history of start/stop with P&L
- `strategy_signals` — semi-auto signals with approval status

- [ ] **Step 1: Add strategy tables to init_db()**

---

## Task 11: Wire into FastAPI App

**Files:**
- Modify: `api/main.py`

- Include strategies router
- Initialize StrategyManager in lifespan startup
- Shutdown strategies gracefully in lifespan shutdown

- [ ] **Step 1: Update main.py with strategy router and manager lifecycle**

---

## Task 12: Frontend Strategy Store (Zustand)

**Files:**
- Create: `apps/nova/src/stores/strategy-store.ts`

State:
- `strategies: Strategy[]` — list of all strategies with status
- `activeConfigId: string | null` — which strategy config panel is open
- `fetchStrategies()` — GET /api/strategies
- `startStrategy(id, mode, config)` — POST start
- `stopStrategy(id)` — POST stop
- `updateConfig(id, config)` — PUT config
- `fetchRegime()` — GET /api/strategies/regime
- Polling: refetch every 5s when any strategy is running

- [ ] **Step 1: Implement strategy store**

---

## Task 13: Strategy Card Component

**Files:**
- Create: `apps/nova/src/components/strategies/strategy-card.tsx`

Cosmic-themed card showing:
- Strategy name + icon
- Status badge (Idle=dim, Running=cyan glow, Armed=purple pulse, Error=red)
- Live P&L (green/red with flash animation)
- Trade count today
- Start/Stop button
- Mode toggle (Full Auto / Semi-Auto)
- Config button (opens dialog)
- Regime indicator (shows current regime relevance)

- [ ] **Step 1: Implement strategy card**

---

## Task 14: Strategy Config Panel

**Files:**
- Create: `apps/nova/src/components/strategies/strategy-config.tsx`

Dialog/sheet for editing strategy parameters:
- Symbol selector (NIFTY, BANKNIFTY, FINNIFTY)
- Entry/exit time pickers
- Lot size input
- Max rolls/adjustments
- Risk params (max loss/day, max loss/trade)
- Strategy-specific params (roll threshold, premium factor, ORB times)
- Save button (PUT /api/strategies/{id}/config)

- [ ] **Step 1: Implement strategy config dialog**

---

## Task 15: Auto-Mode & Semi-Auto Components

**Files:**
- Create: `apps/nova/src/components/strategies/auto-mode.tsx`
- Create: `apps/nova/src/components/strategies/semi-auto.tsx`

Auto-mode: one-click start with risk guardrails display
Semi-auto: shows pending signals with approve/reject buttons, reasoning chain

- [ ] **Step 1: Implement auto-mode controls**
- [ ] **Step 2: Implement semi-auto approval panel**

---

## Task 16: Strategies Page

**Files:**
- Modify: `apps/nova/src/app/strategies.tsx`

Replace placeholder with full page:
- Grid of strategy cards (3 columns)
- Market regime gauge at top
- Active strategy summary bar
- Config dialogs
- Semi-auto signal feed

- [ ] **Step 1: Build complete strategies page**

---

## Task 17: Run Tests

- [ ] **Step 1: Run all backend tests (pytest)**
- [ ] **Step 2: Verify frontend builds (npm run build)**
