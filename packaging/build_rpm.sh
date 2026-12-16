#!/usr/bin/env bash
# Build a Fedora .rpm package (auto-runs PyInstaller if dist/cv-maker is not present).
#   ./packaging/build_rpm.sh
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
PY="${PYTHON:-python3}"
ARCH="${ARCH:-$(uname -m)}"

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
TOPDIR="$ROOT/build/rpmbuild"

rm -rf "$TOPDIR"
mkdir -p "$TOPDIR"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

tar -C "$ROOT/dist" -czf "$TOPDIR/SOURCES/cv-maker-${VERSION}.tar.gz" cv-maker
cp "$ROOT/packaging/cv-maker.desktop" "$TOPDIR/SOURCES/"
cp "$ROOT/packaging/cv-maker.png" "$TOPDIR/SOURCES/"
cp "$ROOT/packaging/io.github.cv_maker.appdata.xml" "$TOPDIR/SOURCES/"

cat > "$TOPDIR/SPECS/cv-maker.spec" <<EOF
%global debug_package %{nil}
%global _build_id_links none
%global __os_install_post %{nil}

Name:           cv-maker
Version:        ${VERSION}
Release:        1%{?dist}
Summary:        AI-powered CV & cover letter studio
License:        MIT
Source0:        cv-maker-%{version}.tar.gz
Source1:        cv-maker.desktop
Source2:        cv-maker.png
Source3:        io.github.cv_maker.appdata.xml
AutoReqProv:    no
Requires:       glib2, mesa-libGL, mesa-libEGL, libxkbcommon, libxkbcommon-x11, xcb-util-cursor, fontconfig, dbus-libs

%description
Tailor your CV and cover letter to any job advert with AI (local Ollama,
Google Antigravity, or Cloud APIs), exported as one-page Typst PDFs.

%prep
%setup -q -n cv-maker

%install
mkdir -p %{buildroot}/opt/cv-maker
cp -a . %{buildroot}/opt/cv-maker/
mkdir -p %{buildroot}/usr/bin
ln -sf /opt/cv-maker/cv-maker %{buildroot}/usr/bin/cv-maker
install -Dm644 %{SOURCE1} %{buildroot}/usr/share/applications/io.github.cv_maker.desktop
install -Dm644 %{SOURCE2} %{buildroot}/usr/share/icons/hicolor/256x256/apps/cv-maker.png
install -Dm644 %{SOURCE3} %{buildroot}/usr/share/metainfo/io.github.cv_maker.appdata.xml

%files
/opt/cv-maker
/usr/bin/cv-maker
/usr/share/applications/io.github.cv_maker.desktop
/usr/share/icons/hicolor/256x256/apps/cv-maker.png
/usr/share/metainfo/io.github.cv_maker.appdata.xml
EOF

rpmbuild --define "_topdir $TOPDIR" -bb "$TOPDIR/SPECS/cv-maker.spec"
RPM_FILE="$(find "$TOPDIR/RPMS" -name '*.rpm' | head -n 1)"
OUT_RPM="$ROOT/cv-maker-${VERSION}-1.${ARCH}.rpm"
cp -f "$RPM_FILE" "$OUT_RPM"
echo "Built: $OUT_RPM"
