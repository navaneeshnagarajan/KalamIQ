#!/usr/bin/env bash
# KalamIQ deploy script — run on Ubuntu after Windows/Mac confirms tests pass
#
# Usage:
#   cd ~/KalamIQ && bash infra/deploy.sh
#
# What it does:
#   1. Pulls latest code from GitHub
#   2. Restarts OpenAlgo if strategy/infra files changed
#   3. Logs completion timestamp

set -euo pipefail

cd ~/KalamIQ && git pull

# Restart services if strategy/infra files changed
sudo systemctl restart openalgo

echo "Deploy complete: $(date)"
