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
digest=$(curl --proto '=https' -fsSL --retry 3 --max-time 60 \
    "https://api.github.com/repos/google/bundletool/releases/tags/$version" |
    jq -er --arg name "bundletool-all-$version.jar" '.assets[] | select(.name == $name) | .digest | sub("^sha256:";"")')
[[ "$digest" =~ ^[0-9a-f]{64}$ ]]
echo "bundletool $version SHA256 $digest"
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
