# KalamIQ Nova -- Phase 5: Analytics & Backtesting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Use all available skills: @fastapi-microservices-development, @python-testing, @react-tanstack-senior, @tailwind-v4-shadcn, @zustand-patterns, @animation-designer, @redis-best-practices. Dispatch subagents for independent tasks. Use voltagent-lang:typescript-pro for frontend, voltagent-lang:python-pro for backend.

**Goal:** Migrate all 5 Qarvest analytics modules (greeks, IV surface, screener, payoff, portfolio) into the Nova async architecture, build the backtest service with ARQ background jobs and DuckDB historical queries, create REST endpoints for all analytics and backtest operations, build the frontend analytics page (tabbed: screener, IV surface, payoff builder, portfolio Greeks, market regime) and backtest lab page (strategy form, progress tracking, results with equity curve, run comparison), and wire everything into the existing FastAPI app and React frontend.

**Architecture:** Phase 4 established the strategy service with async lifecycle management, Redis pub/sub for real-time status, and SQLite persistence. Phase 5 adds: async analytics services (replacing synchronous `qarvest/*.py`), all using the Phase 2 `OpenAlgoBroker` (async httpx) instead of the old synchronous openalgo SDK; a backtest service that enqueues long-running backtest jobs via ARQ (Redis task queue) and stores results in DuckDB; REST endpoints for Greeks computation, IV surface data, screener signals, payoff calculations, portfolio risk analytics, and backtest CRUD; Redis caching for expensive computations (IV surface, screener snapshots) with TTL; and a Zustand-powered frontend with tabbed analytics views and a backtest lab with progress polling.

**Tech Stack (additions to Phase 4):** py_vollib (Black-76 Greeks -- already installed), numpy + pandas (calculations -- already installed), plotly (server-side IV surface data generation), DuckDB (historical data for backtests -- already in deps), ARQ (background job queue -- already in deps), Recharts (frontend equity curves + charts via shadcn), Plotly.js (frontend 3D IV surface)

**Spec:** `docs/superpowers/specs/2026-03-25-kalamiq-nova-rewrite-design.md` (Section 6.6: Backtest Lab, Section 6.7: Analytics page, Section 10: Background Jobs, Section 13 Phase 5)

**Depends on:** Phase 2 complete (broker service, market data endpoints), Phase 4 complete (strategy base classes used by backtest)

**Old code reference:** `git show backup/pre-nova-rewrite:qarvest/<file>.py` -- analytics modules preserved at git tag

---

## File Map

### Backend (`api/`)

