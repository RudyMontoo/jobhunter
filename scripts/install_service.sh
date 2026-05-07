#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────
#  scripts/install_service.sh
#  Installs InternHunter as a systemd service so it runs 24/7,
#  survives reboots, and auto-restarts on crash.
#
#  Usage:
#    chmod +x scripts/install_service.sh
#    sudo scripts/install_service.sh
# ─────────────────────────────────────────────────────────────────

set -euo pipefail

SERVICE_NAME="jobhunter"
SERVICE_FILE="jobhunter.service"
INSTALL_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  InternHunter — systemd Service Installer"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Check we're running as root
if [[ "$EUID" -ne 0 ]]; then
    echo "❌ Run this script with sudo: sudo $0"
    exit 1
fi

# Verify service file exists
if [[ ! -f "${PROJECT_DIR}/${SERVICE_FILE}" ]]; then
    echo "❌ Service file not found: ${PROJECT_DIR}/${SERVICE_FILE}"
    exit 1
fi

# Create logs dir if missing
mkdir -p "${PROJECT_DIR}/logs"
mkdir -p "${PROJECT_DIR}/output"

# Copy and install the service
cp "${PROJECT_DIR}/${SERVICE_FILE}" "${INSTALL_PATH}"
echo "✅ Copied service file to ${INSTALL_PATH}"

# Reload systemd, enable + start
systemctl daemon-reload
echo "✅ systemd daemon reloaded"

systemctl enable "${SERVICE_NAME}"
echo "✅ Service enabled (auto-start on reboot)"

systemctl restart "${SERVICE_NAME}"
sleep 2
systemctl status "${SERVICE_NAME}" --no-pager || true

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  🚀 InternHunter is running 24/7!"
echo ""
echo "  Useful commands:"
echo "    sudo systemctl status ${SERVICE_NAME}   # check status"
echo "    sudo systemctl stop   ${SERVICE_NAME}   # stop agent"
echo "    sudo systemctl start  ${SERVICE_NAME}   # start agent"
echo "    journalctl -u ${SERVICE_NAME} -f        # live logs"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
