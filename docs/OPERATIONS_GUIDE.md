# KalamIQ — Week 2+ Operations Guide

**Last updated:** March 12, 2026 (end of Week 1)
**Status:** All infrastructure operational. Ready for development.

This document is the single source of truth for continuing KalamIQ development across all three machines. Every agent (Claude Code, Antigravity, VS Code) should read this before starting work.

---

## How Agents Stay in Sync

All three machines share context through this Git repo:

```
Machine A (any agent) makes changes → git commit → git push
Machine B (any agent) → git pull → sees all changes
Machine C (any agent) → git pull → sees all changes
```

**Rules for every agent session:**
1. `git pull` before starting work
2. Read `CLAUDE.md` (project root) for full context
3. Read `AGENTS.md` for codebase structure
4. Read this file (`docs/OPERATIONS_GUIDE.md`) for current status and tasks
5. `git commit` + `git push` after completing work

**Machine-specific context** lives in `~/.claude/CLAUDE.md` (NOT in the repo). Each machine has its own copy from `docs/KalamIQ-machine-configs/`.

---

## Current System Status

### Services Running on Ubuntu (192.168.8.50 / 10.10.10.1)

| Service | Port | Command to check |
|---------|:----:|-----------------|
| OpenAlgo | 5000 | `sudo systemctl status openalgo` |
| OpenClaw | 18789 | `ps aux \| grep openclaw` |
| Ollama | 11434 | `sudo systemctl status ollama` |
| LM Studio | 1234 | Open GUI app |
| WireGuard | 51820 | `sudo wg show` |
| DDNS Watcher | — | `sudo systemctl status ddns-watch` |
| Cockpit | 9090 | Browser: http://127.0.0.1:9090 |
| fail2ban | — | `sudo systemctl status fail2ban` |
| UFW | — | `sudo ufw status` |

### Access from Other Machines (via VPN)

| Service | URL |
|---------|-----|
| OpenAlgo Dashboard | http://10.10.10.1:5000 |
| OpenAlgo API | http://10.10.10.1:5000/api/v1/ |
| Cockpit | http://10.10.10.1:9090 |
| OpenClaw | http://10.10.10.1:18789 |
| Ollama API | http://10.10.10.1:11434 |
| LM Studio API | http://10.10.10.1:1234 |

### OpenAlgo API Key

Get from: http://127.0.0.1:5000 → Settings → API Key (on Ubuntu)
Or via VPN: http://10.10.10.1:5000 → Settings → API Key

### Sandbox Mode

OpenAlgo is in **Analyzer/Sandbox mode** with ₹1,00,00,000 (1 Crore) virtual capital.
All trades are simulated. Order IDs prefixed with "SB-".
Toggle: OpenAlgo Dashboard → Settings → API Analyzer Mode

---

## Week 2 Tasks — Step by Step

### Task 1: First Sandbox Trade (Ubuntu)

**On Ubuntu, open terminal:**

```bash
cd ~/KalamIQ
claude
```

**Tell Claude Code:**
```
Read CLAUDE.md. Then place a test sandbox trade on OpenAlgo:
- Buy 1 lot NIFTY ATM CE
- Use the placeorder API at http://127.0.0.1:5000/api/v1/placeorder
- API key is in OpenAlgo Settings page
- Use product type MIS (intraday)
- Symbol format: NIFTY28MAR26XXXCE (replace XXX with current ATM strike)
```

**Or do it manually with curl:**

```bash
# Get current NIFTY price first
curl -s -X POST http://127.0.0.1:5000/api/v1/quotes \
  -H "Content-Type: application/json" \
  -d '{"apikey":"YOUR_API_KEY","symbol":"NIFTY","exchange":"NSE"}'

# Place order (replace strike with ATM)
curl -s -X POST http://127.0.0.1:5000/api/v1/placeorder \
  -H "Content-Type: application/json" \
  -d '{
    "apikey":"YOUR_API_KEY",
    "symbol":"NIFTY28MAR2623000CE",
    "exchange":"NFO",
    "action":"BUY",
    "quantity":"75",
    "pricetype":"MARKET",
    "product":"MIS"
  }'
```

**Verify in dashboard:** http://127.0.0.1:5000 → Order Book → should show SB-prefixed order.

### Task 2: TOTP Auto-Login Script (Ubuntu)

**Create the auto-login script:**

```bash
mkdir -p ~/KalamIQ/infra
```

**Tell Claude Code:**
```
Create ~/KalamIQ/infra/auto_login.py that:
1. Uses pyotp to generate Dhan TOTP code
2. Calls Dhan's token generation API
3. Stores the token for OpenAlgo
4. Handles timing edge cases (wait if <5 seconds left in TOTP period)
5. Retries 3 times with 30-second intervals
6. Logs to /var/log/trading/login.log
7. Skips weekends and NSE holidays (use jugaad-data holidays)
8. Sends Telegram alert on failure

Read the OpenAlgo docs for Dhan broker login flow.
The TOTP secret will come from environment variable DHAN_TOTP_SECRET.
```

