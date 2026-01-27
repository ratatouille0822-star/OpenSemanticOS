#!/usr/bin/env bash
set -euo pipefail

PORT="${1:-8000}"

if command -v lsof >/dev/null 2>&1; then
  PID="$(lsof -ti tcp:${PORT} || true)"
else
  PID=""
fi

if [ -z "${PID}" ]; then
  echo "No process found on port ${PORT}."
  exit 0
fi

echo "Stopping process ${PID} on port ${PORT}..."
kill -TERM "${PID}"

for _ in {1..10}; do
  if kill -0 "${PID}" 2>/dev/null; then
    sleep 1
  else
    echo "Stopped."
    exit 0
  fi
done

echo "Process still running, sending SIGKILL..."
kill -KILL "${PID}"
