#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT/scripts/common.sh"

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is recommended on macOS: https://brew.sh" >&2
fi
if ! command -v ffmpeg >/dev/null 2>&1 && command -v brew >/dev/null 2>&1; then
  echo "Installing FFmpeg with Homebrew…"
  brew install ffmpeg
fi
if ! command -v python3 >/dev/null 2>&1 && command -v brew >/dev/null 2>&1; then
  brew install python
fi
if ! command -v npm >/dev/null 2>&1 && command -v brew >/dev/null 2>&1; then
  brew install node
fi

ensure_ffmpeg
ensure_python
ensure_frontend
start_server