**Set up cron:**

```bash
sudo mkdir -p /var/log/trading
sudo chown navaneesh:navaneesh /var/log/trading

# Add to crontab
crontab -e
# Add these lines:
30 8 * * 1-5 cd ~/KalamIQ && python3 infra/auto_login.py >> /var/log/trading/login.log 2>&1
10 9 * * 1-5 cd ~/KalamIQ && python3 infra/check_session.py >> /var/log/trading/health.log 2>&1
```

### Task 3: Install openchart Library (Ubuntu)

```bash
source ~/openalgo/.venv/bin/activate
pip install openchart
```

**Test:**
```python
from openchart import NSEData
from datetime import datetime, timedelta

nse = NSEData()
end = datetime.now()
start = end - timedelta(days=30)
data = nse.historical('NIFTY 50', 'IDX', start, end, '1d')
print(data)
```

### Task 4: Dhan Expired Options Data Download (Ubuntu)

**Tell Claude Code:**
```
Create ~/KalamIQ/data/dhan_downloader.py that:
1. Uses Dhan's Rolling Option API (POST /v2/charts/rollingoption)
2. Downloads NIFTY + BANKNIFTY 5-year expired options data
3. Parameters: 1-minute interval, ATM±10 strikes, weekly+monthly expiries
4. Loops through 30-day windows (API constraint)
5. Saves as Parquet files to /data/options/
6. Includes IV, OI, volume, spot price
7. Handles rate limits (100K requests/day)
8. Implements checkpoint/resume for interrupted downloads
9. Logs progress

Reference: docs/The_Definitive_Master_Blueprint_for_Autonomous_Indian_F_and_O_Trading.md
Section 7 has the exact API details.
```

### Task 5: First Strategy Backtest (Any Machine)

**Tell Claude Code:**
```
Create ~/KalamIQ/thetakine/straddle_v1.py that:
1. Implements ATM short straddle with rolling adjustments
2. Uses real expired options data from /data/options/ Parquet files
3. Entry: 10:00 AM, sell ATM CE + PE
4. Roll when underlying moves ±0.4% from reference
5. Max 3 rolls per day
6. Exit: 3:15 PM forced square-off
7. Backtest using vectorbt
8. Output: Sharpe ratio, max drawdown, win rate, profit factor

Reference: docs/Kalamiq_Master_Blueprint.md for strategy details.
```

---

## Week 3-4 Tasks

### Qarvest Screener
- OI spurt detection daemon
- PCR extreme alerts
- IV rank tracker
- Install optionlab for payoff diagrams

### Telegram Bot
- Trade execution notifications
- /positions command
- /killswitch emergency command
- Daily P&L summary

### FinRL Setup
- Custom gym environment for Indian F&O
- PPO agent for position management
- Train on historical data from /data/options/

### Agency Agents (all machines)
```bash
# In Claude Code on any machine
/plugin marketplace add HKUDS/CLI-Anything
/plugin install cli-anything

# Install agency-agents
git clone https://github.com/msitarzewski/agency-agents.git /tmp/agency-agents
cp -r /tmp/agency-agents/* ~/.claude/agents/ 2>/dev/null || true
```

### OpenClaw Workspace (Ubuntu)
Configure these files in ~/.openclaw/workspace/:
- SOUL.md — trading agent personality
- AGENTS.md — available agents and capabilities
- HEARTBEAT.md — 30-minute scheduled checks
- USER.md — user preferences and risk tolerance
- MEMORY.md — persistent trading context

---

## Development Workflows

### Workflow A: Strategy Development (recommended)

```
1. Research strategy (Perplexity Pro / web search)
2. Claude Code on Ubuntu: implement strategy in ~/KalamIQ/thetakine/
3. Backtest with vectorbt on historical data
4. Paper trade on OpenAlgo Sandbox
5. Git commit + push
6. Monitor via Cockpit/Telegram
```

### Workflow B: Frontend Development (Strilox terminal)

```
1. Antigravity on Mac/Windows: design React components
2. Claude Code: implement with TradingView Lightweight Charts
3. Test locally: cd strilox && npm run dev (port 3000)
4. Connect to OpenAlgo via API (http://10.10.10.1:5000 via VPN)
5. Git commit + push
```

### Workflow C: AI/ML Pipeline (Zeptiq)

```
1. Feature engineering on Ubuntu (close to data)
2. LightGBM training on Ubuntu or Nitro
3. RL training on Nitro (RTX 5050 CUDA)
4. Fine-tuning on Nitro WSL2 (Unsloth QLoRA)
5. Deploy models to Ubuntu for inference
6. Git commit + push
```

