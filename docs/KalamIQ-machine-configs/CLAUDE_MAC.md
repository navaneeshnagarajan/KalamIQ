# Machine: MacBook Air M4 15" — Mobile Development + Monitoring

macOS 26.3.1 (Build 25D2128) · Apple M4 · 16GB Unified Memory (Metal/MLX) · 256GB SSD
VPN: 10.10.10.3

## No live trading from this machine — use Ubuntu server via VPN

## Installed Software

- Python 3.12.13 (Homebrew: /opt/homebrew/opt/python@3.12/bin/python3.12)
- Node.js 22.22.1 (Homebrew: /opt/homebrew/opt/node@22/bin/)
- npm 10.9.4
- LM Studio — Qwen3 8B MLX 4-bit (Metal GPU, 21.18 tk/s)
- Claude Code 2.1.71
- Claude Desktop
- VS Code, Antigravity, GitHub Desktop
- WireGuard (App Store app, wg-kalamiq tunnel, connect on demand: WiFi + Ethernet, any SSID)
- tmux, btop, git, wireguard-tools (Homebrew)

## PATH (~/.zshrc)

```bash
export PATH="/opt/homebrew/opt/python@3.12/libexec/bin:$PATH"
export PATH="/opt/homebrew/opt/node@22/bin:$PATH"
source ~/kalamiq-env/bin/activate
```

## Python Virtual Environment

```bash
# Homebrew Python blocks system-wide pip installs
# All packages live in ~/kalamiq-env/
source ~/kalamiq-env/bin/activate  # auto-activated via .zshrc
```

Packages installed: openalgo, jugaad-data, vectorbt, lightgbm, pyotp, chromadb

## LM Studio Settings (M4 16GB, MLX engine)

```
Engine:            MLX (20-30% faster than llama.cpp on Apple Silicon)
Flash Attention:   ON
Context Length:    8192 (5GB model + ~2GB KV = ~7GB, leaves 9GB for macOS)
Batch Size:        512
CPU Threads:       Auto (MLX manages this)
Temperature:       0.7
Top K:             20
Top P:             0.95
Repeat Penalty:    1.1
```

## WireGuard

```
Tunnel name: wg-kalamiq
Endpoint: kalamiq.ddns.net:51820
Address: 10.10.10.3/24
Connect on demand: ON (WiFi + Ethernet, any SSID)
Server pubkey: tG5hY+kQPtNojwvcs5913C1WnDmntSlCv+I31OpcPB0=
```

Old CLI WireGuard files cleaned up: /etc/wireguard removed, /tmp keys removed, launchd plist removed.

## Access Ubuntu Services via VPN

- OpenAlgo Dashboard: http://10.10.10.1:5000
- OpenAlgo API: http://10.10.10.1:5000/api/v1/
- Cockpit: http://10.10.10.1:9090
- OpenClaw: SSH tunnel needed (`ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1`)
  Then access: http://localhost:18789

## KalamIQ

Cloned via GitHub Desktop: ~/Documents/GitHub/KalamIQ/
CLAUDE.md: ~/.claude/CLAUDE.md

## 256GB SSD — Keep Lean

- Max 1-2 LM Studio models downloaded locally
- Use LM Link for Ubuntu's larger models
- No large datasets — everything on Ubuntu server (/data 5TB HDD)
- Dev repos only

## LM Link

Signed in with same LM Studio account as all machines.
Can access Ubuntu's Qwen 3.5 9B (29.74 tk/s) and Nitro's Qwen 3.5 9B (37.37 tk/s) remotely.

## Development Workflow

1. git pull via GitHub Desktop
2. Read DEVLOG.md
3. Code in VS Code, Antigravity, or Claude Code
4. Claude Desktop for MCP + Cowork file management
5. Test via OpenAlgo Sandbox on Ubuntu (API over VPN)
6. Append to DEVLOG.md
7. Git commit + push via GitHub Desktop
