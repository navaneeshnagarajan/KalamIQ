# KalamIQ DEVLOG

## 2026-06-26 14:27 IST | Nitro | Codex | Agent tooling cleanup and generated route tree normalization

- Added project-local GitNexus skill documentation and a Codex verification reminder hook so agent workflows are versioned with the repo.
- Kept Playwright MCP snapshots and temporary Nova screenshots out of Git by ignoring local visual-QA scratch output.
- Preserved the generated TanStack route tree after frontend tooling normalized formatting.
- Verification: `npm run build` in `apps/nova/` passed; Vite reported existing bundle-size/dynamic-import warnings.

## 2026-03-31 00:30 IST | Mac | Claude Code | Critical F&O trading fixes — correct NSE symbols, option chain, backtest simulation

**FIX 1 — NSE option symbol format (show-stopper)**
- `api/services/broker/symbols.py` fully rewritten: added `get_atm_strike(spot, symbol)`, `get_current_weekly_expiry()`, `get_current_monthly_expiry()`, `_next_thursday()`, `_last_thursday_of_month()`, `WEEKLY_EXPIRY_SYMBOLS`, `MONTH_CODES`, updated `build_option_symbol()` to accept `(underlying, strike, option_type, expiry, weekly)` — generates correct `NIFTY28MAR2624800CE` format
- `api/services/strategies/base.py`: `get_atm_strike()` now delegates to `symbols.get_atm_strike(spot, symbol)` for all intervals (NIFTY=50, BANKNIFTY=100, FINNIFTY=50, SENSEX=100, MIDCPNIFTY=25); added `build_symbol(strike, opt_type, weekly)` method using `build_option_symbol`
- `api/services/strategies/straddle.py`: removed `_fallback_symbol()`; `_sell_straddle()` uses `self.build_symbol(strike, "CE/PE")`
- `api/services/strategies/strangle.py`: removed `_fallback_symbol()`; `_sell_strangle()` uses `self.build_symbol()`; `_reenter_leg_further_otm()` uses `get_strike_interval()` instead of hardcoded values
- `api/services/strategies/orb_scalp.py`: removed `_fallback_symbol()`; `_enter_breakout()` uses `self.build_symbol()`

**FIX 2 — Option chain fetcher**
- Created `api/services/broker/option_chain.py`: `fetch_option_chain()` tries OpenAlgo `/api/v1/optionchain` first, falls back to jugaad-data NSE public chain; `find_atm_strike()`, `find_otm_strikes()`, `find_highest_oi_strikes()` helpers; all graceful fallbacks with logging

**FIX 3 — Strangle uses OI-based strike selection**
- `strangle._sell_strangle()` now calls `fetch_option_chain()` + `find_highest_oi_strikes()` when live chain is available; falls back to fixed offsets silently

**FIX 4 — jugaad-data in requirements.txt**
- Added `jugaad-data>=0.14` to `api/requirements.txt`

**FIX 5 — Backtest engine strategy-aware simulation**
- `api/services/backtest/engine.py`: `_simulate_session()` now dispatches on `strategy_id`: straddle/strangle simulate theta-decay seller (profit on range-bound days, loss on trending days), orb_scalp simulates breakout buyer (profit on momentum days, loss on choppy days), default keeps buy-open/sell-close equity simulation
- All changes ruff-clean, 364/364 tests passing

## 2026-03-30 23:55 IST | Mac | Claude Code | Phase 9 tests + audits

- Added 7 Phase 9 tests (kill switch config, WS reader lifecycle, Telegram wiring)
- Total: 364 tests passing
- Running code review + accessibility audit in background
- Preparing commit for Phase 9

## 2026-03-30 23:45 IST | Mac | Claude Code | Phase 9C backend — Telegram alerts, kill switch, OpenAlgo WS reader

Three wire-up tasks connecting existing infrastructure.

**Task 1 — Telegram alerts in strategy manager** (`api/services/strategies/manager.py`):
- `_start_inner()`: fires `_tg_strategy_started()` after task is launched
- `stop()`: fires `_tg_strategy_stopped(strategy_id, pnl, trades)` after task completes
- `_run_strategy()` exception handler: fires `_tg_error_alert(strategy_id, error_msg)` on crash
- All three are `asyncio.create_task()` fire-and-forget; wrapped in try/except with `tg.enabled` guard
- Three private helpers: `_tg_strategy_started`, `_tg_strategy_stopped`, `_tg_error_alert`

