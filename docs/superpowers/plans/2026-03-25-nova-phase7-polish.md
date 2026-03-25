# KalamIQ Nova -- Phase 7: MCP + Polish + Deploy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Use all available skills: @fastapi-microservices-development, @python-testing, @react-tanstack-senior, @tailwind-v4-shadcn, @zustand-patterns, @animation-designer, @redis-best-practices, @mcp-builder. Dispatch subagents for independent tasks. Use voltagent-lang:typescript-pro for frontend, voltagent-lang:python-pro for backend.

**Goal:** Build the MCP server for external AI agents (Claude Desktop, OpenClaw), implement the data import pipeline (Dhan expired options + jugaad NSE data), build the full Settings page UI and backend, create production nginx config and updated deploy scripts with systemd services, apply performance optimizations across the stack, and update all project documentation (CLAUDE.md, AGENTS.md, README.md) to reflect the Nova architecture.

**Architecture:** Phase 6 completed the AI/ML layer (LightGBM, Chronos, FinRL, RAG). Phase 7 ties everything together: an MCP server that exposes KalamIQ's trading and analytics capabilities to external AI agents (bound to 127.0.0.1, API key auth, audit logging per spec C4); data import services that populate DuckDB with historical market data from Dhan (5yr expired options) and jugaad-data (NSE bhavcopies, FII/DII); a Settings page with tabbed UI (API keys, risk params, LLM config, UI prefs, notifications) backed by SQLite persistence; production deployment configs (nginx reverse proxy, systemd units, deploy.sh); and frontend/backend performance passes (bundle splitting, Redis cache tuning, lazy imports).

**Key design decisions:**
- **MCP via FastAPI-MCP** -- Use the `fastapi-mcp` library (or `mcp` SDK directly) to mount an MCP server on the existing FastAPI app. This avoids running a separate process while exposing standardized MCP tools. Bind to 127.0.0.1 only (spec C4).
- **Settings in SQLite** -- User settings stored in a `user_settings` SQLite table (JSON column per user). API reads/writes via `/api/settings`. Frontend uses Zustand persist for local UI prefs (animation intensity, layout) and syncs risk/API config to server.
- **Data import as scheduled tasks** -- Dhan and jugaad imports run as ARQ background jobs, triggered post-market (3:45 PM IST) or manually from settings. Write Parquet files into DuckDB's Hive-partitioned store.
- **nginx serves Nova dist** -- Static files from `apps/nova/dist/` served by nginx. API and WebSocket reverse-proxied to uvicorn on port 8080.

**Tech Stack (additions to Phase 6):** fastapi-mcp or mcp SDK (MCP server), jugaad-data (already installed -- NSE data fetcher), Dhan API via httpx (expired options download), nginx (production reverse proxy), systemd (service units)

**Spec:** `docs/superpowers/specs/2026-03-25-kalamiq-nova-rewrite-design.md` (Section 7: MCP Server, Section 6.9: Settings, Section 12: Development & Deployment, Section 13 Phase 7, Section 16: C4 MCP Security)

**Depends on:** All previous phases complete (1-6). MCP tools wrap existing services from Phases 2-6.

---

## File Map

### Backend (`api/`)

| File | Responsibility |
|------|---------------|
| `api/mcp/__init__.py` | Package init |
| `api/mcp/server.py` | MCP server setup, FastAPI mount, auth middleware, 127.0.0.1 binding |
| `api/mcp/tools.py` | MCP tool definitions: place_order, get_positions, get_funds, close_position, kill_switch, get_quote, get_option_chain, get_market_regime, get_portfolio_greeks, get_screener_signals, start_strategy, stop_strategy |
| `api/mcp/resources.py` | MCP resources: market://positions, market://funds, market://regime, market://watchlist |
| `api/services/data/__init__.py` | Package init |
| `api/services/data/dhan.py` | Async Dhan Rolling Option API client -- download 5yr expired options history to Parquet |
| `api/services/data/jugaad.py` | Async NSE data fetcher -- bhavcopies, FII/DII, live OC via jugaad-data |
| `api/services/data/historify.py` | DuckDB historical data manager -- Parquet import, Hive partitioning, query interface |
| `api/models/settings.py` | Pydantic schemas: UserSettings, RiskParams, LLMConfig, UIPreferences, NotificationConfig, SettingsUpdate |
| `api/routers/settings.py` | GET /api/settings, PUT /api/settings, PUT /api/settings/risk, PUT /api/settings/llm, PUT /api/settings/notifications |
| `tests/api/test_mcp.py` | MCP server unit tests (tool invocation, auth, audit logging) |
| `tests/api/test_settings.py` | Settings CRUD endpoint tests |
| `tests/api/test_data_import.py` | Data import service tests (Dhan + jugaad) |

### Frontend (`apps/nova/src/`)

| File | Responsibility |
|------|---------------|
| `stores/settings-store.ts` | Zustand persist store -- API keys (server-synced), risk params, LLM config, UI prefs, notifications |
| `app/settings.tsx` | Full settings page with tabbed layout (replace placeholder) |
| `components/settings/api-keys-tab.tsx` | OpenAlgo, Dhan, Telegram, Claude, LM Studio endpoint config |
| `components/settings/risk-tab.tsx` | Max loss/day, max positions, max lots, kill switch thresholds |
| `components/settings/llm-tab.tsx` | Provider priority, model selection, local endpoint URLs, test connection button |
| `components/settings/ui-tab.tsx` | Animation intensity (Full/Reduced/None), performance mode toggle, layout presets |
| `components/settings/notifications-tab.tsx` | Telegram alerts toggle, browser push, sound effects |
| `components/settings/data-import-tab.tsx` | Manual data import trigger, import status, last import timestamp |
| `lib/types.ts` | Add Settings TypeScript types |

