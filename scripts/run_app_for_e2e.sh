#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -x "$ROOT/.venv/bin/uvicorn" ]]; then
  exec "$ROOT/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000
fi
exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

