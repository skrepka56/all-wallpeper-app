#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p dist
for sdk in iphonesimulator iphoneos; do
    if [[ "$sdk" == iphonesimulator ]]; then
        suffix=Simulator
        options=(CODE_SIGN_IDENTITY=-)
    else
        suffix=Unsigned
        options=(CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO)
    fi
    xcodebuild -project native/ios/AllWallpeper.xcodeproj -target AllWallpeper \
        -configuration Release -sdk "$sdk" SYMROOT="$work/bin" OBJROOT="$work/obj" \
        ONLY_ACTIVE_ARCH=NO "${options[@]}" build
    app="$work/bin/Release-$sdk/AllWallpeper.app"
    test -x "$app/AllWallpeper"
    cmp "$app/LICENSE" LICENSE
    cmp "$app/catalog.json" native/catalog.json
    plutil -lint "$app/Info.plist"
    /usr/libexec/PlistBuddy -c 'Print :NSPhotoLibraryAddUsageDescription' "$app/Info.plist"
    file "$app/AllWallpeper"
    ditto -c -k --keepParent "$app" "dist/All-Wallpaper-iOS-$suffix.zip"
done
