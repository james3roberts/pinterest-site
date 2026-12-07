#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$HOME/JRC/pinterest-site"
cd "$REPO_DIR"

BRANCH="$(git branch --show-current)"
if [[ "$BRANCH" != "agent-foundation" ]]; then
  echo "STOP: expected branch agent-foundation, found '$BRANCH'. No files were changed."
  exit 1
fi

echo "Current local changes (this script will not delete or overwrite them):"
git status --short
echo
echo "Updating agent-foundation..."
git pull --ff-only origin agent-foundation

echo
echo "Running the full local worker test suite..."
python3 -m unittest discover -s agent -p 'test_*.py' -v

echo
echo "Checking the live Supabase schema and Storage configuration..."
python3 agent/preflight.py

echo
if systemctl --user is-enabled jrc-market-hunter.service >/dev/null 2>&1; then
  echo "Restarting the existing JRC worker service..."
  systemctl --user restart jrc-market-hunter.service
else
  echo "Installing and starting the JRC worker service..."
  bash agent/install-user-service.sh
fi

echo
systemctl --user --no-pager --full status jrc-market-hunter.service
echo
echo "Update complete. Recent worker logs:"
journalctl --user -u jrc-market-hunter.service -n 20 --no-pager
