#!/usr/bin/env bash
set -euo pipefail

ACTION="${1:-}"
PORT="${2:-8000}"
LOG_FILE="${3:-/tmp/opensemantic-backend.log}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  echo "Usage: $0 {start|stop|restart|status} [port] [log_file]"
  exit 1
}

find_pid() {
  if command -v lsof >/dev/null 2>&1; then
    lsof -ti tcp:${PORT} || true
  else
    echo ""
  fi
}

start_server() {
  local pid
  pid="$(find_pid)"
  if [ -n "${pid}" ]; then
    echo "Backend already running on port ${PORT} (PID ${pid})."
    exit 0
  fi
  echo "Starting backend on port ${PORT}..."
  cd "${ROOT_DIR}"
  source .venv/bin/activate
  nohup uvicorn src.backend.main:app --host 127.0.0.1 --port "${PORT}" > "${LOG_FILE}" 2>&1 &
  echo "Log: ${LOG_FILE}"
}

stop_server() {
  local pid
  pid="$(find_pid)"
  if [ -z "${pid}" ]; then
    echo "No process found on port ${PORT}."
    exit 0
  fi
  echo "Stopping process ${pid} on port ${PORT}..."
  kill -TERM "${pid}"
  for _ in {1..10}; do
    if kill -0 "${pid}" 2>/dev/null; then
      sleep 1
    else
      echo "Stopped."
      exit 0
    fi
  done
  echo "Process still running, sending SIGKILL..."
  kill -KILL "${pid}"
}

status_server() {
  local pid
  pid="$(find_pid)"
  if [ -n "${pid}" ]; then
    echo "Backend running on port ${PORT} (PID ${pid})."
  else
    echo "Backend not running on port ${PORT}."
  fi
}

case "${ACTION}" in
  start)
    start_server
    ;;
  stop)
    stop_server
    ;;
  restart)
    stop_server
    start_server
    ;;
  status)
    status_server
    ;;
  *)
    usage
    ;;
esac