**Task 2 — Auto kill switch PnL monitor** (`api/services/strategies/manager.py` + `api/core/config.py`):
- New `_monitor_daily_pnl()` background task: sleeps 30s, sums PnL across all running strategies
- If `kill_switch_enabled=True` and `total_pnl < -threshold`: calls `shutdown()` + Telegram alert + breaks loop
- Fast path: skips threshold check when `kill_switch_enabled=False` (default)
- Task started in `initialize()`, cancelled in `shutdown()` before stopping strategies
- Two new settings fields: `kill_switch_enabled: bool = False`, `kill_switch_loss_inr: float = 50000.0`

**Task 3 — OpenAlgo WebSocket reader** (new file `api/services/broker/ws_reader.py`):
- `OpenAlgoWSReader` class: connects to `ws://{openalgo_host}/ws/v1/marketdata?apikey={key}`
- Sends subscribe message with symbols list (`["NIFTY", "BANKNIFTY"]` default)
- Parses JSON ticks, calls `MarketDataProxy.publish_tick()` for throttle + Redis fan-out
- Auto-reconnect loop with exponential backoff (1s, 2s, 4s... max 30s)
- Graceful `websockets` import guard: warns and sleeps 60s if library missing
- `start_ws_reader()` / `stop_ws_reader()` singleton lifecycle functions
- Wired into `api/main.py` lifespan: start after Redis, stop before Redis shutdown
- No-op if `openalgo_api_key` is not set

**Lint:** ruff — all checks passed.
**Tests:** 357 passed, 0 failed, 0 regressions.

## 2026-03-30 23:15 IST | Mac | Claude Code | Phase 8B backend — MiroFish Multi-Agent Market Simulation

Built all Phase 8B backend files for the MiroFish simulation engine.

**Files created:**
- `api/models/simulation.py` — Pydantic models: `AgentPersona`, `SimulationStatus`, `AgentAction`, `SimulationConfig`, `SimulationRunRequest`, `ScenarioInjectRequest`, `AgentState`, `ConsensusPrediction`, `AgentTradeRecord`, `SimulationRunResponse`, `SimulationListResponse`, `SimulationAgentsResponse`, `SimulationPredictionsResponse`, `SimulationReportResponse`.
- `api/services/ai/simulation_log.py` — SQLite CRUD layer following experiment_log.py pattern exactly. Methods: `create_agents_bulk`, `update_agent`, `get_agents`, `record_trade`, `get_trades`, `create_run`, `update_run_status`, `get_run`, `list_runs`, `delete_run`, `verify_run_ownership` (raises HTTP 404 on mismatch).
- `api/services/ai/scenarios.py` — Market scenario engine. 9 predefined Indian F&O scenarios (rbi_rate_cut, rbi_rate_hike, fii_outflow, fii_inflow, earnings_beat, earnings_miss, vix_spike, global_selloff, rupee_crash). `create_custom_scenario(text, severity)` for freetext + `apply_scenario_to_state` with linear decay + `build_scenario_prompt` for agent prompts.
- `api/services/ai/market_sim.py` — Core simulation engine. `PERSONA_CONFIGS` + `AGENT_NAMES` dicts for 5 personas. `AgentPersonality` + `SimulationAgent` dataclasses with position tracking, `apply_rule_based_decision` fallback, `build_decision_prompt`. `SimulatedOrderBook` with weighted pressure price formula and `compute_consensus`. `create_agent_pool(config)` factory. `_llm_decide(prompt, system, provider)` async LLM helper with JSON parse + regex extraction. `MarketSimulation.run()` main loop: per-tick gather of agent decisions (LLM+fallback), order book price computation, PnL + accuracy updates, DuckDB async writes via asyncio.to_thread, Redis stop/progress/scenario-inject support.
- `api/services/ai/report_agent.py` — Claude-powered report generator. Builds structured system+user prompts grouping agents by persona, summarising price path, bull/bear/minority reasoning. 8-section Markdown report format. Falls back to `_template_report()` when Claude unavailable. Returns `(report_markdown, provider_used)`.
- `api/routers/simulation.py` — 9 REST endpoints following optimize.py pattern exactly: `_bg_tasks` set + `_active_simulations` registry + `_verify_run_ownership`. POST /run (rate limit 2), GET /runs, GET /{id}, GET /{id}/agents (live + SQLite fallback), GET /{id}/predictions, POST /{id}/inject (live scenario injection), POST /{id}/stop (Redis signal), DELETE /{id}, GET /{id}/report (cached + on-demand generation via Claude).

