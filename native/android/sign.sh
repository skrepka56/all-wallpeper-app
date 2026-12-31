#!/usr/bin/env bash
# Run only on a clean runner. Use one pinned identity for the APK and bundle.
set -euo pipefail
umask 077
apk=dist/All-Wallpeper-Android.apk
bundle=dist/All-Wallpeper-Android.aab
tool="${ANDROID_HOME}/build-tools/35.0.0/apksigner"
: "${ANDROID_KEY_B64:?The Android release key is required}"
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
STORE_PASS=$(openssl rand -hex 32)
export STORE_PASS
/usr/bin/python3 native/android/keystore.py "$temp"
unset ANDROID_KEY_B64
"$tool" sign --ks "$temp/app.p12" --ks-pass env:STORE_PASS --ks-key-alias wallpeper \
    --v4-signing-enabled false --v2-signing-enabled true --v3-signing-enabled true "$apk"
jarsigner -keystore "$temp/app.p12" -storepass:env STORE_PASS -digestalg SHA-256 \
    -sigalg SHA256withRSA "$bundle" wallpeper
keytool -exportcert -alias wallpeper -keystore "$temp/app.p12" -storepass:env STORE_PASS \
    -file "$temp/android.der"
rm "$temp/app.p12"
unset STORE_PASS
expected=$(sha256sum "$temp/android.der" | cut -d' ' -f1)
[[ "$expected" == "$(cat native/android/cert.sha256)" ]] || { echo "Android release certificate mismatch"; exit 1; }
"$tool" verify --verbose --print-certs "$apk" | tee "$temp/apk.log"
grep -F "Signer #1 certificate SHA-256 digest: $expected" "$temp/apk.log"
grep -E '^Verified using v2 scheme .*: true' "$temp/apk.log"
grep -E '^Verified using v3 scheme .*: true' "$temp/apk.log"
# Only accept a valid JAR signature with the same signer on every payload entry.
java native/android/VerifyBundle.java "$bundle" "$temp/android.der"
unzip -t "$bundle"
