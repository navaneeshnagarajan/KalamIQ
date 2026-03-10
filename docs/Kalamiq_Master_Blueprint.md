# The Definitive Master Blueprint for Autonomous Indian F&O Trading

**Project: Kalamiq** (களம் + IQ) — The Intelligent Trading Arena
**Repo:** https://github.com/navaneeshnagarajan/KalamIQ
**Built on:** OpenAlgo v2 + OpenClaw + Ollama + AlgoMirror
**Target:** Fully autonomous options selling, manual scalping, multi-broker routing
**SEBI Compliance Deadline:** April 1, 2026
**Development Tools:** Claude Max + Gemini Pro + Perplexity Pro + VS Code + Antigravity

> This document consolidates four research phases into a single actionable blueprint.
> It serves as the master context file for Claude Code, Antigravity, and all AI agents.

### Module Naming

| Module | Name | Meaning | Purpose |
|--------|------|---------|---------|
| **Parent project** | **Kalamiq** | களம் (kalam, arena) + IQ | The intelligent trading arena |
| **Scalper terminal** | **Strilox** | Strike + Lock | Manual trading terminal (3-chart CE/Spot/PE, keyboard execution) |
| **AI engine** | **Zeptiq** | Zepto (billionth) + IQ | AI/ML engine (LLM, LightGBM, RL, RAG, time series) |
| **Strategy engine** | **ThetaKine** | Theta + Kinetic | Autonomous strategy execution (straddle, strangle, ORB, regime) |
| **Screener** | **Qarvest** | Quant + Harvest | Screener & analytics (OI spurts, PCR, IV rank, payoff diagrams) |



---

## 1. Complete Hardware Inventory


### Custom Build PC — 24/7 Trading Server
| Component | Spec |
|-----------|------|
| Motherboard | ASRock H370M-HDV (Thunderbolt) |
| CPU | Intel i3-9350KF (4C/4T, 4.0GHz, NO iGPU) |
| GPU | AMD Radeon RX 6600 XT 8GB (gfx1032, ROCm 6.4) |
| RAM | 32GB DDR4 |
| SSD | 512GB NVMe (OS + apps) |
| HDD | 5TB internal (data + audit logs) |
| Display | 32" monitor |
| Network | Gigabit LAN to ER605 |
| OS | **Ubuntu Server 24.04 LTS** (HWE kernel) |
| Role | Production trading, Ollama inference (ROCm), OpenAlgo, OpenClaw |

### Acer Nitro Laptop — Development + ML Training
| Component | Spec |
|-----------|------|
| CPU | Intel i5-13420H (8C/12T, 4.6GHz) |
| GPU | NVIDIA RTX 5050 8GB (Blackwell, sm_120, CUDA 12.8) |
| RAM | 16GB DDR5 |
| SSD | 512GB NVMe |
| Thunderbolt | Yes |
| OS | **Windows 11 + WSL2 Ubuntu 24.04** |
| Role | ML training (Unsloth/QLoRA), development (Antigravity + VS Code + Claude Code) |

### MacBook Air M4 15" — Mobile Command
| Component | Spec |
|-----------|------|
| SoC | Apple M4 (10C CPU/GPU, 16C Neural Engine) |
| RAM | 16GB unified (120 GB/s bandwidth) |
| SSD | 256GB |
| OS | **macOS Sequoia** |
| Role | Claude Desktop + MCP trading, monitoring dashboard, Ollama failover, code review |

### Network & Power
| Component | Spec |
|-----------|------|
| Router | TP-Link ER605 — dual WAN (WAN1: static IP, WAN2: failover) |
| Mesh WiFi | TP-Link Deco X60 × 3 APs |
| External SSD | 1TB USB 3.2 10Gbps (backup) |
| UPS | 2kW inverter + 2×200Ah batteries (~9 hours at 200W server load) |
| VPN | WireGuard (server: 10.10.10.1, laptop: .2, mac: .3) |


---

## 2. OS Installation & Prerequisites


### Custom PC: Ubuntu Server 24.04 LTS

