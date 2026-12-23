#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

need() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required tool: $1" >&2
    exit 1
  fi
}

ensure_python() {
  need python3
  if [[ ! -d "$ROOT/.venv" ]]; then
    python3 -m venv "$ROOT/.venv"
  fi
  # shellcheck disable=SC1091
  source "$ROOT/.venv/bin/activate"
  python -m pip install -q --upgrade pip
  python -m pip install -q -r "$ROOT/requirements.txt"
  if [[ "${OPENWATCH_INSTALL_ARLO:-1}" == "1" ]]; then
    python -m pip install -q -r "$ROOT/requirements-arlo.txt" || echo "Arlo support could not be installed. Demo cameras still work."
  fi
}

ensure_frontend() {
  need npm
  if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
    (cd "$ROOT/frontend" && npm install)
  fi
  if [[ ! -f "$ROOT/frontend/dist/index.html" ]]; then
    (cd "$ROOT/frontend" && npm run build)
  fi
}

ensure_ffmpeg() {
  if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "FFmpeg is required to record MP4 clips. Install it, then re-run this script." >&2
    echo "  macOS:  brew install ffmpeg" >&2
    echo "  Debian: sudo apt install ffmpeg" >&2
    exit 1
  fi
}

start_server() {
  export OPENWATCH_DATA_DIR="${OPENWATCH_DATA_DIR:-$ROOT/data}"
  export OPENWATCH_PORT="${OPENWATCH_PORT:-8787}"
  mkdir -p "$OPENWATCH_DATA_DIR"
  echo
  echo "OpenWatch NVR is starting on http://127.0.0.1:${OPENWATCH_PORT}"
  echo "First visit: create the admin password in the onboarding wizard."
  echo
  exec python -m uvicorn backend.main:app --host 0.0.0.0 --port "$OPENWATCH_PORT"
}
