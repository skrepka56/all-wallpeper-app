<div align="center">
<img src="native/desktop/icon.png" width="84" alt="All Wallpaper">
<h1>All Wallpaper</h1>

Browse a wallpaper collection, try an image on your screen and keep the one you like.

[Download](#download) · [Live wallpapers](#live-wallpapers-optional-desktop) · [Wallpaper library](https://github.com/skrepka56/all-wallpaper) · [Latest release](https://github.com/skrepka56/all-wallpaper-app/releases/latest) · [Verify files](native/SECURITY.md)

</div>

![All Wallpaper desktop gallery with the Blue Mountains wallpaper selected](docs/screenshots/linux.jpg)

## Download

**Upgrading from 2.0.0 or earlier?** Install the current version to use the new repository addresses directly. Use the same edition to keep your settings. If you cloned a repository, see [Updating a local clone](#updating-a-local-clone).

Both desktop editions work independently. **Rust Edition** uses egui and has a smaller download. **Python Edition** uses Qt and includes Python. You can install both editions on one computer.

| Platform | Rust Edition | Python Edition |
| --- | --- | --- |
| Windows x64 · Portable | [Single EXE](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Rust-Windows-x64-Portable.exe) | [Single EXE](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Python-Windows-x64-Portable.exe) |
| Windows x64 · Setup | [Installer](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Rust-Windows-x64-Setup.exe) | [Installer](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Python-Windows-x64-Setup.exe) |
| Linux x86-64 · Portable | [AppImage](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Rust-Linux-x86_64.AppImage) | [AppImage](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Python-Linux-x86_64.AppImage) |
| Linux amd64 · Debian and Ubuntu | [DEB](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Rust-Linux-amd64.deb) | [DEB](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Python-Linux-amd64.deb) |

- **Windows** · Run Portable directly. Setup lets you choose an installation folder and adds a Start menu entry and uninstaller. Both use local storage for settings, cached images and the applied wallpaper.
- **Linux** · Mark the AppImage executable or install the local DEB with your package manager. Wallpaper integration supports GNOME, KDE Plasma, Xfce, Cinnamon and MATE when their desktop tools are installed. For other environments, save the image and select it in desktop settings.
- **Android 8 and later** · [Download the signed APK](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Android.apk). The [AAB](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Android.aab) is for distribution tools.
- **Browser** · [Download Web Edition](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/All-Wallpaper-Web.html) and open the HTML file. Save a wallpaper and set it using your device settings.
- **iPhone and iPad** · [Developer builds](native/ios/README.md) include a Simulator archive and an unsigned device build. Sign the device build with Apple credentials before installing it. Export to Photos and choose the wallpaper in Settings.

Each release includes [SHA-256 checksums](https://github.com/skrepka56/all-wallpaper-app/releases/latest/download/SHA256SUMS.txt) and detached OpenPGP signatures. Windows builds do not have an Authenticode publisher certificate. See [how to verify a download](native/SECURITY.md) before installing.

## Live wallpapers (optional, desktop)

### Browse and download

Click **Live** in the top bar on Windows or Linux (Python and Rust). Pick a title to see a looping preview. **Pause preview** holds the current frame. The seven previews are sampled from the actual videos and bundled for offline viewing. No player, account, API key or background video download is required.

- **Download MP4** saves just the selected silent 1920 × 1080 video. The app checks its size and SHA-256 before saving it in the edition’s local data folder under `Motion`. Use **Open folder** (Python) or **Copy file path** (Rust). To remove or repair a file, stop playback, remove that MP4 and select the title again. Existing files are never overwritten.
- **Apply** checks the saved copy again and starts the separate Frame player. If unavailable, use **Player settings** to locate Frame. Downloading alone never changes the desktop. Use **Player settings → Stop playback** to stop.
- Six original loops from [this project](motion) are served from a pinned GitHub revision. [Moon Phases Loop](https://science.nasa.gov/svs/moon-phases-loop/) downloads directly from NASA (Goddard Scientific Visualization Studio / Ernie Wright). If a provider replaces a file, the app rejects the new bytes until the catalog is updated. [Credits](THIRD_PARTY.md#motion-catalog).
- The other source links open websites, not additional in-app downloads. Check each site’s terms and use **Settings → Live wallpapers → Play local video or image** for permitted local files. This curated set is not a mirror of Frame’s Discover feeds or Steam Workshop.

### Windows Portable storage

The single Windows Portable EXE stores the app's settings, favorites, playlists, persistent cache, saved wallpapers and Motion downloads under `All-Wallpaper-Python-Data` or `All-Wallpaper-Rust-Data` beside the executable. Renaming the executable does not change the mode. Put the application in a writable directory; it displays an error instead of silently using AppData if the portable folder is unwritable. Setup puts an edition-specific marker beside the executable and keeps its existing AppData storage. Install 2.3.0 over earlier Setup versions to receive this marker. Existing AppData is not migrated or deleted by Portable. Linux and Frame's separate storage are unchanged. Explicit Save As destinations remain your choice.

### Search online sources

Choose **Live → Online search…** and select a provider. The catalog sends only the search terms to the selected source; no account or API key is required. Existing offline animated previews and the seven-item curated catalog remain available.

- **NASA:** video search and still preview; download only explicitly silent, eligible material. A bounded MP4 is checked for video-only tracks before saving. NASA sometimes lists a silent clip whose encoded media contains an audio track; it is rejected. Consult NASA's media guidelines and the original item. Prefix the NASA search with `svs:` (e.g. `svs:Moon Phases Loop`) for live results from NASA Science's SVS archive; the reviewed Moon Phases Loop item supports a pinned-hash download, while other SVS results link to the source.
- **Wikimedia Commons:** video search, still preview and open-license metadata; downloads require public domain, CC0, CC BY or CC BY-SA, a supported video format, video-only metadata, an available provider SHA-1, and no listed restrictions. The original is checked against the provider digest. If the Action API search is busy, a separate official REST search provides up to 100 hits, in pages of 12.
- **Wallhaven:** official keyless SFW static-image search with thumbnails, pagination and original web links; no direct download via the live catalog because individual image rights are not established.
- **MotionBGs / Steam Workshop:** the keyword is passed to the provider's browser search. Downloads and subscriptions remain on the respective site; Wallpaper Engine content may require Steam and ownership.
- **WallsFlow:** the site refused automated access during testing. Open its native live-wallpaper catalog and use Copy query to transfer your keyword manually. No third-party search, scraped results or automatic download.

Source links open your browser. The online still previews are not moving-video previews. Direct media downloads are limited to 128 MiB, use HTTPS to a fixed provider allowlist, and never overwrite files. An attribution JSON (title, creator, terms, source and download URL, local SHA-256) is saved beside each eligible file in the existing data directory under `Motion/Online`. **Apply saved video** rechecks the local file and requires the separately installed Frame. Unsupported, unclear, or failed requests remain in the search window. No automatic playback, audio extraction or installation.

### Set up the player

Both desktop editions can use [frame-rust 3.9.1](https://github.com/aliumutidiz/frame-rust/releases/tag/v3.9.1) as a separate player. Static wallpapers, browsing and playlists still work without it. The existing Portable, Setup, AppImage and DEB packages do not bundle Frame or install it for you.

1. Install the official Frame release or unpack its full Windows portable package. Keep its companion files intact. On Linux, follow the [desktop-specific setup](https://github.com/aliumutidiz/frame-rust/blob/v3.9.1/docs/linux/USER_GUIDE.md); Frame needs Wayland. Enable the Frame extension on GNOME. Plasma 6 requires the experimental Frame wallpaper plugin. Hyprland uses experimental layer-shell support. X11 playback is not verified. On Windows, the separate Frame 3.9.1 packages are [unsigned](https://github.com/aliumutidiz/frame-rust/blob/v3.9.1/README.md); verify the download before use.
2. Open **Settings → Live wallpapers**. If the worker is not detected, use **Locate**. Choose only a trusted installation. Windows defaults to `%LOCALAPPDATA%\Programs\frame-rust\bin\frame-tools.exe`; Linux defaults to `/usr/bin/frame-tools`. A custom path lasts for the session.
3. Use **Play selected wallpaper** for a loaded gallery image, **Play local video or image** for media (including GIF, MP4 and WebM), or **Play trusted scene or Live2D model** for a local `.pkg` or `.model3.json` with its supporting files. Scenes can contain scripts. Never open untrusted projects. Format and codec support depend on Frame. Video scaling: fill, fit, stretch or center. Video and scene audio are muted until enabled. Selecting a still does not animate it.
4. **Stop playback**, apply a static wallpaper, or exit All Wallpaper to end this session's player. Start a different file to replace it. **Open Frame manager** opens the separate program for advanced features such as per-monitor configuration and web wallpapers. It manages its own playback and lifetime. Stop one player before using the other.

No automatic startup or remote executable downloads. The gallery does not pass downloaded archives, URLs, web pages or executables to the worker. Live playback is a desktop-only feature.

## Pick a wallpaper

1. Start in **Library** or open **Browse** to choose a collection. On Android use the folder icon.
2. Search the current collection, filter by file type or size, or save an image to Favorites or a playlist.
3. Choose a wallpaper and check the framing. **Try for a minute** opens a timed preview inside the app. Closing it leaves your system wallpaper unchanged.
4. Confirm **Set wallpaper** to apply it. On Android you can choose the home screen, lock screen or both.

<p align="center">
<img src="docs/screenshots/android.jpg" width="35%" alt="Android gallery and filters">
&nbsp;&nbsp;
<img src="docs/screenshots/phone.jpg" width="35%" alt="Wallpaper placement, crop and screen selection on Android">
</p>

<details>
<summary>Compare the desktop editions and the web gallery</summary>

### Windows · Python Edition

![Windows gallery](docs/screenshots/windows.jpg)

### Linux · Rust Edition

![Rust gallery](docs/screenshots/rust.jpg)

### Web Edition

![Web gallery in Chrome](docs/screenshots/web.jpg)

</details>

## How new images appear

The app checks the [live catalog](https://github.com/skrepka56/all-wallpaper/blob/main/.wallpaper/catalog.json) at launch and on refresh. It requests a folder's file list when you open the collection. Visible previews use individual GitHub files. Large images may show a placeholder until selected. You never need to clone the wallpaper repository.

To publish more wallpapers, follow [Add wallpapers](https://github.com/skrepka56/all-wallpaper#add-wallpapers). Upload files to the collection's main branch, wait for the catalog workflow and refresh the gallery. Both READMEs stay current without editing them or releasing a new app.

## Updating a local clone

Run the appropriate command from the existing clone if its GitHub remote is named `origin`. This keeps your local changes and commit history.

| Clone | HTTPS remote |
| --- | --- |
| Gallery application | `git remote set-url origin https://github.com/skrepka56/all-wallpaper-app.git` |
| Wallpaper collection | `git remote set-url origin https://github.com/skrepka56/all-wallpaper.git` |

## Privacy and storage

No gallery account, tracking service or separate website is required. Network requests for the catalog and images go to GitHub. Favorites, playlists and settings stay on your device. Local imports stay local. Web imports last until you close the tab. GitHub caching and rate limits can delay refreshes. Keep the file used as your desktop background in place.

## Build from source

Download the app source from a release or clone this repository. Use a clean environment and run commands at the repository root.

| Component | Start or build |
| --- | --- |
| Rust desktop | `cargo run --locked --release --manifest-path native/rust/Cargo.toml` |
| Python desktop | With Python 3.12, run `python -m pip install -r native/desktop/requirements.txt`, then `python native/desktop/main.py`. Package with `python native/desktop/pack.py`. |
| Android | Use Java 17 and Android SDK 35 with `bash native/android/build.sh`. Local output is unsigned. |
| iOS | Open the [Xcode project](native/ios/README.md) on macOS. |
| Web | Open `index.html` directly. For responsive tests, run `python -m http.server 8000 --bind 127.0.0.1` and visit `http://127.0.0.1:8000/test.html`. |

See the [release workflow](.github/workflows/native.yml) for platform dependencies, packaging and tests. Windows installers use Inno Setup 6. Linux packages are built on Ubuntu 22.04. The optional [desktop helper](desktop.py) applies an existing local image.

## License and credits

[MIT](LICENSE) covers this project's code and documentation. See [third-party notices](THIRD_PARTY.md) for runtime and library licenses. Wallpaper rights remain with their creators. The [collection directory](https://github.com/skrepka56/all-wallpaper#all-sources) links to upstream projects and usage terms.