```bash
# 1. Download Ubuntu Server 24.04.x LTS ISO, flash to USB
# 2. Install with: minimal server, OpenSSH, LVM on 512GB SSD
# 3. Post-install:

sudo apt update && sudo apt upgrade -y
sudo apt install -y build-essential git curl wget tmux btop htop
sudo apt install -y python3.12 python3.12-venv python3-pip
sudo apt install -y nodejs npm  # Or via nodesource for v22

# ROCm 6.4 for RX 6600 XT
wget https://repo.radeon.com/amdgpu-install/6.4.3/ubuntu/noble/amdgpu-install_6.4.60403-1_all.deb
sudo dpkg -i ./amdgpu-install_6.4.60403-1_all.deb
sudo apt update
sudo amdgpu-install --usecase=rocm
sudo usermod -aG render,video $LOGNAME

# Critical: gfx1032 override
echo 'HSA_OVERRIDE_GFX_VERSION=10.3.0' | sudo tee -a /etc/environment
echo 'ROCR_VISIBLE_DEVICES=0' | sudo tee -a /etc/environment

# Ollama
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl edit ollama
# Add under [Service]:
# Environment="HSA_OVERRIDE_GFX_VERSION=10.3.0"

# OpenAlgo v2
cd /opt && sudo git clone https://github.com/marketcalls/openalgo.git
cd openalgo && pip install -r requirements.txt --break-system-packages
# Configure .env: BROKER_API_KEY, SESSION_EXPIRY_TIME=08:00, etc.

# OpenClaw
npm install -g openclaw@latest
openclaw onboard --install-daemon
# Configure: workspace/AGENTS.md, SOUL.md, HEARTBEAT.md for trading

# Node.js 22 (for OpenClaw)
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs

# WireGuard VPN server
sudo apt install -y wireguard
wg genkey | tee /etc/wireguard/privatekey | wg pubkey > /etc/wireguard/publickey
# Configure /etc/wireguard/wg0.conf (see CLAUDE_SERVER.md)
sudo systemctl enable wg-quick@wg0

# XFCE desktop (on-demand, not default)
sudo apt install -y xfce4 xfce4-goodies lightdm
sudo systemctl set-default multi-user.target

# Cockpit web admin
sudo apt install -y cockpit
sudo systemctl enable --now cockpit.socket

# Mount 5TB HDD
sudo mkdir /data
echo '/dev/sdb1 /data ext4 defaults 0 2' | sudo tee -a /etc/fstab
sudo mount -a

# BIOS: Set Restore on AC Power Loss → Power On (ASRock H370M-HDV)
```

### Acer Nitro: Keep Windows 11 + WSL2

```powershell
# Windows side:
# 1. Install Google Antigravity from antigravity-ide.com
# 2. Install VS Code
# 3. Install NVIDIA driver (latest for RTX 5050)

# WSL2 setup:
wsl --install -d Ubuntu-24.04
wsl --set-default Ubuntu-24.04

# Create .wslconfig (C:\Users\<user>\.wslconfig):
# [wsl2]
# memory=12GB
# swap=4GB
# processors=8
```

```bash
# Inside WSL2:
sudo apt update && sudo apt upgrade -y

# CUDA (auto-detected from Windows NVIDIA driver)
nvidia-smi  # Should show RTX 5050

# PyTorch 2.7+ with CUDA 12.8
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128

# Unsloth for fine-tuning
pip install unsloth
export TORCH_CUDA_ARCH_LIST="12.0"

# Claude Code
npm install -g @anthropic-ai/claude-code

# Python ML stack
pip install openalgo jugaad-data vectorbt lightgbm xgboost scikit-learn
pip install llama-index chromadb pyotp optionlab py_vollib
pip install stable-baselines3 gymnasium finrl

# WireGuard client
sudo apt install -y wireguard
# Configure /etc/wireguard/wg0.conf
```

### MacBook Air M4: macOS

```bash
# Homebrew
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Core
brew install python@3.12 node@22 rust git wireguard-tools tmux btop
brew install --cask visual-studio-code docker orbstack

# Ollama (native Metal, NOT Docker)
brew install ollama
brew services start ollama

# Claude Code
npm install -g @anthropic-ai/claude-code

# Python
pip3 install openalgo jugaad-data vectorbt lightgbm pyotp chromadb

# Google Antigravity — download from website
# WireGuard — Mac App Store
```


---

## 3. Broker Analysis & Configuration


### Broker Ranking (all 30+ OpenAlgo-supported brokers evaluated)

