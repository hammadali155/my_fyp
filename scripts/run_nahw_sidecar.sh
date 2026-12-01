#!/usr/bin/env bash
# Start the CamelParser2.0 Nahw sidecar and wait until its model is loaded.
#
# Usage: scripts/run_nahw_sidecar.sh
# Environment: NAHW_PARSER_HOST (default 127.0.0.1), NAHW_PARSER_PORT (default 8765)
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../services/nahw_parser" && pwd)"
HOST="${NAHW_PARSER_HOST:-127.0.0.1}"
PORT="${NAHW_PARSER_PORT:-8765}"
PY="$DIR/.venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "CamelParser virtualenv not found at $DIR/.venv." >&2
  echo "Run services/nahw_parser/setup.sh first." >&2
  exit 1
fi

cd "$DIR"
echo "Starting CamelParser2.0 on http://$HOST:$PORT (model load can take a minute)..."
"$PY" -m uvicorn app:app --host "$HOST" --port "$PORT" &
PID=$!
trap 'kill "$PID" 2>/dev/null || true' INT TERM

for _ in $(seq 1 150); do
  if ! kill -0 "$PID" 2>/dev/null; then
    wait "$PID"
    exit $?
  fi
  if curl -fsS --max-time 2 "http://$HOST:$PORT/health" 2>/dev/null | grep -q '"loaded":true'; then
    echo "Nahw sidecar ready on http://$HOST:$PORT"
    break
  fi
  sleep 2
done

wait "$PID"
