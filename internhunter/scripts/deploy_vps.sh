#!/bin/bash
# scripts/deploy_vps.sh — one-shot deploy on Oracle Cloud Free Tier (Ubuntu 22.04 ARM)
set -e

echo "=== InternHunter Pro — VPS Deploy ==="

# 1. Update & install system deps
sudo apt update -y
sudo apt install -y python3 python3-pip pandoc texlive-xetex git

# 2. Install Python deps
pip3 install httpx pyyaml schedule pytz

# 3. Create logs + output dirs
mkdir -p logs output

echo ""
echo "✅ Dependencies installed."
echo ""
echo "Next steps:"
echo "  1. Edit config/config.yaml — paste your 4 API keys"
echo "  2. Edit config/resume.txt — verify your resume"
echo "  3. python3 main.py --check"
echo "  4. python3 main.py --scan-now    (test run)"
echo "  5. nohup python3 main.py > logs/agent.log 2>&1 &"
echo ""
echo "Agent will run 24/7 and Telegram you every morning at 9 AM IST."
