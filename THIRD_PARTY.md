# Third-party software and artwork

The MIT license in [LICENSE](LICENSE) covers the original All Wallpaper code and documentation. Other projects, trademarks and artwork retain their own terms.

## Wallpapers

The bundled catalog contains file paths, titles and sizes. The gallery requests images from GitHub as you browse. The artwork belongs to its respective creators. Review the source project and the individual image terms before redistributing artwork, including in publications or commercial projects.

## Motion catalog

The six original silent loops under `motion/` and their previews are included under this project's MIT license. They contain no third-party footage or audio.

The lunar preview consists of sampled frames from [Moon Phases Loop](https://science.nasa.gov/svs/moon-phases-loop/), NASA Goddard Space Flight Center / Scientific Visualization Studio, visualization by Ernie Wright. The full MP4 is fetched directly from NASA only on request. NASA material is not covered by this project's MIT license. See [NASA media usage guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). No endorsement by NASA is implied.

Frame is a separate optional application. External catalog links do not convey rights to their contents.

## Python Edition

- CPython 3.12 is distributed under the PSF License and accompanying terms. [Source releases](https://www.python.org/downloads/source/)
- Qt, PySide6 Essentials and Shiboken6 6.9.3 are unmodified shared libraries used under LGPLv3. [Qt source](https://download.qt.io/archive/qt/6.9/6.9.3/submodules/) · [Qt for Python source](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.9.3-src/) · [License details](https://doc.qt.io/qtforpython-6/licenses.html)
- The PyInstaller 6.16.0 bootloader is used under its distribution exception. [Source and license](https://github.com/pyinstaller/pyinstaller/tree/v6.16.0)

You may replace the Qt libraries with compatible modified versions and reverse engineer the application to debug those modifications. Use the source from the release tag in a clean Python 3.12 environment with compatible builds of PySide6 and Shiboken6. Run `python native/desktop/main.py` or rebuild with `python native/desktop/pack.py`. The executable stores license texts under `licenses`. Use `pyi-archive_viewer` to extract them.

## Rust Edition

The Rust client uses eframe and egui, image, ureq, rustls, serde, url, dirs, ring and rfd. The application source is MIT licensed. Each crate retains its own license. See the dependency versions in `native/rust/Cargo.lock` and the Rust notices archive attached to the release.

## Packaging

The Linux AppImage uses [type2-runtime 20251108](https://github.com/AppImage/type2-runtime/tree/20251108). Windows Setup is built using [Inno Setup](https://jrsoftware.org/isinfo.php). The Portable executables run directly without the installer.

## Mobile

Android uses the system WallpaperManager. The iOS client uses Photos to add a selected image with your permission.
