#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$HOME/JRC/pinterest-site"
cd "$REPO_DIR"

BRANCH="$(git branch --show-current)"
if [[ -z "$BRANCH" || "$BRANCH" == "main" || "$BRANCH" == "master" ]]; then
  echo "STOP: run this validation script from a non-production development branch. No files were changed."
  exit 1
fi

echo "Current local changes (this script will not delete or overwrite them):"
git status --short
echo
echo "Updating development branch $BRANCH..."
git pull --ff-only origin "$BRANCH"

PYTHON="$REPO_DIR/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo
  echo "Creating the local Python environment..."
  python3 -m venv "$REPO_DIR/.venv"
fi

echo
echo "Installing the free worker dependency (Pillow)..."
"$PYTHON" -m pip install -r agent/requirements.txt

echo
echo "Compiling all worker and setup scripts..."
"$PYTHON" -m compileall -q agent

echo
echo "Running the full local worker test suite..."
"$PYTHON" -m unittest discover -s agent -p 'test_*.py' -v

echo
echo "Checking the live Supabase schema and Storage configuration..."
"$PYTHON" agent/preflight.py

echo
echo "Verifying Supabase Storage can upload, read, and remove a temporary probe..."
"$PYTHON" agent/storage_smoke_test.py

echo
echo "Installing or restarting the JRC worker service..."
bash agent/install-user-service.sh

echo
systemctl --user --no-pager --full status jrc-market-hunter.service || true
echo
echo "Recent worker logs:"
journalctl --user -u jrc-market-hunter.service -n 20 --no-pager
if ! systemctl --user is-active --quiet jrc-market-hunter.service; then
  echo "The worker service is not active. Review the logs above before continuing."
  exit 1
fi
echo
echo "Latest agent and Pin queue status:"
"$PYTHON" agent/launch_status.py || echo "WARNING: launch status could not be read; worker startup was not affected."

echo
echo "Update complete. The JRC worker is active."
