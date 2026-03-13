# KalamIQ Development Log

**Every agent MUST read this before starting work and APPEND after completing work.**

Format:
```
## YYYY-MM-DD HH:MM IST | Machine | Agent | Summary
- What was done
- What was changed
- What's next
```

---

## 2026-03-13 02:00 IST | All Machines | Claude.ai Chat | Week 1 Complete — Final State

### Infrastructure (all verified working)
- Ubuntu 24.04 Desktop on Custom PC (192.168.8.50, 32GB RAM, RX 6600 XT)
- 5TB HDD mounted at /data (ext4, fstab, 4.3TB free)
- ROCm 6.4 + RX 6600 XT (HSA_OVERRIDE_GFX_VERSION=10.3.0)
- OpenAlgo v2 + Dhan Sandbox ₹1Cr (gunicorn+eventlet systemd, 0.0.0.0:5000)
- OpenClaw 2026.3.8 gateway (systemd user service, port 18789, LAN bind, LM Studio backend)
- LM Studio on all 3 machines with LM Link connected (E2E encrypted model sharing)
- WireGuard VPN mesh (10.10.10.0/24, auto-connect on all devices)
- Dual WAN: ACT 500Mbps primary, BSNL 200Mbps failover
- DDNS: kalamiq.ddns.net (auto-updated every 10s from Ubuntu)
- Cockpit web admin (port 9090)
- Docker 27.5.1 installed on Ubuntu
- fail2ban + UFW firewall configured
- Claude Code + VS Code + Antigravity on all 3 machines
- Claude Desktop on Mac + Windows
- GitHub Desktop on Mac + Windows
- GitNexus codebase intelligence installed
- First sandbox trade placed: NIFTY17MAR2623650CE, BUY, 65 qty, Order ID 26031228105022

### LLM Configuration
- Ubuntu: LM Studio GUI, Qwen 3.5 9B Q4_K_M, 29.74 tk/s, port 1234
- Nitro: LM Studio GUI, Qwen 3.5 9B Q4_K_M, 37.37 tk/s (dedicated GPU only, shared OFF)
- Mac: LM Studio GUI, Qwen3 8B MLX 4-bit, 21.18 tk/s
- Ollama COMPLETELY REMOVED from all machines
- OpenClaw uses LM Studio via openai-completions API (NOT anthropic-messages — Qwen jinja bug)
- OpenClaw context: 32768 (minimum 16K needed — system prompt is ~10K tokens)

### Key Decisions Made
- Gunicorn+eventlet for OpenAlgo (not python app.py — Werkzeug blocks in systemd)
- OpenAlgo bound to 0.0.0.0:5000 (not 127.0.0.1 — allows VPN access)
- OpenClaw bind=lan (not loopback — allows VPN access, but Control UI needs SSH tunnel)
- LM Studio replaces Ollama everywhere (better GPU utilization, GUI, LM Link)
- No WSL2 heavyweight setup — minimal install for Unsloth only (Week 19)
- SESSION_EXPIRY_TIME=08:00 (not 3AM — pyotp auto-login at 8:30 AM)
- ACT Fibernet as primary WAN (500Mbps > BSNL 200Mbps)
- ER605 policy routing ensures server always uses ACT

### Files in Repo
- CLAUDE.md — project context (all agents read this)
- README.md — GitHub readme
- DEVLOG.md — this file (agent change log)
- AGENTS.md — GitNexus codebase structure
- .claude/skills/gitnexus/ — 6 codebase skills
- docs/OPERATIONS_GUIDE.md — Week 2+ step-by-step tasks
- docs/Kalamiq_Master_Blueprint.md — master architecture
- docs/Autonomous_Indian_F_and_O_Platform__Enhancement_Blueprint.md — enhancements
- docs/The_Definitive_Master_Blueprint_for_Autonomous_Indian_F_and_O_Trading.md — original research
- docs/KalamIQ-machine-configs/CLAUDE_SERVER.md — Ubuntu config
- docs/KalamIQ-machine-configs/CLAUDE_DEV.md — Windows config
- docs/KalamIQ-machine-configs/CLAUDE_MAC.md — Mac config

### Known Issues
- OpenClaw Control UI needs SSH tunnel from Mac/Windows (WebCrypto browser security)
- LM Studio must be running + model loaded (32K context) before OpenClaw responds
- npm on Windows needs `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`
- LM Studio .deb on Ubuntu needs --no-sandbox flag (space in /opt/LM Studio/ path)
- No-IP DDNS credentials were exposed in setup chat — ROTATE THEM
- Dhan static IPs (both WANs) — verify registration at web.dhan.co

