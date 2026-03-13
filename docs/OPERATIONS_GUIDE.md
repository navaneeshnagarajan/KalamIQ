# KalamIQ — Week 2+ Operations Guide

**Last updated:** 2026-03-13 (end of Week 1)

## Development → Test → Deploy Workflow

```
DEVELOP (Nitro)  →  PUSH (GitHub)  →  TEST (Mac)  →  PUSH fixes  →  DEPLOY (Ubuntu)
```

**Nitro (Developer):**
1. `git pull` before starting
2. Read `DEVLOG.md` + `CLAUDE.md`
3. Write code
4. Append to `DEVLOG.md` with agent name
5. `git commit` + `git push`

**Mac (Tester + Developer):**
1. `git pull` to get Nitro's changes
2. Run code locally — check imports, logic, deps
3. Test API calls against Ubuntu OpenAlgo via VPN (http://10.10.10.1:5000)
4. Fix any issues, append to `DEVLOG.md`
5. Mark as "tested, ready for deploy" in DEVLOG
6. `git push`

**Ubuntu (Live Server + Debug):**
1. ONLY pull after Mac confirms tests pass
2. `cd ~/KalamIQ && git pull`
3. Restart services if needed
4. Monitor logs — debug live issues only

## Access Ubuntu Services (from Windows/Mac via VPN)

| Service | URL |
|---------|-----|
| OpenAlgo Dashboard | http://10.10.10.1:5000 |
| OpenAlgo API | http://10.10.10.1:5000/api/v1/ |
| Cockpit | http://10.10.10.1:9090 |
| OpenClaw | SSH tunnel: `ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1` then http://localhost:18789 |

OpenAlgo API Key: Get from http://10.10.10.1:5000 → Settings

## Week 2 Tasks

### Task 1: TOTP Auto-Login Script (develop on Windows, deploy on Ubuntu)

**On Windows — Claude Code in VS Code:**
```
Read CLAUDE.md and AGENTS.md. Create infra/auto_login.py that:
1. Uses pyotp to generate Dhan TOTP code
2. Calls Dhan's token generation API
3. Handles timing edge cases (wait if <5 seconds left in TOTP period)
4. Retries 3 times with 30-second intervals
5. Logs to stdout (Ubuntu cron will redirect to log file)
6. Skips weekends and NSE holidays (use jugaad-data holidays)
7. TOTP secret comes from environment variable DHAN_TOTP_SECRET
Append to DEVLOG.md after completing.
```

**Deploy on Ubuntu:**
```bash
cd ~/KalamIQ && git pull
# Set up cron
sudo mkdir -p /var/log/trading && sudo chown navaneesh:navaneesh /var/log/trading
crontab -e
# Add:
# 30 8 * * 1-5 cd ~/KalamIQ && python3 infra/auto_login.py >> /var/log/trading/login.log 2>&1
```

### Task 2: Dhan Data Downloader (develop on Windows, run on Ubuntu)

**On Windows — Claude Code:**
```
Read CLAUDE.md and AGENTS.md. Create data/dhan_downloader.py that:
1. Uses Dhan's Rolling Option API (POST /v2/charts/rollingoption)
2. Downloads NIFTY + BANKNIFTY 5-year expired options data
3. 1-minute interval, ATM±10 strikes, weekly+monthly expiries
4. Loops through 30-day windows (API constraint)
5. Saves as Parquet files
6. Includes IV, OI, volume, spot price
7. Handles rate limits (100K requests/day)
8. Implements checkpoint/resume for interrupted downloads
Reference: docs/The_Definitive_Master_Blueprint_for_Autonomous_Indian_F_and_O_Trading.md Section 7.
Append to DEVLOG.md.
```

**Deploy on Ubuntu:**
```bash
cd ~/KalamIQ && git pull
source ~/openalgo/.venv/bin/activate
python3 data/dhan_downloader.py --output /data/options_history/
```

### Task 3: First Strategy Backtest (develop + run on Windows)

**On Windows — Claude Code:**
```
Read CLAUDE.md and AGENTS.md. Create thetakine/straddle_v1.py:
1. ATM short straddle with rolling adjustments
2. Entry: 10:00 AM, sell ATM CE + PE
3. Roll when underlying moves ±0.4% from reference
4. Max 3 rolls per day, exit 3:15 PM
5. Backtest using vectorbt on sample data
6. Output: Sharpe ratio, max drawdown, win rate, profit factor
Reference: docs/Kalamiq_Master_Blueprint.md strategy section.
Append to DEVLOG.md.
```

### Task 4: Install Data Libraries (on each machine)

**Windows (PowerShell):**
```powershell
pip install openchart optionlab
```

**Mac:**
```bash
source ~/kalamiq-env/bin/activate
pip install openchart optionlab
```

**Ubuntu:**
```bash
source ~/openalgo/.venv/bin/activate
pip install openchart optionlab
```

### Task 5: Telegram Bot (develop on Windows, deploy on Ubuntu)

**On Windows — Claude Code:**
```
Read CLAUDE.md and AGENTS.md. Create alerts/telegram_bot.py:
1. Uses python-telegram-bot library
2. Trade execution notifications (calls OpenAlgo API for position changes)
3. /positions command — shows current positions
4. /funds command — shows available capital
5. /killswitch command — closes all positions via OpenAlgo cancelallorder + closeposition
6. Daily P&L summary at 4:00 PM IST
7. Bot token from environment variable TELEGRAM_BOT_TOKEN
Append to DEVLOG.md.
```

## Common Commands

### Windows (PowerShell)
```powershell
# Pull latest
cd "$env:USERPROFILE\Documents\GitHub\KalamIQ" ; git pull

# Test OpenAlgo API via VPN
Invoke-WebRequest -Uri http://10.10.10.1:5000/api/v1/funds -Method POST -Body '{"apikey":"YOUR_KEY"}' -ContentType "application/json"

# SSH to Ubuntu
ssh navaneesh@10.10.10.1
```

### Mac (Terminal)
```bash
source ~/kalamiq-env/bin/activate
cd ~/Documents/GitHub/KalamIQ && git pull

# Test OpenAlgo
curl -s -X POST http://10.10.10.1:5000/api/v1/funds -H "Content-Type: application/json" -d '{"apikey":"YOUR_KEY"}'
```

### Ubuntu (deploy only)
```bash
cd ~/KalamIQ && git pull
sudo systemctl restart openalgo
sudo journalctl -u openalgo -f
```

## Troubleshooting

### Can't reach OpenAlgo via VPN
```bash
# Check VPN is connected
ping 10.10.10.1
# If not, toggle WireGuard off/on

# Check OpenAlgo is running (on Ubuntu)
sudo systemctl status openalgo
```

### OpenClaw not responding
```bash
# On Ubuntu — check LM Studio is running
curl -s http://127.0.0.1:1234/v1/models
# If empty, start LM Studio and load model:
lms server start
lms load qwen/qwen3.5-9b --context-length 32768 --yes
openclaw gateway restart
```

### LM Studio crash on Nitro
Settings → Shared GPU=OFF, Limit dedicated=ON, Context=4096

## File Locations

### Windows
```
%USERPROFILE%\Documents\GitHub\KalamIQ\     # Repo
%USERPROFILE%\.claude\CLAUDE.md              # Machine context
```

### Mac
```
~/Documents/GitHub/KalamIQ/                  # Repo
~/.claude/CLAUDE.md                          # Machine context
~/kalamiq-env/                               # Python venv
```

### Ubuntu
```
~/KalamIQ/                                   # Repo (pull only)
~/openalgo/                                  # OpenAlgo install
~/openalgo/.env                              # Broker creds (NEVER commit)
~/.openclaw/                                 # OpenClaw config
/data/                                       # 5TB HDD
```
