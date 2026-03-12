# Machine: Acer Nitro — Development + ML Training

Windows 11 Home (Build 26200) · i5-13420H (8P+4E cores) · RTX 5050 8GB VRAM (CUDA 12.8, sm_120)
NVIDIA Driver 595.79 · 16GB RAM · 512GB + 1TB SSD
VPN: 10.10.10.2

## No live trading from this machine — use Ubuntu server via VPN

## Windows Native Software

- Python 3.12.8 (C:\Users\navan\AppData\Local\Programs\Python\Python312\)
- Node.js 24.14.0 (npm needs: `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`)
- PyTorch 2.10.0+cu128 (CUDA 12.8 verified, RTX 5050 detected)
- LM Studio — Qwen 3.5 9B Q4_K_M (CUDA, 37.37 tk/s)
- Claude Code 2.1.73
- Claude Desktop
- VS Code, Antigravity, GitHub Desktop
- WireGuard (wireguard.com app, wg-kalamiq tunnel, auto-activate on launch)

## Python Packages Installed

openalgo, jugaad-data, vectorbt, lightgbm, pyotp, chromadb,
llama-index, optionlab, py_vollib, scikit-learn, xgboost,
stable-baselines3, gymnasium, torch+torchvision+torchaudio (cu128)

## LM Studio Settings (optimized for RTX 5050 8GB strict VRAM)

```
GPU Offload:              All layers → dedicated GPU
Shared GPU:               OFF (causes crashes — was the root cause of instability)
Limit to dedicated VRAM:  ON
Flash Attention:          ON
Context Length:            4096 (max safe — 6.5GB model + KV cache must fit 8GB)
Batch Size:               512
CPU Threads:              6
Temperature:              0.7
Top K:                    20
Top P:                    0.95
Min P:                    0
Repeat Penalty:           1.1
```

For longer context (8K+), use Ubuntu model via LM Link instead.

## WireGuard

```
Tunnel name: wg-kalamiq
Endpoint: kalamiq.ddns.net:51820
Address: 10.10.10.2/24
Auto-activate on launch: YES
Server pubkey: tG5hY+kQPtNojwvcs5913C1WnDmntSlCv+I31OpcPB0=
```

## Access Ubuntu Services via VPN

- OpenAlgo Dashboard: http://10.10.10.1:5000
- OpenAlgo API: http://10.10.10.1:5000/api/v1/
- Cockpit: http://10.10.10.1:9090
- OpenClaw: SSH tunnel needed (`ssh -N -L 18789:127.0.0.1:18789 navaneesh@10.10.10.1`)

## WSL2 (minimal — Unsloth QLoRA only, Week 19)

Ubuntu-24.04 installed, stopped by default. Everything else runs Windows native.

```bash
# Inside WSL2:
nvidia-smi                    # CUDA passthrough from Windows
python3 -c "import unsloth"   # Verify Unsloth
ls ~/KalamIQ/                 # Repo cloned for fine-tuning scripts
```

## KalamIQ

Cloned via GitHub Desktop: `%USERPROFILE%\Documents\GitHub\KalamIQ\`
CLAUDE.md: `%USERPROFILE%\.claude\CLAUDE.md`

## Development Workflow

1. git pull via GitHub Desktop
2. Read DEVLOG.md (what changed)
3. Write strategies/code in VS Code, Antigravity, or Claude Code
4. Test via OpenAlgo Sandbox on Ubuntu (API calls over VPN)
5. Append to DEVLOG.md
6. Git commit + push via GitHub Desktop

## LM Link

Signed in with same LM Studio account as all machines.
Can access Ubuntu's Qwen 3.5 9B and Mac's Qwen3 8B remotely.
