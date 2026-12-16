# Reproducible Linux AppImage & Ubuntu .deb build on Ubuntu 22.04 (glibc 2.35)
# so resulting binaries run across Ubuntu 22.04, 24.04+, Debian 12+, and derivatives.
#   docker build -t cv-maker-build packaging
#   docker run --rm -v "$PWD":/src cv-maker-build
FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl dpkg-dev file binutils git appstream gnupg \
      python3.11 python3.11-venv python3.11-dev python3-pip \
      libglib2.0-0 libgssapi-krb5-2 libgl1 libegl1 \
      libfontconfig1 libfreetype6 fonts-dejavu-core libdbus-1-3 \
      libx11-6 libx11-xcb1 libxcb1 libxext6 \
      libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0 \
      libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
      libxcb-render-util0 libxcb-shape0 libxcb-shm0 libxcb-sync1 \
      libxcb-xfixes0 libxcb-xinerama0 libxcb-xkb1 \
      libwayland-client0 libwayland-cursor0 libwayland-egl1 && \
    rm -rf /var/lib/apt/lists/*
WORKDIR /src
ENV PYTHON=python3.11
CMD ["bash", "-c", "rm -rf .venv && ./packaging/build_appimage.sh && SKIP_PYINSTALLER=1 ./packaging/build_deb.sh"]
