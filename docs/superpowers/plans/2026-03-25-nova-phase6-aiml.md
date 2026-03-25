# KalamIQ Nova -- Phase 6: AI/ML & RAG Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Use all available skills: @fastapi-microservices-development, @python-testing, @react-tanstack-senior, @tailwind-v4-shadcn, @zustand-patterns, @animation-designer, @redis-best-practices. Dispatch subagents for independent tasks. Use voltagent-lang:typescript-pro for frontend, voltagent-lang:python-pro for backend.

**Goal:** Migrate all 5 Zeptiq AI/ML modules (features, LightGBM, Chronos, FinRL, RAG) into the Nova async architecture, build REST endpoints for signal/forecast/action queries, implement lazy model loading with Redis-cached predictions, create the RAG pipeline for trading knowledge retrieval, add AI overlay components on charts (predicted levels, signal markers, forecast bands), wire the existing Phase 3 AI tool placeholders (`get_lgbm_signal`, `get_forecast`, `get_rl_action`) to real service implementations, and build the auto-router enhancement (spec M1: train against real usage data).

**Architecture:** Phase 5 established the analytics and backtest services with async patterns, Redis caching, and ARQ background jobs. Phase 6 adds: async AI service wrappers around CPU-bound ML inference (using `asyncio.to_thread` for thread pool offloading), lazy model loading (models loaded on first request, not at startup -- critical for memory on Mac M4 16GB), Redis caching for predictions (5min TTL for signals, 1min for forecasts), a ChromaDB-backed RAG pipeline using LlamaIndex for trading knowledge retrieval (strategy docs, SEBI rules, market commentary), and frontend AI overlay components on TradingView Lightweight Charts (predicted price levels, signal arrows, forecast confidence bands).

**Key design decisions:**
- **Lazy loading everywhere** -- LightGBM (small, ~1MB), Chronos-Bolt tiny (8M params per spec m2), and PPO models are loaded on first call. This avoids blocking FastAPI startup and keeps memory low until needed.
- **Thread pool for inference** -- All ML inference is CPU-bound (pandas, numpy, torch). Wrap in `asyncio.to_thread()` so the event loop stays responsive.
- **Redis prediction cache** -- Signal and forecast results cached with short TTL (5min for signals, 1min for forecasts) because models run on the same input data during a candle window.
- **RAG uses LM Studio** -- Embeddings and retrieval use the local LM Studio (OpenAI-compatible) endpoint, not Ollama (the old code used Ollama). This aligns with the Nova architecture's existing LM Studio integration.
- **Feature engineering reuses broker data** -- The feature pipeline takes OHLCV + options data fetched via the Phase 2 `OpenAlgoBroker` (async httpx), not the old synchronous openalgo SDK.

**Tech Stack (additions to Phase 5):** LightGBM (already installed), scikit-learn (already installed), stable-baselines3 + gymnasium (RL), torch + transformers (Chronos/TTM -- already installed on all machines), chronos-forecasting (Chronos-Bolt), llama-index-core + llama-index-vector-stores-chroma + llama-index-llms-openai-like + llama-index-embeddings-openai (RAG with OpenAI-compatible LM Studio), chromadb (vector store)

**Spec:** `docs/superpowers/specs/2026-03-25-kalamiq-nova-rewrite-design.md` (Section 5: AI Tools, Section 10: Background Jobs, Section 13 Phase 6, Section 16: m2 Chronos-Bolt tiny)

**Depends on:** Phase 2 complete (broker service, market data endpoints), Phase 3 complete (AI chat, tool execution pipeline), Phase 5 complete (analytics services for feature data)

**Old code reference:** `git show backup/pre-nova-rewrite:zeptiq/<file>.py` -- AI/ML modules preserved at git tag

---

## File Map

### Backend (`api/`)