| Rank | Broker | Expired Options Data | WebSocket | API Free | Brokerage | Verdict |
|------|--------|---------------------|-----------|----------|-----------|---------|
| 1 | **Dhan** | 5yr minute-level with IV+OI ✅ | 5×5000 instruments ✅ | Free (25+ trades/mo) | ₹20/order | **Primary** |
| 2 | **Kotak Neo** | None ❌ | 1000 instruments | Free | **₹0** ✅ | **Execution** |
| 3 | **Upstox** | Contract-level OHLC+OI (6mo+) | Good | Free | ₹20/order | **Backup data** |
| 4 | Zerodha | None | Good | ₹500/mo | ₹20/order | Skip |
| 5 | Angel One | None | Good | Free | ₹20/order | Skip |
| 6 | Fyers | 50-level depth, 25yr daily | Excellent | Free | ₹20/order | Consider later |
| 7 | Groww | New API, limited | Basic | Free | ₹20/order | Too new |
| 8 | TradeSmart | Not in OpenAlgo | N/A | N/A | N/A | Skip |

### Recommended Multi-Broker Architecture

```
AlgoMirror (port 8000)
├── OpenAlgo Instance 1 → Dhan         (data, paper trading, backup execution)
├── OpenAlgo Instance 2 → Kotak Neo    (₹0 live execution)
├── OpenAlgo Instance 3 → Upstox      (supplementary data)
└── Family accounts      → Dhan/Kotak  (mirrored via AlgoMirror)
```

### Kotak Neo Zero Brokerage — Verified

Kotak Neo charges **₹0 brokerage + ₹0 platform fee** on ALL API orders (equity + F&O).
Only statutory charges apply (STT, exchange fees, GST, stamp duty, SEBI fees).
Savings for 100 F&O trades/day: **~₹44,000/month vs Dhan** (₹20/order).

Post April 1, 2026 STT increases: futures 0.02%→0.05%, options 0.1%→0.15%.
These are unavoidable at every broker — Kotak Neo still saves on brokerage.

### Dhan Expired Options API

```python
# POST https://api.dhan.co/v2/charts/rollingoption
# Returns: OHLCV + IV + OI + Spot + Strike
# 5 years, minute-level, ATM±10 strikes, weekly/monthly expiries
# Rate limit: 10 req/sec, 100K/day

import requests
response = requests.post("https://api.dhan.co/v2/charts/rollingoption", 
    headers={"access-token": DHAN_TOKEN},
    json={
        "exchangeSegment": "IDX_I",
        "securityId": "13",  # NIFTY
        "instrument": "OPTIDX",
        "expiryFlag": "WEEK",
        "expiryCode": 1,  # nearest
        "strike": "ATM",
        "drvOptionType": "CALL",
        "fromDate": "2024-01-01",
        "toDate": "2024-01-31",
        "interval": "5",  # 5-minute
        "requiredData": ["open","high","low","close","volume","iv","oi","spot","strike"]
    })
```

### Daily Broker Login (The 3 AM Fix)

**The session does NOT need renewal at 3 AM.** Set `SESSION_EXPIRY_TIME=08:00` in OpenAlgo `.env`.

Automated login runs at **8:30 AM IST** via cron + pyotp:

```python
# infra/auto_login.py
import pyotp, requests

# Dhan — direct token generation
totp = pyotp.TOTP('DHAN_TOTP_SECRET').now()
response = requests.post("https://auth.dhan.co/app/generateAccessToken", json={
    "client_id": DHAN_CLIENT_ID, "pin": DHAN_PIN, "totp": totp
})
# Store token, update OpenAlgo .env, restart service

# Angel One — SmartAPI SDK
from SmartApi import SmartConnect
totp = pyotp.TOTP('ANGEL_TOTP_SECRET').now()
smartApi.generateSession(USERNAME, PASSWORD, totp)

# Kotak Neo — neo_api_client SDK
from neo_api_client import NeoAPI
totp = pyotp.TOTP('KOTAK_TOTP_SECRET').now()
client = NeoAPI(consumer_key=KEY, consumer_secret=SECRET)
client.login(mobilenumber=MOBILE, password=PWD)
client.session_2fa(totp)
```

```cron
# Weekdays only, skip holidays (check via jugaad-data holidays())
30 8 * * 1-5 python3 /home/trader/infra/auto_login.py
10 9 * * 1-5 python3 /home/trader/infra/check_session.py
```


---

## 4. OpenAlgo v2 Complete Ecosystem


### Built-in Features (DO NOT rebuild these)

