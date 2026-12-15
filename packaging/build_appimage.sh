#!/usr/bin/env bash
# Build CV_Maker-x86_64.AppImage.
#   ./packaging/build_appimage.sh            (uses ./.venv or creates one)
# For maximum compatibility build on an old distro (see packaging/Dockerfile):
#   docker build -t cv-maker-build packaging && docker run --rm -v "$PWD":/src cv-maker-build
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
PY="${PYTHON:-python3}"
ARCH="${ARCH:-x86_64}"
TOOLS="$ROOT/packaging/.tools"
mkdir -p "$TOOLS"

if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q . pyinstaller

rm -rf build dist AppDir
.venv/bin/pyinstaller --noconfirm --clean --distpath dist --workpath build packaging/cv-maker.spec

# Assemble the AppDir
mkdir -p AppDir/usr/lib AppDir/usr/share/applications AppDir/usr/share/icons/hicolor/256x256/apps \
         AppDir/usr/share/metainfo
cp -a dist/cv-maker AppDir/usr/lib/cv-maker
cp packaging/AppRun AppDir/AppRun
cp packaging/cv-maker.desktop AppDir/cv-maker.desktop
cp packaging/cv-maker.desktop AppDir/usr/share/applications/
cp packaging/cv-maker.png AppDir/cv-maker.png
cp packaging/cv-maker.png AppDir/usr/share/icons/hicolor/256x256/apps/cv-maker.png
cp packaging/io.github.cv_maker.appdata.xml AppDir/usr/share/metainfo/
ln -sf cv-maker.png AppDir/.DirIcon

# Safety: make sure no personal data ends up in the bundle.
LEAKS="$(find AppDir \( -name 'profile.yaml' -o -name 'settings.json' -o -name 'secrets.json' \
          -o -name 'photo.*' -o -name 'signature.*' \) -print)"
if [ -n "$LEAKS" ]; then
  echo "ERROR: user data found in bundle:" >&2; echo "$LEAKS" >&2; exit 1
fi

if [ ! -x "$TOOLS/appimagetool" ]; then
  curl -fsSL -o "$TOOLS/appimagetool" \
    "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
  chmod +x "$TOOLS/appimagetool"
fi
VERSION="$(.venv/bin/python -c 'import cv_maker; print(cv_maker.__version__)')"
export ARCH VERSION
# --appimage-extract-and-run lets this work in containers without FUSE
"$TOOLS/appimagetool" --appimage-extract-and-run AppDir "CV_Maker-${VERSION}-${ARCH}.AppImage"
echo "Built: $ROOT/CV_Maker-${VERSION}-${ARCH}.AppImage"
