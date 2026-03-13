# Machine: MacBook Air M4 15" — TESTER + DEVELOPER

macOS 26.3.1 · Apple M4 · 16GB Unified (Metal/MLX) · 256GB SSD · VPN: 10.10.10.3

## THIS IS THE TESTER + DEVELOPER MACHINE
## Pull from GitHub → test everything → fix issues → push → THEN Ubuntu can deploy
## Also develop features, review code, and work during travel

## Testing Responsibilities

Before any code reaches Ubuntu:
1. `git pull` to get Nitro's latest changes
2. Run the code locally — check for import errors, logic bugs, missing deps
3. Test API calls against Ubuntu's OpenAlgo Sandbox via VPN (http://10.10.10.1:5000)
4. If issues found: fix, append to DEVLOG.md, push
5. If tests pass: confirm in DEVLOG.md that code is tested and ready for deploy
6. Only then tell Ubuntu to `git pull`

## Installed Software

- Python 3.12.13 (Homebrew), venv: ~/kalamiq-env/ (auto-activated in .zshrc)
- Node.js 22.22.1, npm 10.9.4 (Homebrew)
- LM Studio — Qwen3 8B MLX 4-bit (Metal, 21.18 tk/s)
- Claude Code (VS Code extension), Claude Desktop
- VS Code, Antigravity, GitHub Desktop
- WireGuard (App Store, wg-kalamiq, connect on demand)

## PATH (~/.zshrc)

```bash
export PATH="/opt/homebrew/opt/python@3.12/libexec/bin:$PATH"
export PATH="/opt/homebrew/opt/node@22/bin:$PATH"
source ~/kalamiq-env/bin/activate
```

## LM Studio (M4 16GB MLX)

Engine=MLX, Flash Attention=ON, Context=8192, Batch=512, CPU threads=Auto

## Access Ubuntu via VPN

- OpenAlgo: http://10.10.10.1:5000
- Cockpit: http://10.10.10.1:9090
- OpenClaw: `ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1` → http://localhost:18789

## KalamIQ

Repo: ~/Documents/GitHub/KalamIQ/ (GitHub Desktop)
CLAUDE.md: ~/.claude/CLAUDE.md

## 256GB SSD — keep lean. Max 1-2 LM Studio models.

## Workflow

1. git pull (GitHub Desktop)
2. Read DEVLOG.md
3. Test Nitro's code: run locally, test against Ubuntu API via VPN
4. Fix issues, develop features
5. Append to DEVLOG.md with agent name
6. git commit + push
7. If tests pass: mark "tested, ready for deploy" in DEVLOG.md

## DEVLOG Convention

When logging to DEVLOG.md, always use:
```
## YYYY-MM-DD HH:MM IST | Mac | AgentName | Summary
```
For Antigravity: `Antigravity/Reviewer-1`
For Claude Code: `Claude Code`
