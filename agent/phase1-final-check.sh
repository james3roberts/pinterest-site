#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

BRANCH="$(git branch --show-current)"
if [[ -z "$BRANCH" || "$BRANCH" == "main" || "$BRANCH" == "master" ]]; then
  echo "STOP: run Phase 1 verification from a development branch, not main/master."
  exit 1
fi

PYTHON="$REPO_DIR/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3 || true)"
fi
if [[ -z "$PYTHON" || ! -x "$PYTHON" ]]; then
  echo "STOP: Python 3 is required. No files or production services were changed."
  exit 1
fi

echo "JRC MARKET HUNTER — PHASE 1 FINAL VERIFICATION"
echo "Branch: $BRANCH"
echo "Repository: $REPO_DIR"
echo
echo "Existing local changes (preserved):"
git status --short
echo

echo "1/8 — Check patch whitespace"
git diff --check
git diff --cached --check

echo
echo "2/8 — Compile Python worker and scripts"
"$PYTHON" -m compileall -q agent

echo
echo "3/8 — Run complete Python agent test suite"
"$PYTHON" -m unittest discover -s agent -p 'test_*.py' -v

echo
echo "4/8 — Install exact frontend lockfile dependencies"
npm ci

echo
echo "5/8 — Run frontend unit tests"
npm run test:unit

echo
echo "6/8 — Run frontend lint"
npm run lint

echo
echo "7/8 — Build production frontend bundle"
npm run build

echo
echo "8/8 — Read-only live Supabase preflight and Phase 1 acceptance report"
echo "These checks read production configuration/data only; they do not write rows, upload files, or change Pins."
"$PYTHON" agent/preflight.py
"$PYTHON" agent/phase1_acceptance_report.py

echo
echo "FINAL VERIFICATION PASSED"
echo "No worker restart, service installation, database mutation, Storage upload, or Pin publishing was performed."
echo "Review local changes before committing or deploying:"
git status --short
