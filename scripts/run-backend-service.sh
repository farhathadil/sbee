#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
VENV_PYTHON="$BACKEND_DIR/.venv/bin/python"

cd "$BACKEND_DIR"

if [[ -x "$VENV_PYTHON" ]] && "$VENV_PYTHON" -c "import uvicorn" >/dev/null 2>&1; then
  exec "$VENV_PYTHON" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
fi

exec /usr/bin/python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