### Infrastructure (`infra/`)

| File | Responsibility |
|------|---------------|
| `infra/nginx.conf` | Production nginx config: static files + API reverse proxy + WebSocket proxy |
| `infra/deploy.sh` | Updated deploy script: git pull, npm build, pip install, systemd restart, nginx reload |
| `infra/kalamiq-api.service` | systemd unit for FastAPI (uvicorn on port 8080) |
| `infra/kalamiq-worker.service` | systemd unit for ARQ background worker |
| `infra/kalamiq-redis.service` | systemd unit for Redis (if not using system Redis) |

### Documentation

| File | Responsibility |
|------|---------------|
| `CLAUDE.md` | Update architecture section, file tree, deploy workflow for Nova |
| `AGENTS.md` | Update codebase structure for Nova layout |
| `README.md` | Update with Nova branding, setup instructions, screenshots placeholder |

---

## Task 0: Create packages and add dependencies

- [ ] **Step 1: Initialize the MCP service package**

Create the `api/mcp/` directory and `__init__.py`.

```bash
mkdir -p api/mcp
touch api/mcp/__init__.py
```

- [ ] **Step 2: Initialize the data service package**

Create the `api/services/data/` directory and `__init__.py`.

```bash
mkdir -p api/services/data
touch api/services/data/__init__.py
```

- [ ] **Step 3: Add Phase 7 dependencies to requirements.txt**

Append to `api/requirements.txt`:

```
# MCP Server (Phase 7)
mcp>=1.0.0

# Data Import (Phase 7) — jugaad-data already installed
pyarrow>=18.0.0
```

Note: `jugaad-data` is already installed on all machines per CLAUDE.md. `httpx` is already a dependency (used by OpenAlgoBroker). `pyarrow` is needed for Parquet file writing.

- [ ] **Step 4: Install dependencies**

```bash
cd api && pip install -r requirements.txt
```

---

## Task 1: Settings backend -- models + SQLite table + router

### Rationale

The settings system is foundational for Phase 7. The MCP server needs the API key from settings (spec C4). The data import pipeline needs Dhan tokens from settings. The frontend needs settings endpoints to build the Settings page. Build this first.

- [ ] **Step 1: Create the settings Pydantic models**

Create `api/models/settings.py` with these schemas:

```python
"""Settings models -- user preferences, risk params, LLM config."""

from pydantic import BaseModel, Field


class RiskParams(BaseModel):
    """Risk management guardrails."""
    max_daily_loss_inr: float = Field(default=5000.0, description="Max loss per day in INR")
    max_positions: int = Field(default=10, description="Max open positions")
    max_lots_per_order: int = Field(default=5, description="Max lots per single order")
    kill_switch_loss_inr: float = Field(default=10000.0, description="Auto kill switch threshold")
    kill_switch_enabled: bool = Field(default=True)


class LLMConfig(BaseModel):
    """LLM provider configuration."""
    default_provider: str = Field(default="claude", description="claude|lmstudio|openclaw|openai|gemini|grok|ollama|auto")
    claude_model: str = "claude-sonnet-4-20250514"
    lmstudio_endpoint: str = "http://127.0.0.1:1234/v1"
    lmstudio_model: str = "qwen3-8b"
    openclaw_endpoint: str = "http://127.0.0.1:18789"
    openai_model: str = "gpt-4o-mini"
    gemini_model: str = "gemini-2.0-flash"
    grok_model: str = "grok-3-mini"
    ollama_endpoint: str = "http://127.0.0.1:11434/v1"
    ollama_model: str = "qwen3:8b"
    auto_router_enabled: bool = False


class NotificationConfig(BaseModel):
    """Notification preferences."""
    telegram_enabled: bool = False
    browser_push_enabled: bool = False
    sound_enabled: bool = True
    trade_alerts: bool = True
    strategy_alerts: bool = True
    kill_switch_alerts: bool = True


class UIPreferences(BaseModel):
    """UI/visual preferences."""
    animation_intensity: str = Field(default="full", description="full|reduced|none")
    performance_mode: bool = False
    layout_preset: str = Field(default="default", description="default|compact|wide")
    chart_theme: str = "cosmic"


class ApiKeyConfig(BaseModel):
    """API key configuration (write-only for secrets, masked on read)."""
    openalgo_host: str = "http://127.0.0.1:5000"
    openalgo_api_key: str = ""
    dhan_access_token: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    grok_api_key: str = ""
    mcp_api_key: str = ""  # API key for MCP server auth (spec C4)


class UserSettings(BaseModel):
    """Complete user settings bundle."""
    risk: RiskParams = Field(default_factory=RiskParams)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    notifications: NotificationConfig = Field(default_factory=NotificationConfig)
    ui: UIPreferences = Field(default_factory=UIPreferences)
    api_keys: ApiKeyConfig = Field(default_factory=ApiKeyConfig)


class SettingsResponse(BaseModel):
    """Settings response -- API keys are masked."""
    risk: RiskParams
    llm: LLMConfig
    notifications: NotificationConfig
    ui: UIPreferences
    api_keys_configured: dict[str, bool]  # Which keys are set (no values)
```

Note: API keys are never returned in responses. Only a `dict[str, bool]` indicating which keys are configured.

- [ ] **Step 2: Add user_settings table to database.py**

Add to `api/core/database.py` inside `init_db()`:

```python
# Phase 7: User settings table
await db.execute("""
    CREATE TABLE IF NOT EXISTS user_settings (
        user_id INTEGER PRIMARY KEY REFERENCES users(id),
        settings_json TEXT NOT NULL DEFAULT '{}',
        updated_at TEXT DEFAULT (datetime('now'))
    )
""")
```