### Pending (NOT done — Week 2+)
- TOTP auto-login script (pyotp cron at 8:30 AM)
- Dhan expired options data download → Parquet → /data
- openchart library install
- First ThetaKine strategy backtest (ATM straddle)
- Telegram bot for trade alerts
- OpenClaw workspace customization (SOUL.md, AGENTS.md, HEARTBEAT.md)
- agency-agents install on all machines
- FinRL setup for RL position management
- Backup cron to external SSD
- NUT/UPS monitoring
- SSH tunnel auto-start for Mac/Windows OpenClaw access
- Kotak Neo broker setup (₹0 execution)
- Upstox broker setup (backup)
- AlgoMirror multi-broker routing

### Next: Week 2
1. TOTP auto-login (pyotp cron) — Ubuntu
2. Install openchart library — Ubuntu
3. Dhan expired options download → Parquet → /data — Ubuntu
4. First ThetaKine strategy backtest (ATM straddle) — Any machine
5. Telegram bot for trade alerts — Ubuntu

---

## 2026-03-13 18:30 IST | Acer Nitro (Windows) | Claude Code | Week 2 Task 1 — infra/auto_login.py

### Created: infra/auto_login.py
- Dhan TOTP auto-login script using pyotp
- Calls `POST https://auth.dhan.co/app/generateAccessToken` with client_id, pin, totp
- TOTP timing edge case: waits if <5 seconds left in 30-second period
- 3 retries with 30-second intervals on failure
- Skips weekends + NSE holidays (via jugaad-data `NSELive().holidays()`)
- Updates OpenAlgo .env (`BROKER_API_KEY = 'clientid:::apikey'`) with fresh token
- Restarts OpenAlgo systemd service after token update
- All credentials from environment variables (DHAN_TOTP_SECRET, DHAN_CLIENT_ID, DHAN_PIN)
- Logs to stdout (cron redirects to /var/log/trading/login.log)

### Deploy on Ubuntu
```bash
cd ~/KalamIQ && git pull
sudo mkdir -p /var/log/trading && sudo chown navaneesh:navaneesh /var/log/trading

# Set env vars (add to ~/.bashrc or /etc/environment or cron MAILTO):
export DHAN_TOTP_SECRET="base32_secret_from_2fa_qr_code"
export DHAN_CLIENT_ID="your_dhan_client_id"
export DHAN_PIN="your_6digit_pin"

# Add cron:
crontab -e
# 30 8 * * 1-5 DHAN_TOTP_SECRET=xxx DHAN_CLIENT_ID=xxx DHAN_PIN=xxx cd ~/KalamIQ && python3 infra/auto_login.py >> /var/log/trading/login.log 2>&1
```

### What's next
- Deploy + test on Ubuntu with sandbox credentials
- Build infra/check_session.py (health check at 9:10 AM)
- Task 2: data/dhan_downloader.py

---

## 2026-03-13 11:55 IST | Acer Nitro (Windows) | Antigravity | Week 2 Task 2 — data/dhan_downloader.py

### Created: data/dhan_downloader.py
- Dhan API to fetch rolling options (POST /v2/charts/rollingoption)
- Implemented rate limiting structure (100K requests/day loop checking)
- Saves 5-year data into Pandas and writes to Hive-partitioned Parquet files
- Uses pyarrow and ZSTD compression for DuckDB compatibility
- Features checkpoints save mechanism to pause/resume interrupted downloads

### Deploy on Ubuntu
```bash
cd ~/KalamIQ && git pull
source ~/openalgo/.venv/bin/activate
python3 data/dhan_downloader.py --output /data/options_history/
```

### What's next
- Install required openchart and optionlab libraries
- Begin first ThetaKine strategy backtest (ATM straddle)

---

## 2026-03-13 20:00 IST | MacBook M4 | Claude Code (Opus 4.6) | Code Review + Strilox Architecture Spec

### Reviewed: infra/auto_login.py (from Windows)
- **Status: LGTM** — clean, well-structured, production-ready
- TOTP timing safety margin handles edge case where code expires mid-request
- Holiday check via jugaad-data with graceful fallback
- Retry loop (3x, 30s intervals) is reasonable
- Credentials from env vars only — no hardcoded secrets
- Note: uses `date | None` union syntax (Python 3.10+ only, fine for Ubuntu 3.12)

### Reviewed: data/dhan_downloader.py (from Windows)
- **Status: Functional, minor issues flagged for Ubuntu testing**
- Timestamp parsing (line 139): fragile `pd.to_datetime` guess logic — needs testing against real Dhan API responses
- Rate limiting: 50ms sleep is below Dhan's 10 req/sec limit (should be 100ms+)
- Checkpointing empty responses: permanently skips windows with no data — could miss transient API failures
- Only NIFTY + BANKNIFTY targets — blueprint calls for FINNIFTY + SENSEX too (minor, add later)
- Hive-partitioned Parquet with ZSTD compression is correct for DuckDB

