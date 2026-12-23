#!/usr/bin/env bash
# Catalina-safe pyaarlo install for the OpenWatch Arlo Friend-account path.
# Uses the project virtualenv and prefers prebuilt wheels so older Intel Macs
# (especially macOS 10.15) do not have to compile cryptography, curl_cffi, or
# pycryptodome. Does not sign in to Arlo or touch cameras.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"
PYAARLO_PIN="pyaarlo==0.8.0.27"
# requirements.txt asks for cryptography>=43.0.0. Pin 48.0.1 on this Mac path
# so pip keeps a known wheel instead of compiling a newer sdist.
CRYPTOGRAPHY_PIN="cryptography==48.0.1"
WHEEL_ONLY="cryptography,curl_cffi,pycryptodome"

if [[ ! -x "$PYTHON" ]]; then
  echo "OpenWatch virtualenv is missing: $ROOT/.venv" >&2
  echo "Create it first, then re-run this script:" >&2
  echo "  ./scripts/start-mac.sh" >&2
  echo "Stop the server after the wizard loads, then:" >&2
  echo "  ./scripts/install-arlo-mac.sh" >&2
  exit 1
fi

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This script is the macOS Arlo installer. On Linux use:" >&2
  echo "  .venv/bin/python -m pip install -r requirements-arlo.txt" >&2
  exit 1
fi

echo "Installing $PYAARLO_PIN with prebuilt wheels into $ROOT/.venv"
echo "Keeping $CRYPTOGRAPHY_PIN (satisfies requirements.txt cryptography>=43.0.0)."
"$PYTHON" -m pip install --only-binary="$WHEEL_ONLY" "$PYAARLO_PIN" "$CRYPTOGRAPHY_PIN"

echo "Checking that pyaarlo imports…"
"$PYTHON" -c "from pyaarlo import PyArlo; print('pyaarlo import ok:', PyArlo.__name__)"

echo
echo "Arlo bridge install finished. Next:"
echo "  1. Restart OpenWatch (./scripts/start-mac.sh)."
echo "  2. Sign in as admin."
echo "  3. Open Cameras → Arlo login."
echo "  4. Use a spare Friend account with email or SMS 2FA, not the owner login."
echo "Arlo support has not been verified with real cameras in this repository."
