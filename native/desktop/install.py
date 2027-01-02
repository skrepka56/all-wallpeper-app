"""Apply an existing, decoded wallpaper after confirmation in the native UI."""
import os
from pathlib import Path
import subprocess
import sys


def _command(*args):
    # Do not pass PyInstaller's Qt libraries to tools belonging to the desktop.
    env = os.environ.copy()
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is not None:
        env["LD_LIBRARY_PATH"] = original
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    for name in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH"):
        env.pop(name, None)
    try:
        result = subprocess.run(args, capture_output=True, check=True, timeout=18,
                                text=True, errors="replace", env=env)
    except FileNotFoundError as exc:
        raise RuntimeError("Required desktop tool is missing: " + args[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("No response from " + args[0]) from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()[:320]
        raise RuntimeError(f"Error from {args[0]} ({exc.returncode}). {detail}") from exc
    return result.stdout.splitlines()


def _windows(path):
    import ctypes
    from ctypes import wintypes
    spi = ctypes.WinDLL("user32", use_last_error=True).SystemParametersInfoW
    spi.argtypes = (wintypes.UINT, wintypes.UINT, wintypes.LPCWSTR, wintypes.UINT)
    spi.restype = wintypes.BOOL
    # SPI_SETDESKWALLPAPER, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE
    if not spi(0x0014, 0, str(path), 3):
        raise ctypes.WinError(ctypes.get_last_error())


def _linux(path):
    session = (os.getenv("XDG_CURRENT_DESKTOP") or os.getenv("DESKTOP_SESSION", "")).lower()
    if "kde" in session or "plasma" in session:
        _command("plasma-apply-wallpaperimage", str(path))
    elif "xfce" in session:
        query = ("xfconf-query", "-c", "xfce4-desktop")
        keys = [k for k in _command(*query,"-l") if k.startswith("/backdrop/") and k.endswith("/last-image")]
        if not keys:
            raise RuntimeError("Set a background once in Xfce settings first.")
        for key in keys:
            _command(*query, "-p", key, "-s", str(path))
    elif "mate" in session:
        _command("gsettings", "set", "org.mate.background", "picture-filename", str(path))
    elif "gnome" in session or "cinnamon" in session or session in ("ubuntu", "unity", "budgie"):
        schema = "org.cinnamon.desktop.background" if "cinnamon" in session else "org.gnome.desktop.background"
        keys = _command("gsettings", "list-keys", schema)
        if "picture-uri" not in keys:
            raise RuntimeError("System setting picture-uri is unavailable.")
        for key in ("picture-uri", "picture-uri-dark"):
            if key in keys:
                _command("gsettings", "set", schema, key, path.as_uri())
    else:
        raise RuntimeError("Choose the saved file in desktop settings. Automatic setup supports GNOME, KDE Plasma, Xfce, Cinnamon and MATE.")


def apply(path: Path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Wallpaper file unavailable.")
    if sys.platform == "win32":
        _windows(path)
    elif sys.platform.startswith("linux"):
        _linux(path)
    else:
        raise RuntimeError("Unsupported operating system.")
