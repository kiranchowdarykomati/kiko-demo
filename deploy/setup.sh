#!/bin/bash
# KiKo — One-time VM setup script
# Run this once after SSH-ing into your new GCE e2-micro VM
# Usage: bash setup.sh

set -e

echo "=== KiKo VM Setup ==="

# System packages
sudo apt-get update -y
sudo apt-get install -y python3.11 python3.11-venv python3.11-dev git

# Create dedicated user
sudo useradd -m -s /bin/bash kiko || echo "User kiko already exists"

# Clone the repo
sudo -u kiko git clone https://github.com/kiranchowdarykomati/kiko-portfolio-assistant.git /home/kiko/kiko

# Create virtualenv and install dependencies
sudo -u kiko python3.11 -m venv /home/kiko/kiko/venv
sudo -u kiko /home/kiko/kiko/venv/bin/pip install --no-cache-dir -r /home/kiko/kiko/requirements.txt

echo ""
echo "=== Next step: upload your .env file ==="
echo "Run this from your LOCAL machine:"
echo ""
echo "  gcloud compute scp .env kiko-bot:/home/kiko/kiko/.env --zone=us-central1-a"
echo ""
echo "Then install the systemd service:"
echo "  sudo cp /home/kiko/kiko/deploy/kiko.service /etc/systemd/system/"
echo "  sudo systemctl daemon-reload"
echo "  sudo systemctl enable kiko"
echo "  sudo systemctl start kiko"
echo "  sudo systemctl status kiko"
