# Machine: MacBook Air M4 15" — Mobile Command + Code Review

Mobile development, monitoring, AI-assisted trading via Claude Desktop + MCP,
and secondary Ollama inference node for redundancy.

## Hardware

- SoC: Apple M4 (10-core CPU, 10-core GPU, 16-core Neural Engine)
- RAM: 16GB unified memory (shared CPU/GPU, 120 GB/s bandwidth)
- Storage: 256GB SSD (lean storage — keep large data on server)
- Display: 15.3" Liquid Retina
- Network: WiFi 6E via Deco X60 mesh
- Power: ~10-15W typical, 18-20hr battery

## OS: macOS Sequoia (latest)

## Setup

```bash
# Homebrew
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Core tools
brew install python@3.12 node@22 rust git wireguard-tools tmux btop
brew install --cask visual-studio-code docker orbstack

# Claude Code CLI
npm install -g @anthropic-ai/claude-code

# Ollama (native, uses Metal backend — NOT Docker)
brew install ollama
# Start as background service:
brew services start ollama

# Google Antigravity IDE — download from antigravity-ide.com
# VS Code — already installed via brew

# Python packages
pip3 install openalgo jugaad-data vectorbt lightgbm pyotp chromadb
```

## Six Roles

### 1. Claude Desktop + OpenAlgo MCP (highest value)
Natural language trading from anywhere. Configure MCP server:
```json
// ~/Library/Application Support/Claude/claude_desktop_config.json
{
  "mcpServers": {
    "openalgo": {
      "command": "python",
      "args": ["-m", "openalgo_mcp"],
      "env": {
        "OPENALGO_HOST": "http://10.10.10.1:5000",
        "OPENALGO_API_KEY": "<from-env>"
      }
    }
  }
}
```
Usage: "Buy 2 lots NIFTY 25000 CE for intraday" → MCP → OpenAlgo → Broker

### 2. Monitoring Dashboard
```bash
# SSH tunnel to trading server services
ssh -N -L 9090:localhost:9090 -L 3001:localhost:3001 -L 5000:localhost:5000 trader@10.10.10.1 &

# Access:
# Cockpit: http://localhost:9090
# Uptime Kuma: http://localhost:3001
# OpenAlgo: http://localhost:5000
# Strilox Terminal: http://localhost:3000

# Prevent display sleep for always-on monitoring:
caffeinate -d &
```

### 3. Secondary Ollama Inference
```bash
# Make Ollama network-accessible (for failover from server)
OLLAMA_HOST=0.0.0.0:11434 OLLAMA_KEEP_ALIVE=24h ollama serve

# Models (M4 with 16GB runs 8B models at ~30 tok/s)
ollama pull qwen3:8b-q4_K_M    # ~6.5GB, leaves headroom
ollama pull qwen3:4b-q4_K_M    # ~3.5GB, fast mode

# 14B models are possible but tight:
# ollama pull qwen2.5:14b-q4_K_M  # ~10-11GB, minimal headroom
```

### 4. Redundant OpenClaw Alert Dispatch
```bash
# Install OpenClaw as launchd daemon
npm install -g openclaw@latest
openclaw onboard --install-daemon

# If server's alert system fails, MacBook takes over Telegram notifications
# Configure HEARTBEAT.md to monitor server health via /api/v1/ping
```

### 5. Development Workstation
```bash
# Claude Code for code review and refactoring
cd ~/kalamiq && claude

# VS Code Remote SSH to trading server
# Host: 10.10.10.1, User: trader

# VectorBT backtesting runs well on M4:
python backtest/vectorbt_runner.py --strategy straddle --quick
```

### 6. Secure Remote Access (Travel)
```bash
# WireGuard VPN — full access to trading infrastructure from anywhere
sudo wg-quick up wg0

# Then access all services via VPN IP 10.10.10.1
```

## WireGuard VPN (client)

```
# /etc/wireguard/wg0.conf
[Interface]
Address = 10.10.10.3/24
PrivateKey = <macbook_private_key>
DNS = 1.1.1.1

[Peer]
PublicKey = <server_public_key>
Endpoint = <server_static_ip>:51820
AllowedIPs = 10.10.10.0/24
PersistentKeepalive = 25
```

## Storage Constraint

256GB SSD is tight. Keep lean:
- 2-3 Ollama models max (~15GB)
- No historical data locally (stream from server)
- Use external Thunderbolt SSD for any large datasets
- Docker images: prune regularly (`docker system prune -af`)

## AI Subscriptions Used Here

- **Claude Max**: Claude Desktop + MCP for trading, Claude Code for development
- **Claude Cowork**: Multi-step file management and analysis tasks
- **Gemini Pro**: Antigravity IDE for large codebase review (1M token context)
- **Perplexity Pro**: Quick research during trading hours
