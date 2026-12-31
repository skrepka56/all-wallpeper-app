#!/usr/bin/env bash
# Compile with the standard command line SDK. Sign the aligned output separately.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="${GITHUB_WORKSPACE:-$(cd ../.. && pwd)}"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Set ANDROID_HOME or ANDROID_SDK_ROOT}}"
TOOLS="$SDK/build-tools/35.0.0"
ANDROID_JAR="$SDK/platforms/android-35/android.jar"
BUILD="$(mktemp -d)"
trap 'rm -rf "$BUILD"' EXIT
mkdir -p "$ROOT/dist" "$BUILD"/{gen,classes,dex,assets}
cp ../catalog.json "$BUILD/assets/catalog.json"
"$TOOLS/aapt2" compile --dir res -o "$BUILD/resources.zip"
"$TOOLS/aapt2" link -o "$BUILD/app.apk" --manifest AndroidManifest.xml \
    -I "$ANDROID_JAR" -A "$BUILD/assets" --java "$BUILD/gen" "$BUILD/resources.zip"
javac -encoding UTF-8 --release 8 -classpath "$ANDROID_JAR" -d "$BUILD/classes" \
    src/*.java "$BUILD/gen/io/github/skrepka56/wallpeper/R.java"
jar cf "$BUILD/classes.jar" -C "$BUILD/classes" .
"$TOOLS/d8" --release --min-api 26 --lib "$ANDROID_JAR" --output "$BUILD/dex" "$BUILD/classes.jar"
zip -q -j "$BUILD/app.apk" "$BUILD/dex/classes.dex"
OUT="$ROOT/dist/All-Wallpeper-Android.apk"
"$TOOLS/zipalign" -f 4 "$BUILD/app.apk" "$OUT"
"$TOOLS/zipalign" -c 4 "$OUT"
"$TOOLS/aapt" dump badging "$OUT" > "$BUILD/badging.txt"
grep -F "package: name='io.github.skrepka56.wallpeper'" "$BUILD/badging.txt"
grep -F "launchable-activity: name='io.github.skrepka56.wallpeper.MainActivity'" "$BUILD/badging.txt"
unzip -t "$OUT"
