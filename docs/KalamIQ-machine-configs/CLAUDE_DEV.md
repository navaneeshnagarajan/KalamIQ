# Machine: Acer Nitro — Development + ML Training

Windows 11 · i5-13420H (8P+4E cores) · RTX 5050 8GB VRAM (CUDA, sm_120)
16GB RAM · 512GB + 1TB SSD
VPN IP: 10.10.10.2

## Primary Role: ML training, development, backtesting
## No live trading from this machine — use Ubuntu server via VPN

## Windows Native Software

- Python 3.12 (python.org, added to PATH)
- Node.js LTS (winget)
- LM Studio (lmstudio.ai) — Qwen 3.5 9B Q4_K_M, RTX 5050 CUDA
- Claude Desktop (claude.ai/download)
- Claude Code (npm -g)
- VS Code, Antigravity, GitHub Desktop
- WireGuard (wireguard.com) — wg-kalamiq tunnel, auto-activate on launch

## LM Studio Settings (optimized for RTX 5050 8GB)

```
GPU Offload:              All layers → dedicated GPU
Shared GPU:               OFF (causes RAM spill + crashes)
Limit to dedicated VRAM:  ON
Flash Attention:          ON
Context Length:            4096 (max safe for 8GB VRAM with 9B model)
Batch Size:               512
CPU Threads:              6
Temperature:              0.7
Top K:                    20
Top P:                    0.95
Repeat Penalty:           1.1
```

Speed: 37.37 tk/s. For longer context (8K+), use Ubuntu model via LM Link.

## Python Packages (Windows native)

```
openalgo, jugaad-data, vectorbt, lightgbm, pyotp, chromadb
llama-index, optionlab, py_vollib, scikit-learn, xgboost
stable-baselines3, gymnasium
torch + torchvision + torchaudio (CUDA 12.8: --index-url .../cu128)
```

## WireGuard

```
Endpoint: kalamiq.ddns.net:51820
Address: 10.10.10.2/24
Auto-activate on launch: YES
```

Access Ubuntu services via VPN:
- OpenAlgo: http://10.10.10.1:5000
- Cockpit: http://10.10.10.1:9090
- OpenClaw: http://10.10.10.1:18789

## WSL2 (minimal — Unsloth only)

WSL2 Ubuntu 24.04 exists solely for Unsloth QLoRA fine-tuning (Week 19).
Everything else runs on Windows native.

```bash
# Inside WSL2:
nvidia-smi                    # CUDA passthrough from Windows
python3 -c "import unsloth"   # Verify Unsloth
ls ~/KalamIQ/                 # Repo cloned for fine-tuning scripts
```

## KalamIQ

Cloned via GitHub Desktop to: `%USERPROFILE%\Documents\GitHub\KalamIQ\`
CLAUDE.md: `%USERPROFILE%\.claude\CLAUDE.md` (copied from docs/KalamIQ-machine-configs/CLAUDE_DEV.md)

## Development Workflow

1. Write strategies/code in VS Code or Antigravity on Windows
2. Test via OpenAlgo Sandbox on Ubuntu (API calls over VPN)
3. Claude Code for terminal-based agentic development
4. Claude Desktop for MCP interactions
5. Git commit via GitHub Desktop → push to main
6. Deploy to Ubuntu server via git pull

## LM Link

Signed into LM Studio with same account as all machines.
Can access Ubuntu's models remotely for heavier workloads.
