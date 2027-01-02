#!/usr/bin/env bash
set -euo pipefail
version=$(cat native/release.txt)
[[ "$version" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ "$GITHUB_REPOSITORY" == skrepka56/all-wallpeper-app && "$GITHUB_REF" == refs/heads/main ]]
if gh release view "$version" >/dev/null 2>&1; then
  echo "Version $version exists. Leaving it untouched."
  exit 0
fi
bash native/verify.sh
cd packages
mapfile -t files < ../native/assets.txt
files+=(SHA256SUMS.txt)
attachments=("${files[@]}" All-Wallpeper-public.asc "${files[@]/%/.asc}")
[[ $(find . -type f | wc -l) == "${#attachments[@]}" ]]
for f in "${attachments[@]}"; do [[ -s $f && ! -L $f ]]; done
gh release create "$version" --target "$GITHUB_SHA" --latest \
  --title "All Wallpeper ${version#v} · Rust and Python Editions" \
  --notes-file ../native/RELEASE.md "${attachments[@]}"
# Re-download only from this GitHub release and compare every published byte.
audit=$(mktemp -d)
trap 'rm -rf -- "$audit"' EXIT
gh release download "$version" --dir "$audit"
for item in "${attachments[@]}"; do cmp -- "$item" "$audit/$item"; done
echo "PASS: all ${#attachments[@]} published files match the verified build"
sha256sum "${attachments[@]}"
