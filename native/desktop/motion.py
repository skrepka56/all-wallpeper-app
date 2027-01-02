"""Offline motion previews; only a deliberate download contacts a provider."""
import hashlib
import json
import os
import tempfile
import online_motion
from subprocess import TimeoutExpired

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QPixmap, QDesktopServices
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget,
                               QPushButton, QVBoxLayout)

MOON = ("https://assets.science.nasa.gov/content/dam/science/cds/svs/"
        "a000000/a004300/a004310/moon_1080p30.mp4")
REVISION = "aa70cb85595c84e0f68f00e07e47af9e29dc6122"


def url(item, raw):
    if item["id"] == "moon":
        return MOON
    root = raw.removesuffix("all-wallpaper/main/")
    return f"{root}all-wallpaper-app/{REVISION}/motion/{item['id']}.mp4"


def verify(item, data):
    if len(data) != item["size"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise ValueError("Could not verify this video. Check the file and try again.")


def store(item, data, path):
    verify(item, data)
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with temp:
            temp.write(data)
        os.link(temp.name, path)  # Atomic publication, never replace user content.
    finally:
        os.unlink(temp.name)


class Library(QDialog):
    def __init__(self, owner, assets, raw):
        super().__init__(owner)
        self.setWindowTitle("Live wallpapers")
        self.owner, self.assets, self.raw = owner, assets, raw
        self.items = json.loads((assets / "index.json").read_text("utf-8"))
        self.folder = owner.directory / "Motion"
        self.busy = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.list = QListWidget()
        self.list.setStyleSheet("QListWidget { background:#13181f; border:0; }"
                                "QListWidget::item { padding:8px; }"
                                "QListWidget::item:selected { background:#24577e; color:white; }")
        self.list.setFixedWidth(202)
        self.list.addItems([item["title"] for item in self.items])
        row.addWidget(self.list)
        self.preview = QLabel()
        self.preview.setFixedSize(448, 252)
        row.addWidget(self.preview)
        self.meta, self.status = QLabel(), QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setMaximumWidth(655)
        layout.addWidget(self.meta)
        layout.addWidget(self.status)

        def action(title, callback):
            b = QPushButton(title)
            b.clicked.connect(callback)
            controls.addWidget(b)
            return b

        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.pause = action("Pause preview", self.toggle)
        self.save = action("Download MP4", self.download)
        self.save.setObjectName("apply")
        self.apply = action("Apply", self.play)
        self.show_file = action("Open folder", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.folder))))
        action("Player settings", self.settings)
        action("Online search…", self.online)
        self.links = QLabel('More sources in browser: <a style="color:#69ccfa" href="https://science.nasa.gov/svs/moon-phases-loop/">NASA</a>'
                            ' · <a style="color:#69ccfa" href="https://motionbgs.com/">MotionBGs</a>'
                            ' · <a style="color:#69ccfa" href="https://wallsflow.com/">WallsFlow</a> · Check usage rights before import.')
        self.links.setOpenExternalLinks(True)
        layout.addWidget(self.links)
        self.list.currentRowChanged.connect(self.select)
        self.list.setCurrentRow(0)

    def select(self, index):
        self.item = self.items[index]
        self.path = self.folder / (self.item["id"] + ".mp4")
        self.sheet = QPixmap(str(self.assets / (self.item["id"] + ".jpg")))
        self.frame = 0
        self.advance()
        self.timer.setInterval(round(self.item["seconds"] * 1000 / 24))
        if self.pause.text() == "Pause preview":
            self.timer.start()
        self.refresh()

    def advance(self):
        tile = self.sheet.copy(self.frame % 6 * 256, self.frame // 6 * 144, 256, 144)
        self.preview.setPixmap(tile.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))
        self.frame = (self.frame + 1) % 24

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
            self.pause.setText("Play preview")
        else:
            self.timer.start()
            self.pause.setText("Pause preview")

    def refresh(self, message=""):
        saved = self.path.is_file() and not self.path.is_symlink()
        self.meta.setText(f'{self.item["provider"]}   ·   1080p   ·   {self.item["seconds"]:g} s   ·   '
                          f'{self.item["size"]/1e6:.2f} MB   ·   Silent loop')
        self.save.setText("Downloading…" if self.busy else "Saved" if saved else "Download MP4")
        self.save.setEnabled(not saved and not self.busy and not self.owner.offline)
        self.show_file.setEnabled(self.folder.is_dir())
        self.apply.setEnabled(saved and bool(self.owner.live.tool) and not self.owner.offline)
        self.list.setEnabled(not self.busy)
        tip = "Apply requires Frame. Preview and download work without it."
        if self.owner.live.tool:
            tip = str(self.path) if saved else "Download to apply this wallpaper."
        self.status.setText(message or tip)

    def download(self):
        self.busy = True
        self.refresh("Downloading and verifying…")

        def done(data, error):
            self.busy = False
            if error:
                self.refresh(error)
                return
            try:
                store(self.item, data, self.path)
                self.refresh("Verified and saved. " + (str(self.path) if self.owner.live.tool
                             else "Install Frame to apply, or open the folder to use the MP4."))
            except (ValueError, OSError) as exc:
                self.refresh(str(exc))

        self.owner.get(url(self.item, self.raw), self.item["size"], "motion", done)

    def play(self):
        try:
            if self.path.is_symlink() or not self.path.is_file():
                raise ValueError("Not a regular video.")
            with self.path.open("rb") as f:
                verify(self.item, f.read(self.item["size"] + 1))
            self.owner.live.start(self.path, "fill", False)
            self.refresh("Started playback. Use Player settings to stop.")
        except (OSError, RuntimeError, ValueError, TimeoutError, TimeoutExpired) as exc:
            self.refresh(str(exc))

    def online(self):
        if not hasattr(self,"online_dialog"):
            self.online_dialog=online_motion.Online(self.owner)
        self.online_dialog.exec()

    def settings(self):
        self.owner.live_settings()
        self.refresh()
