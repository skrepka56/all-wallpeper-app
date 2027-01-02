#!/usr/bin/env bash
set -euo pipefail
sudo apt-get -q -o Acquire::Retries=3 update
sudo apt-get install --no-install-recommends -y curl file dpkg-dev squashfs-tools desktop-file-utils \
  libgl1 libegl1 libglib2.0-0 libdbus-1-3 libfontconfig1 libxkbcommon-x11-0 libxcb-cursor0 \
  libxcb-icccm4 libxcb-keysyms1 libxcb-image0 libxcb-render-util0 libxcb-randr0 libxcb-shape0 \
  libxcb-xfixes0 libx11-xcb1 xvfb xauth libxcb-xinerama0 libxcb-xkb1 libsm6 libice6 libxrender1
if [[ ${1:-Python} == Rust ]]; then
  sudo apt-get install --no-install-recommends -y libgl1-mesa-dev libgl1-mesa-dri \
    libxkbcommon-dev libwayland-dev libx11-dev pkg-config libxcb1-dev libxrandr2 libxcursor1 libxi6
fi