**Files modified:**
- `api/core/database.py` — Added 3 simulation tables to `init_db()`: `simulation_runs`, `simulation_agents`, `simulation_agent_trades` with indexes. Added `init_duckdb_simulation_table()` function for DuckDB `simulation_results` tick-level table.
- `api/main.py` — Phase 8B DuckDB init in lifespan startup. `simulation.router` included in `create_app()`. Simulation `_bg_tasks` cleanup in lifespan shutdown.

**Architecture decisions:**
- Agents are plain dataclass objects (not coroutines) — asyncio.gather batches all LLM calls per tick
- Price formula: `new_price = price * (1 + net_pressure * vol_mult * 0.001)` where weight = lots * confidence * accuracy
- LLM provider: lmstudio for per-agent decisions (fast, free, 50+ concurrent calls), Claude for final report
- Rule-based fallback activates automatically per persona when LLM unavailable
- Scenario injection works mid-simulation via `_active_simulations` registry + linear decay model
- DuckDB writes are async via `asyncio.to_thread` to never block the event loop
- Redis keys: `simulation:stop:{id}`, `simulation:progress:{id}` (mirrors optimize.py pattern)

**Tests:** 305 existing tests pass, zero regressions.

## 2026-03-30 22:10 IST | Mac | Claude Code | Phase 8B frontend — Market Simulation dashboard

Built all Phase 8B frontend files for the Market Simulation feature (MiroFish simulation UI).

**Files created:**
- `apps/nova/src/stores/simulation-store.ts` — Zustand persisted store: `activeRun`, `viewedRunId`, `formDefaults` (symbol, marketDate, agentCount, ticksPerRun, scenarioText). Follows optimize-store.ts pattern exactly. Persists `formDefaults` to localStorage under `kalamiq-simulation`.
- `apps/nova/src/app/simulation.tsx` — Main simulation dashboard page with two-panel layout matching optimize.tsx. Components (all inline): `SimRunListItem` (run list with status badges, consensus direction), `AgentCard` (persona icon+color, position, PnL, confidence, accuracy, last reasoning), `AgentsPanel` (persona summary bar + agent grid with 2s live polling), `ConsensusCard` (direction banner, bull/bear/neutral bar, argument cards with colored left border), `ActivityFeed` (scrollable last-50 trades feed with tick/name/action/price/confidence/reasoning), `ReportPanel` (markdown renderer with h1/h2/ul/p handling + Generate/Regenerate button), `ScenarioInjector` (dropdown + custom text + severity slider + Inject button, shown only while running).

**Files modified:**
- `apps/nova/src/lib/types.ts` — Appended Phase 8B simulation types: `SimulationStatus`, `AgentPersona`, `AgentActionType`, `SimulationConfig`, `SimulationRunRequest`, `AgentState`, `ConsensusPrediction`, `AgentTradeRecord`, `SimulationRun`, `SimulationListResponse`, `SimulationAgentsResponse`, `SimulationPredictionsResponse`, `SimulationReportResponse`.
- `apps/nova/src/components/layout/sidebar.tsx` — Added `Radar` to lucide-react import. Added `{ to: "/simulation", icon: Radar, label: "Simulation" }` nav item between Optimizer and Analytics.
- `apps/nova/src/routeTree.gen.ts` — Added `SimulationRouteImport` import, `SimulationRoute` constant, `/simulation` entry in all 4 interfaces (FileRoutesByFullPath, FileRoutesByTo, FileRoutesById, FileRouteTypes fullPaths/to/id unions), `SimulationRoute` in `RootRouteChildren` interface and `rootRouteChildren` object, `/simulation` FileRoutesByPath module declaration.

**Design decisions:**
- Polling: 2s refetchInterval on agents, predictions, and run detail while status is running/pending; 5s for run list
- API paths: `/simulation/runs`, `/simulation/{id}`, `/simulation/{id}/agents`, `/simulation/{id}/predictions`, `/simulation/{id}/report`, `/simulation/{id}/stop`, `/simulation/{id}/inject` (all no /api/ prefix — api-client prepends it)
- Persona colors: FII=text-nova-purple, DII=text-nova-cyan, RETAIL=text-amber-400, ALGO=text-emerald-400, MM=text-moonlight
- Status styles: pending=moonlight, running=nova-cyan, completed=profit, stopped=amber-400, failed=loss (same as optimize.tsx)
- INR formatting: `"₹" + val.toLocaleString("en-IN")` throughout
- TypeScript: `npx tsc --noEmit` passes with zero errors