| Feature | Description |
|---------|-------------|
| **Option Greeks** | Black-76 model via py_vollib — Delta/Gamma/Theta/Vega/Rho/IV |
| **IV Smile** | Plotly visualization of volatility skew across strikes |
| **Option Chain** | Full chain with OI, volume, bid/ask per strike |
| **3D Volatility Surface** | Interactive surface plot |
| **ATM Straddle Chart** | Premium tracking over time |
| **GEX Dashboard** | Gamma exposure analysis |
| **OI Profile/Tracker** | Open interest distribution and changes |
| **Max Pain** | Pin risk analysis |
| **Fast Scalper** | Built-in + Tauri desktop app (L/LX/SE/SX buttons) |
| **Flow Visual Builder** | Drag-and-drop strategy nodes (orders, conditions, alerts) |
| **Historify** | DuckDB historical data with Parquet import, computed timeframes |
| **PnL Tracker** | Real-time MTM with TradingView charts, drawdown analysis |
| **Action Center** | Semi-auto/auto order approval system |
| **API Analyzer (Sandbox)** | ₹1Cr virtual capital, realistic margin, isolated DB |
| **Traffic & Latency Monitor** | Per-endpoint RTT tracking |
| **API Playground** | Bruno-style collection browser, WebSocket testing |
| **Python Strategies** | Upload, schedule, monitor .py scripts with IST/holiday awareness |
| **TradingView Webhooks** | Native integration for signal reception |
| **ChartInk Integration** | Scanner → execution pipeline |
| **Telegram Bot** | Trade alerts, position monitoring, chart generation |
| **MCP Server** | 15+ AI trading tools for Claude/Cursor/Windsurf |
| **WebSocket Proxy** | 3 modes (LTP/Quote/Depth), 3000 symbols, broker-agnostic |
| **80+ Indicators** | Numba-optimized: trend, momentum, volatility, volume, hybrid |

### All Marketcalls Repos (25+)

**Core Platform:**
- `openalgo` — Main platform (Flask + React 19, 29 brokers, 1400+ stars)
- `openalgo-desktop` — Tauri 2.0 desktop app (OS Keychain, SQLite/DuckDB)
- `openalgo-mobile` — Flutter mobile app (watchlist, orders, charts)

**Execution & Routing:**
- `algomirror` — Multi-account handler (family mirroring, trailing SL, Supertrend exits)
- `fastscalper-tauri` — Rust scalping tool (L/LX/SE/SX, voice alerts)

**Data & Charts:**
- `historify` — DuckDB historical data management
- `openquest` — Real-time tick aggregation → QuestDB + TradingView streaming
- `openalgo-pinets` — PineTS indicators + Lightweight Charts
- `openalgo-chart` — Community charting integration

**SDKs:**
- `openalgo-python-library` — Python SDK v1.0.45+ (PyPI: openalgo)
- `openalgo-node` — Node.js SDK
- `openalgo-rust` — Rust SDK (tokio async)
- `openalgo-go` — Go SDK
- `openalgo-java` — Java SDK (async WebSocket)
- `openalgo.NET` — C#/.NET SDK

**AI & Automation:**
- `openalgo-mcp` — MCP server for AI agent bridge
- `vectorbt-backtesting-skills` — VectorBT for 40+ AI agents

**Extensions:**
- `openalgo-chrome` — Chrome extension (draggable LE/LX/SE/SX)
- `OpenAlgo-Excel` — Excel add-in (VBA, WebSocket streaming in cells)
- `OpenAlgoPlugin` — AmiBroker data plugin (C++)

**Analytics:**
- `openalgo-portfoliogreeks` — Portfolio-level Greeks aggregation
- `openengine` — Event-driven backtesting engine

**Docs & Marketing:**
- `openalgo-docs` — GitBook documentation
- `openalgo-webpage` — Next.js website


---

## 5. Combined Fork Strategy (Monorepo)


### Clone all repos, merge via git subtree

