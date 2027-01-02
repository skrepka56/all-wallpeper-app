## All Wallpeper 2.0

A new dark gallery with edge-to-edge photos, clearer selection, favorites and a one-minute preview. The live catalog follows new uploads and folders in [all-wallpeper](https://github.com/skrepka56/all-wallpeper). No collection download is required.

| Device | Choose a file |
| --- | --- |
| Windows x64 | Pick **Rust** or **Python**. Run **Portable.exe** directly, or use **Setup.exe** for installation, shortcuts and an uninstaller. |
| Linux x86-64 | Pick **Rust** or **Python**. Make the **AppImage** executable, or install the **DEB** on a compatible Debian or Ubuntu system. |
| Android 8+ | Install **All-Wallpeper-Android.apk**. The AAB is for distribution tooling. |
| Browser | Download **All-Wallpeper-Web.html** and open it in a browser. |
| iOS developers | **Simulator.zip** is for Xcode Simulator. **Unsigned.zip** needs Apple signing before device installation. |

Rust Edition uses egui. Python Edition uses Qt and includes the interpreter. Both desktop editions can be installed side by side and keep their own settings.

Use **Browse** to explore collections. Preview is a simulation inside the app. Your wallpaper changes only after you confirm. On iOS, save the image to Photos and choose it in system settings.

## For maintainers

[Catalog tools](https://github.com/skrepka56/all-wallpeper/tree/313643fa567e12574f08b7169ba0e787a2f40c35/.github) are included in **All-Wallpeper-Catalog-Tools.zip**. The archive contains the automatic indexer, tests, workflow, README and metadata. It excludes wallpapers and imported project snapshots. The app source is available from this release tag.

## Verification

Every listed package, the catalog tools, Rust dependency notices and checksum list have detached OpenPGP signatures. See [verification instructions](https://github.com/skrepka56/all-wallpeper-app/blob/v2.0.0/native/SECURITY.md). The Windows builds have no Authenticode publisher certificate. Browsers and operating systems may still warn about downloaded files.

The app code is MIT licensed. Wallpaper rights remain with the creators.
