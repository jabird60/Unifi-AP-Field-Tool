#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"/..
if [ ! -d .venv ]; then python3 -m venv .venv; fi
# shellcheck disable=SC1091
source .venv/bin/activate || true
git fetch --all --prune
git pull --rebase origin main || true
if git remote get-url upstream >/dev/null 2>&1; then
  git fetch upstream
  git merge upstream/main || true
fi
if [ -f requirements.txt ]; then
  pip install -r requirements.txt
fi
echo "✅ Updated. To run: source .venv/bin/activate && python app.py"
