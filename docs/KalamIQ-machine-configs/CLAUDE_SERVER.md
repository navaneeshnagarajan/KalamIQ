# Machine: Custom PC — 24/7 Trading Server

Ubuntu 24.04.4 LTS Desktop · Kernel 6.17.0-14-generic
ASRock H370M-HDV · i3-9350KF (4C/4T, no iGPU) · RX 6600 XT 8GB (ROCm 6.4, gfx1032)
32GB RAM · 512GB NVMe SSD + 5TB HDD (/data) · 32" Monitor
LAN: 192.168.8.50 · VPN: 10.10.10.1
Power: 2kW UPS + 2×200Ah batteries (~9hr backup)

## ⚠️ LIVE TRADING SERVER — changes here affect real money (when live)

## Storage

- `/` (512GB NVMe) — OS, OpenAlgo (~81GB used, ~364GB free), Python envs, applications
- `/data` (5TB HDD, ext4, fstab) — historical data, Parquet, bhavcopies, audit logs, backups, models (4.3TB free)
- `/data/` subdirs: options_history, bhavcopies, tick_archive, audit_logs, backtest_results, models, backup

## Running Services

```
sudo systemctl status openalgo         # gunicorn+eventlet, 0.0.0.0:5000
sudo systemctl status wg-quick@wg0     # WireGuard server, port 51820
sudo systemctl status ddns-watch        # DDNS updater, kalamiq.ddns.net
sudo systemctl status fail2ban          # SSH protection
openclaw gateway status                 # port 18789, bind=lan, systemd user service
sudo ufw status                         # Firewall rules
```

LM Studio: GUI app (launch from menu, --no-sandbox fix applied to .desktop file)
- Server on port 1234 (start via Developer tab or `lms server start`)
- Model: Qwen 3.5 9B Q4_K_M, load with: `lms load qwen/qwen3.5-9b --context-length 32768 --yes`
- LM Studio MUST be running before OpenClaw can respond
- Speed: 29.74 tk/s (general) at 8K context

## ROCm

```
HSA_OVERRIDE_GFX_VERSION=10.3.0  # /etc/environment
ROCR_VISIBLE_DEVICES=0           # /etc/environment
```

ROCm 6.4 via AMD apt repo. LM Studio auto-detects GPU.

## OpenAlgo

- Install: ~/openalgo (cloned from marketcalls/openalgo, NVMe SSD)
- Venv: ~/openalgo/.venv
- Service file: /etc/systemd/system/openalgo.service
- Exec: gunicorn --worker-class eventlet -w 1 --bind 0.0.0.0:5000 --timeout 300 app:app
- Env vars in service: FLASK_DEBUG=0, WERKZEUG_RUN_MAIN=true, OPENBLAS_NUM_THREADS=2, OMP_NUM_THREADS=2
- .env: ~/openalgo/.env (BROKER=dhan, SESSION_EXPIRY_TIME=08:00, FLASK_HOST_IP=127.0.0.1)
- Broker: Dhan (Sandbox/Analyzer mode ON, ₹1Cr virtual capital)
- API Key: Get from http://127.0.0.1:5000 → Settings
- Redirect URL: http://127.0.0.1:5000/dhan/callback
- Postback URL: blank (OpenAlgo polls, doesn't use Dhan postback)
- Logs: `sudo journalctl -u openalgo -f`

## OpenClaw

- Version: 2026.3.8
- Config: ~/.openclaw/openclaw.json
- Model: lmstudio/qwen/qwen3.5-9b (openai-completions API, NOT anthropic-messages — Qwen jinja bug)
- Context: 32768 (minimum 16K required — OpenClaw system prompt is ~10K tokens)
- Gateway: port 18789, bind=lan (0.0.0.0)
- Auth: token mode (token in config)
- controlUi allowedOrigins: localhost, 127.0.0.1, 10.10.10.1, 192.168.8.50
- Service: `openclaw gateway install` (systemd user service openclaw-gateway)
- Dashboard: http://127.0.0.1:18789 (paste token on first visit)
- Remote access: SSH tunnel needed (WebCrypto limitation)
- Workspace: ~/.openclaw/workspace/ (SOUL.md, AGENTS.md, HEARTBEAT.md, USER.md, MEMORY.md)
- Hooks: session-memory, command-logger, boot-md (all enabled)

## WireGuard Server

```
Interface: 10.10.10.1/24, port 51820
Server pubkey: tG5hY+kQPtNojwvcs5913C1WnDmntSlCv+I31OpcPB0=
Peers:
  10.10.10.2/32 — Acer Nitro (pubkey: tPQ5Bm8PfZcoyu+PIGuKjWK+zvzI9NIabw6RMkUmQ3Q=)
  10.10.10.3/32 — MacBook M4 (pubkey: CANGTz2u3CoYdrZHep5MTSQXdspM6BVgQgSTeEHBWS4=)
Config: /etc/wireguard/wg0.conf
```

## DDNS

- Hostname: kalamiq.ddns.net
- Script: /usr/local/bin/ddns-watch.sh (checks api.ipify.org every 10s, updates No-IP on change)
- Service: systemd ddns-watch
- No-IP credentials: In script (ROTATE periodically — were exposed in setup chat)

## Network

- WAN1 (ACT Fibernet): 106.51.153.65 — 500Mbps, PRIMARY
- WAN2 (BSNL): 117.221.66.155 — 200Mbps, FAILOVER
- Router: TP-Link ER605 (dual WAN, policy routing: server → ACT)
- Port forwarding: UDP 51820 on both WANs → 192.168.8.50
- Dhan static IPs: Both WANs should be registered (verify at web.dhan.co)

## Installed Software

Python 3.12.3, Node.js 22.22.1, npm 10.9.4
Docker 27.5.1 + docker-compose
Claude Code 2.1.72, VS Code, Antigravity
LM Studio (.deb, --no-sandbox desktop fix), lms CLI
Cockpit (port 9090), btop, tmux, jq, git, curl
fail2ban, UFW, WireGuard
GitNexus (codebase intelligence)

## Key Files

```
~/openalgo/.env                           # Broker creds (NEVER commit)
~/openalgo/.venv/                         # Python venv
~/openalgo/db/                            # SQLite + DuckDB
~/.openclaw/openclaw.json                 # OpenClaw config
~/.openclaw/workspace/                    # Agent workspace
~/.claude/CLAUDE.md                       # This file (machine context)
~/KalamIQ/                                # Project repo
/data/                                    # 5TB HDD mount
/etc/wireguard/wg0.conf                   # WireGuard server
/etc/systemd/system/openalgo.service      # OpenAlgo service
/usr/local/bin/ddns-watch.sh              # DDNS updater
/usr/share/applications/lm-studio.desktop # LM Studio launcher (--no-sandbox)
```

## NEVER do on this machine

- Run untested strategies against live broker
- Restart OpenAlgo during market hours (9:15-3:30) without stopping strategies first
- Modify .env without restarting: `sudo systemctl restart openalgo`
- Expose ports directly to internet — VPN only
- Commit secrets (WireGuard keys, DDNS creds, API keys, TOTP secrets)
- Start OpenClaw without LM Studio server running (will error with "context too small")
