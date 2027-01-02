#!/usr/bin/env bash
# Package either desktop executable on Ubuntu x86_64.
# Run from the repository root after building the Linux executable.
set -euo pipefail
umask 022
edition=${1:-Python}
case $edition in
  Python) name=all-wallpeper ;;
  Rust) name=all-wallpeper-rust ;;
  *) echo 'Expected Python or Rust' >&2; exit 2 ;;
esac
version=$(sed -e "s/^v//" native/release.txt)
bin="$PWD/dist/All-Wallpaper-$edition-Linux-x86_64"
icon="$PWD/native/desktop/icon.png"
deb="$PWD/dist/All-Wallpaper-$edition-Linux-amd64.deb"
image="$bin.AppImage"
[[ $(uname -m) == x86_64 && -x "$bin" && -s "$icon" ]]
file "$bin" | grep -E 'ELF 64-bit.*x86-64'
file "$icon" | grep -F 'PNG image data, 512 x 512'

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
pkg="$work/package"
apps="usr/share/applications"
icons="usr/share/icons/hicolor/512x512/apps"

install -Dm755 "$bin" "$pkg/usr/bin/$name"
install -Dm644 "$icon" "$pkg/$icons/$name.png"
install -Dm644 LICENSE "$pkg/usr/share/doc/$name/copyright"
install -Dm644 THIRD_PARTY.md "$pkg/usr/share/doc/$name/THIRD_PARTY.md"
install -d "$pkg/$apps" "$pkg/DEBIAN"
cat > "$pkg/$apps/$name.desktop" <<DESKTOP
[Desktop Entry]
Version=1.0
Name=All Wallpaper $edition Edition
GenericName=Wallpaper Gallery
Comment=Browse collections and set the desktop background
Exec=$name
Icon=$name
Type=Application
Terminal=false
Categories=Graphics;Viewer;
Keywords=wallpapers;desktop;background;
X-AppImage-Version=$version
DESKTOP
desktop-file-validate "$pkg/$apps/$name.desktop"
deps='ca-certificates, libc6 (>= 2.34), libstdc++6, libgl1, libegl1, libglib2.0-0, libdbus-1-3, libfontconfig1, libx11-xcb1, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-image0, libxcb-render-util0, libxcb-randr0, libxcb-shape0, libxcb-xfixes0, libxcb-sync1, libxrender1, libsm6, libice6, libssl3'
if [[ $edition == Rust ]]; then
    deps='ca-certificates, libc6 (>= 2.34), libgcc-s1, libgl1, libegl1, libx11-6, libxkbcommon0, libxcb1, libwayland-client0, libxrandr2, libxcursor1, libxi6, libx11-xcb1'
fi
cat > "$pkg/DEBIAN/control"  <<CONTROL
Package: $name
Version: $version
Architecture: amd64
Maintainer: All Wallpaper Project
Section: graphics
Priority: optional
Installed-Size: $(du -sk "$pkg/usr" | cut -f1)
Depends: $deps
Recommends: libglib2.0-bin
Suggests: xfconf, plasma-workspace, xdg-desktop-portal
Description: All Wallpaper ($edition Edition)
 Browse remote image collections and apply individual wallpapers without
 cloning the full repository. Includes the $edition desktop client.
CONTROL
dpkg-deb --root-owner-group -Zgzip -z1 --build "$pkg" "$deb"
dpkg-deb --info "$deb"
test "$(dpkg-deb -f "$deb" Maintainer)" = "All Wallpaper Project"
if [[ -n ${GITHUB_REPOSITORY_OWNER:-} ]] && grep -Fi -- "$GITHUB_REPOSITORY_OWNER" "$pkg/DEBIAN/control" "$pkg/$apps/$name.desktop"; then
    echo 'Unexpected owner name in Linux package metadata'
    exit 1
fi
dpkg-deb --extract "$deb" "$work/installed"
cmp "$bin" "$work/installed/usr/bin/$name"

smoke() {
    if command -v xvfb-run >/dev/null && command -v xauth >/dev/null; then
        QT_QPA_PLATFORM=xcb timeout 90s xvfb-run -a "$@" --smoke-test
    else
        QT_QPA_PLATFORM=offscreen timeout 90s "$@" --smoke-test
    fi
}
smoke "$work/installed/usr/bin/$name"

# Use the versioned official type-2 runtime. Verify it before use.
runtime="$work/runtime"
curl --proto '=https' --proto-redir '=https' --retry 4 --retry-all-errors \
    --fail --silent --show-error --location --max-time 90 \
    https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 \
    -o "$runtime"
printf '%s  %s\n' 2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d "$runtime" | sha256sum --check -

app="$work/AppDir"
mkdir -p "$app"
cp -a "$pkg/usr" "$app/"
cp "$pkg/$apps/$name.desktop" "$app/"
cp "$icon" "$app/$name.png"
ln -s "$name.png" "$app/.DirIcon"
cat > "$app/AppRun" <<'RUN'
#!/bin/sh
set -eu
exec "$(dirname "$0")/usr/bin/all-wallpeper" "$@"
RUN
sed -i "s|/usr/bin/all-wallpeper|/usr/bin/$name|" "$app/AppRun"
chmod 755 "$app/AppRun"

# The PyInstaller archive is already compressed. Avoid a second heavy pass.
mksquashfs "$app" "$work/image.squashfs" -all-root -noappend -no-progress \
    -comp gzip -b 131072 -noD -noF
cat "$runtime" "$work/image.squashfs" > "$image"
chmod 755 "$image"
# This exercises the real AppImage entry point on hosts with no /dev/fuse.
smoke "$image" --appimage-extract-and-run
sha256sum "$deb" "$image"
