#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${1:-1.0.0}"
cd "$ROOT/frontend"
npm run build:static
npx cap sync android

if [[ -z "${OPENWATCH_ANDROID_KEYSTORE:-}" ]]; then
  echo "Set OPENWATCH_ANDROID_KEYSTORE and passwords to sign a release APK." >&2
  echo "Later versions must use the same keystore or Android will refuse the update." >&2
  exit 1
fi

cd "$ROOT/frontend/android"
./gradlew assembleRelease
mkdir -p "$ROOT/dist"
cp app/build/outputs/apk/release/app-release.apk "$ROOT/dist/openwatch-${VERSION}.apk"
echo "Wrote $ROOT/dist/openwatch-${VERSION}.apk"
