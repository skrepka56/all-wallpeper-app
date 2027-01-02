#!/usr/bin/env bash
# Verify all of the downloadable files using an empty GnuPG home.
set -euo pipefail
export GNUPGHOME=$(mktemp -d)
trap 'rm -rf -- "$GNUPGHOME"' EXIT
cd packages
mapfile -t files < ../native/assets.txt
gpg --batch --no-options --import All-Wallpeper-public.asc
primary=$(gpg --batch --with-colons --fingerprint | awk -F: '$1=="fpr"{print $10}')
[[ "$primary" == E03B05FAC12174E349948CAEC922C4B4C687ADC5 ]] || { echo 'Unexpected release fingerprint'; exit 1; }
echo "Verified OpenPGP fingerprint $primary"
for f in SHA256SUMS.txt "${files[@]}"; do
  gpg --batch --no-auto-key-retrieve --verify "$f.asc" "$f"
done
sha256sum "${files[@]}" | cmp - SHA256SUMS.txt
sha256sum --strict -c SHA256SUMS.txt
