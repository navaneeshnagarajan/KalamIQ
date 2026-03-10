# Machine: Acer Nitro Laptop — Development + ML Training

Primary development workstation and ML training node.
NO live trading from this machine. Sandbox/Analyze mode ONLY.

## Hardware

- CPU: Intel i5-13420H (8C/12T, up to 4.6GHz)
- GPU: NVIDIA RTX 5050 8GB (Blackwell, sm_120, CUDA 12.8+)
- RAM: 16GB DDR5
- Storage: 512GB NVMe SSD + 1TB expansion slot available
- Display: Built-in laptop display
- Network: WiFi via Deco X60 mesh + Thunderbolt for wired
- Power: Charger + home UPS backup

## OS: Windows 11 + WSL2 Ubuntu 24.04

Windows stays for: Google Antigravity IDE, native GPU drivers, VS Code
WSL2 handles: Python development, ML training, Docker, Claude Code

```bash
# WSL2 configuration (~/.wslconfig on Windows side)
[wsl2]
memory=12GB        # Leave 4GB for Windows
swap=4GB
processors=8

# CUDA inside WSL2 (NVIDIA driver auto-passes through)
nvidia-smi         # Should show RTX 5050
```

## RTX 5050 Setup (Blackwell Architecture)

```bash
# PyTorch 2.7+ with CUDA 12.8 (required for sm_120)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128

# Verify
python -c "import torch; print(torch.cuda.get_device_name(0))"

# Unsloth for QLoRA fine-tuning
pip install unsloth
# Set arch for xformers compilation
export TORCH_CUDA_ARCH_LIST="12.0"
```

## Development Environment

```bash
# IDEs (all three installed)
# 1. Google Antigravity — Windows native (Gemini Pro integration, Manager View)
# 2. VS Code — Windows native + Remote SSH to trading server
# 3. Claude Code — WSL2 terminal (`npm install -g @anthropic-ai/claude-code`)

# Python (WSL2)
pyenv install 3.12.8 && pyenv global 3.12.8
pip install openalgo jugaad-data nsefin vectorbt lightgbm xgboost
pip install llama-index chromadb pyotp py_vollib optionlab

# Node.js (WSL2)
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs

# Rust (WSL2, for FastScalper/Tauri builds)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
```

## Primary Workflows

### 1. Strategy Development
```bash
# SSH into trading server from WSL2
ssh trader@10.10.10.1  # Via WireGuard VPN

# Or use VS Code Remote SSH
# Host: 10.10.10.1, User: trader, Port: 22
```

### 2. ML Model Training (RTX 5050)
```bash
cd zeptiq/
# Zeptiq: Feature engineering
python features.py --build --data /mnt/data/options_history/ --output features.parquet

# Zeptiq: LightGBM training
python lgbm_signal.py --train --data features.parquet --cv timeseries

# Zeptiq: QLoRA fine-tuning (Unsloth)
python finetune.py --model qwen3-8b --data training_data.jsonl \
  --lora-rank 16 --batch-size 1 --epochs 3 --max-seq-len 2048
# Output: adapter weights → copy to trading server for Ollama GGUF conversion
```

### 3. Strilox Terminal Development
```bash
cd strilox/
npm install
npm run dev  # Vite hot reload on localhost:3000
# Point VITE_OPENALGO_URL=http://10.10.10.1:5000 # Strilox → OpenAlgo for server data
```

### 4. Backtesting
```bash
cd backtest/
# Fast parameter sweep (VectorBT, vectorized)
python vectorbt_runner.py --strategy straddle --params grid.json

# Detailed event-driven backtest (Backtrader)
python backtrader_runner.py --strategy strangle_oi --walkforward --windows 30
```

## Ollama (RTX 5050, inference + testing)

```bash
# Install Ollama in WSL2
curl -fsSL https://ollama.com/install.sh | sh

# Same models as server for consistency
ollama pull qwen3:8b-q4_K_M
ollama pull qwen3:4b-q4_K_M
```

## WireGuard VPN (client)

```
# /etc/wireguard/wg0.conf (WSL2)
[Interface]
Address = 10.10.10.2/24
PrivateKey = <laptop_private_key>

[Peer]
PublicKey = <server_public_key>
Endpoint = <server_static_ip>:51820
AllowedIPs = 10.10.10.0/24
PersistentKeepalive = 25
```

## AI Subscriptions Used Here

- **Claude Max**: Claude Code in WSL2 terminal (unlimited with plan)
- **Gemini Pro**: Antigravity IDE Manager View for parallel multi-agent tasks
- **Perplexity Pro**: Strategy research, API documentation analysis

## Key Rules

- This machine is for DEVELOPMENT and TRAINING only
- NEVER execute live trades from here
- Always point OpenAlgo SDK at Dhan Sandbox or localhost
- ML training outputs (model weights) must be validated on sandbox before server deployment
- Keep WSL2 distro updated: `sudo apt update && sudo apt upgrade` weekly