| File | Responsibility |
|------|---------------|
| `api/services/analytics/__init__.py` | Package init, exports |
| `api/services/analytics/greeks.py` | Async Black-76 Greeks (port of qarvest/greeks.py, 241 lines) |
| `api/services/analytics/iv_surface.py` | Async IV surface computation (port of qarvest/iv_surface.py, 257 lines) |
| `api/services/analytics/screener.py` | Async screener: OI spurts, PCR, IV rank, max pain (port of qarvest/screener.py, 348 lines) |
| `api/services/analytics/payoff.py` | Multi-leg payoff computation (port of qarvest/payoff.py, 295 lines) |
| `api/services/analytics/portfolio.py` | Async portfolio Greeks, VaR, scenarios (port of qarvest/portfolio_greeks.py, 806 lines) |
| `api/services/backtest/__init__.py` | Package init |
| `api/services/backtest/engine.py` | Backtest execution engine (runs strategies against DuckDB historical data) |
| `api/services/backtest/worker.py` | ARQ worker task definitions for async backtest execution |
| `api/models/analytics.py` | Pydantic schemas: GreeksRequest/Response, IVSurfaceResponse, ScreenerResponse, PayoffRequest/Response, PortfolioGreeksResponse, VaRResponse, ScenarioResponse |
| `api/models/backtest.py` | Pydantic schemas: BacktestRequest, BacktestResult, BacktestRun, BacktestStats |
| `api/routers/analytics.py` | GET/POST /api/analytics/* -- greeks, IV surface, screener, payoff, portfolio |
| `api/routers/backtest.py` | POST /api/backtest/run, GET /api/backtest/{id}, GET /api/backtest/results |
| `tests/api/test_greeks.py` | Greeks service unit tests |
| `tests/api/test_iv_surface.py` | IV surface service unit tests |
| `tests/api/test_screener.py` | Screener service unit tests |
| `tests/api/test_payoff.py` | Payoff service unit tests |
| `tests/api/test_portfolio.py` | Portfolio analytics unit tests |
| `tests/api/test_backtest.py` | Backtest service + endpoint tests |
| `tests/api/test_analytics_endpoints.py` | Analytics endpoint integration tests |

### Frontend (`apps/nova/src/`)

| File | Responsibility |
|------|---------------|
| `stores/analytics-store.ts` | Active tab, screener data, IV surface params, payoff legs, portfolio state |
| `stores/backtest-store.ts` | Backtest form state, active jobs, results, comparison selections |
| `components/analytics/screener-grid.tsx` | OI spurts table, PCR gauge, IV rank, max pain, FII/DII -- auto-refresh 30s |
| `components/analytics/iv-surface.tsx` | 3D Plotly.js interactive IV surface + 2D IV smile toggle |
| `components/analytics/payoff-diagram.tsx` | Multi-leg payoff chart with drag-to-adjust strikes, breakeven markers |
| `components/analytics/portfolio-greeks.tsx` | Aggregated Greeks display, VaR, theta decay curve, scenario heatmap |
| `components/analytics/regime-gauge.tsx` | VIX + ADX + PCR radial gauges with regime classification |
| `components/analytics/pnl-heatmap.tsx` | P&L heatmap by spot move vs IV change (scenario matrix) |
| `components/backtest/backtest-form.tsx` | Strategy selector, params editor, date range picker, run button |
| `components/backtest/backtest-results.tsx` | Equity curve (Recharts), stats cards, trade log table |
| `components/backtest/backtest-compare.tsx` | Side-by-side comparison of 2+ backtest runs |
| `app/analytics.tsx` | Full analytics page with 5 tabs (replace placeholder) |
| `app/backtest.tsx` | Full backtest lab page (replace placeholder) |

---

## Task 0: Create service directories and package inits

- [ ] **Step 1: Create the analytics and backtest service packages**

```bash
# analytics/ already exists as empty dir from Phase 1 scaffold
touch api/services/analytics/__init__.py
mkdir -p api/services/backtest
touch api/services/backtest/__init__.py
```

---

## Task 1: Analytics Pydantic Models

**Files:**
- Create: `api/models/analytics.py`

Analytics models define the API contract for all analytics endpoints. These replace the untyped dict returns from the old qarvest code.

- [ ] **Step 1: Create analytics models**

Models needed:

**Greeks:**
- `GreeksRequest` -- spot, strike, expiry_date, option_type (CE/PE), iv (decimal), risk_free_rate (default 0.065)
- `GreeksResponse` -- delta, gamma, theta, vega, rho, iv, price, t_years
- `IVRequest` -- spot, strike, expiry_date, option_type, market_price, risk_free_rate
- `PortfolioGreeksRequest` -- positions: list of PositionLeg (strike, expiry_date, option_type, iv, lots, lot_size, risk_free_rate?), spot
- `PositionLeg` -- strike, expiry_date, option_type, iv, lots, lot_size, risk_free_rate (optional)
- `PortfolioGreeksResponse` -- total (delta, gamma, theta, vega), positions (per-leg breakdown)

**IV Surface:**
- `IVSurfaceRequest` -- underlying, expiry_dates (list), strike_count (default 20)
- `IVSurfaceResponse` -- underlying, points (list of IVSurfacePoint), strikes (unique), expiries (unique)
- `IVSmileRequest` -- underlying, expiry_date, strike_count (default 20)
- `IVSmileResponse` -- underlying, expiry_date, dte, strikes, ce_ivs, pe_ivs

**Screener:**
- `OISpurtsResponse` -- rows (list of OISpurtRow: strike, ce_oi, pe_oi, total_oi, oi_pct_of_max)
- `PCRResponse` -- pcr (float), total_ce_oi, total_pe_oi
- `IVRankResponse` -- iv_rank (0-100), current_iv, historical_low, historical_high
- `MaxPainResponse` -- max_pain_strike, underlying, expiry
- `ScreenerSnapshotResponse` -- oi_spurts, pcr, iv_rank, max_pain, regime, timestamp (combined endpoint)

**Payoff:**
- `PayoffLeg` -- strike, type (CE/PE), action (BUY/SELL), premium, lots (default 1)
- `PayoffRequest` -- legs (list of PayoffLeg), lot_size (default 75), spot_range (optional tuple), underlying_price (optional)
- `PayoffResponse` -- spots (list float), payoffs (list float), breakeven_points, max_profit, max_loss, max_profit_note?, max_loss_note?

**Portfolio Risk:**
- `VaRRequest` -- confidence (default 0.95)
- `VaRResponse` -- confidence, daily_vol_assumed, z_score, spot_move_1sd, net_delta, net_gamma, var_1day_inr, var_5day_inr
- `ScenarioRequest` -- spot_moves (list float, optional), iv_changes (list float, optional)
- `ScenarioResponse` -- scenarios (list of ScenarioPoint: spot_move_pct, iv_change, new_spot, portfolio_value, pnl)
- `ThetaDecayResponse` -- projections (list of ThetaDecayPoint: day, date, theta, cumulative_theta, portfolio_value)
- `RiskSummaryResponse` -- spot, position_count, unrealised_pnl_inr, greeks (PortfolioGreeksResponse), var (VaRResponse), max_loss, theta_projection, scenarios, margin, timestamp

---

## Task 2: Backtest Pydantic Models

**Files:**
- Create: `api/models/backtest.py`

Note: Some backtest types already exist in `apps/nova/src/lib/types.ts` (BacktestRequest, BacktestResult, BacktestStatus). The backend models must match those existing frontend types.

- [ ] **Step 1: Create backtest models**

Models needed:
- `BacktestRunRequest` -- strategy_id, symbol, exchange (default "NSE"), from_date, to_date, config (optional dict of strategy params), lot_size (default 75)
- `BacktestStatus` -- enum (queued, running, complete, failed)
- `BacktestStats` -- total_pnl, win_rate, sharpe_ratio, max_drawdown, total_trades, profit_factor, avg_trade_return, annualized_return, max_consecutive_wins, max_consecutive_losses, avg_holding_period_minutes
- `BacktestTrade` -- entry_time, exit_time, symbol, side, quantity, entry_price, exit_price, pnl, pnl_pct
- `EquityCurvePoint` -- date (str), equity (float)
- `BacktestResult` -- id, strategy_id, status, symbol, from_date, to_date, config, stats (BacktestStats?), equity_curve (list EquityCurvePoint?), trades (list BacktestTrade?), error (str?), started_at, completed_at
- `BacktestListResponse` -- runs (list of BacktestResult summary -- id, strategy_id, status, symbol, dates, pnl)
- `BacktestCompareRequest` -- run_ids (list of str, max 4)

---

## Task 3: Async Greeks Service

**Files:**
- Create: `api/services/analytics/greeks.py`
- Create: `tests/api/test_greeks.py` (TDD)

Port `qarvest/greeks.py` (241 lines) to the Nova async architecture. The Greeks computation itself is CPU-bound (py_vollib), not I/O, so the functions remain sync internally but are wrapped in async endpoints. Key changes from old code:

1. Remove dependency on synchronous `openalgo` SDK -- data is passed in from the router
2. Keep pure computation functions sync (they are CPU-bound, not I/O)
3. Add proper type hints via Pydantic models for input/output
4. Expose as importable service functions that the router, portfolio service, and backtest engine all call

Core functions to port:
- `_time_to_expiry(expiry_date: str) -> float` -- stays sync, pure computation
- `_to_flag(option_type: str) -> str` -- stays sync
- `compute_greeks(spot, strike, expiry_date, option_type, iv, risk_free_rate) -> GreeksResponse` -- stays sync
- `compute_iv(spot, strike, expiry_date, option_type, market_price, risk_free_rate) -> float` -- stays sync
- `portfolio_greeks(positions, spot) -> PortfolioGreeksResponse` -- stays sync, called by portfolio service

All edge cases from old code preserved: MIN_T guard, zero-IV bail, rho via finite difference, discounted price for Black model IV.

- [ ] **Step 1: Write Greeks service tests (TDD)**

Test cases:
- `test_compute_greeks_atm_call` -- ATM call, verify delta near 0.5
- `test_compute_greeks_atm_put` -- ATM put, verify delta near -0.5
- `test_compute_greeks_deep_itm` -- deep ITM, delta near 1.0/-1.0
- `test_compute_greeks_deep_otm` -- deep OTM, delta near 0.0
- `test_compute_greeks_zero_iv` -- returns all zeros (edge case)
- `test_compute_iv_from_market_price` -- round-trip: compute price -> compute IV -> match
- `test_compute_iv_zero_price` -- returns 0.0
- `test_time_to_expiry_future_date` -- positive t_years
- `test_time_to_expiry_past_date` -- returns MIN_T
- `test_to_flag_valid` -- CE->c, PE->p, CALL->c, PUT->p
- `test_to_flag_invalid` -- raises ValueError
- `test_portfolio_greeks_multiple_legs` -- verify aggregation
- `test_portfolio_greeks_empty` -- empty list returns zeros

- [ ] **Step 2: Implement Greeks service**

---

## Task 4: Async IV Surface Service

**Files:**
- Create: `api/services/analytics/iv_surface.py`
- Create: `tests/api/test_iv_surface.py` (TDD)

Port `qarvest/iv_surface.py` (257 lines) to async. Key changes:

1. Replace synchronous `openalgo.api` calls with async `OpenAlgoBroker` from Phase 2
2. Return structured data (lists/dicts), not Plotly figures -- the frontend renders charts
3. Cache IV surface data in Redis with 60s TTL (expensive computation, spec Section 10 says 3-5s)
4. Remove all Plotly imports -- the backend returns raw data, frontend does visualization

Core functions:
- `async def fetch_chain_iv(underlying, expiry_date, broker) -> list[dict]` -- fetch chain via broker, compute IV per strike
- `async def iv_smile_data(underlying, expiry_date, broker, strike_count) -> IVSmileResponse` -- 2D smile data
- `async def iv_surface_data(underlying, expiry_dates, broker, strike_count) -> IVSurfaceResponse` -- 3D surface data

Redis caching pattern:
- Key: `analytics:iv_surface:{underlying}:{expiry_hash}` -- SET with 60s TTL
- Key: `analytics:iv_smile:{underlying}:{expiry_date}` -- SET with 60s TTL

- [ ] **Step 1: Write IV surface tests (TDD)**

Test cases:
- `test_fetch_chain_iv_returns_dataframe` -- mock broker, verify columns
- `test_fetch_chain_iv_empty_chain` -- returns empty list
- `test_iv_smile_data_structure` -- verify IVSmileResponse fields
- `test_iv_smile_data_filters_zero_iv` -- zero IV strikes excluded
- `test_iv_surface_data_multiple_expiries` -- verify 3D grid structure
- `test_iv_surface_data_no_data` -- graceful empty response
- `test_iv_surface_redis_cache_hit` -- second call returns cached data
- `test_iv_surface_redis_cache_miss` -- first call computes and caches

- [ ] **Step 2: Implement async IV surface service**

---

## Task 5: Async Screener Service

**Files:**
- Create: `api/services/analytics/screener.py`
- Create: `tests/api/test_screener.py` (TDD)

Port `qarvest/screener.py` (348 lines) to async. Key changes:

1. All OpenAlgo calls through async `OpenAlgoBroker`
2. Return Pydantic models, not DataFrames or raw dicts
3. Cache screener snapshots in Redis with 30s TTL (auto-refresh every 30s per spec Section 6.7)
4. Remove jugaad-data FII/DII function for now -- add back when jugaad-data is properly async-wrapped

Core functions:
- `async def oi_spurts(underlying, broker, threshold_pct, strike_count) -> OISpurtsResponse` -- strikes with high OI concentration
- `async def pcr(underlying, broker, strike_count) -> PCRResponse` -- put-call ratio from OI
- `async def iv_rank(underlying, broker, lookback_days) -> IVRankResponse` -- IV percentile rank
- `async def max_pain(underlying, broker, strike_count) -> MaxPainResponse` -- max pain strike
- `async def screener_snapshot(underlying, broker) -> ScreenerSnapshotResponse` -- combined view, cached 30s

Redis caching pattern:
- Key: `analytics:screener:{underlying}` -- SET with 30s TTL
- Pipeline all cache reads for the combined snapshot endpoint

- [ ] **Step 1: Write screener tests (TDD)**

Test cases:
- `test_oi_spurts_filters_by_threshold` -- only returns strikes above threshold
- `test_oi_spurts_empty_chain` -- returns empty rows
- `test_oi_spurts_sorts_by_total_oi` -- descending order
- `test_pcr_normal` -- verify ratio computation
- `test_pcr_zero_call_oi` -- returns 0.0
- `test_pcr_empty_chain` -- returns 0.0
- `test_iv_rank_normal_range` -- returns 0-100
- `test_iv_rank_insufficient_data` -- returns 0.0
- `test_max_pain_computation` -- verify against known chain data
- `test_max_pain_empty_chain` -- returns 0.0
- `test_screener_snapshot_combines_all` -- all fields populated
- `test_screener_snapshot_cache_hit` -- returns cached within 30s

- [ ] **Step 2: Implement async screener service**

---

## Task 6: Payoff Service

**Files:**
- Create: `api/services/analytics/payoff.py`
- Create: `tests/api/test_payoff.py` (TDD)

Port `qarvest/payoff.py` (295 lines). The payoff computation is pure math (no broker calls), so it stays sync. Key changes:

1. Input/output via Pydantic models (PayoffRequest/PayoffResponse)
2. Remove Plotly figure generation -- backend returns raw data, frontend renders
3. Remove convenience functions (straddle_payoff, iron_condor_payoff) -- the frontend assembles legs generically
4. Keep breakeven interpolation, max profit/loss detection, unbounded profit/loss detection

Core functions:
- `compute_payoff(legs, lot_size, spot_range, num_points) -> PayoffResponse` -- pure computation
- `_find_breakevens(spots, payoffs) -> list[float]` -- linear interpolation helper

- [ ] **Step 1: Write payoff tests (TDD)**

Test cases:
- `test_long_call_payoff` -- single call buy, verify breakeven at strike+premium
- `test_short_put_payoff` -- single put sell, verify breakeven at strike-premium
- `test_straddle_payoff_symmetric` -- CE+PE same strike, verify two breakevens
- `test_iron_condor_payoff_bounded` -- 4 legs, verify max profit/loss bounded
- `test_empty_legs` -- returns empty response
- `test_breakeven_interpolation_accuracy` -- verify within 0.01 of analytical
- `test_unbounded_profit_note` -- naked call buy detected as potentially unlimited
- `test_custom_spot_range` -- respects provided range
- `test_payoff_lot_size_scaling` -- lot_size multiplies correctly

- [ ] **Step 2: Implement payoff service**

---

## Task 7: Async Portfolio Analytics Service

**Files:**
- Create: `api/services/analytics/portfolio.py`
- Create: `tests/api/test_portfolio.py` (TDD)

Port `qarvest/portfolio_greeks.py` (806 lines) to async. This is the largest analytics module. Key changes:

1. `PortfolioAnalyzer` becomes a stateless async service (not a class with its own OpenAlgo client)
2. Position fetching is done by the router (using the existing Phase 2 trading endpoints), then passed to the service
3. Greeks computation uses the Task 3 greeks service
4. Symbol parsing stays as a utility function
5. VaR, scenario analysis, theta decay, max loss -- all refactored to accept positions + spot as args
6. Remove the CLI entry point (main function) -- replaced by REST endpoints
7. `_norm_ppf` utility stays (avoids scipy dependency)

Core functions:
- `parse_option_symbol(symbol: str) -> dict` -- extract underlying, expiry, strike, type from NSE symbol
- `async def compute_portfolio_greeks(positions, spot, broker) -> PortfolioGreeksResponse` -- aggregated Greeks (computes IV from LTP if needed via broker)
- `var_estimate(net_delta, net_gamma, spot, confidence) -> VaRResponse` -- parametric VaR (pure math)
- `scenario_pnl(positions, spot, spot_moves, iv_changes) -> list[ScenarioPoint]` -- P&L matrix
- `theta_decay_curve(positions, spot, days) -> list[ThetaDecayPoint]` -- theta projection
- `max_loss_estimate(positions, spot) -> dict` -- worst-case scenario scan
- `async def risk_summary(positions, spot, broker) -> RiskSummaryResponse` -- full risk report

- [ ] **Step 1: Write portfolio analytics tests (TDD)**

Test cases:
- `test_parse_option_symbol_nifty_ce` -- NIFTY28MAR2624000CE -> correct fields
- `test_parse_option_symbol_banknifty_pe` -- BANKNIFTY28MAR2651000PE -> correct fields
- `test_parse_option_symbol_equity` -- non-option symbol returns empty option_type
- `test_portfolio_greeks_aggregation` -- 2 legs, verify delta/gamma/theta/vega sum
- `test_portfolio_greeks_computes_iv_from_ltp` -- mock broker for IV calc
- `test_portfolio_greeks_skips_non_options` -- futures positions skipped
- `test_var_estimate_positive_delta` -- verify 1-day and 5-day VaR
- `test_var_estimate_zero_positions` -- returns zero VaR
- `test_scenario_pnl_grid` -- verify matrix dimensions and spot/IV combinations
- `test_scenario_pnl_default_ranges` -- 7 spot x 5 IV = 35 scenarios
- `test_theta_decay_curve_days` -- verify correct number of points
- `test_theta_decay_monotonic` -- cumulative theta changes monotonically
- `test_max_loss_scans_extremes` -- worst case at an extreme spot/IV
- `test_norm_ppf_standard_values` -- 0.95 -> ~1.645, 0.99 -> ~2.326

- [ ] **Step 2: Implement async portfolio analytics service**

---

## Task 8: Backtest Engine

**Files:**
- Create: `api/services/backtest/__init__.py`
- Create: `api/services/backtest/engine.py`
- Create: `tests/api/test_backtest.py` (TDD)

The backtest engine runs a strategy against historical DuckDB data. It reuses the Phase 4 strategy base class but overrides broker calls to use historical data instead of live API.

Architecture:
- `BacktestEngine` accepts a strategy class, config, and date range
- Fetches historical OHLCV + options data from DuckDB
- Simulates market sessions day by day
- Strategies execute their entry/adjust/exit logic against historical data
- Tracks all trades, computes equity curve and statistics
- Stores results in DuckDB `backtest_results` table

Core components:
- `BacktestEngine` class:
  - `__init__(strategy_id, config, symbol, from_date, to_date, lot_size)`
  - `async run() -> BacktestResult` -- main execution loop
  - `_simulate_session(date, ohlcv_data) -> list[BacktestTrade]` -- one trading day
  - `_compute_stats(trades, equity_curve) -> BacktestStats` -- Sharpe, drawdown, win rate, etc.
- `HistoricalDataProvider` -- wraps DuckDB queries for OHLCV and options data
  - `get_ohlcv(symbol, date, interval) -> list[OHLCV]`
  - `get_option_chain(underlying, date, expiry) -> list[dict]`
  - `get_spot_price(underlying, date, time) -> float`

Statistics computed:
- Total P&L, Win rate, Profit factor
- Sharpe ratio (annualized, using daily returns)
- Max drawdown (peak-to-trough)
- Average trade return, Average holding period
- Max consecutive wins/losses
- Annualized return

- [ ] **Step 1: Write backtest engine tests (TDD)**

Test cases:
- `test_engine_runs_single_day` -- one session, verify trades generated
- `test_engine_runs_date_range` -- multi-day, verify equity curve length
- `test_engine_no_historical_data` -- graceful error when DuckDB empty
- `test_engine_compute_stats_profitable` -- verify all metrics correct
- `test_engine_compute_stats_losing` -- negative PnL, verify drawdown
- `test_engine_sharpe_ratio` -- verify against manual calculation
- `test_engine_max_drawdown` -- verify peak-to-trough computation
- `test_engine_win_rate` -- verify with known win/loss set
- `test_engine_stores_result_in_duckdb` -- verify persistence
- `test_historical_data_provider_ohlcv` -- mock DuckDB, verify query

- [ ] **Step 2: Implement BacktestEngine**
- [ ] **Step 3: Implement HistoricalDataProvider**

---

## Task 9: ARQ Backtest Worker

**Files:**
- Create: `api/services/backtest/worker.py`
- Modify: `api/core/tasks.py` (if exists, otherwise create)

Backtest execution is a long-running task (10s - 5min per spec Section 10). It must run as an ARQ background job so it does not block the FastAPI event loop.

Architecture:
- `run_backtest_job(ctx, job_id, request)` -- ARQ task function
- On enqueue: stores job metadata in Redis with key `backtest:{job_id}:status` (TTL 24h)
- During execution: updates progress in Redis `backtest:{job_id}:progress` (0-100%)
- On completion: stores result in DuckDB, updates Redis status to "complete"
- On failure: stores error in Redis status, sets "failed"
- Frontend polls `GET /api/backtest/{id}` which reads from Redis (fast) or DuckDB (complete results)

Redis key patterns:
- `backtest:{job_id}:status` -- "queued" | "running" | "complete" | "failed" (TTL 24h)
- `backtest:{job_id}:progress` -- integer 0-100 (TTL 24h)
- `backtest:{job_id}:error` -- error message string (TTL 24h)

- [ ] **Step 1: Write ARQ worker tests**

Test cases:
- `test_job_enqueue_sets_status_queued` -- Redis key created
- `test_job_updates_progress` -- progress increments during run
- `test_job_sets_complete_on_success` -- status transitions
- `test_job_sets_failed_on_error` -- error stored in Redis
- `test_job_result_stored_in_duckdb` -- verify persistence

- [ ] **Step 2: Implement ARQ worker**

---

## Task 10: Database Schema Updates

**Files:**
- Modify: `api/core/database.py`

Add backtest tables to SQLite init_db() and DuckDB setup.

SQLite tables (metadata/audit):
- `backtest_runs` -- id, strategy_id, symbol, from_date, to_date, config_json, status, started_at, completed_at, error

DuckDB tables (analytical results -- stored in the existing `duckdb_path`):
- `backtest_results` -- run_id, strategy_id, stats_json, equity_curve_json, trades_json
- Note: DuckDB is used for backtest results because it handles large analytical result sets well, while SQLite handles metadata/state

- [ ] **Step 1: Add backtest_runs table to SQLite init_db()**
- [ ] **Step 2: Create DuckDB initialization helper for backtest_results table**

Schema for SQLite `backtest_runs`:
```sql
CREATE TABLE IF NOT EXISTS backtest_runs (
    id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    from_date TEXT NOT NULL,
    to_date TEXT NOT NULL,
    config_json TEXT DEFAULT '{}',
    status TEXT DEFAULT 'queued',
    error TEXT DEFAULT '',
    started_at TEXT DEFAULT (datetime('now')),
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_backtest_runs_status
ON backtest_runs(status, started_at DESC);
```

---

## Task 11: Analytics REST Endpoints

**Files:**
- Create: `api/routers/analytics.py`

All endpoints are auth-protected (use existing auth dependency from Phase 1).

Endpoints:

**Greeks (sync computation, fast):**
- `POST /api/analytics/greeks` -- compute Greeks for a single option (body: GreeksRequest -> GreeksResponse)
- `POST /api/analytics/iv` -- compute implied volatility (body: IVRequest -> float)
- `POST /api/analytics/portfolio-greeks` -- portfolio aggregated Greeks (body: PortfolioGreeksRequest -> PortfolioGreeksResponse)

**IV Surface (async, broker calls, cached):**
- `GET /api/analytics/iv-surface?underlying=NIFTY&expiries=28MAR26,03APR26&strike_count=20` -- 3D IV surface data (-> IVSurfaceResponse)
- `GET /api/analytics/iv-smile?underlying=NIFTY&expiry=28MAR26&strike_count=20` -- 2D IV smile (-> IVSmileResponse)

**Screener (async, broker calls, cached):**
- `GET /api/analytics/screener?underlying=NIFTY` -- combined screener snapshot (-> ScreenerSnapshotResponse, cached 30s)
- `GET /api/analytics/oi-spurts?underlying=NIFTY&threshold=10` -- OI spurts only (-> OISpurtsResponse)
- `GET /api/analytics/pcr?underlying=NIFTY` -- PCR only (-> PCRResponse)
- `GET /api/analytics/iv-rank?underlying=NIFTY&lookback=252` -- IV rank only (-> IVRankResponse)
- `GET /api/analytics/max-pain?underlying=NIFTY` -- max pain only (-> MaxPainResponse)

**Payoff (sync computation, fast):**
- `POST /api/analytics/payoff` -- multi-leg payoff computation (body: PayoffRequest -> PayoffResponse)

**Portfolio Risk (async, uses live positions + broker):**
- `GET /api/analytics/risk-summary` -- full risk report (-> RiskSummaryResponse)
- `POST /api/analytics/var` -- VaR estimate (body: VaRRequest, uses live positions -> VaRResponse)
- `POST /api/analytics/scenarios` -- scenario P&L matrix (body: ScenarioRequest -> ScenarioResponse)
- `GET /api/analytics/theta-decay?days=5` -- theta decay projection (-> ThetaDecayResponse)

- [ ] **Step 1: Write analytics endpoint tests (TDD)**
- [ ] **Step 2: Implement analytics router**

---

## Task 12: Backtest REST Endpoints

**Files:**
- Create: `api/routers/backtest.py`

All endpoints are auth-protected.

Endpoints:
- `POST /api/backtest/run` -- enqueue a backtest job (body: BacktestRunRequest -> {id, status: "queued"})
- `GET /api/backtest/{id}` -- get backtest status and results (-> BacktestResult)
- `GET /api/backtest/{id}/progress` -- lightweight progress check (-> {progress: 0-100, status})
- `GET /api/backtest/runs` -- list all backtest runs (-> BacktestListResponse, paginated)
- `POST /api/backtest/compare` -- compare multiple runs side-by-side (body: BacktestCompareRequest -> list[BacktestResult])
- `DELETE /api/backtest/{id}` -- delete a backtest run and its results

Rate limit: POST /api/backtest/run max 3/minute (backtests are expensive)

- [ ] **Step 1: Write backtest endpoint tests (TDD)**
- [ ] **Step 2: Implement backtest router**

---

## Task 13: Wire into FastAPI App

**Files:**
- Modify: `api/main.py`

- Include analytics router
- Include backtest router
- Add DuckDB initialization in lifespan startup (for backtest_results table)

- [ ] **Step 1: Update main.py with analytics and backtest routers**

Add after the existing Phase 4 strategy router inclusion:

```python
# Phase 5: Analytics & backtesting
from api.routers import analytics, backtest

app.include_router(analytics.router)
app.include_router(backtest.router)
```

---

## Task 14: Frontend Analytics Store (Zustand)

**Files:**
- Create: `apps/nova/src/stores/analytics-store.ts`

State:
- `activeTab: "screener" | "iv-surface" | "payoff" | "greeks" | "regime"` -- current tab
- `underlying: string` -- selected symbol (default "NIFTY")
- `screenerData: ScreenerSnapshotResponse | null` -- cached screener snapshot
- `screenerLoading: boolean`
- `ivSurfaceData: IVSurfaceResponse | null` -- IV surface data
- `ivSmileData: IVSmileResponse | null`
- `payoffLegs: PayoffLeg[]` -- editable legs for payoff builder
- `payoffResult: PayoffResponse | null`
- `portfolioGreeks: RiskSummaryResponse | null`
- `setTab(tab)` -- switch active tab
- `setUnderlying(symbol)` -- change symbol, clear stale data
- `addPayoffLeg(leg)` / `removePayoffLeg(index)` / `updatePayoffLeg(index, leg)`
- Use TanStack Query for all data fetching (no manual fetch in store)
- Persist `activeTab` and `underlying` with Zustand persist middleware (user preference)

- [ ] **Step 1: Implement analytics store**

---

## Task 15: Frontend Backtest Store (Zustand)

**Files:**
- Create: `apps/nova/src/stores/backtest-store.ts`

State:
- `activeJobs: Map<string, {id, status, progress}>` -- currently running backtest jobs
- `selectedRunIds: string[]` -- selected runs for comparison (max 4)
- `formDefaults: { strategyId, symbol, fromDate, toDate }` -- last used form values
- `addJob(id)` / `removeJob(id)` / `updateJobProgress(id, progress, status)`
- `toggleRunSelection(id)` -- add/remove from comparison set
- Persist `formDefaults` with Zustand persist middleware
- Use TanStack Query for polling active job progress (refetch every 2s while status is "queued" | "running")

- [ ] **Step 1: Implement backtest store**

---

## Task 16: Screener Grid Component

**Files:**
- Create: `apps/nova/src/components/analytics/screener-grid.tsx`

Cosmic-themed screener dashboard showing:
- **OI Spurts table** -- strike, CE OI, PE OI, total OI, % of max (sorted by total OI desc)
- **PCR gauge** -- radial gauge, bullish (<0.7) / neutral (0.7-1.3) / bearish (>1.3) color coding
- **IV Rank** -- percentage bar with percentile color (low=green, mid=yellow, high=red)
- **Max Pain** -- strike price display with spot comparison
- **Market Regime** -- badge from regime detector (Phase 4)

TanStack Query: `useQuery` with `refetchInterval: 30_000` (30s auto-refresh per spec)

- [ ] **Step 1: Implement screener grid component**

---

## Task 17: IV Surface Component

**Files:**
- Create: `apps/nova/src/components/analytics/iv-surface.tsx`

Interactive 3D IV surface using Plotly.js:
- X-axis: strike price
- Y-axis: days to expiry
- Z-axis: implied volatility (%)
- Colorscale: Viridis (matching old code)
- Toggle between 3D surface and 2D IV smile view
- Expiry selector: multi-select for surface, single for smile
- Dark theme matching cosmic palette

Uses `react-plotly.js` (lazy-loaded to avoid bundle bloat):
```tsx
const Plot = React.lazy(() => import("react-plotly.js"));
```

TanStack Query: `useQuery` for IV surface/smile data, `staleTime: 60_000` (matches Redis cache TTL)

- [ ] **Step 1: Implement IV surface component**

---

## Task 18: Payoff Diagram Component

**Files:**
- Create: `apps/nova/src/components/analytics/payoff-diagram.tsx`

Interactive multi-leg payoff builder:
- **Leg editor**: add/remove legs, each with strike, type (CE/PE), action (BUY/SELL), premium, lots
- **Quick templates**: buttons for Straddle, Strangle, Iron Condor, Bull Spread (auto-fill legs)
- **Payoff chart** (Recharts): P&L line with green fill above zero, red below
- **Breakeven markers**: vertical dashed lines with labels
- **Current spot marker**: orange vertical line
- **Stats bar**: max profit, max loss, breakevens
- **Lot size selector**: NIFTY (75), BANKNIFTY (30), FINNIFTY (65), MIDCPNIFTY (120)

TanStack Query: `useMutation` for POST /api/analytics/payoff (recompute on any leg change, debounced 300ms)

- [ ] **Step 1: Implement payoff diagram component**

---

## Task 19: Portfolio Greeks Component

**Files:**
- Create: `apps/nova/src/components/analytics/portfolio-greeks.tsx`

Portfolio risk analytics dashboard:
- **Greeks summary cards**: delta, gamma, theta, vega -- each with number + spark visualization
- **Per-position breakdown table**: symbol, strike, type, qty, delta, gamma, theta, vega, IV
- **VaR display**: 1-day and 5-day VaR (95%) in INR
- **Theta decay chart** (Recharts): projected theta over 5 days
- **Scenario P&L heatmap**: spot move % (rows) x IV change (columns), green/red color scale

TanStack Query: `useQuery` for risk summary, `refetchInterval: 30_000`

- [ ] **Step 1: Implement portfolio Greeks component**

---

## Task 20: P&L Heatmap Component

**Files:**
- Create: `apps/nova/src/components/analytics/pnl-heatmap.tsx`

Scenario analysis heatmap (used by portfolio Greeks component):
- Rows: spot price moves (-3% to +3% in 1% steps)
- Columns: IV changes (-10% to +10% in 5% steps)
- Cells: P&L in INR, colored green (profit) to red (loss) on gradient scale
- Hover tooltip: exact P&L, spot price, IV change
- Cosmic dark theme with glassmorphism cell styling

- [ ] **Step 1: Implement P&L heatmap component**

---

## Task 21: Regime Gauge Component

**Files:**
- Create: `apps/nova/src/components/analytics/regime-gauge.tsx`

Note: The regime detector was built in Phase 4 (Task 6). This component just visualizes its output.

Three radial gauges in a row:
- **VIX gauge**: 0-50 range, zones (low <15 green, mid 15-25 yellow, high >25 red)
- **ADX gauge**: 0-60 range, zones (weak <20 dim, moderate 20-40 yellow, strong >40 cyan)
- **PCR gauge**: 0-2 range, zones (bullish <0.7 green, neutral 0.7-1.3 white, bearish >1.3 red)
- **Regime badge**: below gauges, large text with color (e.g. "RANGEBOUND" in yellow)
- **Suggested strategies**: list of strategy names suited for current regime

Data source: `GET /api/strategies/regime` (existing Phase 4 endpoint)

- [ ] **Step 1: Implement regime gauge component**

---

## Task 22: Analytics Page

**Files:**
- Modify: `apps/nova/src/app/analytics.tsx`

Replace the placeholder with the full tabbed analytics page:
- **Tab bar**: Screener | IV Surface | Payoff Builder | Portfolio Greeks | Market Regime
- Symbol selector (NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY) at top-right, shared across tabs
- Each tab lazy-renders its component (code-split for performance)
- Cosmic tab styling with aurora underline on active tab
- URL state: store active tab in search params (`?tab=screener`) via TanStack Router

Layout per tab:
- **Screener**: ScreenerGrid (full width)
- **IV Surface**: IVSurface (full width, tall for 3D view)
- **Payoff Builder**: PayoffDiagram (full width)
- **Portfolio Greeks**: PortfolioGreeks top, PnLHeatmap bottom
- **Market Regime**: RegimeGauge centered

- [ ] **Step 1: Build complete analytics page with 5 tabs**

---

## Task 23: Backtest Form Component

**Files:**
- Create: `apps/nova/src/components/backtest/backtest-form.tsx`

Backtest configuration form using React Hook Form + Zod:
- **Strategy selector**: dropdown of available strategies (from strategy store -- Phase 4)
- **Symbol selector**: NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY
- **Date range picker**: from_date and to_date (default last 3 months)
- **Lot size**: auto-filled from symbol, editable
- **Strategy-specific parameters**: dynamic form based on selected strategy config schema
- **Run button**: POST /api/backtest/run, adds job to backtest store
- **Running indicator**: shows active backtest count with progress bars

Zod schema validates:
- from_date < to_date
- Date range max 2 years
- from_date not in future
- Strategy ID must be valid

- [ ] **Step 1: Implement backtest form component**

---

## Task 24: Backtest Results Component

**Files:**
- Create: `apps/nova/src/components/backtest/backtest-results.tsx`

Results dashboard shown after backtest completes:
- **Stats cards row**: Total P&L, Win Rate, Sharpe, Max Drawdown, Profit Factor, Total Trades
- **Equity curve** (Recharts AreaChart): time on X, equity on Y, green fill above initial, red below
- **Drawdown chart** (Recharts AreaChart): drawdown % over time, red fill
- **Trade log table**: sortable/filterable table of all trades (entry time, exit time, symbol, side, qty, entry price, exit price, P&L, P&L %)
- **Progress bar**: shown while backtest is running (polls progress every 2s)
- **Error display**: shown if backtest failed

TanStack Query:
- `useQuery` for backtest result, `refetchInterval: 2000` while status is "queued" | "running"
- Stop polling when status is "complete" or "failed"

- [ ] **Step 1: Implement backtest results component**

---

## Task 25: Backtest Compare Component

**Files:**
- Create: `apps/nova/src/components/backtest/backtest-compare.tsx`

Side-by-side comparison of 2-4 backtest runs:
- **Selection**: checkboxes on run list, max 4 selected
- **Overlay equity curves**: all selected runs on same Recharts chart, different colors
- **Stats comparison table**: rows = metrics (Sharpe, drawdown, etc.), columns = runs
- **Highlight best/worst**: green highlight on best metric per row, red on worst

- [ ] **Step 1: Implement backtest compare component**

---

## Task 26: Backtest Lab Page

**Files:**
- Modify: `apps/nova/src/app/backtest.tsx`

Replace the placeholder with the full backtest lab page:
- **Left panel** (1/3 width): BacktestForm + recent runs list with selection checkboxes
- **Right panel** (2/3 width): BacktestResults (for latest/selected run) or BacktestCompare (when 2+ selected)
- **Recent runs list**: shows last 20 runs with strategy, dates, status badge, P&L
- Clicking a run shows its results in the right panel
- Cosmic styling: progress bars with aurora gradient, stat cards with glassmorphism

- [ ] **Step 1: Build complete backtest lab page**

---

## Task 27: Add TypeScript Types for New Analytics/Backtest Models

**Files:**
- Modify: `apps/nova/src/lib/types.ts`

The existing types.ts already has some analytics types (ScreenerSignal, MarketRegime, IVSurfacePoint, BacktestRequest, BacktestResult). Add or update:

- `PayoffLeg` -- strike, type, action, premium, lots
- `PayoffRequest` / `PayoffResponse` -- legs, lot_size, spots, payoffs, breakevens, max_profit, max_loss
- `OISpurtRow` -- strike, ce_oi, pe_oi, total_oi, oi_pct_of_max
- `OISpurtsResponse` -- rows, underlying, expiry
- `PCRResponse` -- pcr, total_ce_oi, total_pe_oi
- `IVRankResponse` -- iv_rank, current_iv, historical_low, historical_high
- `MaxPainResponse` -- max_pain_strike, underlying, expiry
- `ScreenerSnapshotResponse` -- oi_spurts, pcr, iv_rank, max_pain, regime, timestamp
- `IVSmileResponse` -- underlying, expiry_date, dte, strikes, ce_ivs, pe_ivs
- `PortfolioGreeksResponse` -- total, positions (per-leg)
- `VaRResponse` -- var_1day_inr, var_5day_inr, confidence, net_delta, net_gamma
- `ScenarioPoint` -- spot_move_pct, iv_change, new_spot, portfolio_value, pnl
- `ThetaDecayPoint` -- day, date, theta, cumulative_theta, portfolio_value
- `RiskSummaryResponse` -- full risk report shape
- `BacktestStats` -- all metrics
- `BacktestTrade` -- entry_time, exit_time, symbol, side, qty, prices, pnl
- `EquityCurvePoint` -- date, equity
- `BacktestListItem` -- summary for runs list

- [ ] **Step 1: Add/update TypeScript types**

---

## Task 28: Run Tests

- [ ] **Step 1: Run all backend tests**

```bash
cd api && python -m pytest tests/api/test_greeks.py tests/api/test_iv_surface.py tests/api/test_screener.py tests/api/test_payoff.py tests/api/test_portfolio.py tests/api/test_backtest.py tests/api/test_analytics_endpoints.py -v
```

Target: 80%+ coverage on all analytics services, 100% on Greeks (critical path -- wrong Greeks = wrong trades).

- [ ] **Step 2: Verify frontend builds**

```bash
cd apps/nova && npm run build
```

- [ ] **Step 3: Manual integration check**

Start the full stack and verify:
1. Analytics page loads with all 5 tabs
2. Screener tab auto-refreshes every 30s
3. IV surface renders 3D plot with real data (via VPN to OpenAlgo)
4. Payoff builder computes correctly for a straddle
5. Portfolio Greeks show data for open positions
6. Backtest form submits and shows progress
7. Backtest results display equity curve and stats
