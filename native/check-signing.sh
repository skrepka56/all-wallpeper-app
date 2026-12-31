#!/usr/bin/env bash
# Integration test with disposable credentials and non-release outputs.
set -euo pipefail
umask 077
[[ $GITHUB_ACTIONS == true && ! -e native/android/spki.sha256 && ! -e native/release-spki.sha256 ]]
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
generate() {
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out "$work/test.pem" 2>/dev/null
  openssl pkey -in "$work/test.pem" -pubout -outform DER | sha256sum | cut -d ' ' -f1 > "$1"
  openssl pkcs8 -topk8 -nocrypt -in "$work/test.pem" -outform DER | base64 -w 0
}
case $1 in
android)
  ANDROID_KEY_B64=$(generate native/android/spki.sha256)
  export ANDROID_KEY_B64
  bash native/android/sign.sh
  ;;
release)
  RELEASE_KEY_B64=$(generate native/release-spki.sha256)
  export RELEASE_KEY_B64
  bash native/sign-release.sh
  unset RELEASE_KEY_B64
  echo 'tampered' >> packages/All-Wallpeper-Android.apk
  if bash native/verify.sh > /dev/null 2>&1; then exit 1; fi
  echo "Detected a modified APK"
  ;;
*) exit 1 ;;
esac
