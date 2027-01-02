## All Wallpaper 2.0.1

The [wallpaper library](https://github.com/skrepka56/all-wallpaper) and [app](https://github.com/skrepka56/all-wallpaper-app) have moved to their correctly spelled GitHub addresses. Update to 2.0.1 to use the new catalog and image links directly. Earlier clients may fail to open albums if they do not follow redirects.

The Android package and signing certificate, desktop application IDs and local preference keys stay the same. Install the matching edition over your existing copy. Earlier releases retain their original filenames and signatures.

| Device | Choose a file |
| --- | --- |
| Windows x64 | Pick **Rust** or **Python**. Run **Portable.exe** directly, or use **Setup.exe** for installation, shortcuts and an uninstaller. |
| Linux x86-64 | Pick **Rust** or **Python**. Make the **AppImage** executable, or install the **DEB** on a compatible Debian or Ubuntu system. |
| Android 8+ | Install **All-Wallpaper-Android.apk**. The AAB is for distribution tooling. |
| Browser | Download **All-Wallpaper-Web.html** and open it in a browser. |
| iOS developers | **Simulator.zip** is for Xcode Simulator. **Unsigned.zip** needs Apple signing before device installation. |

Rust Edition uses egui. Python Edition uses Qt and includes the interpreter. Both desktop editions can be installed side by side and keep their own settings.

Use **Browse** to explore collections. Preview is a simulation inside the app. Your wallpaper changes only after you confirm. On iOS, save the image to Photos and choose it in system settings.

## For maintainers

[Catalog tools](https://github.com/skrepka56/all-wallpaper/tree/1d1637dfc986c25bb3255a3324d922d51c0fcb74/.github) are included in **All-Wallpaper-Catalog-Tools.zip**. The archive contains the automatic indexer, tests, workflow, README and metadata. It excludes wallpapers and imported project snapshots. The app source is available from this release tag.

## Verification

Every listed package, the catalog tools, Rust dependency notices and checksum list have detached OpenPGP signatures. See [verification instructions](https://github.com/skrepka56/all-wallpaper-app/blob/v2.0.1/native/SECURITY.md). The Windows builds have no Authenticode publisher certificate. Browsers and operating systems may still warn about downloaded files.

The app code is MIT licensed. Wallpaper rights remain with the creators.
