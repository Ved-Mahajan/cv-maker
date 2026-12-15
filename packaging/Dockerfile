# Reproducible AppImage build on Ubuntu 22.04 (glibc 2.35) so the result runs on most distros.
#   docker build -t cv-maker-build packaging
#   docker run --rm -v "$PWD":/src cv-maker-build
FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends software-properties-common curl ca-certificates \
      file binutils git && \
    add-apt-repository -y ppa:deadsnakes/ppa && apt-get update && \
    apt-get install -y --no-install-recommends python3.12 python3.12-venv python3.12-dev \
      libgl1 libegl1 libxkbcommon0 libxkbcommon-x11-0 libfontconfig1 libdbus-1-3 \
      libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-randr0 \
      libxcb-render-util0 libxcb-image0 libwayland-client0 libwayland-cursor0 libwayland-egl1 && \
    rm -rf /var/lib/apt/lists/*
WORKDIR /src
ENV PYTHON=python3.12
CMD ["bash", "-c", "rm -rf .venv && ./packaging/build_appimage.sh"]