### Workflow D: Multi-Agent Complex Task

```
1. Open Antigravity on Nitro (parallel multi-agent)
2. Point at ~/Documents/GitHub/KalamIQ/
3. Describe the complex task
4. Antigravity spawns multiple agents working in parallel
5. Review changes → git commit + push
```

---

## Common Commands Reference

### Ubuntu Server

```bash
# Services
sudo systemctl restart openalgo
sudo systemctl status openalgo
sudo journalctl -u openalgo -f          # Live logs

# OpenAlgo
curl -s -X POST http://127.0.0.1:5000/api/v1/funds \
  -H "Content-Type: application/json" \
  -d '{"apikey":"YOUR_KEY"}' | python3 -m json.tool

# WireGuard
sudo wg show
sudo wg-quick down wg0 && sudo wg-quick up wg0

# DDNS
sudo journalctl -u ddns-watch --since "5 min ago"
curl -s https://api.ipify.org

# Ollama
ollama list
ollama run qwen3:8b "What is theta decay?"

# LM Studio CLI
lms ls                  # List downloaded models
lms load qwen3.5-9b    # Load a model
lms server start        # Start API server on :1234
```

### Windows (PowerShell)

```powershell
# VPN test
ping 10.10.10.1

# OpenAlgo via VPN
Invoke-WebRequest -Uri http://10.10.10.1:5000 -UseBasicParsing | Select StatusCode

# LM Studio
lms ls
lms chat
```

### Mac (Terminal)

```bash
# Activate Python env
source ~/kalamiq-env/bin/activate

# VPN test
ping 10.10.10.1

# Claude Code
cd ~/Documents/GitHub/KalamIQ && claude
```

---

## Troubleshooting

### OpenAlgo not responding
```bash
sudo systemctl restart openalgo
sudo journalctl -u openalgo -n 20
```

### VPN not connecting
```bash
# On Ubuntu: check WireGuard
sudo wg show
# If no peers shown:
sudo wg-quick down wg0 && sudo wg-quick up wg0

# On Mac/Windows: toggle VPN off then on in app
# Check DDNS:
nslookup kalamiq.ddns.net
```

### LM Studio crash on Nitro
- Settings → Shared GPU → OFF
- Limit to dedicated GPU → ON
- Context length → 4096 (not higher)

### OpenClaw not running
```bash
# It runs as user service, not systemd
ps aux | grep openclaw
# If not running:
cd ~/.openclaw && openclaw-gateway &
```

### DDNS showing wrong IP
```bash
sudo journalctl -u ddns-watch --since "1 min ago"
curl -s https://api.ipify.org  # What IP does the server see?
# If wrong, check ER605 → Load Balancing → which WAN is primary
```

---

## File Locations Quick Reference

### Ubuntu
```
~/openalgo/                    # OpenAlgo installation
~/openalgo/.env                # Broker credentials (NEVER commit)
~/openalgo/.venv/              # Python virtual environment
~/KalamIQ/                     # Project repo
~/.openclaw/                   # OpenClaw config + workspace
~/.claude/CLAUDE.md            # Machine-specific context
/data/                         # 5TB HDD (historical data, backups)
/etc/wireguard/wg0.conf        # WireGuard server config
/usr/local/bin/ddns-watch.sh   # DDNS updater
```

### Windows
```
%USERPROFILE%\Documents\GitHub\KalamIQ\    # Project repo
%USERPROFILE%\.claude\CLAUDE.md             # Machine context
LM Studio models: %USERPROFILE%\.lmstudio\
```

### Mac
```
~/Documents/GitHub/KalamIQ/    # Project repo
~/.claude/CLAUDE.md            # Machine context
~/kalamiq-env/                 # Python venv
```

---

## Security Reminders

- NEVER commit: .env files, API keys, TOTP secrets, WireGuard private keys, DDNS credentials
- NEVER expose ports 5000/18789 directly to internet — VPN only
- NEVER run untested strategies on live broker
- Rotate DDNS credentials periodically (they were exposed in setup chat)
- All trading happens from Ubuntu server only (SEBI static IP compliance)
- Sandbox mode stays ON until strategies are proven profitable over 3+ weeks

---

## Repos to Install (in order)

| When | Repo | Install Command |
|------|------|----------------|
| Week 2 | openchart | `pip install openchart` |
| Week 2 | optionlab | `pip install optionlab` |
| Week 3 | FinRL | `pip install finrl` |
| Week 3 | agency-agents | `git clone` → copy to `~/.claude/agents/` |
| Week 7 | CLI-Anything | Claude Code plugin |
| Week 19 | autoresearch | `git clone` on Nitro |