- [ ] **Step 3: Create the settings router**

Create `api/routers/settings.py`:

Endpoints:
- `GET /api/settings` -- Returns current settings with masked API keys. Load from SQLite `user_settings` table. If no row exists, return defaults.
- `PUT /api/settings` -- Full settings update. Validate with Pydantic. Write to SQLite. API keys: only update non-empty values (empty string = "don't change").
- `PUT /api/settings/risk` -- Partial update: risk params only.
- `PUT /api/settings/llm` -- Partial update: LLM config only.
- `PUT /api/settings/notifications` -- Partial update: notification prefs only.
- `PUT /api/settings/ui` -- Partial update: UI prefs only.
- `PUT /api/settings/api-keys` -- Partial update: API keys only.
- `POST /api/settings/test-connection` -- Test a provider connection (OpenAlgo, LM Studio, Claude, etc.). Body: `{"provider": "openalgo"}`. Returns `{"ok": true/false, "latency_ms": N, "error": "..."}`.

All endpoints require JWT auth. Settings are scoped to the authenticated user.

Implementation notes:
- Read: `SELECT settings_json FROM user_settings WHERE user_id = ?`. Parse JSON, overlay on defaults.
- Write: `INSERT OR REPLACE INTO user_settings (user_id, settings_json, updated_at) VALUES (?, ?, datetime('now'))`.
- Mask API keys on read: replace values with `""`, return `api_keys_configured: {"openalgo_api_key": true, "anthropic_api_key": false, ...}`.
- Test connection: for each provider, make a lightweight request (health check or list models) and measure latency.

- [ ] **Step 4: Register the settings router in main.py**

In `api/main.py`, add:

```python
# Phase 7: Settings
from api.routers import settings
app.include_router(settings.router)
```

- [ ] **Step 5: Write settings endpoint tests**

Create `tests/api/test_settings.py`:
- Test GET returns defaults for new user
- Test PUT updates and persists settings
- Test API keys are masked in GET response
- Test partial updates (risk, llm, notifications, ui separately)
- Test connection tester (mock the external calls)
- Test auth required (401 without token)

---

## Task 2: MCP server -- tools, resources, security

### Rationale

The MCP server is the marquee Phase 7 feature. It allows Claude Desktop and other MCP-compatible AI agents to trade, query positions, and control strategies through KalamIQ. Per spec C4: bind to 127.0.0.1 only, require API key, require confirmation tokens for destructive actions, log all invocations.

- [ ] **Step 1: Create the MCP server entry point**

Create `api/mcp/server.py`:

```python
"""
MCP server exposing KalamIQ tools to external AI agents.

Security (spec C4):
- Bind to 127.0.0.1 only (no external access without SSH tunnel)
- Require API key in MCP auth headers (from user_settings.api_keys.mcp_api_key)
- kill_switch and close_all_positions require a confirmation token
- All tool invocations logged to SQLite audit trail with agent identity
"""
```

Implementation approach:
1. Use the `mcp` Python SDK to create an MCP server.
2. Mount it alongside the FastAPI app (or run as a separate process on a different port, e.g., 8081).
3. Auth middleware: check `Authorization: Bearer <mcp_api_key>` header on every request. Key loaded from user settings in SQLite.
4. Audit logging: every tool invocation writes to `trade_audit_log` with `source = "mcp:{agent_id}"`.
5. Bind only to `127.0.0.1:8081` -- external agents must SSH tunnel.

Decision: Run the MCP server as a separate uvicorn endpoint on port 8081 rather than mounting on the main FastAPI app. This keeps the MCP protocol isolated and allows independent restart/monitoring.

- [ ] **Step 2: Define MCP tools**

Create `api/mcp/tools.py`:

Each tool wraps an existing Nova service. The MCP tool definitions should include parameter schemas, descriptions, and return types.

Trading tools (wrap `api/services/broker/openalgo.py`):
- `place_order(symbol, side, qty, order_type, price?, idempotency_key)` -- Requires idempotency key with format `{agent_id}_{request_id}` (spec C3)
- `get_positions()` -- Returns current positions
- `get_funds()` -- Returns available margin
- `close_position(symbol)` -- Close a specific position
- `kill_switch(confirmation_token)` -- Emergency close all. Requires confirmation token (spec C4). Generate token via `get_kill_switch_token()` tool first.
- `get_kill_switch_token()` -- Returns a short-lived token (30s TTL in Redis) for kill_switch confirmation

Market data tools (wrap `api/services/broker/openalgo.py` + `api/services/analytics/`):
- `get_quote(symbol)` -- LTP, change, volume, OI
- `get_option_chain(symbol, expiry)` -- Full option chain
- `get_market_regime()` -- Regime classification from regime detector

Analytics tools (wrap `api/services/analytics/`):
- `get_portfolio_greeks()` -- Aggregated portfolio Greeks
- `get_screener_signals()` -- OI spurts, PCR, IV rank signals

Strategy tools (wrap `api/services/strategies/manager.py`):
- `start_strategy(name, mode, params)` -- Start a strategy
- `stop_strategy(name)` -- Stop a running strategy

Each tool function:
1. Validates inputs
2. Checks auth (API key already verified by middleware)
3. Calls the corresponding Nova service
4. Logs the invocation to SQLite audit trail
5. Returns structured result

- [ ] **Step 3: Define MCP resources**

Create `api/mcp/resources.py`:

Resources provide read-only access to live state:
- `market://positions` -- Current positions (polls broker service)
- `market://funds` -- Available margin
- `market://regime` -- Current market regime classification
- `market://watchlist` -- Tracked symbols list

Each resource returns a JSON payload. Resources are cached in Redis with 5s TTL to avoid hammering the broker API.

- [ ] **Step 4: Add MCP audit logging**

