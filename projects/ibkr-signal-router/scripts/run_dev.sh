#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 -m venv .venv 2>/dev/null || true
source .venv/bin/activate
pip -q install -r requirements.txt

export IBKR_SIGNAL_ROUTER_DATA="$(pwd)/data"

exec uvicorn app.main:app --host 0.0.0.0 --port 8787 --reload
