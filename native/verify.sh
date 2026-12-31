#!/usr/bin/env bash
# Verify all of the downloadable files using an empty GnuPG home.
set -euo pipefail
export GNUPGHOME=$(mktemp -d)
trap 'rm -rf -- "$GNUPGHOME"' EXIT
cd packages
files=(All-Wallpeper-Android.apk All-Wallpeper-Android.aab All-Wallpeper-Windows-x64.exe All-Wallpeper-Linux-x86_64.AppImage All-Wallpeper-Linux-amd64.deb)
gpg --batch --no-options --import All-Wallpeper-public.asc
gpg --batch --with-colons --fingerprint | grep '^fpr:'
for f in SHA256SUMS.txt "${files[@]}"; do
  gpg --batch --no-auto-key-retrieve --verify "$f.asc" "$f"
done
sha256sum "${files[@]}" | cmp - SHA256SUMS.txt
sha256sum --strict -c SHA256SUMS.txt