```bash
mkdir ~/kalamiq && cd ~/kalamiq && git init

# Core
git subtree add --prefix=packages/openalgo https://github.com/marketcalls/openalgo.git main --squash
git subtree add --prefix=packages/algomirror https://github.com/marketcalls/algomirror.git main --squash
git subtree add --prefix=packages/fastscalper https://github.com/marketcalls/fastscalper-tauri.git main --squash
git subtree add --prefix=packages/openalgo-desktop https://github.com/marketcalls/openalgo-desktop.git main --squash

# Data
git subtree add --prefix=data/historify https://github.com/marketcalls/historify.git main --squash
git subtree add --prefix=data/openquest https://github.com/marketcalls/openquest.git master --squash

# Charts & Indicators
git subtree add --prefix=frontend/pinets https://github.com/marketcalls/openalgo-pinets.git main --squash

# SDKs
git subtree add --prefix=libs/python-sdk https://github.com/marketcalls/openalgo-python-library.git main --squash
git subtree add --prefix=libs/node-sdk https://github.com/marketcalls/openalgo-node.git main --squash

# AI
git subtree add --prefix=skills/mcp-server https://github.com/marketcalls/openalgo-mcp.git main --squash

# Analytics
git subtree add --prefix=analytics/portfoliogreeks https://github.com/marketcalls/openalgo-portfoliogreeks.git main --squash
```

### Weekly upstream sync
```bash
#!/bin/bash
# scripts/subtree-sync.sh
repos=(
  "packages/openalgo https://github.com/marketcalls/openalgo.git main"
  "packages/algomirror https://github.com/marketcalls/algomirror.git main"
  # ... all repos
)
for repo in "${repos[@]}"; do
  read -r prefix url branch <<< "$repo"
  echo "Syncing $prefix..."
  git subtree pull --prefix="$prefix" "$url" "$branch" --squash
done
```

### Third-party libraries
- TradingView Lightweight Charts v5.1.0 (Apache-2.0, npm)
- Plotly.py (MIT, pip) — IV surfaces, payoff diagrams
- Recharts (MIT, npm) — React dashboard charts
- D3.js (ISC, npm) — Custom orderflow visualization
- PineTS (MIT, npm) — Pine Script → JS transpiler
- VectorBT (MIT/GPL, pip) — Vectorized backtesting
- TA-Lib (BSD, pip) — Technical indicators
- QuantStats (Apache-2.0, pip) — Performance analytics


---

## 6. Strilox — Manual Trading Terminal


### Design: IndMoney Flash / FYERS Scalper / 1Cliq hybrid

Three synchronized TradingView Lightweight Charts v5: CE (left), Spot (center), PE (right).
Built as a **separate React app** communicating with OpenAlgo REST + WebSocket.

**Key components:**
- `ChartPanel/` — CE/Spot/PE with time-scale sync and crosshair propagation
- `OrderPanel/` — Buy/Sell CE/PE buttons, partial exits (25/50/75/100%), SL/target presets
- `OptionChain/` — Live chain with Greeks, straddle view, OI highlighting
- `Positions/` — Real-time P&L, strategy tags, square-off-all
- Keyboard: `Shift+↑` Buy, `Shift+↓` Sell, `F6` Close All, `F7` Cancel All

**Execution via OpenAlgo API:**
- `placesmartorder` for all orders (position-aware, prevents duplicates)
- `splitorder` for large orders (tranche execution)
- `optionsmultiorder` for spreads/condors
- WebSocket mode=2 (Quote) for real-time OHLCV + volume


---

## 7. Fully Autonomous Trading Architecture


### PDEL Cycle: Perception → Decision → Execution → Learning

**Daily Lifecycle:**
```
08:00  SESSION_EXPIRY_TIME (OpenAlgo resets)
08:30  auto_login.py generates fresh broker tokens (pyotp)
09:00  Pre-market: download OI, compute max pain, FII/DII analysis
09:10  check_session.py verifies all brokers connected
09:15  Market opens — WebSocket connects, ORB range establishing
09:30  Regime detection: VIX + ADX + PCR → strategy selection
09:45  Entry execution: straddle/strangle/scalp via OpenAlgo API
10:00-14:30  Position management: trailing SL, adjustments, theta harvesting
14:30  Wind-down: no new entries, monitor existing
15:15  Square off all MIS positions (closeposition API)
15:30  Market close, WebSocket disconnect
16:00  Post-market: P&L calc, trade journal, strategy attribution
18:00  Nightly: NSE bhav copy download, data archival
22:00  Optional: ML model retrain trigger
```

### Five-Layer Safety Architecture

1. **Order validation**: Price ±5% LTP, qty limits, symbol check, duplicate detection
2. **Strategy controls**: Per-strategy max drawdown, max positions, OPS throttle (8/sec)
3. **Portfolio risk**: 3% daily loss → pause, 15% drawdown → kill, 60% margin cap, Greeks limits
4. **System watchdog**: Independent process, restarts services, triggers graceful shutdown
5. **Human override**: Telegram `/killswitch`, Cockpit web UI, ER605 network cut

