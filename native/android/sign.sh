#!/usr/bin/env bash
# Sign only the generated APK. Never write signing material to the checkout or artifacts.
set -euo pipefail
umask 077
package=dist/All-Wallpeper-Android.apk
tool="${ANDROID_HOME}/build-tools/35.0.0/apksigner"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
if [[ -n "${WALLPEPER_KEYSTORE_B64:-}" ]]; then
    printf %s "$WALLPEPER_KEYSTORE_B64" | base64 --decode > "$temp/app.p12"
    : "${WALLPEPER_STORE_PASS:?Supply the PKCS12 password}"
else
    echo "No persistent signing key supplied. Using a new key for this release only."
    WALLPEPER_STORE_PASS=$(openssl rand -hex 30)
    export WALLPEPER_STORE_PASS
    keytool -genkeypair -keystore "$temp/app.p12" -alias wallpeper -keyalg RSA       -keysize 3072 -validity 10000 -storetype PKCS12 -storepass:env WALLPEPER_STORE_PASS       -dname "CN=All Wallpeper, OU=Android, O=skrepka56"
fi
"$tool" sign --ks "$temp/app.p12" --ks-pass env:WALLPEPER_STORE_PASS --ks-key-alias wallpeper     --v4-signing-enabled false "$package"
"$tool" verify --verbose --print-certs "$package"