Extend the `trade_audit_log` table usage. Every MCP tool invocation logs:
- `action`: tool name
- `source`: `"mcp:{agent_id}"` (agent_id from MCP session metadata)
- `request_json`: full tool input parameters
- `response_json`: tool result
- `created_at`: timestamp

Use the existing `trade_audit_log` table in SQLite (already has the right columns from Phase 2).

- [ ] **Step 5: Add MCP startup to main.py lifespan**

In the `lifespan` function in `api/main.py`, add MCP server startup:

```python
# Phase 7: Start MCP server (separate port 8081, 127.0.0.1 only)
try:
    from api.mcp.server import start_mcp_server
    await start_mcp_server()
    print("MCP server started on 127.0.0.1:8081")
except Exception as e:
    print(f"MCP server start failed (non-fatal): {e}")
```

And corresponding shutdown in the yield-after block.

- [ ] **Step 6: Write MCP tests**

Create `tests/api/test_mcp.py`:
- Test tool invocation with valid API key
- Test tool invocation without API key returns 401
- Test kill_switch requires confirmation token
- Test audit logging captures all invocations
- Test resources return current state
- Test 127.0.0.1 binding (verify not accessible externally)

---

## Task 3: Data import pipeline -- Dhan + jugaad + DuckDB

### Rationale

The backtest engine (Phase 5) needs historical data. The data import pipeline fetches 5yr expired options from Dhan and NSE data from jugaad-data, stores it as Parquet files, and registers it in DuckDB for analytical queries. This replaces the old `data/dhan_downloader.py` and `data/jugaad_fetcher.py`.

- [ ] **Step 1: Create the Dhan data service**

Create `api/services/data/dhan.py`:

```python
"""
Dhan Rolling Option API client.
Downloads 5yr expired options history to Parquet files.

Uses Dhan v2 API (Rolling Options endpoint) via async httpx.
Stores data as Parquet with Hive partitioning: data/options/{symbol}/year={YYYY}/month={MM}/data.parquet
"""
```

Key methods:
- `async def download_expired_options(symbol: str, from_date: str, to_date: str) -> Path` -- Download and save to Parquet
- `async def get_available_expiries(symbol: str) -> list[str]` -- List available expiry dates
- `async def incremental_sync(symbol: str)` -- Download only data newer than last sync

Uses `dhan_access_token` from settings. Falls back to env var `DHAN_ACCESS_TOKEN`.

Old code reference: `git show backup/pre-nova-rewrite:data/dhan_downloader.py`

- [ ] **Step 2: Create the jugaad data service**

Create `api/services/data/jugaad.py`:

```python
"""
NSE data fetcher via jugaad-data library.
Fetches bhavcopies, FII/DII data, live option chains.

jugaad-data is already installed on all machines.
Wraps synchronous jugaad calls in asyncio.to_thread().
"""
```

Key methods:
- `async def fetch_bhavcopy(date: str) -> pd.DataFrame` -- NSE daily bhavcopy
- `async def fetch_fii_dii(from_date: str, to_date: str) -> pd.DataFrame` -- FII/DII activity
- `async def fetch_live_option_chain(symbol: str) -> dict` -- Live NSE option chain (alternative to OpenAlgo OC)
- `async def sync_bhavcopies(from_date: str, to_date: str)` -- Batch download and save to Parquet

Note: jugaad-data functions are synchronous. Wrap in `asyncio.to_thread()` to avoid blocking the event loop.

Old code reference: `git show backup/pre-nova-rewrite:data/jugaad_fetcher.py`

- [ ] **Step 3: Create the DuckDB historify service**

Create `api/services/data/historify.py`:

```python
"""
DuckDB historical data manager.
Reads Parquet files with Hive partitioning.
Provides query interface for backtest engine and analytics.
"""
```

Key methods:
- `def register_parquet_directory(path: str, table_name: str)` -- Register a Parquet directory as a DuckDB view
- `def query_ohlcv(symbol: str, from_date: str, to_date: str, timeframe: str) -> pd.DataFrame` -- Query OHLCV data
- `def query_options(symbol: str, from_date: str, to_date: str) -> pd.DataFrame` -- Query options data
- `def get_import_status() -> dict` -- Last import timestamps, row counts

Note: DuckDB reads are fast and can happen on any thread. No need for `to_thread`.

Old code reference: `git show backup/pre-nova-rewrite:data/historify/` directory

- [ ] **Step 4: Create ARQ background jobs for data import**

