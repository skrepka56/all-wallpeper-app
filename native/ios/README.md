# All Wallpaper for iPhone and iPad

This SwiftUI app runs on iOS and iPadOS 16 or later. Open a collection with the folder button. Search by filename or path, filter by format or file size, and tap a wallpaper to preview it. Swipe to browse or tap the counter to show the filmstrip. The star saves a favorite. Playlists and the history of recent exports stay on the device.

**Save to Photos** asks for permission to add images only. To set the wallpaper, open **Settings → Wallpaper → Add New Wallpaper → Photos**, select the image and adjust its crop. **Fit image** and **Try for a minute** affect the in-app preview only. The original file is exported whenever possible.

## Catalog and downloads

The app starts with a bundled catalog and checks the collection's generated index at launch. Use the refresh button or pull down to check again. A collection opens on demand through its GitHub tree. The app downloads individual images, without cloning the repository.

JPEG, PNG and WebP are supported. Automatic previews are limited to 3 MiB per file, and opening or exporting an image requires a file of at most 40 MiB and 60 megapixels. WebP files are converted to PNG for Photos, with a longest side of up to 4,096 pixels.

## Build

Open [AllWallpeper.xcodeproj](AllWallpeper.xcodeproj) in Xcode on macOS with the full app repository available. The project uses the shared catalog, desktop icon and license. Choose an iPhone or iPad simulator and run the app. For physical devices, choose a development team in Signing & Capabilities and use an available bundle identifier if necessary.

Run `bash native/ios/build.sh` from the repository root to produce two developer packages in `dist/`.

- `All-Wallpaper-iOS-Simulator.zip` contains the app for Xcode Simulator.
- `All-Wallpaper-iOS-Unsigned.zip` contains an unsigned device build. Running it on a device requires Apple signing and an appropriate provisioning profile.

The application code is available under the [MIT license](../../LICENSE). Each wallpaper retains its original ownership and license terms.