| File | Responsibility |
|------|---------------|
| `api/services/ai/__init__.py` | Package init, exports (already exists as empty) |
| `api/services/ai/features.py` | Async feature engineering pipeline (port of zeptiq/features.py, 149 lines) |
| `api/services/ai/lgbm_signal.py` | Async LightGBM signal service with lazy loading (port of zeptiq/lgbm_signal.py, 118 lines) |
| `api/services/ai/chronos.py` | Async Chronos/TTM forecasting with lazy loading (port of zeptiq/chronos_forecast.py, 276 lines) |
| `api/services/ai/finrl_agent.py` | Async RL position manager with lazy loading (port of zeptiq/finrl_agent.py, 328 lines) |
| `api/services/ai/rag.py` | RAG pipeline using LlamaIndex + ChromaDB + LM Studio (port of zeptiq/rag_pipeline.py, 147 lines) |
| `api/models/ai.py` | Pydantic schemas: signal, forecast, RL action, RAG, feature requests/responses |
| `api/routers/ai.py` | GET/POST /api/ai/* -- signal, forecast, rl-action, rag query, features |
| `tests/api/test_features.py` | Feature engineering unit tests |
| `tests/api/test_lgbm_signal.py` | LightGBM signal service unit tests |
| `tests/api/test_chronos.py` | Chronos forecasting service unit tests |
| `tests/api/test_finrl.py` | FinRL agent service unit tests |
| `tests/api/test_rag.py` | RAG pipeline unit tests |
| `tests/api/test_ai_endpoints.py` | AI router integration tests |

### Frontend (`apps/nova/src/`)

| File | Responsibility |
|------|---------------|
| `stores/ai-store.ts` | AI signal/forecast/RL state, overlay visibility toggles, RAG query state |
| `components/charts/ai-overlay.tsx` | AI predicted levels (purple dashed lines), forecast bands, signal arrows on chart |
| `components/ai/signal-card.tsx` | LightGBM signal display: direction, probability bar, top features |
| `components/ai/forecast-card.tsx` | Chronos forecast: mean/high/low with mini sparkline |
| `components/ai/rl-action-card.tsx` | RL agent recommendation: action name, confidence, reasoning |
| `components/ai/rag-results.tsx` | RAG retrieved context display in chat (expandable sources) |
| `lib/types.ts` | Add AI/ML TypeScript types |

---

## Task 0: Create package init and add dependencies

- [ ] **Step 1: Initialize the AI service package**

The `api/services/ai/` directory already exists (empty from Phase 1 scaffold). Create the `__init__.py`.

```bash
touch api/services/ai/__init__.py
```

- [ ] **Step 2: Add AI/ML dependencies to requirements.txt**

Append to `api/requirements.txt`:

```
# AI/ML (Phase 6)
lightgbm>=4.5.0
scikit-learn>=1.6.0
stable-baselines3>=2.4.0
gymnasium>=1.1.0
chronos-forecasting>=1.4.0

# RAG (Phase 6)
llama-index-core>=0.12.0
llama-index-vector-stores-chroma>=0.4.0
llama-index-llms-openai-like>=0.3.0
llama-index-embeddings-openai>=0.3.0
chromadb>=1.0.0
```

Note: `torch`, `transformers`, `numpy`, `pandas`, `joblib` are already installed on all machines. Do NOT pin torch -- it varies by platform (CUDA on Nitro, Metal/MLX on Mac, ROCm on Ubuntu).

- [ ] **Step 3: Add AI config settings**

Add to `api/core/config.py` Settings class:

```python
# AI/ML (Phase 6)
lgbm_model_path: str = "./data/models/lgbm_signal.txt"
chronos_backend: str = "ibm_ttm"  # "ibm_ttm" or "chronos"
chronos_model: str = ""  # empty = use default per backend
chronos_device: str = "cpu"  # "cpu", "cuda", "mps"
chronos_context_length: int = 64
chronos_prediction_length: int = 12
finrl_model_path: str = "./data/models/finrl_ppo"
ai_cache_ttl_signal: int = 300  # 5 minutes
ai_cache_ttl_forecast: int = 60  # 1 minute
ai_cache_ttl_rl: int = 60  # 1 minute
```

---

## Task 1: AI/ML Pydantic Models

**Files:**
- Create: `api/models/ai.py`

AI models define the API contract for all AI/ML endpoints. These replace the untyped returns from the old zeptiq code.

- [ ] **Step 1: Create AI models**

Models needed:

**Feature Engineering:**
- `FeatureRequest` -- symbol (str), timeframe (str, default "5m"), lookback_bars (int, default 300)
- `FeatureResponse` -- symbol, timeframe, feature_count (int), features (dict[str, float] -- latest bar's features), timestamp (str)

**LightGBM Signal:**
- `SignalRequest` -- symbol (str), timeframe (str, default "5m")
- `SignalResponse` -- symbol, direction ("BULLISH" | "BEARISH" | "NEUTRAL"), probability (float 0-1), confidence ("HIGH" | "MEDIUM" | "LOW"), top_features (list of FeatureImportance), timestamp (str), cached (bool)
- `FeatureImportance` -- name (str), importance (float), value (float)

**Chronos Forecast:**
- `ForecastRequest` -- symbol (str), timeframe (str, default "5m"), horizon (int, default 12), backend (str, optional -- "ibm_ttm" | "chronos"), num_samples (int, default 20)
- `ForecastResponse` -- symbol, timeframe, horizon, backend_used (str), mean (list[float]), low (list[float]), high (list[float]), current_price (float), timestamp (str), cached (bool)

**FinRL Agent:**
- `RLStateRequest` -- delta (float), gamma (float), vega (float), theta (float), unrealised_pnl (float), dte (float), iv (float), vix (float)
- `RLActionResponse` -- action (int 0-5), action_name (str -- HOLD/ADD_POSITION/REDUCE_POSITION/ROLL/HEDGE_DELTA/CLOSE_ALL), confidence (float 0-1), state_summary (dict), timestamp (str)
- `RLSymbolRequest` -- symbol (str) -- convenience endpoint that auto-constructs state from live positions/Greeks
- Note: action enum values match old code -- ACTION_HOLD=0, ACTION_ADD=1, ACTION_REDUCE=2, ACTION_ROLL=3, ACTION_HEDGE_DELTA=4, ACTION_CLOSE=5

**RAG:**
- `RAGQueryRequest` -- query (str), top_k (int, default 4), collection (str, default "kalamiq_knowledge")
- `RAGQueryResponse` -- answer (str), sources (list of RAGSource), query_time_ms (float)
- `RAGSource` -- text (str), metadata (dict), score (float)
- `RAGIngestRequest` -- directory_path (str, optional), text (str, optional), metadata (dict, optional), extensions (list[str], default [".md", ".txt"])
- `RAGIngestResponse` -- documents_indexed (int), collection (str), message (str)

**AI Overlay (for chart rendering):**
- `AIOverlayRequest` -- symbol (str), timeframe (str, default "5m")
- `AIOverlayResponse` -- signal (SignalResponse, optional), forecast (ForecastResponse, optional), predicted_levels (list of PredictedLevel), timestamp (str)
- `PredictedLevel` -- price (float), label (str -- "support", "resistance", "target"), confidence (float), source (str -- "lgbm", "chronos", "ensemble")

---

## Task 2: Async Feature Engineering Service

**Files:**
- Create: `api/services/ai/features.py`
- Create: `tests/api/test_features.py` (TDD)

Port `zeptiq/features.py` (149 lines) to async. The feature computation is entirely CPU-bound (pandas/numpy). Key changes from old code:

1. Make the main `process()` method callable from async context via `asyncio.to_thread()`
2. Accept OHLCV data from the Phase 2 broker service or DuckDB -- not fetched internally
3. Add input validation -- require minimum 200 bars for reliable feature computation (SMA_200 needs 200 bars)
4. Return both the full DataFrame (for model training) and the latest bar's features (for live prediction)

Core functions to port (all stay sync internally -- CPU-bound):
- `_compute_price_features(df) -> pd.DataFrame` -- returns, SMAs, EMAs, Bollinger %B, high/low distance (14 features)
- `_compute_momentum_features(df) -> pd.DataFrame` -- RSI-14, MACD, MACD signal/histogram (4 features)
- `_compute_volume_features(df) -> pd.DataFrame` -- volume SMA, relative volume, rolling VWAP (4 features)
- `_compute_options_features(df) -> pd.DataFrame` -- OI change, OI z-score, IV change, IV rank, ATM distance (8 features)
- `_compute_temporal_features(df) -> pd.DataFrame` -- cyclic time-of-day, day-of-week (5 features)
- `process(df) -> pd.DataFrame` -- orchestrates all feature groups, handles inf/NaN cleanup

Async wrapper:
- `async def compute_features(ohlcv_data: list[dict], symbol: str) -> FeatureResponse` -- converts to DataFrame, calls `to_thread(engineer.process, df)`, returns latest bar's features

- [ ] **Step 1: Write feature engineering tests (TDD)**

Test cases:
- `test_price_features_returns_columns` -- verify all 14 price feature columns present
- `test_price_features_sma_values` -- verify SMA-9 matches manual calculation for known data
- `test_momentum_rsi_range` -- RSI always in [0, 100]
- `test_momentum_macd_sign` -- MACD positive when EMA-12 > EMA-26
- `test_volume_relative_vol` -- relative volume = 1.0 when volume equals 20-bar average
- `test_options_features_missing_columns` -- gracefully returns empty when oi/iv not in DataFrame
- `test_options_iv_rank_range` -- IV rank always in [0, 1]
- `test_temporal_features_cyclic` -- sin/cos values in [-1, 1]
- `test_temporal_features_market_open` -- min_from_open = 0 at 9:15 AM
- `test_process_no_nans` -- final output has zero NaN values
- `test_process_no_infs` -- final output has zero inf values
- `test_process_minimum_bars` -- raises ValueError if fewer than 200 bars
- `test_process_feature_count` -- total feature count matches expected (35+ features)
- `test_async_compute_features` -- end-to-end async wrapper returns FeatureResponse

- [ ] **Step 2: Implement FeatureEngineer class**

- [ ] **Step 3: Implement async `compute_features` wrapper**

---

## Task 3: Async LightGBM Signal Service

**Files:**
- Create: `api/services/ai/lgbm_signal.py`
- Create: `tests/api/test_lgbm_signal.py` (TDD)

Port `zeptiq/lgbm_signal.py` (118 lines) to async with lazy loading and Redis caching. Key changes:

1. **Lazy model loading** -- model loaded on first `predict()` call, not at import/init. Use a module-level singleton with a lock to prevent double-loading.
2. **Redis caching** -- prediction results cached at `ai:signal:{symbol}:{timeframe}` with 5min TTL. Check cache before running inference.
3. **Thread pool inference** -- `model.predict()` is CPU-bound, wrap in `asyncio.to_thread()`.
4. **Feature engineering integration** -- calls `FeatureEngineer.process()` on incoming OHLCV data to generate features before prediction.
5. **Confidence thresholds** -- probability > 0.65 = HIGH, > 0.55 = MEDIUM, else LOW. Direction: > 0.55 = BULLISH, < 0.45 = BEARISH, else NEUTRAL.

Architecture:
```
get_lgbm_signal(symbol, timeframe)
  -> check Redis cache (ai:signal:{symbol}:{timeframe})
  -> if cached: return cached SignalResponse
  -> fetch OHLCV from broker (Phase 2 OpenAlgoBroker)
  -> compute features (Task 2 FeatureEngineer)
  -> lazy-load LightGBM model (if not loaded)
  -> run prediction in thread pool
  -> build SignalResponse with top-5 features by importance
  -> cache in Redis (5min TTL)
  -> return
```

Module-level singleton pattern:
```python
_model: LightGBMSignalModel | None = None
_model_lock = asyncio.Lock()

async def _get_model() -> LightGBMSignalModel:
    global _model
    if _model is None:
        async with _model_lock:
            if _model is None:  # double-check after acquiring lock
                _model = await asyncio.to_thread(_load_model)
    return _model
```

- [ ] **Step 1: Write LightGBM signal tests (TDD)**

Test cases:
- `test_predict_returns_probability` -- mock model, verify float in [0, 1]
- `test_predict_bullish_threshold` -- probability 0.7 -> BULLISH, HIGH confidence
- `test_predict_bearish_threshold` -- probability 0.3 -> BEARISH, HIGH confidence
- `test_predict_neutral_threshold` -- probability 0.5 -> NEUTRAL, LOW confidence
- `test_feature_importance_top5` -- verify returns exactly 5 features sorted by importance
- `test_model_lazy_loading` -- model not loaded until first predict() call
- `test_model_singleton` -- two concurrent calls load model only once
- `test_redis_cache_hit` -- second call for same symbol returns cached result
- `test_redis_cache_miss` -- first call for symbol runs full inference
- `test_redis_cache_ttl` -- cached result has correct TTL (300s)
- `test_model_file_not_found` -- returns error response, does not crash
- `test_get_lgbm_signal_end_to_end` -- mock broker + model, verify full pipeline

- [ ] **Step 2: Implement LightGBMSignalModel class (sync core)**

Keep the existing class structure from old code: `train()`, `predict()`, `get_feature_importance()`, `save()`, `load()`. Only changes:
- Add type hints
- Make `predict()` return both raw probability and top-N feature importances
- Keep TimeSeriesSplit for training (no changes needed -- training is an offline/ARQ job)

- [ ] **Step 3: Implement async `get_lgbm_signal` wrapper with caching**

---

## Task 4: Async Chronos Forecasting Service

**Files:**
- Create: `api/services/ai/chronos.py`
- Create: `tests/api/test_chronos.py` (TDD)

Port `zeptiq/chronos_forecast.py` (276 lines) to async with lazy loading and Redis caching. Key changes:

1. **Lazy model loading** -- same singleton pattern as LightGBM. Chronos models are larger (8M-120M params), so lazy loading is critical.
2. **Redis caching** -- forecast cached at `ai:forecast:{symbol}:{timeframe}:{horizon}` with 1min TTL (forecasts change more frequently than signals).
3. **Thread pool inference** -- torch inference is CPU-bound (or GPU-bound), wrap in `asyncio.to_thread()`.
4. **Default to TTM on Mac** -- per spec m2, use Chronos-Bolt tiny (8M params) on Mac for testing. Config determines backend.
5. **Ensemble support** -- keep the static `ensemble_forecasts()` method for combining TTM + Chronos predictions.

Architecture:
```
get_forecast(symbol, timeframe, horizon, backend)
  -> check Redis cache (ai:forecast:{symbol}:{timeframe}:{horizon})
  -> if cached: return cached ForecastResponse
  -> fetch OHLCV from broker (close prices)
  -> lazy-load forecaster model
  -> run forecast in thread pool
  -> build ForecastResponse (mean, low, high bands)
  -> cache in Redis (1min TTL)
  -> return
```

Module-level singleton (one per backend):
```python
_forecasters: dict[str, TimeSeriesForecaster] = {}
_forecaster_lock = asyncio.Lock()

async def _get_forecaster(backend: str) -> TimeSeriesForecaster:
    if backend not in _forecasters:
        async with _forecaster_lock:
            if backend not in _forecasters:
                _forecasters[backend] = await asyncio.to_thread(
                    TimeSeriesForecaster, backend=backend, ...
                )
    return _forecasters[backend]
```

- [ ] **Step 1: Write Chronos forecast tests (TDD)**

Test cases:
- `test_forecast_ttm_returns_arrays` -- mock model, verify mean/low/high are numpy arrays of correct length
- `test_forecast_chronos_returns_samples` -- mock pipeline, verify samples shape
- `test_forecast_horizon_respected` -- horizon=5 returns arrays of length 5
- `test_forecast_insufficient_data` -- series shorter than context_length raises ValueError
- `test_model_lazy_loading` -- model not loaded until first forecast() call
- `test_model_singleton_per_backend` -- TTM and Chronos each loaded independently
- `test_redis_cache_hit` -- second call returns cached result
- `test_redis_cache_ttl` -- 60s TTL for forecasts
- `test_ensemble_forecasts` -- equal-weight ensemble of two forecasts produces averaged result
- `test_ensemble_weights_validation` -- weights must sum to 1.0
- `test_get_forecast_end_to_end` -- mock broker + model, verify full pipeline
- `test_forecast_response_contains_current_price` -- current_price field set from last OHLCV bar

- [ ] **Step 2: Implement TimeSeriesForecaster class (sync core)**

Keep existing class structure: `__init__()`, `_load_model()` (lazy), `_load_ttm()`, `_load_chronos()`, `forecast()`, `_forecast_ttm()`, `_forecast_chronos()`, `ensemble_forecasts()`. Changes:
- Fix TTM model loading to use correct transformers API (the old code used `AutoModelForCausalLM` which may not be correct for TTM -- verify at implementation time)
- Add device detection: prefer `mps` on Mac M4, `cuda` on Nitro, `cpu` fallback

- [ ] **Step 3: Implement async `get_forecast` wrapper with caching**

---

## Task 5: Async FinRL Agent Service

**Files:**
- Create: `api/services/ai/finrl_agent.py`
- Create: `tests/api/test_finrl.py` (TDD)

Port `zeptiq/finrl_agent.py` (328 lines) to async with lazy loading. Key changes:

1. **Lazy model loading** -- PPO model loaded on first `predict()` call. Unlike LightGBM/Chronos, the FinRL agent also needs the environment definition.
2. **Redis caching** -- action cached at `ai:rl_action:{state_hash}` with 1min TTL. State is hashed as a tuple of the 8 observation values rounded to 2 decimals.
3. **State auto-construction** -- the convenience endpoint (`get_rl_action` via symbol) fetches live portfolio Greeks and positions from the Phase 5 analytics services + Phase 2 broker to construct the 8-dimensional state vector automatically.
4. **Action confidence** -- derived from the policy's action probability distribution. If the agent is confident (highest probability > 0.6), confidence is HIGH; > 0.4 MEDIUM; else LOW.

State vector (8 dimensions, matching old code):
```
[delta, gamma, vega, theta, unrealised_pnl, dte, iv, vix]
```

Architecture:
```
get_rl_action(symbol)
  -> fetch positions from broker (Phase 2)
  -> fetch portfolio Greeks from analytics (Phase 5)
  -> fetch VIX from broker
  -> construct 8-dim state vector
  -> check Redis cache (ai:rl_action:{state_hash})
  -> if cached: return cached RLActionResponse
  -> lazy-load PPO model
  -> run predict in thread pool
  -> build RLActionResponse
  -> cache in Redis (1min TTL)
  -> return
```

Also expose a raw endpoint that accepts the state vector directly (for backtesting/custom state):
```
get_rl_action_raw(state: RLStateRequest)
  -> validate state dimensions
  -> predict action
  -> return RLActionResponse
```

- [ ] **Step 1: Write FinRL agent tests (TDD)**

Test cases:
- `test_env_reset_returns_valid_state` -- 8-dim float32 array
- `test_env_step_returns_valid_tuple` -- (obs, reward, terminated, truncated, info)
- `test_env_action_space` -- 6 discrete actions
- `test_env_hold_action_no_state_change` -- HOLD does not modify delta/vega
- `test_env_close_action_zeros_greeks` -- CLOSE sets delta/vega/theta to 0
- `test_env_roll_extends_dte` -- ROLL adds 7 to DTE
- `test_env_drawdown_termination` -- PnL < -5000 terminates with penalty
- `test_env_max_steps_truncation` -- 375 steps triggers truncation
- `test_reward_penalizes_large_delta` -- abs(delta) > 0.5 reduces reward
- `test_reward_transaction_cost` -- non-HOLD actions incur -0.05 penalty
- `test_manager_predict_returns_valid_action` -- action in [0, 5]
- `test_manager_predict_with_info` -- returns action + action_name dict
- `test_manager_lazy_loading` -- model not loaded until first predict()
- `test_manager_save_load_roundtrip` -- save then load produces same predictions
- `test_state_auto_construction` -- mock broker + analytics, verify 8-dim state built correctly
- `test_redis_cache_hit` -- same state returns cached action

- [ ] **Step 2: Implement OptionsPositionEnv (sync, gymnasium)**

Keep existing env from old code. The env is used for training only (offline ARQ job); live prediction uses the trained PPO model.

- [ ] **Step 3: Implement FinRLPositionManager (sync core)**

Keep existing class: `_build_model()`, `train()`, `predict()`, `predict_with_info()`, `save()`, `load()`. Add:
- `predict_with_confidence()` -- returns action + probability distribution
- Constructor accepts optional `env=None` for inference-only mode (loads pre-trained model without building a fresh env)

- [ ] **Step 4: Implement async `get_rl_action` and `get_rl_action_raw` wrappers with caching**

---

## Task 6: RAG Pipeline Service

**Files:**
- Create: `api/services/ai/rag.py`
- Create: `tests/api/test_rag.py` (TDD)

Port `zeptiq/rag_pipeline.py` (147 lines) to async. Key changes from old code:

1. **Replace Ollama with LM Studio** -- the old code used `Ollama` LLM and `OllamaEmbedding`. Nova uses LM Studio (OpenAI-compatible endpoint) for both inference and embeddings. Use `llama-index-llms-openai-like` and `llama-index-embeddings-openai` with the `lmstudio_base_url` from config.
2. **Async query** -- wrap the synchronous LlamaIndex `query_engine.query()` in `asyncio.to_thread()`.
3. **Lazy initialization** -- ChromaDB client and LlamaIndex index created on first query, not at startup.
4. **Source tracking** -- return retrieved source chunks with scores so the frontend can show "Sources" in an expandable section.
5. **Pre-indexed collections** -- on startup (or via admin endpoint), index the `docs/` directory (strategy docs, SEBI rules, operations guide, blueprints).

Architecture:
```
query_rag(query, top_k)
  -> lazy-init ChromaDB + LlamaIndex index
  -> run query in thread pool
  -> extract response + source nodes with scores
  -> return RAGQueryResponse (answer, sources)
```

```
ingest_documents(directory_path, extensions)
  -> lazy-init ChromaDB + LlamaIndex index
  -> load documents from directory
  -> insert into index
  -> return count of indexed documents
```

LM Studio integration (replacing Ollama):
```python
from llama_index.llms.openai_like import OpenAILike
from llama_index.embeddings.openai import OpenAIEmbedding

Settings.llm = OpenAILike(
    model=settings.lmstudio_model,
    api_base=settings.lmstudio_base_url,
    api_key="lm-studio",  # LM Studio accepts any key
    is_chat_model=True,
)
Settings.embed_model = OpenAIEmbedding(
    model="nomic-embed-text",  # or LM Studio's embedding model
    api_base=settings.lmstudio_base_url,
    api_key="lm-studio",
)
```

- [ ] **Step 1: Write RAG pipeline tests (TDD)**

Test cases:
- `test_rag_init_creates_chroma_client` -- verify ChromaDB PersistentClient created at configured path
- `test_rag_init_lazy` -- index not created until first query/ingest
- `test_ingest_directory` -- mock SimpleDirectoryReader, verify documents indexed
- `test_ingest_directory_not_found` -- non-existent path returns 0 documents
- `test_ingest_text` -- add_text inserts a Document into the index
- `test_query_returns_answer` -- mock query engine, verify string response
- `test_query_returns_sources` -- verify source nodes extracted with scores
- `test_query_empty_index` -- graceful response when no documents indexed
- `test_query_top_k_respected` -- similarity_top_k passed to query engine
- `test_async_query_rag` -- end-to-end async wrapper returns RAGQueryResponse
- `test_llm_settings_use_lmstudio` -- verify Settings.llm uses OpenAILike with LM Studio URL

- [ ] **Step 2: Implement TradingKnowledgeBase class**

- [ ] **Step 3: Implement async `query_rag` and `ingest_documents` wrappers**

---

## Task 7: AI Router (REST Endpoints)

**Files:**
- Create: `api/routers/ai.py`
- Modify: `api/main.py` (register router)
- Create: `tests/api/test_ai_endpoints.py` (TDD)

REST endpoints for all AI/ML services. All endpoints require JWT auth.

Endpoints:

```
POST /api/ai/signal          -- Get LightGBM direction signal
  Body: SignalRequest {symbol, timeframe?}
  Response: SignalResponse

POST /api/ai/forecast        -- Get time series forecast
  Body: ForecastRequest {symbol, timeframe?, horizon?, backend?}
  Response: ForecastResponse

POST /api/ai/rl-action       -- Get RL position action (auto-constructs state from live data)
  Body: RLSymbolRequest {symbol}
  Response: RLActionResponse

POST /api/ai/rl-action/raw   -- Get RL action from explicit state vector
  Body: RLStateRequest {delta, gamma, vega, theta, unrealised_pnl, dte, iv, vix}
  Response: RLActionResponse

POST /api/ai/rag/query       -- Query trading knowledge base
  Body: RAGQueryRequest {query, top_k?}
  Response: RAGQueryResponse

POST /api/ai/rag/ingest      -- Index documents into RAG
  Body: RAGIngestRequest {directory_path?, text?, metadata?}
  Response: RAGIngestResponse

POST /api/ai/features        -- Compute feature vector for symbol
  Body: FeatureRequest {symbol, timeframe?, lookback_bars?}
  Response: FeatureResponse

GET  /api/ai/overlay/{symbol} -- Get combined AI overlay data for chart
  Query: timeframe (default "5m")
  Response: AIOverlayResponse (signal + forecast + predicted levels)

GET  /api/ai/status           -- Check which models are loaded and their status
  Response: {lgbm_loaded: bool, chronos_loaded: bool, finrl_loaded: bool, rag_initialized: bool, models_dir_exists: bool}
```

Error handling:
- Model not found (no trained model file) -> 503 Service Unavailable with clear message
- Insufficient data (not enough OHLCV bars) -> 422 Unprocessable Entity
- LM Studio not running (RAG) -> 503 with "LM Studio not available" message
- All errors return JSON with `{"detail": "message"}`

- [ ] **Step 1: Write AI router tests (TDD)**

Test cases:
- `test_signal_endpoint_returns_200` -- mock service, verify response shape
- `test_signal_endpoint_requires_auth` -- no JWT -> 401
- `test_signal_endpoint_model_not_found` -- 503 response
- `test_forecast_endpoint_returns_200` -- mock service, verify response shape
- `test_forecast_endpoint_invalid_backend` -- 422 response
- `test_rl_action_endpoint_returns_200` -- mock service, verify response shape
- `test_rl_action_raw_endpoint` -- direct state vector input works
- `test_rag_query_endpoint_returns_200` -- mock service, verify response shape
- `test_rag_ingest_endpoint_returns_200` -- mock service, verify doc count
- `test_features_endpoint_returns_200` -- mock service, verify feature count
- `test_overlay_endpoint_combines_signal_and_forecast` -- verify AIOverlayResponse has both
- `test_overlay_endpoint_partial_failure` -- signal fails but forecast succeeds, still returns partial data
- `test_status_endpoint` -- verify model load status

- [ ] **Step 2: Implement AI router**

- [ ] **Step 3: Register router in main.py**

Add to `api/main.py`:
```python
from api.routers import ai as ai_router
app.include_router(ai_router.router, prefix="/api/ai", tags=["ai"])
```

---

## Task 8: Wire AI Tool Executors

**Files:**
- Modify: `api/services/llm/tools.py`

Replace the Phase 6 placeholder responses for `get_lgbm_signal`, `get_forecast`, and `get_rl_action` with calls to the real services.

Currently (lines 524-529 in tools.py):
```python
elif name == "get_lgbm_signal":
    data = {"message": "LightGBM signal not yet available (Phase 6)"}
elif name == "get_forecast":
    data = {"message": "Forecast not yet available (Phase 6)"}
elif name == "get_rl_action":
    data = {"message": "RL agent not yet available (Phase 6)"}
```

Replace with:
```python
elif name == "get_lgbm_signal":
    from api.services.ai.lgbm_signal import get_lgbm_signal
    result = await get_lgbm_signal(args.get("symbol", "NIFTY"))
    data = result.model_dump()

elif name == "get_forecast":
    from api.services.ai.chronos import get_forecast
    result = await get_forecast(
        symbol=args.get("symbol", "NIFTY"),
        horizon=args.get("horizon", 12),
    )
    data = result.model_dump()

elif name == "get_rl_action":
    from api.services.ai.finrl_agent import get_rl_action
    result = await get_rl_action(args.get("symbol", "NIFTY"))
    data = result.model_dump()
```

Also add component mappings for inline rendering:
```python
TOOL_COMPONENT_MAP["get_lgbm_signal"] = "SignalCard"
TOOL_COMPONENT_MAP["get_forecast"] = "ForecastCard"
TOOL_COMPONENT_MAP["get_rl_action"] = "RLActionCard"
```

Error handling: wrap in try/except. If the model is not loaded or inference fails, return a graceful error message (not a 500) so the AI chat can inform the user.

- [ ] **Step 1: Update tool executors**

- [ ] **Step 2: Add component mappings**

- [ ] **Step 3: Test tool execution end-to-end**

Write integration test that sends a chat message like "What is the LightGBM signal for NIFTY?" and verifies the tool call returns a SignalResponse (not the old placeholder message).

---

## Task 9: ARQ Background Jobs for Model Training

**Files:**
- Modify: `api/core/tasks.py` (add training job definitions)

Per spec Section 10, `LightGBM model retrain` is a scheduled weekly background job (5-30 min). FinRL training can also be scheduled. These are ARQ jobs.

Job definitions:
- `retrain_lgbm_signal(ctx, symbol, timeframe, lookback_days)` -- fetch historical data from DuckDB, compute features, train LightGBM, save model to disk
- `retrain_finrl_agent(ctx, total_timesteps)` -- train PPO on simulated data, save model to disk
- `ingest_rag_documents(ctx, directory_path, extensions)` -- index documents into ChromaDB (can be slow for large doc sets)

Redis key patterns:
- `jobs:lgbm_retrain:status` -- "running" | "complete" | "failed" (TTL 24h)
- `jobs:lgbm_retrain:last_run` -- ISO timestamp of last successful retrain
- `jobs:finrl_retrain:status` -- same pattern
- `jobs:rag_ingest:status` -- same pattern

Schedule (via ARQ cron):
- LightGBM retrain: every Sunday at 6:00 AM IST (before market opens Monday)
- FinRL retrain: every Sunday at 7:00 AM IST
- RAG ingest: on demand (triggered by admin endpoint or on deploy)

- [ ] **Step 1: Write ARQ job tests**

Test cases:
- `test_lgbm_retrain_job_saves_model` -- mock DuckDB data, verify model file created
- `test_lgbm_retrain_job_updates_redis_status` -- status transitions: running -> complete
- `test_lgbm_retrain_job_failure` -- status set to "failed" on exception
- `test_finrl_retrain_job_saves_model` -- verify PPO model saved
- `test_rag_ingest_job_indexes_documents` -- verify ChromaDB populated

- [ ] **Step 2: Implement ARQ training jobs**

- [ ] **Step 3: Register jobs in ARQ worker config**

---

## Task 10: AI/ML TypeScript Types

**Files:**
- Modify: `apps/nova/src/lib/types.ts`

Add TypeScript types matching the backend Pydantic models:

```typescript
// AI/ML Signal
export interface SignalResponse {
  symbol: string;
  direction: "BULLISH" | "BEARISH" | "NEUTRAL";
  probability: number;
  confidence: "HIGH" | "MEDIUM" | "LOW";
  top_features: FeatureImportance[];
  timestamp: string;
  cached: boolean;
}

export interface FeatureImportance {
  name: string;
  importance: number;
  value: number;
}

// Chronos Forecast
export interface ForecastResponse {
  symbol: string;
  timeframe: string;
  horizon: number;
  backend_used: string;
  mean: number[];
  low: number[];
  high: number[];
  current_price: number;
  timestamp: string;
  cached: boolean;
}

// FinRL Action
export interface RLActionResponse {
  action: number;
  action_name: string;
  confidence: number;
  state_summary: Record<string, number>;
  timestamp: string;
}

// RAG
export interface RAGQueryResponse {
  answer: string;
  sources: RAGSource[];
  query_time_ms: number;
}

export interface RAGSource {
  text: string;
  metadata: Record<string, string>;
  score: number;
}

// AI Overlay (for chart)
export interface AIOverlayResponse {
  signal?: SignalResponse;
  forecast?: ForecastResponse;
  predicted_levels: PredictedLevel[];
  timestamp: string;
}

export interface PredictedLevel {
  price: number;
  label: "support" | "resistance" | "target";
  confidence: number;
  source: "lgbm" | "chronos" | "ensemble";
}
```

- [ ] **Step 1: Add AI/ML TypeScript types**

---

## Task 11: AI Zustand Store

**Files:**
- Create: `apps/nova/src/stores/ai-store.ts`

Zustand store managing AI overlay state and signal/forecast data:

```typescript
interface AIStore {
  // Signal state
  signal: SignalResponse | null;
  signalLoading: boolean;
  signalError: string | null;

  // Forecast state
  forecast: ForecastResponse | null;
  forecastLoading: boolean;
  forecastError: string | null;

  // RL action state
  rlAction: RLActionResponse | null;
  rlActionLoading: boolean;

  // Overlay visibility
  showSignalOverlay: boolean;
  showForecastOverlay: boolean;
  showPredictedLevels: boolean;

  // Actions
  fetchSignal: (symbol: string) => Promise<void>;
  fetchForecast: (symbol: string, horizon?: number) => Promise<void>;
  fetchRLAction: (symbol: string) => Promise<void>;
  toggleSignalOverlay: () => void;
  toggleForecastOverlay: () => void;
  togglePredictedLevels: () => void;
  clearAI: () => void;
}
```

API calls use the existing `api-client.ts` wrapper from Phase 1.

- [ ] **Step 1: Implement AI Zustand store**

---

## Task 12: AI Overlay Chart Component

**Files:**
- Create: `apps/nova/src/components/charts/ai-overlay.tsx`

Renders AI predictions on top of the existing TradingView Lightweight Charts from Phase 2. Uses the chart's `IChartApi` and `ISeriesApi` refs exposed by `TradingChart` (via `TradingChartRef`).

Overlay types:
1. **Predicted levels** (purple dashed horizontal lines) -- support/resistance/target price levels from the `predicted_levels` array. Use LW Charts `createPriceLine()` on the candlestick series.
2. **Forecast band** (semi-transparent purple area) -- mean/low/high from the Chronos forecast. Use LW Charts `AreaSeries` overlaid on the chart, extending past the last candle into the future.
3. **Signal arrow** -- up/down arrow marker at the latest candle indicating BULLISH/BEARISH. Use LW Charts `createSeriesMarker()`.

Component structure:
```tsx
interface AIOverlayProps {
  chartRef: RefObject<TradingChartRef>;
  symbol: string;
  timeframe?: string;
}

function AIOverlay({ chartRef, symbol, timeframe }: AIOverlayProps) {
  // Reads from AI store
  const { signal, forecast, showSignalOverlay, showForecastOverlay, showPredictedLevels } = useAIStore();

  // Fetch data when symbol changes
  // Add/remove price lines when data changes
  // Add/remove forecast area series when data changes
  // Add/remove signal markers when data changes
}
```

Styling per spec:
- Purple dashed lines for predicted levels (color: `hsl(270, 100%, 65%)`)
- Semi-transparent purple band for forecast range
- Green up arrow for BULLISH, red down arrow for BEARISH
- Labels show confidence percentage

Toggle controls: the AI overlay visibility toggles from the AI store are surfaced in `chart-controls.tsx` as toggle buttons (brain icon for signal, chart icon for forecast, crosshair icon for levels).

- [ ] **Step 1: Implement AI overlay component**

- [ ] **Step 2: Add overlay toggle buttons to chart controls**

Modify `apps/nova/src/components/charts/chart-controls.tsx` to add three toggle buttons for the AI overlays. Each toggles the corresponding flag in the AI store.

- [ ] **Step 3: Integrate overlay into TradingChart**

Modify `apps/nova/src/components/charts/trading-chart.tsx` to render `<AIOverlay>` as a sibling/child that receives the chart ref. The overlay component uses the imperative chart API to add/remove visual elements.

---

## Task 13: Signal Card Component

**Files:**
- Create: `apps/nova/src/components/ai/signal-card.tsx`

Inline chat component rendered when the AI calls `get_lgbm_signal`. Shows:
- **Direction badge**: BULLISH (green), BEARISH (red), NEUTRAL (gray)
- **Probability bar**: horizontal bar filled to probability %, colored by direction
- **Confidence label**: HIGH/MEDIUM/LOW with corresponding icon
- **Top features table**: 5 rows showing feature name, importance bar, current value
- **Timestamp + cached badge**: when the prediction was generated, whether it was served from cache

Glassmorphism card styling consistent with the cosmic theme. Use shadcn `Card`, `Badge`, `Progress` components.

- [ ] **Step 1: Implement signal card component**

---

## Task 14: Forecast Card Component

**Files:**
- Create: `apps/nova/src/components/ai/forecast-card.tsx`

Inline chat component rendered when the AI calls `get_forecast`. Shows:
- **Mini sparkline**: small Recharts line chart showing mean/low/high forecast bands (200px wide, 80px tall)
- **Current price**: the last known price
- **Predicted range**: "12-bar forecast: {low} - {high}" with mean highlighted
- **Backend label**: which model generated the forecast (TTM / Chronos)
- **Confidence range**: width of the high-low band as a percentage of current price

Glassmorphism card styling.

- [ ] **Step 1: Implement forecast card component**

---

## Task 15: RL Action Card Component

**Files:**
- Create: `apps/nova/src/components/ai/rl-action-card.tsx`

Inline chat component rendered when the AI calls `get_rl_action`. Shows:
- **Action badge**: HOLD (gray), ADD (green), REDUCE (orange), ROLL (blue), HEDGE_DELTA (purple), CLOSE (red)
- **Confidence meter**: circular gauge showing confidence 0-100%
- **State summary**: compact 2x4 grid showing the 8 state dimensions (delta, gamma, vega, theta, PnL, DTE, IV, VIX)
- **Reasoning hint**: brief explanation of why this action (based on state -- e.g., "High delta exposure (0.8) suggests hedging")

Glassmorphism card styling.

- [ ] **Step 1: Implement RL action card component**

---

## Task 16: RAG Results Component

**Files:**
- Create: `apps/nova/src/components/ai/rag-results.tsx`

When the AI uses RAG for a query (the chat router detects `needs_retrieval`), the response includes source documents. This component renders them:
- **Answer text**: rendered as markdown (the main chat already renders markdown)
- **Sources section**: collapsible "Sources" accordion below the answer
  - Each source shows: truncated text (first 200 chars), metadata tags (filename, type), relevance score as a subtle bar
  - Click to expand full source text

This component is used by the chat `tool-renderer.tsx` or `message-bubble.tsx` when the AI response includes RAG sources.

- [ ] **Step 1: Implement RAG results component**

---

## Task 17: LLM Auto-Router Enhancement

**Files:**
- Modify: `api/services/llm/router.py`

Per spec M1, Phase 3 launched with all queries defaulting to Claude API + user-selectable model picker. Phase 6 adds the auto-router that classifies query complexity:

Classification rules (start simple, iterate with data):
```python
def classify_query(message: str) -> str:
    # Simple lookups -> local LM Studio (fast, free)
    simple_patterns = [
        r"(?:what is|what's) the (?:price|ltp|quote) of",
        r"show (?:me )?(?:the )?chart",
        r"what (?:are|is) my positions",
        r"get (?:the )?option chain",
    ]

    # RAG-needed patterns -> retrieval first, then LLM
    rag_patterns = [
        r"(?:what|how|explain) .* (?:straddle|strangle|strategy|SEBI|regulation)",
        r"(?:what does|how does) .* (?:mean|work)",
        r"(?:tell me about|describe) .* (?:strategy|rule|policy)",
    ]

    # Complex -> Claude (multi-step reasoning, trade decisions)
    # Everything else defaults to Claude for quality
```

Store query classification counts in Redis (`llm:router:stats:{provider}` counter with daily expiry) for future analysis.

- [ ] **Step 1: Write auto-router tests**

Test cases:
- `test_simple_lookup_routes_to_lmstudio` -- "What is the price of NIFTY?" -> lmstudio
- `test_rag_query_routes_to_rag` -- "Explain the straddle strategy" -> rag_then_llm
- `test_complex_query_routes_to_claude` -- "Should I add to my position given current Greeks?" -> claude
- `test_default_routes_to_claude` -- unrecognized patterns -> claude
- `test_user_override_respected` -- user selects "Local" in UI, always uses lmstudio regardless of classification
- `test_router_stats_incremented` -- Redis counter incremented on each classification

- [ ] **Step 2: Implement auto-router classification**

- [ ] **Step 3: Wire into chat router**

Modify the existing chat flow so that when the user has "Auto" selected in the model picker, the auto-router classifies the query before dispatching to the appropriate LLM provider.

---

## Task 18: Run Tests

- [ ] **Step 1: Run all backend tests**

```bash
cd api && python -m pytest tests/api/test_features.py tests/api/test_lgbm_signal.py tests/api/test_chronos.py tests/api/test_finrl.py tests/api/test_rag.py tests/api/test_ai_endpoints.py -v
```

Target: 80%+ coverage on all AI services. Feature engineering and signal service are critical path (wrong features = wrong signals = wrong trades) -- aim for 90%+ on those.

- [ ] **Step 2: Verify frontend builds**

```bash
cd apps/nova && npm run build
```

- [ ] **Step 3: Manual integration check**

Start the full stack and verify:
1. `GET /api/ai/status` returns model load status
2. `POST /api/ai/signal` returns a SignalResponse (or 503 if no trained model)
3. `POST /api/ai/forecast` returns a ForecastResponse with mean/low/high arrays
4. `POST /api/ai/rl-action` returns an RLActionResponse with action name
5. `POST /api/ai/rag/query` returns an answer with sources (requires LM Studio running)
6. AI chat tool call "What is the LightGBM signal for NIFTY?" renders a SignalCard inline
7. AI overlay toggle on chart shows/hides predicted levels and forecast bands
8. Auto-router routes simple queries to LM Studio when "Auto" is selected
