"""Windows executable storage mode; marker is installed by Setup, not bundled."""
from pathlib import Path
import os
import sys
import tempfile

MARKER="All Wallpaper installed edition v1"

def portable_root(executable, windows, frozen):
    if not windows or not frozen:
        return None
    root=Path(executable).absolute().parent
    marker=root/"All-Wallpaper-Python.installed"
    if marker.is_file() and marker.read_text("utf-8").strip()==MARKER:
        return None
    return root/"All-Wallpaper-Python-Data"

def root():
    return portable_root(sys.executable,sys.platform=="win32",getattr(sys,"frozen",False))

def check(folder):
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder,prefix=".write-check-"):
        pass