### Market Regime Detection

```
VIX < 13, ADX < 20  → Calendar spreads, diagonal spreads
VIX 13-18, ADX < 25 → Short straddle, strangle, iron condor (PRIMARY)
VIX 13-18, ADX > 25 → Directional credit spreads
VIX 18-25            → Hedged structures, reduced size
VIX > 25             → Long straddle/strangle or wide iron condors
```


---

## 8. Zeptiq — AI/ML Engine


### Per-GPU Model Assignment

**RX 6600 XT (server, ROCm, 24/7):**
- Qwen3 8B Q4_K_M (~6.5GB) — primary trading analyst
- nomic-embed-text (~300MB CPU) — RAG embeddings
- Qwen3 4B Q4_K_M (~3.5GB) — fast fallback

**RTX 5050 (laptop, CUDA, training):**
- Same inference models + QLoRA fine-tuning via Unsloth
- 8B models: batch_size=1, lora_rank=16, gradient checkpointing
- Training: ~30-60 min for 1000 examples × 3 epochs

**M4 MacBook (Metal/MLX, mobile):**
- Qwen3 8B Q4_K_M (~6.5GB, ~30 tok/s via Ollama)
- Failover inference node (OLLAMA_HOST=0.0.0.0:11434)

### Time Series Models (all CPU-capable)
- IBM TTM (1M params) — primary forecaster, outperforms larger models
- Chronos-Bolt (120M) — fast ensemble partner
- LightGBM — signal generation from 50+ engineered features

### RAG Pipeline
LlamaIndex + ChromaDB + Ollama + nomic-embed-text
Index: OpenAlgo docs, strategy playbooks, trade history, NSE circulars

### RL for Position Management
FinRL + Stable-Baselines3 PPO — tiny models (100K-500K params, CPU)
State: positions + Greeks + P&L + DTE + IV + VIX


---

## 9. Historical Data Pipeline


### Data Sources

| Source | Coverage | Granularity | Fields | Cost |
|--------|----------|-------------|--------|------|
| Dhan Rolling Options | 5 years | 1/5/15/25/60 min | OHLCV + IV + OI + Spot | ₹499/mo data sub |
| Upstox Expired | 6+ months | 1/5/15/30/60 min, daily | OHLCV + OI (no IV) | ₹499/mo |
| NSE Bhav Copy (jugaad-data) | 11+ years | Daily EOD | OHLC + OI + volume + settle | Free |
| NSE Live (jugaad-data) | Real-time | Tick/snapshot | Option chain, quotes, FII/DII | Free |

### Storage Distribution

| Location | Data | Size |
|----------|------|------|
| 512GB SSD | OS + apps + active DuckDB (6 months) | ~150GB used |
| 5TB HDD (/data) | Full Parquet archive + bhavcopies + audit logs | ~200-500GB |
| 1TB External SSD (/backup) | rsync mirror of /data | Mirror |

### Download Strategy
```bash
# Dhan: Loop 30-day windows × 5 years × 4 indices × 21 strikes × 2 types × 3 expiries
# ~80,000 API calls → 1-2 days at 100K/day limit
python data/dhan_downloader.py --underlying NIFTY BANKNIFTY FINNIFTY SENSEX --years 5

# Upstox: Contract-level for recent 6 months
python data/upstox_downloader.py --symbols NIFTY BANKNIFTY --months 6

# NSE bhavcopies: 11+ years daily
python data/jugaad_fetcher.py --bhavcopies --from 2015-01-01

# Storage: Parquet (ZSTD compressed, Hive partitioned by underlying/year/month)
# Import to DuckDB: INSERT INTO options SELECT * FROM read_parquet('/data/options/**/*.parquet')
```


---

## 10. ThetaKine — Trading Strategies


### Primary: ATM Straddle with Rolling Adjustments
- Sell ATM CE + PE at 9:45-10:00 AM (after opening noise settles)
- Roll when underlying moves ±0.4% (NIFTY) or ±0.5% (BANKNIFTY)
- Maximum 3 rolls per day, forced exit at 3:15 PM
- Expected win rate: 65-75%, risk/reward ~1:2.5
- Capital: ₹3-4 lakhs per BANKNIFTY lot (conservative)

