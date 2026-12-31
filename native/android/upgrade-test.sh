#!/usr/bin/env bash
# Install the previous public APK only on our own throwaway CI emulator.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
test "${ANDROID_SERIAL:-}" = emulator-5562
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
prev=$(mktemp -d)
trap 'rm -rf -- "$prev"' EXIT
curl -fLsS --proto '=https' --proto-redir '=https' --retry 3 --max-time 75 \
    https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.1.0/All-Wallpeper-Android.apk \
    -o "$prev/app.apk"
echo "9b5cca5ce7239409a190eedf3ec9d86caf52f3f516734900e170b3ac02d8158d  $prev/app.apk" | sha256sum --check --strict
for apk in "$prev/app.apk" dist/All-Wallpeper-Android.apk; do
    "$ANDROID_HOME/build-tools/35.0.0/apksigner" verify --print-certs "$apk" > "$prev/cert"
    grep -Fx "Signer #1 certificate SHA-256 digest: $(cat native/android/cert.sha256)" "$prev/cert"
done
timeout 65s adb install "$prev/app.apk"
timeout 30s adb shell am start -W -n app.allwallpeper.gallery/.MainActivity
adb shell dumpsys package app.allwallpeper.gallery > "$prev/old"
grep -F 'versionName=1.1.0' "$prev/old"
timeout 70s adb install -r dist/All-Wallpeper-Android.apk
adb shell dumpsys package app.allwallpeper.gallery > "$prev/new"
grep -F "versionName=$(sed 's/^v//' native/release.txt)" "$prev/new"
echo 'PASS: upgraded the installed Android application without uninstalling'
