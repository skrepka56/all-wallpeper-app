#!/usr/bin/env python3
"""Set a local image as the desktop wallpaper. Python 3.8+."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def image_path(filename):
    path = Path(filename).expanduser().resolve()
    if not path.is_file():
        raise ValueError("Choose an existing image file.")
    with path.open("rb") as stream:
        header = stream.read(12)
    signatures = {
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".png": b"\x89PNG\r\n\x1a\n",
        ".bmp": b"BM",
    }
    if sys.platform.startswith("linux"):
        signatures[".webp"] = b"RIFF"
    suffix = path.suffix.lower()
    if suffix not in signatures or not header.startswith(signatures[suffix]):
        raise ValueError("Choose a JPG, PNG, BMP or, on Linux, WebP image.")
    if suffix == ".webp" and header[8:12] != b"WEBP":
        raise ValueError("Invalid WebP header.")
    return path


def command(*args):
    """Pass the path as a separate argument without invoking a shell."""
    try:
        result = subprocess.run(args, capture_output=True, text=True, errors="replace",
                                timeout=20, check=True)
        return result.stdout.splitlines()
    except FileNotFoundError as exc:
        raise RuntimeError(f"System utility {args[0]} was not found.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{args[0]} did not respond within 20 seconds.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()[:400]
        raise RuntimeError(f"{args[0]} failed (exit {exc.returncode}). {detail}") from exc


def apply_windows(path):
    import ctypes
    from ctypes import wintypes

    change = ctypes.WinDLL("user32", use_last_error=True).SystemParametersInfoW
    change.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.LPCWSTR, wintypes.UINT]
    change.restype = wintypes.BOOL
    # SPI_SETDESKWALLPAPER, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE
    if not change(0x0014, 0, str(path), 0x0001 | 0x0002):
        raise ctypes.WinError(ctypes.get_last_error())


def apply_linux(path):
    desktop = (os.getenv("XDG_CURRENT_DESKTOP") or os.getenv("DESKTOP_SESSION") or "").lower()
    if "cinnamon" in desktop or "gnome" in desktop or desktop == "ubuntu":
        schema = ("org.cinnamon.desktop.background" if "cinnamon" in desktop
                  else "org.gnome.desktop.background")
        keys = command("gsettings", "list-keys", schema)
        if "picture-uri" not in keys:
            raise RuntimeError("Your desktop does not support picture-uri.")
        for key in ("picture-uri", "picture-uri-dark"):
            if key in keys:
                command("gsettings", "set", schema, key, path.as_uri())
    elif "kde" in desktop or "plasma" in desktop:
        command("plasma-apply-wallpaperimage", str(path))
    elif "xfce" in desktop:
        base = ("xfconf-query", "-c", "xfce4-desktop")
        keys = [key for key in command(*base, "-l")
                if key.startswith("/backdrop/") and key.endswith("/last-image")]
        if not keys:
            raise RuntimeError("Choose a background in Xfce desktop settings first.")
        for key in keys:
            command(*base, "-p", key, "-s", str(path))
    else:
        raise RuntimeError("Use GNOME, Cinnamon, KDE Plasma or Xfce.")


def apply(path):
    if sys.platform == "win32":
        apply_windows(path)
    elif sys.platform.startswith("linux"):
        apply_linux(path)
    else:
        raise RuntimeError("This helper supports Windows and Linux.")


def prompt(path):
    return (f"Set this file as the desktop wallpaper?\n\n{path}\n\n"
            "This may change all monitors, workspaces and both color schemes. "
            "Leave the image in place after applying it.")


def gui():
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox
    except ImportError as exc:
        raise RuntimeError("Tkinter is unavailable. Run the script from a terminal with an image path.") from exc
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise RuntimeError("Start the program in a graphical desktop session.") from exc
    root.withdraw()
    title = "All Wallpaper · Desktop background"
    try:
        types = "*.jpg *.jpeg *.png *.bmp *.JPG *.JPEG *.PNG *.BMP"
        if sys.platform.startswith("linux"):
            types += " *.webp *.WEBP"
        filename = filedialog.askopenfilename(parent=root, title="Choose a downloaded wallpaper",
                                              filetypes=[("Images", types), ("All files", "*")])
        if filename:
            path = image_path(filename)
            if messagebox.askyesno(title, prompt(path), default="no", parent=root):
                apply(path)
                messagebox.showinfo(title, "The desktop accepted your wallpaper settings.", parent=root)
        return 0
    except (ValueError, OSError, RuntimeError) as exc:
        messagebox.showerror(title, f"Could not set the wallpaper.\n{exc}", parent=root)
        return 1
    finally:
        root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument("-h", "--help", action="help", help="show this help")
    parser.add_argument("file", nargs="?", metavar="FILE",
                        help="path to an image. Omit to open a file picker")
    args = parser.parse_args()
    try:
        if args.file is None:
            return gui()
        path = image_path(args.file)
        if input(prompt(path) + "\nContinue? [y/N] ").strip().lower() not in {"yes", "y"}:
            print("Cancelled.")
            return 0
        apply(path)
        print("The desktop accepted your wallpaper settings.")
        return 0
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return 1
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"Could not set the wallpaper. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
