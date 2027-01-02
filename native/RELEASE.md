## All Wallpaper 2.3.0

### Portable Windows storage

Both Windows Portable editions now keep app data in edition-specific directories beside the EXE, even if renamed. Setup retains its existing AppData storage. No automatic migration or fallback from Portable to AppData.

### Search six online sources

Open **Live → Online search…** in both Windows/Linux editions. NASA and Wikimedia Commons offer live video search, still previews and eligible silent-video downloads with attribution; Wallhaven offers SFW static previews and source links. MotionBGs and Steam Workshop open provider keyword searches in a browser; WallsFlow opens its native catalog and offers Copy query because native search could not be verified. The existing seven animated previews and download catalog remain intact. See the README for license, size, API and playback limitations.

### Download live wallpapers in the app

On Windows or Linux, open **Live** in the top bar of either desktop edition. Select one of seven animated previews, then choose **Download MP4**. Six original scenes and [NASA’s Moon Phases Loop](https://science.nasa.gov/svs/moon-phases-loop/) (NASA GSFC / Ernie Wright) are available in silent Full HD. Previews work offline. Downloads use size and SHA-256 checks. No Frame installation is needed for either step.

Choose **Apply** after download to play the verified copy via Frame. **Player settings** lets you locate the worker or stop playback. Other source links open external websites; their content is not bundled.

### Optional player for Windows and Linux

Open **Settings → Live wallpapers** in the Python or Rust edition. Install [Frame 3.9.1](https://github.com/aliumutidiz/frame-rust/releases/tag/v3.9.1) separately. All Wallpaper does not download or bundle it. Static wallpapers still work without a player.

- Play a local video, GIF or image, or open a trusted scene (.pkg) or Live2D model (.model3.json). A still image stays still.
- Choose video scaling and sound. Use **Stop playback** to stop the player started by All Wallpaper. The separate Frame manager controls its own sessions.
- On Linux, check [Wayland and desktop requirements](https://github.com/aliumutidiz/frame-rust/blob/v3.9.1/docs/linux/USER_GUIDE.md). On Windows, verify Frame separately: its 3.9.1 binaries are unsigned.

Playback depends on the external player, codecs and desktop setup. Read the [setup instructions](https://github.com/skrepka56/all-wallpaper-app/blob/v2.3.0/README.md#live-wallpapers-optional-desktop) before testing. No live playback was added to Android, iOS or the web edition.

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

Every listed package, the catalog tools, Rust dependency notices and checksum list have detached OpenPGP signatures. See [verification instructions](https://github.com/skrepka56/all-wallpaper-app/blob/v2.3.0/native/SECURITY.md). The Windows builds have no Authenticode publisher certificate. Browsers and operating systems may still warn about downloaded files.

The app code is MIT licensed. Wallpaper rights remain with the creators.