### Created: strilox/README.md — Architecture Specification
- Tech stack: React 19 + Vite 6 + TypeScript 5.7 + TradingView Lightweight Charts v5 + PineTS + Zustand + Tailwind
- Full directory tree: 7 source modules (charts, scalper, optionchain, positions, hooks, store, types/utils)
- Data flow: OpenAlgo REST/WS → hooks → Zustand stores → UI
- 14 REST endpoints mapped, 3 WebSocket modes documented
- 16 keyboard shortcuts, screen layout mockup, responsive breakpoints
- Chart synchronization via LW Charts v5 subscribeTimeScaleChange + subscribeCrosshairMove
- 8 safety mechanisms, 15-step implementation order, env vars template

### What's Next
- Deploy + test auto_login.py on Ubuntu with Dhan sandbox credentials
- Build infra/check_session.py (health check at 9:10 AM)
- Test dhan_downloader.py against real Dhan API on Ubuntu
- Strilox build begins Weeks 7-9 — spec is ready

---

## 2026-03-13 21:30 IST | Acer Nitro (Windows) | Claude Code (Opus 4.6) | Week 2 Task 3 — thetakine/base.py + straddle_v1.py

### Created: thetakine/base.py — Abstract BaseStrategy
- `StrategyConfig` dataclass: symbol, exchange, product_type, lot_size, max_rolls, entry_time, exit_time, risk_params, OpenAlgo host/key
- `RiskParams` dataclass: max_loss_per_day, max_loss_per_trade, max_position_value, trailing_sl_points
- `BacktestResult` dataclass: total_trades, winners, losers, gross_pnl, net_pnl, max_drawdown, sharpe_ratio, win_rate, profit_factor, daily_pnl series
- `Trade` dataclass: timestamp, symbol, action, quantity, price, order_id, tag
- `BaseStrategy` abstract class with:
  - `entry()`, `adjust()`, `exit()` — abstract methods
  - `backtest(df)` — abstract, accepts Dhan Parquet DataFrame
  - `run_live()` — full session loop (entry → adjust → exit) with poll interval
  - `place_order()` — wraps OpenAlgo `placesmartorder`
  - `close_all()` — wraps OpenAlgo `closeposition`
  - `get_spot_price()` — fetches LTP via OpenAlgo quotes
  - `get_atm_strike()` — rounds spot to nearest strike interval
- `is_trading_day()` — skips weekends + NSE holidays via jugaad-data (graceful fallback)
- IST timezone via `zoneinfo.ZoneInfo("Asia/Kolkata")`

### Created: thetakine/straddle_v1.py — ATM Short Straddle
- Inherits `BaseStrategy`, implements all abstract methods
- Entry: 10:00 AM, sell ATM CE + PE via `placesmartorder` (position_size=-lot_size)
- Roll trigger: spot moves ±0.4% from entry reference → close both legs, re-enter at new ATM
- Max 3 rolls/day, forced exit 3:15 PM
- Live mode: connects to OpenAlgo at configurable host (default http://10.10.10.1:5000)
- Backtest mode: reads Dhan Parquet DataFrame (timestamp, OHLCV, IV, OI, spot, strike, symbol)
  - Walks minute bars per day, simulates entry/roll/exit
  - Computes: Sharpe (annualized √252), max drawdown, win rate, profit factor
- CLI: `python -m thetakine.straddle_v1 --mode backtest --data /data/options_history/`
- CLI: `python -m thetakine.straddle_v1 --mode live --apikey KEY --host http://10.10.10.1:5000`

### What's Next
- Download Dhan data on Ubuntu → run first backtest with real Parquet data
- Build more strategies: strangle_oi.py, orb_scalp.py
- Build alerts/telegram_bot.py (Week 2 Task 5)

---

## 2026-03-13 14:23 IST | Acer Nitro (Windows) | Antigravity | Week 2 Task 5 — alerts/telegram_bot.py

### Created: alerts/telegram_bot.py
- Built a Telegram bot using `python-telegram-bot` (v20+ async API)
- Commands: `/positions`, `/funds`, `/orders`, `/pnl`, `/killswitch`
- `/killswitch` invokes both `/cancelallorder` and `/closeposition` API endpoints
- Includes `/pnl` to calculate today's realized + unrealized P&L
- Polling mechanism checks `/tradebook` every 30 seconds during market hours (09:15 - 15:30 IST) to alert on new trade fills
- Job queue schedules a daily summary message with total PnL at 4:00 PM IST 
- Credentials read securely from environment variables (`TELEGRAM_BOT_TOKEN`, `OPENALGO_API_KEY`, `OPENALGO_HOST`)

### Deploy on Ubuntu
```bash
cd ~/KalamIQ && git pull
source ~/openalgo/.venv/bin/activate
pip install python-telegram-bot httpx
# Create a systemd service or run via tmux:
export TELEGRAM_BOT_TOKEN="your_bot_token"
export OPENALGO_API_KEY="your_api_key"
export OPENALGO_HOST="http://10.10.10.1:5000"
python3 alerts/telegram_bot.py
```

### What's next
- Need to deploy the bot on Ubuntu as a background service
- Next pending task is Qarvest analytics or Strilox UI