### Secondary: OI-Based Short Strangle
- Sell at max Put OI (support) and max Call OI (resistance) strikes
- Target 15-25 delta each side
- Exit at 50-70% of premium collected
- Win rate: 60-64%

### Scalping: ORB 15-minute + VWAP Bounce
- ORB: Mark first 15 min high/low, trade breakout on 5-min close
- VWAP: Buy calls on VWAP bounce with bullish candle, target 15-25 pts
- Win rate: 65-70%

### Position Sizing
- Quarter Kelly (25% of Kelly Criterion output)
- Max 3% of capital per trade
- Max 2% daily loss → pause
- Max 15% drawdown → kill switch

### Time-of-Day Windows
| Window | Action |
|--------|--------|
| 9:15-9:30 | Observe only (extreme volatility) |
| **9:30-10:30** | **Best setups: ORB, directional buying** |
| 10:30-12:00 | Trend-following, pullback entries |
| 12:00-1:30 | Dead zone — avoid |
| 1:30-2:30 | VWAP scalping, theta harvesting |
| 2:30-3:30 | Position squaring, avoid new entries |


---

## 11. AlgoMirror Multi-Broker Routing


### Architecture
AlgoMirror (port 8000) → multiple OpenAlgo instances:
- Instance 1 (port 5000): Dhan — data + paper + backup execution
- Instance 2 (port 5001): Kotak Neo — ₹0 brokerage live execution
- Family accounts: mirrored proportionally by available margin

### Key Features
- ThreadPoolExecutor parallel order placement across all accounts
- Dynamic lot sizing (proportional to available margin per account)
- AFL-style Trailing Stop Loss (peak P&L ratcheting)
- Supertrend-based exits (Pine Script v6, Numba JIT)
- Trade quality grading: A (95% fill), B (65%), C (36%)
- Holiday-aware scheduling (database-driven)
- Risk Event Audit Logging with timestamps

### Cost Savings
100 F&O option trades/day via Kotak Neo: **₹0 brokerage**
Same via Dhan: ₹2,000/day = **₹5.3 lakh/year saved**


---

## 12. Qarvest — Screening & Free Data Layer


### jugaad-data (pip install jugaad-data)
- Historical equity/F&O: `stock_df()`, `derivatives_df()` with OI/change-in-OI
- NSE bhavcopies: `bhavcopy_save()`, `bhavcopy_fo_save()`
- Live: `NSELive().option_chain()`, `stock_quote()`, `all_indices()`, `tick_data()`
- RBI data: policy rates, T-bill rates, deposit rates
- `holidays()` — for skipping weekends/holidays in cron jobs
- Rate limit: 1 req/3 sec live, 1 req/sec historical

### nsefin (pip install nsefin)
- Pre-market data: `get_pre_market_info(category="FO")`
- Built-in Greek computation: `compute_greek(option_chain, strike_diff=50)`

### ChartInk (native in OpenAlgo)
- Technical screener with 4000+ indicators
- Webhook alerts → OpenAlgo execution pipeline
- Custom scan clauses for OI patterns, volume spikes, EMA crossovers


---

## 13. Backtesting


### Primary: VectorBT (fast parameter sweeps)
- 1M+ simulations in ~20 seconds (NumPy + Numba)
- Walk-forward optimization with TimeSeriesSplit
- Integrated with OpenAlgo via backtesting skills

### Secondary: Backtrader (event-driven validation)
- Realistic execution simulation
- Community openalgo-backtrader bridge exists
- Walk-forward + Monte Carlo (10,000+ randomized sequences)

### Using REAL Expired Options Data
Backtest on actual Dhan historical premiums (not reconstructed).
This captures real IV dynamics, liquidity, and event-driven spikes.

### Anti-Overfitting Protocol
- 30 rolling walk-forward windows (2yr in-sample, 180d out-of-sample)
- Minimum 100 trades for statistical significance
- Parameter stability check (profitable across a range, not one point)
- Required: Sharpe >1.0, max DD <15%, profit factor >1.5


---

## 14. SEBI Compliance (April 1, 2026)


### Key Requirements
- **10 OPS threshold**: Below 10 orders/sec → Generic Algo ID (no registration needed)
- **Static IP**: Mandatory — ER605 WAN1 registered with brokers
- **Daily session logout**: Automatic at 8:00 AM (SESSION_EXPIRY_TIME in .env)
- **Kill switch**: Telegram + Cockpit + network kill
- **5-year audit logs**: DuckDB + logrotate on 5TB HDD
- **Indian hosting**: Home server with static Indian IP qualifies