Add to `api/core/tasks.py` (or create if it doesn't exist):

```python
# Phase 7: Data import tasks
async def task_dhan_sync(ctx, symbol: str = "NIFTY"):
    """Incremental Dhan options data sync. Runs post-market."""
    from api.services.data.dhan import incremental_sync
    await incremental_sync(symbol)

async def task_jugaad_bhavcopy_sync(ctx, from_date: str, to_date: str):
    """Batch bhavcopy download."""
    from api.services.data.jugaad import sync_bhavcopies
    await sync_bhavcopies(from_date, to_date)
```

These tasks can be triggered:
1. **Scheduled:** Post-market daily at 3:45 PM IST (via cron calling the ARQ enqueue endpoint)
2. **Manual:** From the Settings > Data Import tab (frontend triggers `/api/settings/import`)

- [ ] **Step 5: Add data import endpoints to settings router**

Add to `api/routers/settings.py`:

- `POST /api/settings/import/dhan` -- Trigger Dhan options data sync (enqueue ARQ job)
- `POST /api/settings/import/jugaad` -- Trigger jugaad bhavcopy sync (enqueue ARQ job)
- `GET /api/settings/import/status` -- Get import job status (last run, row counts, active jobs)

- [ ] **Step 6: Write data import tests**

Create `tests/api/test_data_import.py`:
- Test Dhan download (mock httpx responses)
- Test jugaad fetch (mock jugaad-data library calls)
- Test DuckDB Parquet registration and query
- Test import status endpoint

---

## Task 4: Settings frontend -- Zustand store + tabbed UI

### Rationale

The Settings page is the user-facing configuration hub. It replaces the Phase 1 placeholder. Uses Zustand persist for local UI prefs and syncs server-side settings via TanStack Query.

- [ ] **Step 1: Create the settings Zustand store**

Create `apps/nova/src/stores/settings-store.ts`:

```typescript
import { create } from "zustand";
import { persist } from "zustand/middleware";

interface SettingsState {
  // Local-only UI preferences (persisted to localStorage)
  animationIntensity: "full" | "reduced" | "none";
  performanceMode: boolean;
  layoutPreset: "default" | "compact" | "wide";

  // Server-synced settings (loaded from API)
  risk: RiskParams | null;
  llm: LLMConfig | null;
  notifications: NotificationConfig | null;
  apiKeysConfigured: Record<string, boolean>;

  // Actions
  setAnimationIntensity: (v: "full" | "reduced" | "none") => void;
  setPerformanceMode: (v: boolean) => void;
  setLayoutPreset: (v: "default" | "compact" | "wide") => void;
  setServerSettings: (settings: SettingsResponse) => void;
}
```

Persist only the local UI preferences to localStorage. Server-synced settings are loaded via TanStack Query on mount and stored in the Zustand store for global access.

- [ ] **Step 2: Add Settings TypeScript types**

Append to `apps/nova/src/lib/types.ts`:

```typescript
// --------------- Settings (Phase 7) ---------------

export interface RiskParams {
  max_daily_loss_inr: number;
  max_positions: number;
  max_lots_per_order: number;
  kill_switch_loss_inr: number;
  kill_switch_enabled: boolean;
}

export interface LLMConfig {
  default_provider: string;
  claude_model: string;
  lmstudio_endpoint: string;
  lmstudio_model: string;
  openclaw_endpoint: string;
  openai_model: string;
  gemini_model: string;
  grok_model: string;
  ollama_endpoint: string;
  ollama_model: string;
  auto_router_enabled: boolean;
}

export interface NotificationConfig {
  telegram_enabled: boolean;
  browser_push_enabled: boolean;
  sound_enabled: boolean;
  trade_alerts: boolean;
  strategy_alerts: boolean;
  kill_switch_alerts: boolean;
}

export interface UIPreferences {
  animation_intensity: "full" | "reduced" | "none";
  performance_mode: boolean;
  layout_preset: string;
  chart_theme: string;
}

export interface ApiKeyConfig {
  openalgo_host: string;
  openalgo_api_key: string;
  dhan_access_token: string;
  telegram_bot_token: string;
  telegram_chat_id: string;
  anthropic_api_key: string;
  openai_api_key: string;
  gemini_api_key: string;
  grok_api_key: string;
  mcp_api_key: string;
}

export interface SettingsResponse {
  risk: RiskParams;
  llm: LLMConfig;
  notifications: NotificationConfig;
  ui: UIPreferences;
  api_keys_configured: Record<string, boolean>;
}

export interface ConnectionTestResult {
  ok: boolean;
  latency_ms: number;
  error?: string;
}

export interface ImportStatus {
  dhan_last_sync: string | null;
  jugaad_last_sync: string | null;
  dhan_rows: number;
  jugaad_rows: number;
  active_jobs: string[];
}
```

- [ ] **Step 3: Build the Settings page with tabs**

Replace the placeholder in `apps/nova/src/app/settings.tsx` with a full tabbed settings page.

Use shadcn/ui Tabs component (if not already added, create a simple tab component using Radix). Six tabs:

1. **API Keys** -- Form fields for all API keys/endpoints. Show green checkmark for configured keys. Masked input fields (type=password). Save button per section.
2. **Risk Management** -- Number inputs for max loss, max positions, max lots, kill switch threshold. Toggle for kill switch enabled. Save button.
3. **LLM Configuration** -- Provider selector (dropdown), model fields per provider, endpoint URLs for local providers. "Test Connection" button per provider that calls `/api/settings/test-connection`.
4. **UI Preferences** -- Animation intensity radio (Full/Reduced/None), performance mode toggle, layout preset selector. These save to localStorage immediately (no server roundtrip).
5. **Notifications** -- Toggles for Telegram, browser push, sound. Sub-toggles for trade/strategy/kill switch alerts.
6. **Data Import** -- Import status display (last sync, row counts). "Sync Now" buttons for Dhan and jugaad. Progress indicator for active import jobs.

Cosmic theme: glassmorphism cards per section, nova-cyan accent on active tab, cosmic-border dividers.

- [ ] **Step 4: Build the API Keys tab component**

Create `apps/nova/src/components/settings/api-keys-tab.tsx`:

Form with sections:
- **OpenAlgo**: Host URL + API key
- **Dhan**: Access token
- **Telegram**: Bot token + Chat ID
- **LLM Providers**: Claude API key, OpenAI API key, Gemini API key, Grok API key
- **MCP**: MCP server API key (for external agents)

Each key field: password input, green/gray indicator dot (configured or not), "Update" button. Use React Hook Form + Zod for validation. On submit, call `PUT /api/settings/api-keys`.

Security note: API keys are never displayed. The form shows empty fields. The indicator dot shows whether a key is configured (from `api_keys_configured` in GET response).

- [ ] **Step 5: Build the Risk Management tab component**

Create `apps/nova/src/components/settings/risk-tab.tsx`:

Number input fields:
- Max daily loss (INR) -- with currency formatting
- Max open positions
- Max lots per order
- Kill switch threshold (INR)
- Kill switch enabled toggle

On save, call `PUT /api/settings/risk`. Show success toast (Sonner).

- [ ] **Step 6: Build the LLM Configuration tab component**

Create `apps/nova/src/components/settings/llm-tab.tsx`:

- Default provider dropdown: Claude, LM Studio, OpenClaw, OpenAI, Gemini, Grok, Ollama, Auto
- Per-provider model field (text input)
- Per-provider endpoint field (for local providers: LM Studio, OpenClaw, Ollama)
- Auto-router toggle
- "Test Connection" button per provider. On click, call `POST /api/settings/test-connection` with `{"provider": "lmstudio"}`. Show result: green check + latency or red X + error.

- [ ] **Step 7: Build the UI Preferences tab component**

Create `apps/nova/src/components/settings/ui-tab.tsx`:

- Animation intensity: radio group (Full / Reduced / None). Full = all cosmic effects. Reduced = respects `prefers-reduced-motion`. None = disables all animations.
- Performance mode: toggle (disables starfield, nebula, aurora backgrounds)
- Layout preset: dropdown (Default / Compact / Wide)

These save directly to the Zustand settings store (localStorage). No API call needed.

- [ ] **Step 8: Build the Notifications tab component**

Create `apps/nova/src/components/settings/notifications-tab.tsx`:

Toggle switches:
- Telegram alerts enabled
- Browser push notifications enabled
- Sound effects enabled
- Sub-toggles (indent): Trade execution alerts, Strategy signal alerts, Kill switch alerts

On save, call `PUT /api/settings/notifications`.

- [ ] **Step 9: Build the Data Import tab component**

Create `apps/nova/src/components/settings/data-import-tab.tsx`:

- Status cards showing: last Dhan sync date, last jugaad sync date, total rows imported
- "Sync Dhan Options" button -- calls `POST /api/settings/import/dhan`
- "Sync NSE Bhavcopies" button -- calls `POST /api/settings/import/jugaad`
- Active jobs list with progress (poll `GET /api/settings/import/status` every 5s while job is active)

---

## Task 5: Production deployment -- nginx + systemd + deploy.sh

### Rationale

Production deployment on Ubuntu needs nginx to serve the Nova frontend build and reverse proxy API/WebSocket traffic, systemd units for process management, and an updated deploy script.

- [ ] **Step 1: Create the nginx config**

Create `infra/nginx.conf`:

```nginx
# KalamIQ Nova — Production nginx config
# Serves: static frontend (apps/nova/dist/) + reverse proxy (FastAPI on :8080)
# Install: sudo cp infra/nginx.conf /etc/nginx/sites-available/kalamiq
#          sudo ln -s /etc/nginx/sites-available/kalamiq /etc/nginx/sites-enabled/
#          sudo nginx -t && sudo systemctl reload nginx

server {
    listen 80;
    server_name kalamiq.ddns.net localhost;

    # Static frontend (Nova build)
    root /home/navaneesh/KalamIQ/apps/nova/dist;
    index index.html;

    # SPA fallback — all non-API routes serve index.html
    location / {
        try_files $uri $uri/ /index.html;
    }

    # API reverse proxy
    location /api/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;  # Long timeout for SSE streaming (chat)
        proxy_buffering off;      # Required for SSE
    }

    # WebSocket proxy
    location /ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 86400s;  # 24hr for persistent WS
    }

    # Cache static assets aggressively
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff2?)$ {
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";

    # Gzip
    gzip on;
    gzip_types text/plain text/css application/json application/javascript text/xml;
    gzip_min_length 1024;
}
```

- [ ] **Step 2: Create systemd service for FastAPI**

Create `infra/kalamiq-api.service`:

```ini
[Unit]
Description=KalamIQ Nova API (FastAPI + Uvicorn)
After=network.target redis.service
Wants=redis.service

[Service]
User=navaneesh
Group=navaneesh
WorkingDirectory=/home/navaneesh/KalamIQ
Environment="PATH=/home/navaneesh/kalamiq-env/bin:/usr/local/bin:/usr/bin"
EnvironmentFile=/home/navaneesh/KalamIQ/.env
ExecStart=/home/navaneesh/kalamiq-env/bin/uvicorn api.main:app --host 127.0.0.1 --port 8080 --workers 2
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

- [ ] **Step 3: Create systemd service for ARQ worker**

Create `infra/kalamiq-worker.service`:

```ini
[Unit]
Description=KalamIQ Nova ARQ Worker (background jobs)
After=network.target redis.service kalamiq-api.service
Wants=redis.service

[Service]
User=navaneesh
Group=navaneesh
WorkingDirectory=/home/navaneesh/KalamIQ
Environment="PATH=/home/navaneesh/kalamiq-env/bin:/usr/local/bin:/usr/bin"
EnvironmentFile=/home/navaneesh/KalamIQ/.env
ExecStart=/home/navaneesh/kalamiq-env/bin/arq api.core.tasks.WorkerSettings
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

- [ ] **Step 4: Update deploy.sh**

Rewrite `infra/deploy.sh` to handle the full Nova deployment:

```bash
#!/usr/bin/env bash
# KalamIQ Nova deploy script — run on Ubuntu after Mac confirms tests pass
#
# Usage:
#   cd ~/KalamIQ && bash infra/deploy.sh
#
# What it does:
#   1. Pulls latest code from GitHub
#   2. Installs/updates Python dependencies
#   3. Builds Nova frontend
#   4. Restarts systemd services
#   5. Reloads nginx
#   6. Logs completion

set -euo pipefail

REPO_DIR="/home/navaneesh/KalamIQ"
VENV="/home/navaneesh/kalamiq-env/bin"
cd "$REPO_DIR"

echo "=== KalamIQ Nova Deploy ==="
echo "Started: $(date)"

# 1. Pull latest
echo "--- git pull ---"
git pull

# 2. Python deps
echo "--- pip install ---"
$VENV/pip install -q -r api/requirements.txt

# 3. Frontend build
echo "--- npm build ---"
cd apps/nova
npm ci --silent
npm run build
cd "$REPO_DIR"

# 4. Install/update systemd services
echo "--- systemd services ---"
sudo cp infra/kalamiq-api.service /etc/systemd/system/
sudo cp infra/kalamiq-worker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl restart kalamiq-api
sudo systemctl restart kalamiq-worker

# 5. nginx
echo "--- nginx ---"
sudo cp infra/nginx.conf /etc/nginx/sites-available/kalamiq
sudo ln -sf /etc/nginx/sites-available/kalamiq /etc/nginx/sites-enabled/kalamiq
sudo nginx -t && sudo systemctl reload nginx

# 6. Health check
echo "--- health check ---"
sleep 3
curl -sf http://127.0.0.1:8080/api/health || echo "WARNING: API health check failed"

echo ""
echo "=== Deploy complete: $(date) ==="
echo "Frontend: http://localhost (nginx)"
echo "API: http://127.0.0.1:8080/api/health"
echo "MCP: 127.0.0.1:8081"
```

- [ ] **Step 5: Create .env.example**

Create `.env.example` (or update existing) with all env vars documented:

```bash
# KalamIQ Nova — Environment Variables
# Copy to .env and fill in values

# Auth (REQUIRED — generate with: python -c "import secrets; print(secrets.token_urlsafe(64))")
JWT_SECRET=

# OpenAlgo
OPENALGO_HOST=http://127.0.0.1:5000
OPENALGO_API_KEY=

# LLM Providers
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
GEMINI_API_KEY=
GROK_API_KEY=
LMSTUDIO_BASE_URL=http://127.0.0.1:1234/v1
OPENCLAW_BASE_URL=http://127.0.0.1:18789

# Data
DHAN_ACCESS_TOKEN=
DUCKDB_PATH=./data/kalamiq.duckdb
REDIS_URL=redis://localhost:6379

# Alerts
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# RAG
CHROMADB_PATH=./data/chromadb
```

---

## Task 6: Performance optimization

### Rationale

With all features built across Phases 1-6, this is the right time for a performance pass. Focus on measurable wins: frontend bundle size, API response times, WebSocket latency.

- [ ] **Step 1: Frontend bundle optimization**

In `apps/nova/vite.config.ts`, add code-splitting configuration:

```typescript
build: {
  rollupOptions: {
    output: {
      manualChunks: {
        "vendor-react": ["react", "react-dom"],
        "vendor-charts": ["lightweight-charts"],
        "vendor-plotly": ["plotly.js-dist-min"],
        "vendor-motion": ["motion"],
      },
    },
  },
},
```

This splits the bundle so Plotly (500KB+) and motion (100KB+) don't block initial page load. TradingView Lightweight Charts gets its own chunk since it's only needed on chart pages.

Also verify TanStack Router's built-in code splitting is active (it should be with file-based routes).

- [ ] **Step 2: Lazy-load heavy page components**

Ensure the following pages use `React.lazy()` or TanStack Router's lazy loading:
- Analytics page (imports Plotly.js for IV surface)
- Backtest page (imports Recharts for equity curves)
- Charts page (imports lightweight-charts)

TanStack Router supports lazy route components natively. Each route file can export a `lazy` loader. Verify this is configured.

- [ ] **Step 3: Redis cache tuning**

Review and optimize Redis cache TTLs across the system:

| Key Pattern | Current TTL | Optimized TTL | Reason |
|-------------|-------------|---------------|--------|
| `ticks:{symbol}` | 5s | 2s | Stale ticks are misleading |
| `positions` | 10s | 5s | Positions change on every trade |
| `screener:snapshot` | 30s | 30s | OK — screener refreshes every 30s |
| `iv_surface:{symbol}` | 60s | 120s | IV surface is expensive and slow-changing |
| `mcp:kill_token:{token}` | N/A | 30s | New: short-lived kill switch confirmation token |
| `settings:{user_id}` | N/A | 300s | New: cache parsed settings to avoid SQLite reads |

- [ ] **Step 4: API response time audit**

Add timing middleware to FastAPI (if not already present):

```python
@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - start) * 1000
    response.headers["X-Response-Time"] = f"{elapsed:.1f}ms"
    return response
```

Target response times:
- Health check: <10ms
- Settings GET: <20ms (cached)
- Positions GET: <100ms
- Chat SSE first token: <500ms (Claude), <100ms (local)
- MCP tool invocation: <200ms (excluding broker latency)

- [ ] **Step 5: Prefers-reduced-motion respect**

Verify that the cosmic theme components (starfield, nebula, aurora) check `prefers-reduced-motion` media query. When the user selects "None" in UI Preferences, add a CSS class to the root that disables all animations:

```css
.performance-mode .starfield,
.performance-mode .nebula,
.performance-mode .aurora {
  animation: none !important;
  opacity: 0 !important;
}
```

Wire this to the `performanceMode` flag in the settings store.

---

## Task 7: Documentation updates

### Rationale

Nova replaces the entire old architecture. CLAUDE.md, AGENTS.md, and README.md must reflect the new structure so agents and developers can orient themselves correctly.

- [ ] **Step 1: Update CLAUDE.md**

Update the root `CLAUDE.md` with:

1. **Architecture section:** Replace the old file tree with the Nova structure (from spec Section 2). Keep the same format.
2. **Services on Ubuntu:** Add `kalamiq-api` (port 8080), `kalamiq-worker` (ARQ), and `kalamiq-mcp` (port 8081) alongside existing OpenAlgo (port 5000).
3. **Deploy Workflow:** Update to reference `infra/deploy.sh` and the new systemd services.
4. **Development commands:**
   - Frontend: `cd apps/nova && npm run dev` (port 3000)
   - Backend: `cd api && uvicorn main:app --reload --port 8080`
   - Redis: `redis-server`
5. **Key Patterns:** Keep existing patterns. Add: "Settings persisted in SQLite user_settings table", "MCP server on 127.0.0.1:8081 — SSH tunnel for remote access".
6. **Testing via VPN:** Add Nova dashboard URL alongside existing OpenAlgo dashboard.

Do NOT change:
- Machine configs
- Network section
- Broker section
- Bookmarked repos
- Critical rules
- Agent coordination workflow

- [ ] **Step 2: Update AGENTS.md**

Update `AGENTS.md` with the Nova codebase structure. Show the directory tree with one-line descriptions per file. Group by: frontend (apps/nova/), backend (api/), infrastructure (infra/), documentation (docs/).

- [ ] **Step 3: Update README.md**

Update `README.md` with:
- Nova branding and description
- Quick start (dev mode): 3 terminal commands
- Production deploy: `bash infra/deploy.sh`
- Architecture overview (brief, link to CLAUDE.md for full detail)
- Tech stack table
- Screenshots placeholder section
- License / credits

---

## Task 8: Integration testing and final verification

### Rationale

Phase 7 ties together all previous phases. Integration testing ensures the full system works end-to-end.

- [ ] **Step 1: End-to-end smoke tests**

Create a checklist script or manual test plan:

1. **Auth flow:** Login page -> JWT -> redirected to chat
2. **Settings:** All 6 tabs load, save, and persist across page reload
3. **MCP:** Claude Desktop can connect via MCP and invoke `get_positions()`
4. **Data import:** Trigger Dhan sync from Settings, verify Parquet files created
5. **Chat -> Trade:** Ask AI to place a paper trade, confirm tool rendering works
6. **Strategy lifecycle:** Start straddle in semi-auto, receive signal, approve
7. **Analytics:** IV surface loads 3D chart, screener refreshes
8. **Performance:** Login -> first render <2s, chat first token <500ms
9. **Production build:** `npm run build` succeeds, nginx serves correctly

- [ ] **Step 2: Production deploy test (Ubuntu)**

On Ubuntu via VPN:
1. Run `bash infra/deploy.sh`
2. Verify `sudo systemctl status kalamiq-api` is running
3. Verify `sudo systemctl status kalamiq-worker` is running
4. Verify `curl http://127.0.0.1:8080/api/health` returns OK
5. Verify nginx serves the Nova frontend at port 80
6. Verify WebSocket market data connects through nginx
7. Verify MCP server is accessible on 127.0.0.1:8081

- [ ] **Step 3: DEVLOG entry**

Append to `DEVLOG.md`:

```
## 2026-XX-XX HH:MM IST | Machine | Claude Code | Phase 7: MCP + Polish + Deploy complete

- MCP server: 12 tools + 4 resources exposed on 127.0.0.1:8081
- Data import: Dhan + jugaad pipeline with Parquet/DuckDB storage
- Settings page: 6-tab configuration UI with server persistence
- Production: nginx + systemd services + updated deploy.sh
- Performance: bundle splitting, Redis cache tuning, timing middleware
- Documentation: CLAUDE.md, AGENTS.md, README.md updated for Nova
```

---

## Dependency Graph

```
Task 0 (packages/deps)
    |
    v
Task 1 (Settings backend) ──────────> Task 4 (Settings frontend)
    |                                      |
    v                                      v
Task 2 (MCP server)                   Task 6 (Performance optimization)
    |                                      |
Task 3 (Data import pipeline)              |
    |                                      |
    +──────────────────────────────────────+
                    |
                    v
             Task 5 (Production deployment)
                    |
                    v
             Task 7 (Documentation updates)
                    |
                    v
             Task 8 (Integration testing)
```

**Parallelizable work:**
- Task 1 (Settings backend) and Task 2 (MCP server) share no code and can be built in parallel after Task 0
- Task 3 (Data import) can proceed in parallel with Tasks 1 and 2
- Task 4 (Settings frontend) depends on Task 1 (needs API endpoints)
- Task 5 (Deployment) depends on Tasks 1-4 (needs everything built to deploy)
- Task 6 (Performance) can start in parallel with Task 5
- Task 7 (Documentation) can start once Task 5 shape is known
- Task 8 (Integration) is last — verifies everything together

---

## Estimated File Counts

| Category | New Files | Modified Files |
|----------|-----------|----------------|
| Backend (api/) | 10 | 3 (main.py, database.py, requirements.txt) |
| Frontend (apps/nova/) | 8 | 3 (settings.tsx, types.ts, vite.config.ts) |
| Infrastructure (infra/) | 4 | 1 (deploy.sh) |
| Tests | 3 | 0 |
| Documentation | 0 | 3 (CLAUDE.md, AGENTS.md, README.md) |
| **Total** | **25** | **10** |

---

## Success Criteria (from spec Section 15)

Phase 7 specifically addresses:
- [ ] MCP server accessible from Claude Desktop (criteria #8)
- [ ] Login -> first chart render in <2 seconds (criteria #7, via performance optimization)
- [ ] All cosmic UI animations run at 60fps on Mac M4 (criteria #5, via performance mode)

Phase 7 enables:
- External AI agents can manage trades via MCP
- Users can configure the full platform from Settings (no .env editing)
- Historical data is importable for backtests
- Ubuntu production deployment is one command (`bash infra/deploy.sh`)
- Documentation matches reality
