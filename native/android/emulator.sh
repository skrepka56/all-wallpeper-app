#!/usr/bin/env bash
# Only for the throwaway CI emulator. Never target a user's phone.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
img='system-images;android-35;google_apis;x86_64'
sdkmanager "$img" "emulator" "platform-tools" > /tmp/sdk.log
if [[ ! -w /dev/kvm ]]; then
  echo 'Hosted runner does not provide KVM access'
  exit 1
fi
echo no | avdmanager create avd -n wallpaper_test -k "$img" --device pixel_5 --force
emulator -avd wallpaper_test -port 5562 -no-window -no-boot-anim -gpu swiftshader_indirect   -no-snapshot -no-audio -no-metrics -cores 2 -memory 2560 -camera-back none -camera-front none >/tmp/wall-avd.log 2>&1 &
pid=$!
export ANDROID_SERIAL=emulator-5562
cleanup(){
    adb logcat -d -t 180 -s AndroidRuntime:E WallpaperManager:W || true
    tail -30 /tmp/wall-avd.log || true
    adb emu kill || true
}
trap cleanup EXIT
timeout 100 adb wait-for-device
for i in {1..80}; do
    kill -0 "$pid"
    if [[ $(adb shell getprop sys.boot_completed | tr -d '\r') = 1 ]]; then break; fi
    sleep 3
done
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
adb shell input keyevent 82
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
adb install dist/All-Wallpeper-Android.apk
adb shell am start -W -n io.github.skrepka56.wallpeper/.MainActivity
python3 native/android/verify_ui.py
