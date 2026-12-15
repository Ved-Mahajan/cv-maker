#!/usr/bin/env bash
# Build an Ubuntu/Debian .deb package from dist/cv-maker.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="$(.venv/bin/python -c 'import cv_maker; print(cv_maker.__version__)')"
PKG="cv-maker_${VERSION}_amd64"
STAGE="$ROOT/build/deb/$PKG"

rm -rf "$STAGE"
mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/opt/cv-maker" \
  "$STAGE/usr/local/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/256x256/apps"

cp -a "$ROOT/dist/cv-maker/." "$STAGE/opt/cv-maker/"
ln -sf /opt/cv-maker/cv-maker "$STAGE/usr/local/bin/cv-maker"
cp "$ROOT/packaging/cv-maker.desktop" "$STAGE/usr/share/applications/cv-maker.desktop"
cp "$ROOT/packaging/cv-maker.png" "$STAGE/usr/share/icons/hicolor/256x256/apps/cv-maker.png"

cat > "$STAGE/DEBIAN/control" <<EOF
Package: cv-maker
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: amd64
Maintainer: CV Maker <noreply@github.com>
Depends: libgl1, libegl1, libxkbcommon0, libxkbcommon-x11-0, libxcb-cursor0, libfontconfig1, libdbus-1-3
Description: AI-powered CV & cover letter studio
 Tailor your CV and cover letter to any job advert with AI (local Ollama,
 Google Antigravity Gemini 4, or Cloud APIs), exported as one-page Typst PDFs.
EOF

dpkg-deb --build --root-owner-group "$STAGE" "$ROOT/${PKG}.deb"
echo "Built: $ROOT/${PKG}.deb"
