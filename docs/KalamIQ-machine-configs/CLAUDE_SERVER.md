# Machine: Custom Build PC — 24/7 Trading Server

⚠️ LIVE TRADING SERVER — changes here affect real money. Extreme caution required.
Static IP registered with Dhan and Kotak Neo for SEBI compliance.

## Hardware

- CPU: Intel i3-9350KF (4C/4T, 4.0GHz, NO integrated GPU)
- GPU: AMD Radeon RX 6600 XT 8GB (ROCm 6.4, gfx1032, HSA_OVERRIDE_GFX_VERSION=10.3.0)
- RAM: 32GB DDR4
- Storage: 512GB NVMe SSD (OS + apps) + 5TB HDD (/data) + 1TB external SSD (/backup)
- Display: 32" monitor (XFCE on-demand, CLI default)
- Network: Gigabit LAN → TP-Link ER605 (static IP WAN1) → Deco X60 mesh
- Power: 2kW inverter + 2×200Ah batteries (~9 hours backup at 200W)
- Motherboard: ASRock H370M-HDV (Thunderbolt capable)

## OS: Ubuntu Server 24.04 LTS (HWE kernel)

```bash
# Default boot: multi-user CLI
sudo systemctl set-default multi-user.target
# Start GUI when needed: sudo systemctl start lightdm

# ROCm override (critical for gfx1032)
# In /etc/environment:
HSA_OVERRIDE_GFX_VERSION=10.3.0
ROCR_VISIBLE_DEVICES=0
```

## Services (all systemd managed)

```bash
# Core trading
systemctl status openalgo-dhan          # OpenAlgo → Dhan (port 5000)
systemctl status openalgo-kotak         # OpenAlgo → Kotak Neo (port 5001)
systemctl status algomirror             # Multi-account router (port 8000)
systemctl status openclaw               # AI agent gateway (port 18789)
systemctl status ollama                 # LLM inference (port 11434)

# Data + monitoring
systemctl status openquest              # Real-time tick → QuestDB
systemctl status nginx                  # Reverse proxy (port 80/443)
systemctl status cockpit                # Web admin (port 9090)
systemctl status uptime-kuma            # Monitoring (port 3001)
systemctl status strilox    # Strilox scalper terminal (port 3000)

# Daemons
systemctl status telegram-alerts        # Trade + OI + PCR alerts
systemctl status watchdog               # Independent safety monitor
```

## Cron Jobs

```cron
# Broker auto-login (pyotp, weekdays only)
30 8 * * 1-5  /home/trader/infra/auto_login.py >> /var/log/trading/login.log 2>&1

# Pre-market health check
10 9 * * 1-5  /home/trader/infra/check_session.py >> /var/log/trading/health.log 2>&1

# Post-market data archival
00 16 * * 1-5 /home/trader/data/nightly_archive.sh >> /var/log/trading/archive.log 2>&1

# NSE bhav copy download
00 18 * * 1-5 python3 /home/trader/data/jugaad_fetcher.py --daily >> /var/log/trading/data.log 2>&1

# Daily backup to external SSD
00 22 * * *   rsync -az /data/ /backup/data/ --delete >> /var/log/trading/backup.log 2>&1

# OpenClaw heartbeat runs every 30 min (configured in HEARTBEAT.md)
```

## Storage Layout

```
/               512GB SSD (OS + apps + Python envs + model weights)
/data/          5TB HDD (mounted, ext4)
  ├── historify.duckdb        # OpenAlgo Historify database
  ├── options_history/        # Parquet: Dhan expired options (5yr)
  ├── bhavcopies/             # NSE equity + F&O daily CSVs (11yr+)
  ├── tick_archive/           # QuestDB exports (compressed)
  ├── audit_logs/             # SEBI 5-year retention (logrotate + xz)
  └── backtest_results/       # Strategy backtest outputs
/backup/        1TB External SSD (mounted at boot, USB 3.2 10Gbps)
  └── data/                   # rsync mirror of /data/
```

## Ollama Models (RX 6600 XT, 8GB VRAM)

```bash
# Always-on inference model
ollama pull qwen3:8b-q4_K_M           # ~6.5GB VRAM, primary analyst
ollama pull nomic-embed-text            # ~300MB, RAG embeddings (CPU)

# On-demand (swap in when needed)
ollama pull qwen3:4b-q4_K_M           # ~3.5GB, fast mode
ollama pull qwen2.5-coder:7b-q4_K_M   # ~6GB, code generation
ollama pull phi4-mini:3.8b-q4_K_M     # ~4GB, math-focused (Greeks calc)
```

## WireGuard VPN (server)

```
# /etc/wireguard/wg0.conf
[Interface]
Address = 10.10.10.1/24
ListenPort = 51820
PrivateKey = <server_private_key>

[Peer]  # Acer Nitro Laptop
PublicKey = <laptop_public_key>
AllowedIPs = 10.10.10.2/32

[Peer]  # MacBook Air M4
PublicKey = <macbook_public_key>
AllowedIPs = 10.10.10.3/32
```

## Network

- ER605 WAN1: Static IP (SEBI compliance) → port forward UDP 51820 → server
- ER605 WAN2: Secondary ISP (failover)
- VLAN 10 (192.168.10.0/24): Trading server isolated from home network
- OpenAlgo: NEVER exposed to public internet — access via WireGuard only

## BIOS Configuration

- ASRock H370M-HDV → Advanced → ACPI → Restore on AC/Power Loss: **Power On**
- This ensures auto-restart after power outage when UPS battery depletes

## NEVER Do On This Machine

- Run pytest against live broker (use Sandbox mode)
- Restart OpenAlgo during market hours (9:15–3:30) without stopping strategies
- Install untested pip packages in the production virtualenv
- Expose ports directly to WAN (everything through nginx + VPN)
- Deploy strategy code that hasn't been validated in sandbox for 5+ trading days
