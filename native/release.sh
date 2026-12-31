#!/usr/bin/env bash
set -euo pipefail
version=$(cat native/release.txt)
[[ "$version" == v1.0.0 ]]
if gh release view "$version" >/dev/null 2>&1; then
  echo "Version $version exists, skipping publication."
  exit 0
fi
cd packages
files=(All-Wallpeper-Windows-x64.exe All-Wallpeper-Android.apk All-Wallpeper-Linux-x86_64.AppImage All-Wallpeper-Linux-amd64.deb)
for i in "${files[@]}"; do test -s "$i"; file "$i"; done
sha256sum "${files[@]}" > SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt
gh release create "$version" --target "$GITHUB_SHA" --latest --title 'All Wallpeper 1.0 · Windows, Android и Linux' \
  --notes-file ../native/RELEASE.md "${files[@]}" SHA256SUMS.txt
