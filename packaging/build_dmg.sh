#!/usr/bin/env bash
# Build CV Maker.app and CV_Maker-<version>-macos-<arch>.dmg on macOS (Apple Silicon arm64).
#   ./packaging/build_dmg.sh
#
# Optional code-signing & notarization environment variables:
#   APPLE_SIGNING_IDENTITY  ("Developer ID Application: ..." — defaults to "-" ad-hoc signing)
#   APPLE_ID, APPLE_TEAM_ID, APPLE_APP_PASSWORD  (enables xcrun notarytool + stapler when set)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
PY="${PYTHON:-python3}"

RAW_ARCH="$(uname -m)"
case "$RAW_ARCH" in
  arm64|aarch64) ARCH_LABEL="arm64" ;;
  x86_64)        ARCH_LABEL="x86_64" ;;
  *)             ARCH_LABEL="$RAW_ARCH" ;;
esac

if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi

APP_PATH="$ROOT/dist/CV Maker.app"

if [ "${SKIP_PYINSTALLER:-0}" != "1" ] || [ ! -d "$APP_PATH" ]; then
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q . pyinstaller pillow
  if [ ! -f "$ROOT/packaging/cv-maker.icns" ]; then
    .venv/bin/python "$ROOT/packaging/make_icon.py"
  fi
  rm -rf build "$ROOT/dist/cv-maker" "$APP_PATH"
  .venv/bin/pyinstaller --noconfirm --clean --distpath dist --workpath build packaging/cv-maker.spec
fi

if [ ! -d "$APP_PATH" ]; then
  echo "ERROR: expected app bundle at $APP_PATH" >&2
  exit 1
fi

# Safety: make sure no personal data ends up in the bundle.
LEAKS="$(find "$APP_PATH" \( -name 'profile.yaml' -o -name 'settings.json' -o -name 'secrets.json' \
          -o -name 'photo.*' -o -name 'signature.*' \) -print)"
if [ -n "$LEAKS" ]; then
  echo "ERROR: user data found in bundle:" >&2
  echo "$LEAKS" >&2
  exit 1
fi

SIGN_ID="${APPLE_SIGNING_IDENTITY:--}"
SIGN_ARGS=()
if [ "$SIGN_ID" != "-" ]; then
  SIGN_ARGS=(--timestamp --options runtime --entitlements "$ROOT/packaging/entitlements.plist")
  echo "Signing CV Maker.app with Developer ID: $SIGN_ID"
else
  echo "Signing CV Maker.app with ad-hoc signature (-)"
fi

# Bottom-up signing required by macOS on Apple Silicon (arm64):
# 1. Shared libraries and Python native extensions (.dylib / .so)
while IFS= read -r -d '' lib; do
  codesign --force --sign "$SIGN_ID" ${SIGN_ARGS[@]+"${SIGN_ARGS[@]}"} "$lib"
done < <(find "$APP_PATH/Contents" -type f \( -name "*.dylib" -o -name "*.so" \) -print0)

# 2. Embedded macOS frameworks (innermost first)
while IFS= read -r fw; do
  [ -n "$fw" ] || continue
  codesign --force --sign "$SIGN_ID" ${SIGN_ARGS[@]+"${SIGN_ARGS[@]}"} "$fw"
done < <(find "$APP_PATH/Contents" -type d -name "*.framework" | sort -r)

# 3. Main executables in Contents/MacOS
while IFS= read -r -d '' bin; do
  codesign --force --sign "$SIGN_ID" ${SIGN_ARGS[@]+"${SIGN_ARGS[@]}"} "$bin"
done < <(find "$APP_PATH/Contents/MacOS" -type f -print0)

# 4. Outer .app bundle
codesign --force --sign "$SIGN_ID" ${SIGN_ARGS[@]+"${SIGN_ARGS[@]}"} "$APP_PATH"
codesign --verify --deep --strict "$APP_PATH"

# Smoke-test the signed app binary (Typst PDF render + headless Qt6/QML load).
SELFTEST_PDF="${TMPDIR:-/tmp}/selftest_macos_$$.pdf"
QT_QPA_PLATFORM=offscreen "$APP_PATH/Contents/MacOS/cv-maker" --selftest "$SELFTEST_PDF"
rm -f "$SELFTEST_PDF"

VERSION="$(.venv/bin/python -c 'import cv_maker; print(cv_maker.__version__)')"
DMG_NAME="CV_Maker-${VERSION}-macos-${ARCH_LABEL}.dmg"
STAGE_DIR="$ROOT/build/dmg-stage"

rm -rf "$STAGE_DIR" "$ROOT/$DMG_NAME"
mkdir -p "$STAGE_DIR"
ditto "$APP_PATH" "$STAGE_DIR/CV Maker.app"
ln -s /Applications "$STAGE_DIR/Applications"

hdiutil create \
  -volname "CV Maker ${VERSION}" \
  -srcfolder "$STAGE_DIR" \
  -ov \
  -format UDZO \
  "$ROOT/$DMG_NAME"

rm -rf "$STAGE_DIR"

if [ "$SIGN_ID" != "-" ]; then
  codesign --force --timestamp --sign "$SIGN_ID" "$ROOT/$DMG_NAME"
  if [ -n "${APPLE_ID:-}" ] && [ -n "${APPLE_TEAM_ID:-}" ] && [ -n "${APPLE_APP_PASSWORD:-}" ]; then
    echo "Submitting $DMG_NAME for Apple notarization..."
    xcrun notarytool submit "$ROOT/$DMG_NAME" \
      --apple-id "$APPLE_ID" \
      --team-id "$APPLE_TEAM_ID" \
      --password "$APPLE_APP_PASSWORD" \
      --wait
    xcrun stapler staple "$ROOT/$DMG_NAME"
  fi
fi

echo "Built: $ROOT/$DMG_NAME"
