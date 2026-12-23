#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

WITH_ARLO=0
for arg in "$@"; do
  case "$arg" in
    --with-arlo)
      WITH_ARLO=1
      ;;
    -h|--help)
      echo "Usage: ./scripts/start-mac.sh [--with-arlo]"
      echo "  --with-arlo  Install pyaarlo with the Catalina-safe wheel helper, then start."
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: ./scripts/start-mac.sh [--with-arlo]" >&2
      exit 1
      ;;
  esac
done

# shellcheck disable=SC1091
source "$ROOT/scripts/common.sh"

# Do not compile Arlo crypto dependencies during a normal Mac start.
# Catalina and other older Macs should use --with-arlo or scripts/install-arlo-mac.sh.
export OPENWATCH_INSTALL_ARLO=0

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
if [[ "$WITH_ARLO" == "1" ]]; then
  "$ROOT/scripts/install-arlo-mac.sh"
fi
ensure_frontend
start_server