## 2026-03-30 21:10 IST | Mac | Claude Code | Phase 8A backend — Autoresearch Strategy Optimizer

Built all Phase 8A backend files for the Autoresearch Strategy Optimizer.

**Files created:**
- `api/models/optimize.py` — Pydantic models: `MutationMode`, `OptimizeStatus`, `OptimizationObjective`, `ParameterBound`, `ParameterSpace`, `OptimizeRunRequest`, `ExperimentResponse`, `OptimizeRunResponse`, `OptimizeListResponse`, `OptimizeExperimentsResponse`
- `api/services/ai/experiment_log.py` — `ExperimentLog` class: SQLite persistence for runs + experiments, DuckDB write for analytical queries. Static methods for run-level CRUD, instance methods for experiment-level ops.
- `api/services/ai/auto_optimize.py` — Core optimizer engine: `parse_program_rules()` (regex NLP parser for maximize/minimize/constraint/param-range directives), `compute_score()` (multi-objective weighted scorer with constraint penalties), `generate_random_mutations()`, `generate_grid_mutations()`, `generate_llm_mutations()` (LLM-guided with fallback to random), `StrategyOptimizer` class (async loop: baseline -> iterate -> converge).
- `api/routers/optimize.py` — REST router at `/api/optimize`: `POST /run`, `GET /runs`, `GET /{id}`, `GET /{id}/experiments`, `POST /{id}/stop`, `DELETE /{id}`. All auth-protected via `get_current_user`.

**Files modified:**
- `api/core/database.py` — Added `optimization_runs` + `optimization_experiments` tables (with indexes) inside `init_db()`. Added `init_duckdb_optimize_table()` function for DuckDB `optimization_results` table.
- `api/main.py` — Added `init_duckdb_optimize_table` call in `lifespan()` after backtest DuckDB init. Added `optimize.router` include in `create_app()` after Phase 7 settings router.

**Optimizer design:**
- Iteration 0 always runs baseline config; subsequent iterations generate batches of `concurrency` mutations
- Convergence check: stops after `CONVERGENCE_PATIENCE=10` iterations without score improvement
- Redis stop signal: `optimize:stop:{run_id}` key checked each iteration
- Redis progress: `optimize:progress:{run_id}` JSON updated each iteration
- LLM mutations: sends top-10 experiments table to LLM router, parses JSON suggestions, clamps to bounds, falls back to random if LLM unavailable
- All experiment failures are isolated (don't crash the run)

**Import check:** all new modules import cleanly. AST parse of main.py passes.

## 2026-03-30 20:25 IST | Mac | Claude Code | Phase 8A frontend — Strategy Optimizer page

Built all Phase 8A frontend files for the Strategy Optimizer feature:

**Files created:**
- `apps/nova/src/stores/optimize-store.ts` — Zustand persist store (activeRun, viewedRunId, formDefaults) mirroring backtest-store.ts pattern
- `apps/nova/src/app/optimize.tsx` — Full optimizer page with TanStack Router file-based route `/optimize`

**Files modified:**
- `apps/nova/src/lib/types.ts` — Added Phase 8A types: `OptimizeStatus`, `MutationMode`, `OptimizeRunRequest`, `OptimizeRun`, `OptimizeExperiment`, `OptimizeListResponse`, `OptimizeExperimentsResponse`
- `apps/nova/src/components/layout/sidebar.tsx` — Added `Zap` import and Optimizer nav item between Backtest and Analytics

**Optimizer page features:**
- Two-panel layout: left (w-96) has program textarea editor + config form + run list; right has results
- Program editor: free-text NLP optimization spec (textarea, monospace font)
- Config form: strategy picker, symbol, date range, mutation mode (random/grid/llm), max iterations
- Run/Stop buttons with loading states via TanStack Query mutations
- Run list with status badges (pending/running/converged/stopped/failed), experiment count, best score
- Experiments tab: sortable table (iteration, score, sharpe, drawdown, win rate, PnL, mutation source, status), polls every 5s
- Best Config tab: baseline vs best param diff view with changed params highlighted in nova-cyan
- Cosmic theme throughout: cosmic-card, nova-purple accent (optimizer), nova-cyan accent (data), all color tokens consistent

**TypeScript:** `npx tsc --noEmit` passes with zero errors.

API paths use `/optimize/...` (no `/api/` prefix — api-client prepends BASE=/api automatically).
