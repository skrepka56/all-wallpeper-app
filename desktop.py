#!/usr/bin/env python3
"""Устанавливает уже скачанное изображение фоном рабочего стола. Python 3.8+."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def image_path(filename):
    path = Path(filename).expanduser().resolve()
    if not path.is_file():
        raise ValueError("Выберите существующий файл с изображением.")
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
        raise ValueError("Проверьте формат файла. Поддерживаются JPG, PNG, BMP и в Linux — WebP.")
    if suffix == ".webp" and header[8:12] != b"WEBP":
        raise ValueError("В файле нет заголовка WebP.")
    return path


def command(*args):
    """Всегда передаём путь отдельным аргументом, без командной оболочки."""
    try:
        result = subprocess.run(args, capture_output=True, text=True, errors="replace",
                                timeout=20, check=True)
        return result.stdout.splitlines()
    except FileNotFoundError as exc:
        raise RuntimeError(f"Системная утилита {args[0]} не найдена.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Утилита {args[0]} не ответила за 20 секунд.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()[:400]
        raise RuntimeError(f"Ошибка {args[0]} (код {exc.returncode}). {detail}") from exc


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
            raise RuntimeError("Среда рабочего стола не поддерживает настройку picture-uri.")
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
            raise RuntimeError("Сначала выберите фон в настройках рабочего стола Xfce.")
        for key in keys:
            command(*base, "-p", key, "-s", str(path))
    else:
        raise RuntimeError("Нужен рабочий стол GNOME, Cinnamon, KDE Plasma или Xfce.")


def apply(path):
    if sys.platform == "win32":
        apply_windows(path)
    elif sys.platform.startswith("linux"):
        apply_linux(path)
    else:
        raise RuntimeError("Помощник работает в Windows и Linux.")


def prompt(path):
    return (f"Установить этот файл фоном рабочего стола?\n\n{path}\n\n"
            "Настройка может затронуть все мониторы, рабочие столы и обе темы оформления. "
            "Оставьте файл на месте после установки.")


def gui():
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox
    except ImportError as exc:
        raise RuntimeError("Нет Tkinter. Запустите скрипт из терминала с путём к изображению.") from exc
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise RuntimeError("Откройте программу из графического сеанса рабочего стола.") from exc
    root.withdraw()
    title = "All Wallpeper · Фон рабочего стола"
    try:
        types = "*.jpg *.jpeg *.png *.bmp *.JPG *.JPEG *.PNG *.BMP"
        if sys.platform.startswith("linux"):
            types += " *.webp *.WEBP"
        filename = filedialog.askopenfilename(parent=root, title="Выберите скачанные обои",
                                              filetypes=[("Изображения", types), ("Все файлы", "*")])
        if filename:
            path = image_path(filename)
            if messagebox.askyesno(title, prompt(path), default="no", parent=root):
                apply(path)
                messagebox.showinfo(title, "Система приняла настройку обоев.", parent=root)
        return 0
    except (ValueError, OSError, RuntimeError) as exc:
        messagebox.showerror(title, f"Ошибка установки обоев.\n{exc}", parent=root)
        return 1
    finally:
        root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument("-h", "--help", action="help", help="показать справку")
    parser.add_argument("file", nargs="?", metavar="ФАЙЛ",
                        help="путь к изображению. Без аргумента открывается окно выбора файла")
    args = parser.parse_args()
    try:
        if args.file is None:
            return gui()
        path = image_path(args.file)
        if input(prompt(path) + "\nПродолжить? [да/Нет] ").strip().lower() not in {"да", "д", "yes", "y"}:
            print("Отменено.")
            return 0
        apply(path)
        print("Система приняла настройку обоев.")
        return 0
    except (EOFError, KeyboardInterrupt):
        print("\nОтменено.")
        return 1
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"Ошибка установки обоев. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
