#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

PYTHON="${PYTHON:-$REPO_DIR/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  echo "STOP: Python environment not found at $PYTHON"
  echo "Create the project virtual environment and install agent/requirements.txt first."
  exit 1
fi

echo "Validating current checkout without pulling, merging, deploying, or restarting the worker."
echo
echo "Compiling agent scripts..."
"$PYTHON" -m compileall -q agent

echo
echo "Running all agent unit tests..."
"$PYTHON" -m unittest discover -s agent -p 'test_*.py' -v

echo
echo "Checking live Supabase schema and required Storage configuration..."
"$PYTHON" agent/preflight.py

echo
echo "Running the temporary Supabase Storage upload/read/remove smoke test..."
echo "This creates and removes a uniquely named temporary probe object."
"$PYTHON" agent/storage_smoke_test.py

echo
echo "Validation passed. No worker service was restarted and no Netlify deployment was triggered."
