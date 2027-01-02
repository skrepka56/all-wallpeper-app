#!/usr/bin/env bash
# Install the previous public APK only on our own throwaway CI emulator.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
test "${ANDROID_SERIAL:-}" = emulator-5562
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
prev=$(mktemp -d)
trap 'rm -rf -- "$prev"' EXIT
curl -fLsS --proto '=https' --proto-redir '=https' --retry 3 --max-time 75 \
    https://github.com/skrepka56/all-wallpaper-app/releases/download/v1.1.0/All-Wallpeper-Android.apk \
    -o "$prev/app.apk"
echo "9b5cca5ce7239409a190eedf3ec9d86caf52f3f516734900e170b3ac02d8158d  $prev/app.apk" | sha256sum --check --strict
for apk in "$prev/app.apk" dist/All-Wallpaper-Android.apk; do
    "$ANDROID_HOME/build-tools/35.0.0/apksigner" verify --print-certs "$apk" > "$prev/cert"
    grep -Fx "Signer #1 certificate SHA-256 digest: $(cat native/android/cert.sha256)" "$prev/cert"
done
timeout 65s adb install "$prev/app.apk"
timeout 30s adb shell am start -W -n app.allwallpeper.gallery/.MainActivity
adb shell dumpsys package app.allwallpeper.gallery > "$prev/old"
grep -F 'versionName=1.1.0' "$prev/old"
curl -fLsS --proto '=https' --proto-redir '=https' --retry 3 --max-time 75 \
    https://github.com/skrepka56/all-wallpaper-app/releases/download/v1.2.0/All-Wallpeper-Android.apk \
    -o "$prev/v120.apk"
echo "4f3a82b4fad829cc80d2769b3079c3fd6c5b9c562c554af7cf3cd57322b3759d  $prev/v120.apk" | sha256sum --check --strict
timeout 70s adb install -r "$prev/v120.apk"
curl -fLsS --proto '=https' --proto-redir '=https' --retry 3 --max-time 75 \
    https://github.com/skrepka56/all-wallpaper-app/releases/download/v1.2.1/All-Wallpeper-Android.apk \
    -o "$prev/v121.apk"
echo "709f7c306b153a17fa123166633a14aa23086556ab1284cac63ffd565fad6fdf  $prev/v121.apk" | sha256sum --check --strict
timeout 70s adb install -r "$prev/v121.apk"
curl -fLsS --proto '=https' --proto-redir '=https' --retry 3 --max-time 75 \
    https://github.com/skrepka56/all-wallpaper-app/releases/download/v2.0.0/All-Wallpeper-Android.apk \
    -o "$prev/v200.apk"
echo "31ac482290a1d95406e0e95301cd46ddff391a47cb4af955e8bfb4b78744db8a  $prev/v200.apk" | sha256sum --check --strict
timeout 70s adb install -r "$prev/v200.apk"
timeout 70s adb install -r dist/All-Wallpaper-Android.apk
adb shell dumpsys package app.allwallpeper.gallery > "$prev/new"
grep -F "versionName=$(sed 's/^v//' native/release.txt)" "$prev/new"
echo 'PASS: upgraded the installed Android application without uninstalling'
