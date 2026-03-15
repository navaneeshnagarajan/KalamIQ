# KalamIQ — Operations Guide

**Last updated:** 2026-03-16 (end of Week 3 — platform code-complete)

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

## Week 2 Tasks — ✅ ALL COMPLETE

| Task | Module | Status |
|------|--------|--------|
| TOTP auto-login | infra/auto_login.py | ✅ Built, tested, deployed (needs cron + env vars) |
| Dhan data downloader | data/dhan_downloader.py | ✅ Built, tested (needs DHAN_ACCESS_TOKEN to run) |
| ATM straddle strategy | thetakine/straddle_v1.py | ✅ Built, tested (needs Dhan data for backtest) |
| OI strangle strategy | thetakine/strangle_oi.py | ✅ Built, tested |
| ORB scalper | thetakine/orb_scalp.py | ✅ Built, tested |
| Regime detector | thetakine/regime_detector.py | ✅ Built, tested |
| Telegram bot | alerts/telegram_bot.py | ✅ Built, tested (needs TELEGRAM_BOT_TOKEN) |
| NSE data fetcher | data/jugaad_fetcher.py | ✅ Built, tested |
| Qarvest analytics | qarvest/ (5 files) | ✅ Built, tested |

## Week 3 Tasks — ✅ ALL COMPLETE

| Task | Module | Status |
|------|--------|--------|
| Feature engineering | zeptiq/features.py | ✅ 50+ features |
| LightGBM signals | zeptiq/lgbm_signal.py | ✅ TimeSeriesSplit CV |
| Chronos forecasting | zeptiq/chronos_forecast.py | ✅ Lazy-loaded TTM + Chronos-Bolt |
| FinRL agent | zeptiq/finrl_agent.py | ✅ PPO via SB3 |
| RAG pipeline | zeptiq/rag_pipeline.py | ⚠️ Built, needs llama_index install |
| Strilox scalper | strilox/ (51 files) | ✅ React 19, Vite build OK |
| AlgoMirror router | algomirror/ (4 files) | ✅ Flask on port 8000 |
| Historify DB | data/historify/ (3 files) | ✅ DuckDB + Parquet |
| Portfolio Greeks | qarvest/portfolio_greeks.py | ✅ VaR, scenarios |

## Week 4+ Tasks — PENDING

### Immediate (Ubuntu — deployment configuration)

1. **Set up auto-login cron** (Ubuntu terminal):
```bash
sudo mkdir -p /var/log/trading && sudo chown navaneesh:navaneesh /var/log/trading
crontab -e
# 30 8 * * 1-5 DHAN_TOTP_SECRET=xxx DHAN_CLIENT_ID=xxx DHAN_PIN=xxx cd ~/KalamIQ && ~/openalgo/.venv/bin/python infra/auto_login.py >> /var/log/trading/login.log 2>&1
# 10 9 * * 1-5 cd ~/KalamIQ && ~/openalgo/.venv/bin/python infra/check_session.py >> /var/log/trading/session.log 2>&1
```

2. **Set environment variables** (add to `~/.bashrc`):
```bash
export DHAN_TOTP_SECRET="base32_secret_from_2fa_qr_code"
export DHAN_CLIENT_ID="your_dhan_client_id"
export DHAN_PIN="your_6digit_pin"
export TELEGRAM_BOT_TOKEN="your_telegram_bot_token"
export OPENALGO_API_KEY="your_openalgo_api_key"
export TELEGRAM_ALLOWED_CHAT_IDS="chat_id_1,chat_id_2"
```

3. **Download Dhan historical data** (Ubuntu — run in screen/tmux):
```bash
source ~/openalgo/.venv/bin/activate
python3 data/dhan_downloader.py --output /data/options_history/
```

4. **Run first backtest** (any machine with data):
```bash
python -m thetakine.straddle_v1 --mode backtest --data /data/options_history/
```

### Week 4: Integration Testing
- Test auto-login with real Dhan TOTP credentials (sandbox first)
- Verify session health check alerts via Telegram
- Run Telegram bot in production (systemd service)
- Test AlgoMirror with Dhan sandbox account
- Run straddle_v1 backtest with downloaded Dhan data

### Week 5-6: Strategy Optimization
- Tune straddle_v1 roll threshold (currently ±0.4%)
- Train LightGBM on downloaded data, evaluate signal quality
- Test regime_detector with live VIX/ADX/PCR data
- Compare strangle_oi vs straddle_v1 on historical data

### Week 7-9: Strilox Polish + Live Paper Trading
- Deploy Strilox on Ubuntu (npm install + serve)
- Connect Strilox to OpenAlgo Sandbox via VPN
- Paper trade manually using keyboard shortcuts
- Iterate on UX based on paper trading experience

### Week 10+: Live Trading Readiness
- Configure Kotak Neo broker (₹0 execution)
- Set up AlgoMirror routing: Dhan (data) → Kotak Neo (execution)
- SEBI compliance: algo registration, audit logs, static IP verification
- Install llama_index + chromadb for RAG pipeline
- Install openchart + optionlab libraries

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
