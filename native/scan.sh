#!/usr/bin/env bash
# Run "prepare" before downloading artifacts, then "scan" on the same runner.
# freshclam only retrieves definitions. clamscan reads files locally.
set -euo pipefail
export LC_ALL=C

fail() { echo "::error::$*" >&2; exit 1; }

case ${1:-scan} in
  prepare)
    [[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]] ||
      fail 'Install dependencies only on disposable GitHub-hosted runners.'
    sudo apt-get -q -o Acquire::Retries=3 update
    sudo apt-get install -y --no-install-recommends clamav clamav-freshclam
    # Avoid racing the packaged updater and its exclusive log lock.
    sudo systemctl stop clamav-freshclam.service
    sudo sed -i '/^NotifyClamd/d' /etc/clamav/freshclam.conf
    sudo timeout 240s freshclam --stdout
    clamscan --version
    exit 0
    ;;
  scan) ;;
  *) fail 'Usage: bash native/scan.sh [prepare|scan]' ;;
esac

cd packages
files=(
  All-Wallpeper-Android.apk
  All-Wallpeper-Android.aab
  All-Wallpeper-Windows-x64.exe
  All-Wallpeper-Linux-x86_64.AppImage
  All-Wallpeper-Linux-amd64.deb
)
for f in "${files[@]}"; do
  [[ -f $f && -s $f && ! -L $f ]] || fail "Missing, empty or invalid file: $f"
done

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
sha256sum "${files[@]}" > "$work/checksums"
status=0
timeout 300s clamscan --official-db-only=yes --fail-if-cvd-older-than=3 \
  --scan-archive=yes --max-filesize=512M --max-scansize=1024M \
  --alert-exceeds-max=yes "${files[@]}" > "$work/log" 2>&1 || status=$?
cat "$work/log"
case $status in
  0) ;;
  1) fail 'ClamAV reported a detection or exceeded a scan limit. Release blocked.' ;;
  *) fail "ClamAV could not complete the scan (exit $status). Release blocked." ;;
esac

# A successful exit alone is insufficient if the scanner skipped a file.
grep -Fxq "Scanned files: ${#files[@]}" "$work/log" || fail 'Incomplete scan'
grep -Fxq 'Infected files: 0' "$work/log" || fail 'Missing clean scan summary'
for f in "${files[@]}"; do
  grep -Fxq -e "$f: OK" -e "$PWD/$f: OK" "$work/log" || fail "No scan result for $f"
done
sha256sum -c "$work/checksums"
# Pass only this exact set of scanned bytes on to signature verification.
cp "$work/checksums" SHA256SUMS.txt
