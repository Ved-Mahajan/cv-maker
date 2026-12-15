#!/usr/bin/env bash
# Build a Fedora .rpm package from dist/cv-maker.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="$(.venv/bin/python -c 'import cv_maker; print(cv_maker.__version__)')"
TOPDIR="$ROOT/build/rpmbuild"

rm -rf "$TOPDIR"
mkdir -p "$TOPDIR"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

tar -C "$ROOT/dist" -czf "$TOPDIR/SOURCES/cv-maker-${VERSION}.tar.gz" cv-maker
cp "$ROOT/packaging/cv-maker.desktop" "$TOPDIR/SOURCES/"
cp "$ROOT/packaging/cv-maker.png" "$TOPDIR/SOURCES/"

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
AutoReqProv:    no
Requires:       mesa-libGL, mesa-libEGL, libxkbcommon, libxkbcommon-x11, xcb-util-cursor, fontconfig, dbus-libs

%description
Tailor your CV and cover letter to any job advert with AI (local Ollama,
Google Antigravity Gemini 4, or Cloud APIs), exported as one-page Typst PDFs.

%prep
%setup -q -n cv-maker

%install
mkdir -p %{buildroot}/opt/cv-maker
cp -a . %{buildroot}/opt/cv-maker/
mkdir -p %{buildroot}/usr/bin
ln -sf /opt/cv-maker/cv-maker %{buildroot}/usr/bin/cv-maker
install -Dm644 %{SOURCE1} %{buildroot}/usr/share/applications/cv-maker.desktop
install -Dm644 %{SOURCE2} %{buildroot}/usr/share/icons/hicolor/256x256/apps/cv-maker.png

%files
/opt/cv-maker
/usr/bin/cv-maker
/usr/share/applications/cv-maker.desktop
/usr/share/icons/hicolor/256x256/apps/cv-maker.png
EOF

rpmbuild --define "_topdir $TOPDIR" -bb "$TOPDIR/SPECS/cv-maker.spec"
RPM_FILE="$(find "$TOPDIR/RPMS" -name '*.rpm' | head -n 1)"
OUT_RPM="$ROOT/cv-maker-${VERSION}-1.x86_64.rpm"
cp -f "$RPM_FILE" "$OUT_RPM"
echo "Built: $OUT_RPM"
