#!/usr/bin/env bash
# KalamIQ Nova deploy script — run on Ubuntu after Mac confirms tests pass
#
# Usage:
#   cd ~/KalamIQ && bash infra/deploy.sh
#
# What it does:
#   1. Pulls latest code from GitHub
#   2. Installs/updates Python dependencies
#   3. Builds Nova frontend
#   4. Restarts systemd services
#   5. Reloads nginx
#   6. Logs completion

set -euo pipefail

REPO_DIR="/home/navaneesh/KalamIQ"
VENV="/home/navaneesh/kalamiq-env/bin"
cd "$REPO_DIR"

echo "=== KalamIQ Nova Deploy ==="
echo "Started: $(date)"

# 1. Pull latest
echo "--- git pull ---"
git pull

# 2. Python deps
echo "--- pip install ---"
$VENV/pip install -q -r api/requirements.txt

# 3. Frontend build
echo "--- npm build ---"
cd apps/nova
npm ci --silent
npm run build
cd "$REPO_DIR"

# 4. Install/update systemd services
echo "--- systemd services ---"
sudo cp infra/kalamiq-api.service /etc/systemd/system/
sudo cp infra/kalamiq-worker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl restart kalamiq-api
sudo systemctl restart kalamiq-worker

# 5. nginx
echo "--- nginx ---"
sudo cp infra/nginx.conf /etc/nginx/sites-available/kalamiq
sudo ln -sf /etc/nginx/sites-available/kalamiq /etc/nginx/sites-enabled/kalamiq
sudo nginx -t && sudo systemctl reload nginx

# 6. Health check
echo "--- health check ---"
sleep 3
curl -sf http://127.0.0.1:8080/api/health || echo "WARNING: API health check failed"

echo ""
echo "=== Deploy complete: $(date) ==="
echo "Frontend: http://localhost (nginx)"
echo "API: http://127.0.0.1:8080/api/health"
echo "MCP: 127.0.0.1:8081"
