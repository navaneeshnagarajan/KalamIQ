# Machine: MacBook Air M4 15" — Mobile Development + Monitoring

macOS · Apple M4 · 16GB Unified Memory (Metal/MLX) · 256GB SSD
VPN IP: 10.10.10.3

## Primary Role: Mobile dev, code review, remote monitoring, travel access
## No live trading from this machine — use Ubuntu server via VPN

## Installed Software

- Python 3.12 (Homebrew: /opt/homebrew/opt/python@3.12/libexec/bin)
- Node.js 22 (Homebrew: /opt/homebrew/opt/node@22/bin — added to PATH)
- LM Studio (lmstudio.ai) — Qwen3 8B MLX 4-bit, Metal GPU
- Claude Desktop (claude.ai/download)
- Claude Code (npm -g)
- VS Code, Antigravity, GitHub Desktop
- WireGuard (App Store) — wg-kalamiq tunnel, connect on demand (WiFi + Ethernet)
- tmux, btop, git, wireguard-tools (Homebrew)

## Python Environment

```bash
# Virtual environment for trading packages (Homebrew blocks system-wide installs)
source ~/kalamiq-env/bin/activate  # auto-activated via .zshrc
# Packages: openalgo, jugaad-data, vectorbt, lightgbm, pyotp, chromadb
```

## PATH additions (~/.zshrc)

```bash
export PATH="/opt/homebrew/opt/python@3.12/libexec/bin:$PATH"
export PATH="/opt/homebrew/opt/node@22/bin:$PATH"
source ~/kalamiq-env/bin/activate
```

## LM Studio Settings (optimized for M4 16GB)

```
Engine:            MLX (20-30% faster than llama.cpp on Apple Silicon)
Flash Attention:   ON
Context Length:    8192 (5GB model + ~2GB KV = ~7GB, leaves 9GB for macOS)
Batch Size:        512
CPU Threads:       Auto (let MLX handle it)
Temperature:       0.7
Top K:             20
Top P:             0.95
Repeat Penalty:    1.1
```

Speed: 21.18 tk/s. For heavier models, use Ubuntu via LM Link.

## WireGuard

```
Endpoint: kalamiq.ddns.net:51820
Address: 10.10.10.3/24
Connect on demand: ON (any WiFi, Ethernet)
```

Access Ubuntu services via VPN:
- OpenAlgo: http://10.10.10.1:5000
- Cockpit: http://10.10.10.1:9090
- OpenClaw: http://10.10.10.1:18789

## KalamIQ

Cloned via GitHub Desktop to: ~/Documents/GitHub/KalamIQ/
CLAUDE.md: ~/.claude/CLAUDE.md (copied from docs/KalamIQ-machine-configs/CLAUDE_MAC.md)

## 256GB SSD — keep lean

- Don't hoard LM Studio models — keep 1-2 max locally
- Use LM Link for accessing Ubuntu's larger model library
- Historical data stays on Ubuntu server (5TB HDD)
- Development repos only — no large datasets

## LM Link

Signed into LM Studio with same account as all machines.
Can access Ubuntu's RX 6600 XT models remotely.
Can access Nitro's RTX 5050 models remotely.

## Development Workflow

1. Code in VS Code or Antigravity
2. Claude Desktop for MCP + Cowork file management
3. Claude Code for terminal-based agentic development
4. Test via OpenAlgo Sandbox on Ubuntu (API calls over VPN)
5. Git commit via GitHub Desktop → push to main
