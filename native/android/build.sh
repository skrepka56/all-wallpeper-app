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
cp "$ROOT/LICENSE" "$ROOT/THIRD_PARTY.md" "$BUILD/assets/"
"$TOOLS/aapt2" compile --dir res -o "$BUILD/resources.zip"
"$TOOLS/aapt2" link -o "$BUILD/app.apk" --manifest AndroidManifest.xml \
    -I "$ANDROID_JAR" -A "$BUILD/assets" --java "$BUILD/gen" "$BUILD/resources.zip"
javac -encoding UTF-8 --release 8 -classpath "$ANDROID_JAR" -d "$BUILD/classes" \
    src/*.java "$BUILD/gen/app/allwallpeper/gallery/R.java"
jar cf "$BUILD/classes.jar" -C "$BUILD/classes" .
"$TOOLS/d8" --release --min-api 26 --lib "$ANDROID_JAR" --output "$BUILD/dex" "$BUILD/classes.jar"
zip -q -j "$BUILD/app.apk" "$BUILD/dex/classes.dex"
OUT="$ROOT/dist/All-Wallpeper-Android.apk"
"$TOOLS/zipalign" -f 4 "$BUILD/app.apk" "$OUT"
"$TOOLS/zipalign" -c 4 "$OUT"
"$TOOLS/aapt" dump badging "$OUT" > "$BUILD/badging.txt"
grep -F "package: name='app.allwallpeper.gallery'" "$BUILD/badging.txt"
grep -F "versionName='$(sed -e 's/^v//' ../release.txt)'" "$BUILD/badging.txt"
"$TOOLS/aapt" dump permissions "$OUT" | tee "$BUILD/permissions.txt"
sed -n "s/^uses-permission[^:]*: name='\([^']*\)'.*/\1/p" "$BUILD/permissions.txt" | LC_ALL=C sort -u > "$BUILD/grants"
printf "%s\n" android.permission.INTERNET android.permission.SET_WALLPAPER | cmp - "$BUILD/grants"
grep -F "launchable-activity: name='app.allwallpeper.gallery.MainActivity'" "$BUILD/badging.txt"
unzip -t "$OUT"

# Use the same manifest, resources, assets and DEX for the base module.
# App bundles require protobuf resources and use JAR signing after this step.
MODULE="$BUILD/base"
mkdir -p "$MODULE"/{manifest,dex}
"$TOOLS/aapt2" link --proto-format -o "$BUILD/module.apk" --manifest AndroidManifest.xml \
    -I "$ANDROID_JAR" -A "$BUILD/assets" "$BUILD/resources.zip"
unzip -q "$BUILD/module.apk" -d "$MODULE"
mv "$MODULE/AndroidManifest.xml" "$MODULE/manifest/"
cp "$BUILD/dex/classes.dex" "$MODULE/dex/"
(
    cd "$MODULE"
    zip -q -r "$BUILD/base.zip" manifest dex assets res resources.pb
)

version=1.18.2
digest='378b5434cd1378bef6b2bc527b8c7f0ff2584b273830335bce54d6d0813c8584'
tool="${BUNDLETOOL_JAR:-$BUILD/bundletool.jar}"
if [[ -z "${BUNDLETOOL_JAR:-}" ]]; then
    curl --fail --silent --show-error --location --proto '=https' --retry 3 --max-time 180 \
        "https://github.com/google/bundletool/releases/download/$version/bundletool-all-$version.jar" \
        --output "$tool"
fi
printf '%s  %s\n' "$digest" "$tool" | sha256sum --check --strict
java -jar "$tool" build-bundle --modules="$BUILD/base.zip" --output="$BUILD/app.aab"
java -jar "$tool" validate --bundle="$BUILD/app.aab"
unzip -t "$BUILD/app.aab"
mv "$BUILD/app.aab" "$ROOT/dist/All-Wallpeper-Android.aab"
