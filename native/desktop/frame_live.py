"""Optional frame-rust 3.9.1 integration. No downloads or shell commands."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

WINDOWS = sys.platform == "win32"
WORKER = "frame-tools.exe" if WINDOWS else "frame-tools"
MEDIA = "mp4 webm mkv mov avi m4v wmv gif png jpg jpeg webp".split()
SCALES = ("fill", "fit", "stretch", "center")


def default_tool():
    if WINDOWS:
        base = os.environ.get("LOCALAPPDATA", "")
        if not base or not Path(base).is_absolute():
            return None
        path = Path(base) / "Programs" / "frame-rust" / "bin" / WORKER
    else:
        path = Path("/usr/bin/frame-tools")
    return path.resolve() if path.is_file() else None


def application(tool, manager=False):
    if not tool or not tool.is_absolute():
        raise ValueError("Locate frame-rust 3.9.1 first.")
    tool = tool.resolve(strict=True)
    if tool.name.lower() != WORKER or not tool.is_file():
        raise ValueError("Select the installed " + WORKER)
    if not manager:
        return tool
    root = tool.parent.parent if WINDOWS else tool.parent
    ui = root / ("frame-rust.exe" if WINDOWS else "frame-rust")
    if not ui.is_file():
        raise ValueError("Frame manager was not found. Check the installation.")
    return ui


def arguments(path, scale, sound):
    media = path.resolve(strict=True)
    if media.is_file() and media.suffix.lower() == ".pkg":
        return ["run-scene", str(media)] + ([] if sound else ["--mute"])
    if media.is_file() and media.name.lower().endswith(".model3.json"):
        return ["run-live2d", str(media)]
    if media.suffix.lower()[1:] not in MEDIA or not media.is_file() or scale not in SCALES:
        raise ValueError("Choose a supported media file, .pkg scene or .model3.json model.")
    return ["run-video", str(media), "--scale", scale] + (["--unmute"] if sound else [])


def spawn(exe, args):
    env = os.environ.copy()
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env.pop("LD_LIBRARY_PATH_ORIG")
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH"):
        env.pop(key, None)
    return subprocess.Popen([str(exe), *args], shell=False, cwd=exe.parent, env=env,
                            creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


class Session:
    def __init__(self):
        self.tool = default_tool()
        self.child = None
        self.manager = None
        self.export = None

    def start(self, path, scale, sound):
        worker = application(self.tool)
        args = arguments(path, scale, sound)
        self.stop()
        self.child = spawn(worker, args)

    def selected(self, image, scale, sound):
        folder = tempfile.TemporaryDirectory(prefix="all-wallpaper-")
        try:
            path = Path(folder.name) / "selected.png"
            if not image.save(str(path), "PNG"):
                raise OSError("Could not export the selected image.")
            self.start(path, scale, sound)
        except Exception:
            folder.cleanup()
            raise
        self.export = folder

    def open_manager(self):
        if self.manager is None or self.manager.poll() is not None:
            self.manager = spawn(application(self.tool, True), [])

    def stop(self):
        if self.child is not None and self.child.poll() is None:
            self.child.kill()
            self.child.wait(timeout=3)
        self.child = None
        if self.export is not None:
            self.export.cleanup()
            self.export = None
