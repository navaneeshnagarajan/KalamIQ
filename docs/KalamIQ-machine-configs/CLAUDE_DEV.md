# Machine: Acer Nitro — PRIMARY DEVELOPMENT

Windows 11 Home (Build 26200) · i5-13420H (8P+4E) · RTX 5050 8GB VRAM (CUDA 12.8)
NVIDIA Driver 595.79 · 16GB RAM · 512GB + 1TB SSD · VPN: 10.10.10.2

## THIS IS THE PRIMARY DEVELOPMENT MACHINE
## All new code is written here → pushed to GitHub → pulled on Ubuntu for deployment

## Development Tools

- Python 3.12.8 (C:\Users\navan\AppData\Local\Programs\Python\Python312\)
- Node.js 24.14.0 (npm needs: `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`)
- PyTorch 2.10.0+cu128 (CUDA 12.8, RTX 5050 verified)
- LM Studio — Qwen 3.5 9B Q4_K_M (CUDA, 37.37 tk/s)
- Claude Code (VS Code extension — primary coding agent)
- Claude Desktop (MCP + Cowork)
- VS Code (primary IDE)
- Antigravity (parallel multi-agent tasks)
- GitHub Desktop (commit + push)

## Python Packages

openalgo, jugaad-data, vectorbt, lightgbm, pyotp, chromadb,
llama-index, optionlab, py_vollib, scikit-learn, xgboost,
stable-baselines3, gymnasium, torch+torchvision+torchaudio (cu128)

## LM Studio Settings (RTX 5050 8GB strict)

GPU Offload=All, Shared GPU=OFF, Limit dedicated=ON, Flash Attention=ON
Context=4096, Batch=512, CPU threads=6, Temp=0.7, Top K=20, Top P=0.95
For longer context: use Ubuntu model via LM Link

## WireGuard

Tunnel: wg-kalamiq, Endpoint: kalamiq.ddns.net:51820, Address: 10.10.10.2/24
Auto-activate on launch: YES

## Testing Against Ubuntu (via VPN)

- OpenAlgo Dashboard: http://10.10.10.1:5000
- OpenAlgo API: http://10.10.10.1:5000/api/v1/
- Cockpit: http://10.10.10.1:9090
- OpenClaw: `ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1` → http://localhost:18789

## KalamIQ

Repo: %USERPROFILE%\Documents\GitHub\KalamIQ\ (GitHub Desktop)
CLAUDE.md: %USERPROFILE%\.claude\CLAUDE.md

## WSL2 (minimal — Unsloth only, Week 19)

Ubuntu-24.04, stopped. Only for QLoRA fine-tuning later.

## Workflow

1. git pull (GitHub Desktop)
2. Read DEVLOG.md
3. Develop in VS Code with Claude Code extension / Antigravity
4. Test API calls against Ubuntu OpenAlgo Sandbox via VPN
5. Append to DEVLOG.md
6. git commit + push (GitHub Desktop)
7. Tell Ubuntu to: `cd ~/KalamIQ && git pull` (or SSH in)

## LM Link

Same account as all machines. Can access Ubuntu + Mac models remotely.
