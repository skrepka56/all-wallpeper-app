#!/usr/bin/env bash
set -euo pipefail
: "${RELEASE_KEY_B64:?A permanent OpenPGP release key is required}"
cd packages
sha256sum --strict -c SHA256SUMS.txt
java --class-path /usr/share/java/bcpg.jar:/usr/share/java/bcprov.jar:/usr/share/java/bcutil.jar ../native/SignRelease.java
unset RELEASE_KEY_B64
cd ..
bash native/verify.sh
