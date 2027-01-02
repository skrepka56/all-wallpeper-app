"""Run from the repository root using a clean virtual environment."""
import sys
import subprocess
from pathlib import Path
from importlib.metadata import distribution

win = sys.platform == "win32"
target = "All-Wallpaper-Python-Windows-x64-Portable" if win else "All-Wallpaper-Python-Linux-x86_64"
base = Path("native/desktop")
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
       "--onefile", "--windowed", "--noupx", "--name", target,
       "--add-data", "native/catalog.json:.", "--add-data", "native/motion:motion", "--add-data", "native/desktop/icon.png:.",
       "--add-data", "LICENSE:licenses/All-Wallpaper", "--add-data", "THIRD_PARTY.md:licenses/All-Wallpaper",
       "--add-data", "native/desktop/licenses:licenses/Qt",
       "--icon", str(base / ("icon.ico" if win else "icon.png"))]
if win:
    cmd.extend(["--version-file", str(base / "version.txt")])
for license_path in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "lib/python3.12/LICENSE.txt"):
    if license_path.is_file():
        cmd.extend(["--add-data", f"{license_path}:licenses/Python"])
        break
# Keep distribution license texts with the runtime.
for package in ("PySide6-Essentials", "shiboken6", "PyInstaller"):
    dist = distribution(package)
    for path in dist.files or ():
        if ("license" in path.name.lower() or "copying" in path.name.lower()) and path.suffix.lower() in ("", ".txt", ".md", ".rst"):
            cmd.extend(["--add-data", f"{path.locate()}:licenses/{package}/"])
cmd.append(str(base / "main.py"))
subprocess.run(cmd, check=True)
binary = Path("dist") / (target + (".exe" if win else ""))
subprocess.run([sys.executable, "native/check-identity.py", str(binary)], check=True)
for mode in ("--smoke-test", "--live-test"):
    runner = [] if win else ["xvfb-run", "-a"]
    print(f"Running {binary} {mode}", flush=True)
    subprocess.run([*runner, str(binary.resolve()), mode], check=True, timeout=105)
    print("PASS " + mode, flush=True)
