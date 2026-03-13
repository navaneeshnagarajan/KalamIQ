# Machine: Custom PC — LIVE SERVER + DEBUG

Ubuntu 24.04.4 LTS Desktop · i3-9350KF · RX 6600 XT 8GB (ROCm 6.4)
32GB RAM · 512GB NVMe + 5TB HDD (/data) · 32" Monitor
LAN: 192.168.8.50 · VPN: 10.10.10.1
Power: 2kW UPS + 2×200Ah batteries (~9hr backup)

## ⚠️ LIVE PRODUCTION SERVER — DEBUG ONLY
## Code is developed on Nitro → tested on Mac → pulled here to deploy
## Only use Claude Code/Antigravity here for DEBUGGING LIVE ISSUES
## NEVER pull untested code — Mac must confirm tests pass first

## Deploy Tested Code

```bash
cd ~/KalamIQ && git pull
# Restart services if needed:
sudo systemctl restart openalgo
openclaw gateway restart
```

## Running Services

```
sudo systemctl status openalgo         # gunicorn+eventlet, 0.0.0.0:5000
openclaw gateway status                 # port 18789, bind=lan
sudo systemctl status wg-quick@wg0     # WireGuard, port 51820
sudo systemctl status ddns-watch        # kalamiq.ddns.net updater
sudo systemctl status fail2ban          # SSH protection
sudo ufw status                         # Firewall
```

LM Studio: GUI app, port 1234, Qwen 3.5 9B Q4_K_M (29.74 tk/s)
Load for OpenClaw: `lms load qwen/qwen3.5-9b --context-length 32768 --yes`

## Storage

- `/` (512GB NVMe) — OS, OpenAlgo, apps (~81GB used)
- `/data` (5TB HDD) — historical data, Parquet, audit logs, backups (4.3TB free)

## OpenAlgo

- Install: ~/openalgo (.venv, gunicorn systemd)
- .env: BROKER=dhan, SESSION_EXPIRY_TIME=08:00
- Sandbox mode ON (₹1Cr virtual)
- Bound to 0.0.0.0:5000 (VPN accessible)
- Logs: `sudo journalctl -u openalgo -f`

## OpenClaw

- Config: ~/.openclaw/openclaw.json
- Model: lmstudio/qwen/qwen3.5-9b (openai-completions, NOT anthropic-messages)
- Context: 32768 (min 16K — system prompt ~10K)
- Dashboard: http://127.0.0.1:18789 (localhost only, SSH tunnel for remote)

## WireGuard Server

```
Interface: 10.10.10.1/24, port 51820
Peers: .2 (Nitro), .3 (Mac)
Config: /etc/wireguard/wg0.conf
```

## DDNS

kalamiq.ddns.net — /usr/local/bin/ddns-watch.sh (10s interval, api.ipify.org)

## Network

- WAN1 (ACT): 106.51.153.65, 500Mbps, PRIMARY
- WAN2 (BSNL): 117.221.66.155, 200Mbps, FAILOVER
- ER605 policy routing: server → ACT

## Key Files

```
~/openalgo/.env                      # NEVER commit
~/.openclaw/openclaw.json            # OpenClaw config
/etc/wireguard/wg0.conf              # WireGuard
/usr/local/bin/ddns-watch.sh         # DDNS
/etc/systemd/system/openalgo.service # OpenAlgo service
```

## NEVER do on this machine

- Develop new features (do that on Nitro, test on Mac)
- Pull code that hasn't been tested on Mac
- Restart OpenAlgo during market hours without stopping strategies
- Expose ports to internet — VPN only
- Commit secrets

## DEVLOG Convention

When logging to DEVLOG.md, always use:
```
## YYYY-MM-DD HH:MM IST | Ubuntu | AgentName | Summary
```
For Claude Code: `Claude Code`
For manual debug: `Manual`
