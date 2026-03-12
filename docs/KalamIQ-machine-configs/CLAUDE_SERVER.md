# Machine: Custom PC — 24/7 Trading Server

Ubuntu 24.04 Desktop · i3-9350KF · RX 6600 XT 8GB (ROCm) · 32GB RAM
512GB NVMe SSD + 5TB HDD (/data) · 32" Monitor · ASRock H370M-HDV
LAN IP: 192.168.8.50 · VPN IP: 10.10.10.1
Power: 2kW UPS + 2×200Ah batteries (~9hr backup)

## LIVE TRADING SERVER — changes here affect real money

## Storage Layout

- `/` (512GB NVMe) — OS, OpenAlgo, OpenClaw, applications, Python envs
- `/data` (5TB HDD, ext4, fstab) — historical data, Parquet, bhavcopies, audit logs, backups, models

## Running Services (all auto-start)

```
systemctl status openalgo      # gunicorn+eventlet on 127.0.0.1:5000
systemctl status openclaw      # port 18789 (loopback, token auth)
systemctl status ollama        # port 11434 (ROCm, HSA_OVERRIDE_GFX_VERSION=10.3.0)
systemctl status wg-quick@wg0  # WireGuard server, port 51820
systemctl status ddns-watch    # DDNS updater (kalamiq.ddns.net via api.ipify.org)
```

LM Studio GUI — manual launch, Qwen 3.5 9B Q4_K_M, port 1234

## ROCm

```
HSA_OVERRIDE_GFX_VERSION=10.3.0  # in /etc/environment
```
ROCm 6.4 via AMD apt repo. Ollama auto-detects GPU.

## OpenAlgo

- Install: ~/openalgo (cloned from marketcalls/openalgo)
- Venv: ~/openalgo/.venv
- Service: gunicorn --worker-class eventlet -w 1 --bind 127.0.0.1:5000
- Broker: Dhan (Sandbox/Analyzer mode, ₹1Cr virtual)
- API Key: Settings → API Key in web UI
- .env: ~/openalgo/.env (BROKER=dhan, SESSION_EXPIRY_TIME=08:00)
- Logs: sudo journalctl -u openalgo -f

## OpenClaw

- Config: ~/.openclaw/openclaw.json
- Model: ollama/qwen3:8b (primary), anthropic/claude-opus-4-6
- Gateway token: auth.token in config
- Workspace: ~/.openclaw/workspace (AGENTS.md, SOUL.md, MEMORY.md, HEARTBEAT.md)
- Security: loopback bind, fs.workspaceOnly=true, exec.ask=always

## WireGuard Server

```
[Interface]
Address = 10.10.10.1/24
ListenPort = 51820

Peers:
  10.10.10.2/32 — Acer Nitro (Windows)
  10.10.10.3/32 — MacBook Air M4
```

Port 51820 UDP forwarded on ER605 (both WAN + WAN/LAN1).

## DDNS

- Hostname: kalamiq.ddns.net
- Updater: /usr/local/bin/ddns-watch.sh (checks every 10s via api.ipify.org)
- Service: systemctl status ddns-watch
- Credentials: No-IP DDNS Key (in script, rotate periodically)

## Network

- WAN1 (ACT): 106.51.153.65 — primary, 500Mbps
- WAN2 (BSNL): 117.221.66.155 — failover, 200Mbps
- Router: TP-Link ER605 (dual WAN, failover mode)
- Both IPs registered in Dhan Static IP settings

## Web UIs (browser bookmarks)

```
OpenAlgo     → http://127.0.0.1:5000
Cockpit      → http://127.0.0.1:9090
OpenClaw     → http://127.0.0.1:18789
LM Studio    → localhost:1234 (API)
Dhan Web     → https://web.dhan.co
```

## Installed Software

- Python 3.12.3, Node.js 22.22.1, Docker + docker-compose
- Claude Code, VS Code, Antigravity
- Ollama 0.17.7 (Qwen3 8B, Qwen 3.5 9B)
- LM Studio (Qwen 3.5 9B Q4_K_M)
- Cockpit (port 9090), btop, tmux, jq

## Key Files

```
~/openalgo/.env                    # Broker credentials (NEVER commit)
~/openalgo/db/                     # SQLite + DuckDB databases
~/.openclaw/openclaw.json          # OpenClaw config
~/.openclaw/workspace/             # Agent workspace files
/etc/wireguard/wg0.conf            # WireGuard server config
/usr/local/bin/ddns-watch.sh       # DDNS updater script
/etc/systemd/system/openalgo.service
/etc/systemd/system/ddns-watch.service
```

## NEVER do on this machine

- Run untested strategies against live broker
- Restart OpenAlgo during market hours (9:15-3:30) without stopping strategies first
- Modify .env without restarting: sudo systemctl restart openalgo
- Expose ports 5000/18789 directly to internet — VPN only
- Commit WireGuard private keys or DDNS credentials