### What You DON'T Need
- No algo registration if staying below 10 OPS (use Generic Algo ID)
- No Research Analyst license for personal algorithms
- No exchange approval for self-developed algos (personal/family use only)


---

## 15. Development Workflow


### AI Tool Assignment

| Tool | Plan | Use For |
|------|------|---------|
| **Claude Code** | Claude Max | Terminal-based coding, refactoring, debugging |
| **Claude Desktop + MCP** | Claude Max | Natural language trading, Cowork file management |
| **Antigravity IDE** | Gemini Pro | Large codebase review (1M tokens), Manager View parallel agents |
| **Perplexity Pro** | Perplexity Pro | Strategy research, API doc analysis, news sentiment |
| **VS Code** | N/A | Remote SSH to server, extension ecosystem |

### All three IDEs on all three machines
Every machine gets: VS Code + Antigravity + Claude Code

### Remote Development Pattern
```bash
# From laptop or MacBook → trading server
ssh trader@10.10.10.1  # Via WireGuard

# VS Code Remote SSH
# Host: 10.10.10.1, User: trader

# Claude Code on server (via SSH)
cd ~/kalamiq && claude
```


---

## 16. Additional Capabilities to Build


### High Priority
- Telegram bot: trade notifications, /positions, /killswitch, OI alerts
- OI spurt detector: polls NSE chain every 3 min, Telegram alert on threshold
- PCR extreme alerts: bullish <0.8, bearish >1.2
- FII/DII flow tracker: daily institutional activity vs market levels
- Brokerage calculator: cross-broker cost comparison with post-April 2026 STT

### Medium Priority
- Options payoff diagrams (OptionLab or opstrat)
- IV surface visualization (Plotly 3D)
- Portfolio margin optimizer (SPAN calculation)
- Earnings calendar with IV crush analysis
- Tax optimizer (STT tracking, turnover computation, loss harvesting)

### Lower Priority
- Voice-based trading via OpenClaw
- OpenClaw trade copytrading for family
- Sector rotation tracker
- Custom screener UI in Strilox terminal


---

## 17. 20-Week Implementation Roadmap


### Phase 1: Foundation (Weeks 1-3)
- Week 1: Ubuntu Server install, ROCm + Ollama, ER605 + WireGuard, Cockpit
- Week 2: OpenAlgo v2 + Dhan + Sandbox, OpenClaw, monorepo setup
- Week 3: WSL2 + CUDA + Unsloth on laptop, all IDEs configured, MacBook setup

### Phase 2: Data Pipeline (Weeks 4-6)
- Week 4: Dhan 5-year expired options download (NIFTY + BANKNIFTY)
- Week 5: FINNIFTY + SENSEX + stocks, Upstox supplementary, NSE bhavcopies
- Week 6: Daily incremental pipeline, IV calculation, OpenQuest real-time ticks

### Phase 3: Strategies + Backtesting (Weeks 7-9)
- Week 7: Top 3 strategies backtested on real data (straddle, strangle, ORB)
- Week 8: Walk-forward optimization, Monte Carlo, regime detector
- Week 9: Paper trading on Dhan Sandbox, 5-layer safety validation

### Phase 4: Manual Terminal (Weeks 10-11)
- Week 10: Strilox scalping terminal (3-chart layout, order panel, keyboard trading)
- Week 11: Option chain integration, positions panel, P&L tracking

### Phase 5: AI/ML Integration (Weeks 12-14)
- Week 12: RAG pipeline (ChromaDB + LlamaIndex + Ollama)
- Week 13: LightGBM signal model + time series forecasting (TTM/Chronos)
- Week 14: OpenClaw autonomous agent with persistent memory

### Phase 6: Multi-Broker + AlgoMirror (Weeks 15-16)
- Week 15: Kotak Neo integration, AlgoMirror multi-account routing
- Week 16: Family account mirroring, failover testing

### Phase 7: Live Deployment (Weeks 17-18)
- Week 17: Go live with 2-3 lots, highest-confidence strategy, manual monitoring
- Week 18: Add second strategy, increase to 5-7 lots

### Phase 8: Advanced (Weeks 19-20)
- Week 19: QLoRA fine-tune on trading data, RL position management
- Week 20: Full autonomy, comprehensive alerting, documentation
