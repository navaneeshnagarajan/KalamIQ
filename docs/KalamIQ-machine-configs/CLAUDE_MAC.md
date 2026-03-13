# Machine: MacBook Air M4 15" — Secondary Dev + Travel

macOS 26.3.1 · Apple M4 · 16GB Unified (Metal/MLX) · 256GB SSD · VPN: 10.10.10.3

## SECONDARY DEVELOPMENT + TRAVEL ACCESS
## Test, review, small fixes, code review. Push to GitHub → pull on Ubuntu to deploy.

## Installed Software

- Python 3.12.13 (Homebrew), venv: ~/kalamiq-env/ (auto-activated in .zshrc)
- Node.js 22.22.1, npm 10.9.4 (Homebrew)
- LM Studio — Qwen3 8B MLX 4-bit (Metal, 21.18 tk/s)
- Claude Code (VS Code extension), Claude Desktop
- VS Code, Antigravity, GitHub Desktop
- WireGuard (App Store, wg-kalamiq, connect on demand: WiFi + Ethernet)

## PATH (~/.zshrc)

```bash
export PATH="/opt/homebrew/opt/python@3.12/libexec/bin:$PATH"
export PATH="/opt/homebrew/opt/node@22/bin:$PATH"
source ~/kalamiq-env/bin/activate
```

## LM Studio (M4 16GB MLX)

Engine=MLX, Flash Attention=ON, Context=8192, Batch=512, CPU threads=Auto, Temp=0.7

## Access Ubuntu via VPN

- OpenAlgo: http://10.10.10.1:5000
- Cockpit: http://10.10.10.1:9090
- OpenClaw: `ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1` → http://localhost:18789

## KalamIQ

Repo: ~/Documents/GitHub/KalamIQ/ (GitHub Desktop)
CLAUDE.md: ~/.claude/CLAUDE.md

## 256GB SSD — keep lean. Max 1-2 LM Studio models. Use LM Link for larger models.

## Workflow

1. git pull (GitHub Desktop)
2. Read DEVLOG.md
3. Code review, testing, small fixes in VS Code with Claude Code / Antigravity
4. Test against Ubuntu OpenAlgo Sandbox via VPN
5. Append to DEVLOG.md
6. git commit + push (GitHub Desktop)
