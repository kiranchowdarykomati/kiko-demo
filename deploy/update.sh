#!/bin/bash
# KiKo — pull latest code, install deps, restart bot
# Run on the GCP VM after SSH: bash deploy/update.sh
set -e

APP_DIR="/home/kiko/kiko"
cd "$APP_DIR"

echo "=== KiKo update ==="

# Stop any stray bot processes (old nohup instances steal Telegram polling)
echo "Stopping old bot processes..."
sudo pkill -f "${APP_DIR}/.*python.*main.py" 2>/dev/null || true
sudo pkill -f "python.*main.py" 2>/dev/null || true
sleep 2

echo "Pulling latest code..."
git pull origin main

# Pick venv — setup.sh uses venv; some VMs use bot_env
if [ -x "${APP_DIR}/venv/bin/pip" ]; then
    PIP="${APP_DIR}/venv/bin/pip"
    PYTHON="${APP_DIR}/venv/bin/python"
elif [ -x "${APP_DIR}/bot_env/bin/pip" ]; then
    PIP="${APP_DIR}/bot_env/bin/pip"
    PYTHON="${APP_DIR}/bot_env/bin/python"
else
    echo "ERROR: No venv found at ${APP_DIR}/venv or ${APP_DIR}/bot_env"
    exit 1
fi

echo "Installing dependencies..."
"$PIP" install --no-cache-dir -r requirements.txt

echo "Verifying /news and /sentiment are in code..."
grep -q "cmd_news" main.py && grep -q "cmd_sentiment" main.py && grep -q "/news" bot/commands.py
echo "Code check OK ($(git rev-parse --short HEAD))"

echo "Restarting systemd service..."
sudo systemctl restart kiko
sleep 2
sudo systemctl status kiko --no-pager

echo ""
echo "Done. Send /start in Telegram — you should see:"
echo "  /news and /sentiment under AI Insights"
echo "  Build: $(git rev-parse --short HEAD)"