#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$HOME/JRC/pinterest-site"
AGENT_DIR="$REPO_DIR/agent"
PYTHON="$REPO_DIR/.venv/bin/python"
UNIT_SOURCE="$AGENT_DIR/jrc-market-hunter.service"
UNIT_DIR="$HOME/.config/systemd/user"
UNIT_TARGET="$UNIT_DIR/jrc-market-hunter.service"

if [[ ! -f "$AGENT_DIR/worker.py" || ! -f "$AGENT_DIR/.env" ]]; then
  echo "Expected worker.py and agent/.env under $AGENT_DIR"
  echo "Confirm the repository is at ~/JRC/pinterest-site and the worker secret is configured locally."
  exit 1
fi

if ! command -v systemctl >/dev/null 2>&1 || ! systemctl --user show-environment >/dev/null 2>&1; then
  echo "The systemd user manager is not available in this session."
  exit 1
fi

if [[ ! -x "$PYTHON" ]]; then
  echo "Creating the local Python environment..."
  python3 -m venv "$REPO_DIR/.venv"
fi
echo "Checking free Python dependencies..."
"$PYTHON" -m pip install -r "$AGENT_DIR/requirements.txt"

mkdir -p "$UNIT_DIR"
install -m 0644 "$UNIT_SOURCE" "$UNIT_TARGET"
systemctl --user daemon-reload
systemctl --user enable jrc-market-hunter.service
if systemctl --user is-active --quiet jrc-market-hunter.service; then
  echo "Restarting the existing JRC worker with the updated virtual-environment interpreter..."
  systemctl --user restart jrc-market-hunter.service
else
  systemctl --user start jrc-market-hunter.service
fi

echo
echo "JRC Market Hunter service installed and started."
echo "Python environment: $PYTHON"
echo "Check status:  systemctl --user status jrc-market-hunter.service"
echo "View logs:     journalctl --user -u jrc-market-hunter.service -f"
echo "Stop service:  systemctl --user stop jrc-market-hunter.service"
echo "Disable:       systemctl --user disable --now jrc-market-hunter.service"
