#!/usr/bin/env bash
# Only for the throwaway CI emulator. Never target a user's phone.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
img='system-images;android-35;default;x86_64'
sdkmanager --list > /tmp/android-packages.log
if ! grep -Fq "$img" /tmp/android-packages.log; then img='system-images;android-35;google_apis;x86_64'; fi
echo "Installing $img"
sdkmanager "$img" "emulator" "platform-tools" > /tmp/sdk.log
if [[ ! -w /dev/kvm ]]; then
    echo 'Hosted runner does not provide KVM access'
    exit 1
fi
# Pin both tools to the same directory even on runners with separate SDK/user homes.
export ANDROID_USER_HOME="$HOME/.android"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
mkdir -p "$ANDROID_AVD_HOME"
avd="$ANDROID_AVD_HOME/wallpaper_test.avd"
avdmanager create avd -n wallpaper_test -k "$img" --device pixel_5 --force --path "$avd" <<< no
config="$avd/config.ini"
test -s "$config"
printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-35\n' "$avd" > "$ANDROID_AVD_HOME/wallpaper_test.ini"
emulator -list-avds
if [[ -e "$config" ]]; then
  sed -i -e '/^disk.dataPartition.size/d' -e '/^hw.sdCard/d' -e '/^sdcard.size/d' "$config"
  echo 'disk.dataPartition.size=1536M' >> "$config"
  echo 'hw.sdCard=no' >> "$config"
fi
df -h "$HOME"
export ANDROID_SERIAL=emulator-5562
adb start-server
emulator -avd wallpaper_test -port 5562 -no-window -no-boot-anim -gpu swiftshader \
  -no-snapshot -noaudio -no-metrics -cores 2 -memory 2560 -camera-back none -camera-front none \
  > >(tee /tmp/wall-avd.log) 2>&1 &
pid=$!
cleanup(){
    timeout 6s adb logcat -d -t 200 -s AndroidRuntime:E WallpaperManager:W || true
    timeout 5s adb emu kill || true
    kill "$pid" 2>/dev/null || true
}
trap cleanup EXIT
booted=''
for i in {1..62}; do
    kill -0 "$pid"
    if [[ $(timeout 4s adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true) = 1 ]]; then
        booted=1; break
    fi
    if [[ $((i%5)) = 1 ]]; then adb devices; fi
    sleep 2
done
test "$booted" = 1
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
adb shell input keyevent 82
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
bash native/android/upgrade-test.sh
timeout 35s adb shell am start -W -n app.allwallpeper.gallery/.MainActivity
python3 native/android/verify_ui.py
# Also test a first install, with no settings from an earlier version.
timeout 35s adb uninstall app.allwallpeper.gallery
timeout 70s adb install dist/All-Wallpeper-Android.apk
timeout 35s adb shell am start -W -n app.allwallpeper.gallery/.MainActivity
sleep 3
adb shell pidof app.allwallpeper.gallery
echo 'PASS: clean installation and launch'
