#!/usr/bin/env bash
# Build an Ubuntu/Debian .deb package (auto-runs PyInstaller if dist/cv-maker is not present).
#   ./packaging/build_deb.sh
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
PY="${PYTHON:-python3}"

if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi

if [ "${SKIP_PYINSTALLER:-0}" != "1" ] && [ ! -x "$ROOT/dist/cv-maker/cv-maker" ]; then
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q . pyinstaller
  rm -rf build dist
  .venv/bin/pyinstaller --noconfirm --clean --distpath dist --workpath build packaging/cv-maker.spec
fi

if [ ! -x "$ROOT/dist/cv-maker/cv-maker" ]; then
  echo "ERROR: dist/cv-maker/cv-maker not found" >&2
  exit 1
fi

# Safety: make sure no personal data ends up in the bundle.
LEAKS="$(find "$ROOT/dist/cv-maker" \( -name 'profile.yaml' -o -name 'settings.json' -o -name 'secrets.json' \
          -o -name 'photo.*' -o -name 'signature.*' \) -print)"
if [ -n "$LEAKS" ]; then
  echo "ERROR: user data found in bundle:" >&2
  echo "$LEAKS" >&2
  exit 1
fi

VERSION="$(.venv/bin/python -c 'import cv_maker; print(cv_maker.__version__)')"
DEB_ARCH="${DEB_ARCH:-$(dpkg --print-architecture 2>/dev/null || echo amd64)}"
PKG="cv-maker_${VERSION}_${DEB_ARCH}"
STAGE="$ROOT/build/deb/$PKG"

rm -rf "$STAGE"
mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/opt/cv-maker" \
  "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/256x256/apps" \
  "$STAGE/usr/share/metainfo"

cp -a "$ROOT/dist/cv-maker/." "$STAGE/opt/cv-maker/"
ln -sf /opt/cv-maker/cv-maker "$STAGE/usr/bin/cv-maker"
cp "$ROOT/packaging/cv-maker.desktop" "$STAGE/usr/share/applications/io.github.cv_maker.desktop"
cp "$ROOT/packaging/cv-maker.png" "$STAGE/usr/share/icons/hicolor/256x256/apps/cv-maker.png"
cp "$ROOT/packaging/io.github.cv_maker.appdata.xml" "$STAGE/usr/share/metainfo/io.github.cv_maker.appdata.xml"

cat > "$STAGE/DEBIAN/control" <<EOF
Package: cv-maker
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${DEB_ARCH}
Maintainer: CV Maker <noreply@github.com>
Depends: libglib2.0-0, libgl1, libegl1, libx11-6, libx11-xcb1, libxcb1, libxext6, libxkbcommon0, libxkbcommon-x11-0, libxcb-cursor0, libfontconfig1, libfreetype6, libdbus-1-3
Recommends: libwayland-client0, libwayland-cursor0, libwayland-egl1
Description: AI-powered CV & cover letter studio
 Tailor your CV and cover letter to any job advert with AI (local Ollama,
 Google Antigravity, or Cloud APIs), exported as one-page Typst PDFs.
EOF

dpkg-deb --build --root-owner-group "$STAGE" "$ROOT/${PKG}.deb"
echo "Built: $ROOT/${PKG}.deb"
