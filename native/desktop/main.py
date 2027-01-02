"""All Wallpaper desktop gallery."""
from __future__ import annotations

from html import escape
import hashlib
import json
import math
import time
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote

from PySide6.QtCore import (
    QBuffer, QByteArray, QIODevice, QRectF, QSaveFile, QSize, QStandardPaths,
    Qt, QTimer, QUrl,
)
from PySide6.QtGui import (
    QColor, QIcon, QImage, QImageReader, QPainter, QLinearGradient, QPainterPath, QPen, QPixmap, QShortcut, QKeySequence,
)
from PySide6.QtNetwork import (
    QNetworkAccessManager, QNetworkDiskCache, QNetworkReply, QNetworkRequest,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QSizePolicy, QSpinBox,
    QStackedWidget, QDialog, QInputDialog, QFileDialog, QMenu, QVBoxLayout, QWidget,
)
from install import apply
import frame_live
import motion
import portable


BASE = Path(__file__).resolve().parent
CATALOG = BASE / "catalog.json"
if not CATALOG.exists():
    CATALOG = BASE.parent / "catalog.json"
API = "https://api.github.com/repos/skrepka56/all-wallpaper/git/trees/"
RAW = "https://raw.githubusercontent.com/skrepka56/all-wallpaper/main/"
MIB = 1024 * 1024
MAX_IMAGE = 40 * MIB
VERSION = "2.3.0"
SIZES = ((5, 4), (4, 3), (3, 3), (2, 2))
ACCENT = "#69ccfa"
CENTER = Qt.AlignmentFlag.AlignCenter
READ = QIODevice.OpenModeFlag.ReadOnly
WRITE = QIODevice.OpenModeFlag.WriteOnly


STYLE = """
QWidget { background: #161b22; color: #f4f7fb; font-size: 14px; }
QLabel { background: transparent; }
QLabel#title { font-size: 21px; font-weight: bold; }
QLabel#subhead { font-size: 15px; font-weight: bold; }
QLabel#secondary { color: #afbdca; font-size: 13px; }
QLabel#chip { color: #dfeaf5; background: #2b343f; border-radius: 7px; padding: 4px 9px; font-size: 12px; }
QLabel#status { padding: 10px 18px; color: #c6ebff; background: #203748; }
QFrame#head { background: #13181f; border-bottom: 1px solid #323945; }
QFrame#side, QFrame#prompt { background: #1c232b; border: 1px solid #343e49; border-radius: 12px; }
QFrame#seg { background: #11161c; border: 1px solid #35404c; border-radius: 8px; }
QFrame#line { background: #35404c; max-height: 1px; min-height: 1px; }
QPushButton, QComboBox, QLineEdit, QSpinBox {
    background: #282f39; border: 1px solid #434d59; border-radius: 7px;
    padding: 6px 10px; min-height: 20px; selection-background-color: #205778;
}
QLineEdit, QSpinBox { background: #11161d; }
QSpinBox { padding: 3px; }
QComboBox { padding-right: 29px; }
QComboBox::drop-down { border: none; width: 0; }
QComboBox QAbstractItemView, QMenu {
    background: #202833; selection-background-color: #334f65; selection-color: white;
    border: 1px solid #444d57; padding: 5px; outline: 0;
}
QMenu::item { padding: 7px 22px; }
QMenu::item:selected { background: #334f65; border-radius: 4px; }
QComboBox QAbstractItemView::item { min-height: 30px; }
QPushButton#flat, QPushButton#tab, QPushButton#size {
    background: transparent; border: 1px solid transparent; padding: 2px;
}
QPushButton#tab { padding: 7px 14px; font-weight: bold; }
QPushButton#float { background: rgba(5,11,19,155); padding: 1px; border: 1px solid rgba(220,235,250,55); }
QPushButton:hover, QComboBox:hover, QPushButton#flat:hover, QPushButton#tab:hover,
QPushButton#size:hover, QPushButton#float:hover { background: #334151; }
QPushButton#tab:checked, QPushButton#size:checked, QPushButton:checked {
    background: #353f4c; font-weight: bold; color: white;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPushButton:focus { border-color: #69ccfa; }
QPushButton#apply { font-weight: bold; color: #051522; background: #69ccfa; border-color: #88d7fc; }
QPushButton#apply:hover { background: #95ddfe; }
QPushButton:disabled, QPushButton#apply:disabled { color: #84909d; background: #202630; border-color: #303843; }
QToolTip { color: white; background: #232a32; border: 1px solid #435465; padding: 6px; }
"""


def glyph(symbol, color="#f6f6f6"):
    """Draw resolution-independent UI marks without external icon fonts."""
    result = QPixmap(72, 72)
    result.fill(Qt.GlobalColor.transparent)
    p = QPainter(result)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(3, 3)
    pen = QPen(QColor(color), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    path = QPainterPath()
    if symbol in ("back", "left", "right", "down"):
        if symbol == "right":
            p.translate(24, 0)
            p.scale(-1, 1)
        if symbol == "down":
            p.translate(0, 24)
            p.rotate(-90)
        if symbol == "back":
            path.moveTo(20, 12)
            path.lineTo(4, 12)
            x, y = 4, 11
        else:
            x, y = 9, 15
        path.moveTo(y, 12-y+x)
        path.lineTo(x, 12)
        path.lineTo(y, 12+y-x)
    elif symbol == "grid":
        for x in (3, 14):
            for y in (3, 14):
                path.addRoundedRect(QRectF(x, y, 7, 7), 1, 1)
    elif symbol == "search":
        path.addEllipse(QRectF(3, 3, 14, 14))
        path.moveTo(15, 15)
        path.lineTo(21, 21)

    elif symbol == "star":
        for i in range(10):
            r = 10.5 if i % 2 == 0 else 5.3
            a = i * math.pi / 5
            (path.moveTo if i == 0 else path.lineTo)(12+r*math.sin(a), 12-r*math.cos(a))
        path.closeSubpath()
        if color == ACCENT:
            p.fillPath(path, QColor(color))
    elif symbol == "photo":
        path.addRoundedRect(QRectF(2, 4, 20, 16), 2, 2)
        path.addEllipse(QRectF(6, 7, 3, 3))
        path.moveTo(3, 18)
        path.lineTo(9, 13)
        path.lineTo(12, 15)
        path.lineTo(16, 10)
        path.lineTo(22, 16)
    elif symbol == "compass":
        path.addEllipse(QRectF(2, 2, 20, 20))
        path.moveTo(16, 8)
        path.lineTo(14, 14)
        path.lineTo(8, 16)
        path.lineTo(10, 10)
        path.closeSubpath()
    elif symbol == "list":
        for y in (5, 12, 19):
            path.moveTo(3, y)
            path.lineTo(21 if y == 5 else 12, y)
        path.moveTo(16, 11)
        path.lineTo(22, 15)
        path.lineTo(16, 19)
        path.closeSubpath()
    elif symbol == "filter":
        path.moveTo(2, 4)
        for xy in [(22, 4), (14, 13), (14, 19), (10, 21), (10, 13)]:
            path.lineTo(*xy)
        path.closeSubpath()
    elif symbol == "import":
        for points in (((12, 2), (12, 15)), ((6, 9), (12, 15), (18, 9)),
                       ((3, 15), (3, 21), (21, 21), (21, 15))):
            path.moveTo(*points[0])
            for xy in points[1:]:
                path.lineTo(*xy)
    elif symbol == "time":
        path.addEllipse(QRectF(2, 2, 20, 20))
        path.moveTo(12, 6)
        path.lineTo(12, 12)
        path.lineTo(16, 15)
    elif symbol == "settings":
        for y, x in ((5, 8), (12, 16), (19, 10)):
            path.moveTo(2, y)
            path.lineTo(x-2.5, y)
            path.addEllipse(QRectF(x-2.5, y-2.5, 5, 5))
            path.moveTo(x+2.5, y)
            path.lineTo(22, y)
    elif symbol == "refresh":
        path.arcMoveTo(QRectF(4, 4, 16, 16), 27)
        path.arcTo(QRectF(4, 4, 16, 16), 27, 300)
        path.moveTo(20, 3)
        path.lineTo(20, 9)
        path.lineTo(14, 9)
    elif symbol == "expand":
        for x, dx in ((3, 6), (21, -6)):
            for y, dy in ((3, 6), (21, -6)):
                path.moveTo(x+dx, y)
                path.lineTo(x, y)
                path.lineTo(x, y+dy)
    elif symbol == "crop":
        path.addRect(QRectF(3, 5, 18, 14))
        path.moveTo(3, 2)
        path.lineTo(3, 5)
        path.moveTo(21, 19)
        path.lineTo(21, 22)
    p.drawPath(path)
    p.end()
    result.setDevicePixelRatio(3)
    return QIcon(result)


class Selector(QComboBox):
    def __init__(self):
        super().__init__()
        self.chevron = glyph("down")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        self.chevron.paint(p, self.width()-22, (self.height()-16)//2, 16, 16)
        p.end()

    def wheelEvent(self, event):
        # Browsing the grid should not inadvertently load another folder.
        event.ignore()


def tool(symbol, title, action):
    widget = button("", action, "flat")
    widget.setToolTip(title)
    widget.setAccessibleName(title)
    widget.setIcon(glyph(symbol))
    widget.setIconSize(QSize(18, 18))
    widget.setFixedSize(32, 32)
    return widget


def label(text="", name="", wrap=False):
    widget = QLabel()
    widget.setObjectName(name)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setText(text)
    widget.setWordWrap(wrap)
    return widget


def button(text, action, name=""):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(action)
    return widget


def flow(*widgets):
    layout = QHBoxLayout()
    layout.setSpacing(8)
    for widget in widgets:
        if widget is None:
            layout.addStretch()
        else:
            layout.addWidget(widget)
    return layout



def action_button(text, symbol, action, style=""):
    widget = button("  " + text, action, style)
    widget.setIcon(glyph(symbol))
    widget.setIconSize(QSize(18, 18))
    return widget


def mb(size):
    return f"{size/MIB:.1f} MB" if size >= MIB else f"{max(1, size//1024)} KB"


def safe_folder(path):
    return (isinstance(path, str) and len(path) < 4096 and ":" not in path and chr(92) not in path
            and all(segment not in ("", ".", "..") for segment in path.split("/"))
            and not any(ord(c) < 32 for c in path))


def safe_path(path):
    return safe_folder(path) and path.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))


def valid(item, local=False):
    return (isinstance(item, list) and len(item) == 3 and isinstance(item[0], str)
            and (safe_path(item[0]) or (local and item[0].startswith("local:")
                                        and Path(item[0][6:]).is_absolute()))
            and type(item[1]) is int and 0 < item[1] <= MAX_IMAGE and isinstance(item[2], str))


def folders(nodes):
    return [f for f in nodes if isinstance(f, dict) and safe_folder(f.get("path"))
            and not f["path"].startswith(".") and isinstance(f.get("sha"), str)
            and re.fullmatch("[0-9a-f]{40,64}", f["sha"])]


def catalog(data):
    if not isinstance(data["chosen"], list) or not isinstance(data["folders"], list):
        raise ValueError("Invalid catalog")
    picks = [it for it in data["chosen"] if valid(it)]
    dirs = folders(data["folders"])
    if not (picks or dirs):
        raise ValueError("Empty catalog")
    return picks, dirs


def name(item):
    return item[2] or Path(item[0]).stem.replace("_", " ")


def source(item):
    if item[0].startswith("local:"):
        return "This computer"
    if "/" not in item[0]:
        return "Library"
    return item[0].split("/")[0].replace("--", " / ", 1)


def parse_tree(folder, data):
    result = []
    seen = set()
    for node in data["tree"]:
        path = node["path"]
        size = node.get("size", 0)
        if (node["type"] != "blob" or node.get("mode") == "120000" or
                not safe_path(path) or type(size) is not int or not 0 < size <= MAX_IMAGE or node.get("sha", path) in seen):
            continue
        seen.add(node.get("sha", path))
        result.append([(folder + "/" if folder else "") + path, size, ""])
    return result


def decode(data, thumb=False):
    """Decode raster images only. Refuse decompression bombs before allocation."""
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(READ)
    reader = QImageReader(buf)
    reader.setDecideFormatFromContent(True)
    if bytes(reader.format()).lower() not in (b"jpg", b"jpeg", b"png", b"webp"):
        raise ValueError("Unsupported file or Git LFS pointer.")
    dimensions = reader.size()
    if (not dimensions.isValid() or max(dimensions.width(), dimensions.height()) > 16384
            or not 0 < dimensions.width() * dimensions.height() <= 50_000_000):
        raise ValueError("Image dimensions are outside the supported range.")
    reader.setAutoTransform(True)
    if thumb and max(dimensions.width(), dimensions.height()) > 800:
        reader.setScaledSize(dimensions.scaled(QSize(760, 500), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        raise ValueError("Image decoding failed.")
    return image


def frame(image, screen, mode):
    """Create the centered crop or matte for the monitor without upscaling."""
    if mode == 2 or image.isNull():
        return image
    w, h = image.width(), image.height()
    ratio = screen.width() / max(1, screen.height())
    if mode == 0:
        cw, ch = min(w, max(1, round(h*ratio))), min(h, max(1, round(w/ratio)))
        return image.copy((w-cw)//2, (h-ch)//2, cw, ch)
    # Letterbox on a screen-sized canvas. Bound memory on unusual displays.
    size = screen.scaled(QSize(7680, 4320), Qt.AspectRatioMode.KeepAspectRatio)
    if screen.width() < size.width():
        size = screen
    result = QImage(size, QImage.Format.Format_RGB32)
    if result.isNull():
        raise ValueError("Insufficient memory to prepare this image.")
    result.fill(Qt.GlobalColor.black)
    p = QPainter(result)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(fit(w, h, QRectF(result.rect())), image)
    p.end()
    return result


def fit(iw, ih, bounds, crop=False):
    scale = (max if crop else min)(bounds.width()/iw, bounds.height()/ih)
    w, h = iw*scale, ih*scale
    return QRectF(bounds.center().x()-w/2, bounds.center().y()-h/2, w, h)


class Picture(QWidget):
    """A cropped thumbnail, aspect-aware inspector or full-screen preview."""
    def __init__(self, full=False):
        super().__init__()
        self.full = full
        self.mode = 0
        self.image = QImage()
        self.hint = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

    def show_image(self, image=None, hint=""):
        self.image = image if image is not None else QImage()
        self.hint = hint
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = QRectF(self.rect())
        outline = QPainterPath()
        radius = 0 if self.full else 9
        outline.addRoundedRect(bounds.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        p.setClipPath(outline)
        p.fillRect(bounds, QColor("#000000" if self.full else "#111822"))
        if not self.image.isNull():
            p.drawImage(fit(self.image.width(), self.image.height(), bounds, self.mode == 0), self.image)
        else:
            p.setPen(QColor("#a8b8c8"))
            p.drawText(bounds.adjusted(14, 14, -14, -14), CENTER | Qt.TextFlag.TextWordWrap, self.hint)
        if not self.full:
            p.setClipping(False)
            p.setPen(QPen(QColor("#35404a"), 1))
            p.drawPath(outline)
        p.end()


class Tile(QPushButton):
    def __init__(self, gallery):
        super().__init__()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.item = None
        self.image = QImage()
        self.hint = ""
        self.selected = False
        self.clicked.connect(lambda: gallery.select(self.item))
        self.star = tool("star", "Add to favorites", lambda: gallery.toggle(self.item))
        self.star.setFixedSize(28, 28)
        self.star.setObjectName("float")
        self.star.setParent(self)

    def resizeEvent(self, event):
        self.star.move(self.width()-36, 8)

    def bind(self, item, starred):
        self.item = item
        self.show_image(hint="Loading…")
        self.setToolTip("<b>" + escape(name(item)) + "</b><br>" + escape(source(item)) + " · " + mb(item[1]))
        self.setAccessibleName("Select " + name(item))
        self.set_star(starred)
        self.show()

    def set_star(self, starred):
        self.star.setIcon(glyph("star", ACCENT if starred else "#ffffff"))
        text = "Remove from favorites" if starred else "Add to favorites"
        self.star.setToolTip(text)
        self.star.setAccessibleName(text)

    def show_image(self, image=None, hint=""):
        self.image = image if image is not None else QImage()
        self.hint = hint
        self.update()

    def paintEvent(self, event):
        if not self.item:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(bounds.adjusted(1, 1, -1, -1), 10, 10)
        p.setClipPath(clip)
        if self.image.isNull():
            p.fillRect(bounds, QColor("#222c38"))
            p.setPen(QColor("#b4c8dc"))
            p.drawText(bounds, CENTER, self.hint)
        else:
            p.drawImage(fit(self.image.width(), self.image.height(), bounds, True), self.image)
        shade = QLinearGradient(0, max(0, self.height()-64), 0, self.height())
        shade.setColorAt(0, QColor(3, 7, 16, 0))
        shade.setColorAt(1, QColor(3, 7, 16, 235))
        p.fillRect(bounds, shade)
        p.setPen(QColor("#ffffff"))
        font = self.font()
        font.setPixelSize(14 if self.width() >= 185 else 12)
        font.setBold(True)
        p.setFont(font)
        caption = p.fontMetrics().elidedText(name(self.item), Qt.TextElideMode.ElideRight, self.width()-24)
        p.drawText(12, self.height()-13, caption)
        p.setClipping(False)
        color = ACCENT if self.selected else "#d2e7f4" if self.underMouse() or self.hasFocus() else "#34404d"
        p.setPen(QPen(QColor(color), 3 if self.selected else 1))
        p.drawPath(clip)
        p.end()


class Preview(QDialog):
    """The desktop is untouched until Keep. Closing or timing out discards the trial."""
    def __init__(self, owner, image, mode, timed):
        super().__init__(owner, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setWindowTitle("Wallpaper preview")
        self.setModal(True)
        picture = Picture(full=True)
        picture.mode = mode
        picture.show_image(image)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(picture)
        layout = QVBoxLayout(picture)
        layout.setContentsMargins(0, 25, 0, 45)
        layout.addStretch(2 if timed else 1)
        panel = QFrame()
        panel.setObjectName("prompt")
        body = QVBoxLayout(panel)
        body.setContentsMargins(18, 15, 18, 15)
        body.setSpacing(12)
        back = button("Cancel" if timed else "Back", self.reject)
        keep = button("Keep" if timed else "Set wallpaper", self.accept, "apply")
        for btn in (back, keep):
            btn.setMinimumWidth(105)
        back.setDefault(True)
        self.clock = label("01:00", "title")
        if timed:
            question = label("Keep this wallpaper?", "subhead")
            question.setAlignment(CENTER)
            body.addWidget(question)
            self.clock.setAlignment(CENTER)
            self.clock.setStyleSheet("color: #69ccfa; font-size: 27px")
            body.addWidget(self.clock)
            self.deadline = time.monotonic() + 60
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.timer.start(200)
        body.addLayout(flow(back, keep))
        layout.addWidget(panel, 0, CENTER)
        if timed:
            layout.addStretch(1)
        QShortcut(QKeySequence("F11"), self).activated.connect(self.reject)

    def tick(self):
        remaining = math.ceil(self.deadline - time.monotonic())
        if remaining <= 0:
            self.timer.stop()
            self.reject()
        else:
            self.clock.setText(f"{remaining // 60:02}:{remaining % 60:02}")


def read_json(path, default):
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    output = QSaveFile(str(path))
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    if not output.open(WRITE) or output.write(body) != len(body) or not output.commit():
        raise OSError("Unable to save preferences")


def index_items(items):
    return {item[0]: item for item in items if valid(item, local=True)} if isinstance(items, list) else {}


class Gallery(QWidget):
    def __init__(self, offline=False):
        super().__init__()
        self.offline = offline
        self.live = frame_live.Session()
        self.live_status = None
        self.live_timer = QTimer(self)
        self.live_timer.timeout.connect(self.poll_live)
        self.live_timer.start(1000)
        QApplication.instance().aboutToQuit.connect(self.live.stop)
        self.setWindowTitle(f"All Wallpaper   ·   Python Edition {VERSION}")
        self.setMinimumSize(920, 570)
        self.resize(1380, 665)
        self.setWindowIcon(QIcon(str(BASE / "icon.png")))
        self.setStyleSheet(STYLE)
        self.portable = portable.root()
        self.directory = self.portable or Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation))
        self.fav_file = self.directory / "favorites.json"
        self.prefs_file = self.directory / "library.json"
        self.catalog_file = self.directory / "catalog-cache.json"
        self.favorites = {} if offline else index_items(read_json(self.fav_file, []))
        prefs = {} if offline else read_json(self.prefs_file, {})
        if not isinstance(prefs, dict):
            prefs = {}
        self.imported = index_items(prefs.get("imports"))
        lists = prefs.get("playlists", {})
        self.playlists = {k: index_items(v) for k, v in lists.items()} if isinstance(lists, dict) else {}
        self.network = QNetworkAccessManager(self)
        if not offline:
            cache = QNetworkDiskCache(self.network)
            cache.setCacheDirectory(str((self.portable / "Cache" if self.portable else
                                         Path(QStandardPaths.writableLocation(
                                             QStandardPaths.StandardLocation.CacheLocation))) / "images"))
            cache.setMaximumCacheSize(128 * MIB)
            self.network.setCache(cache)
        self.requests = {}
        self.revision = 0
        self.trees = {}
        self.active = None
        self.items = []
        self.selected = []
        self.problem = ""
        self.picks, self.folders = catalog(json.loads(CATALOG.read_text("utf-8")))
        if not offline:
            try:
                self.picks, self.folders = catalog(read_json(self.catalog_file, {}))
            except (KeyError, TypeError, ValueError):
                pass
        self.thumb_cache = {}
        self.section = 0
        self.file_filter = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        header = QFrame()
        header.setObjectName("head")
        nav = QHBoxLayout(header)
        nav.setContentsMargins(16, 7, 14, 7)
        self.tabs = []
        for index, (title, icon) in enumerate((("Library", "photo"), ("Browse", "compass"),
                                               ("Favorites", "star"), ("Playlists", "list"))):
            tab = action_button(title, icon, lambda checked=False, i=index: self.open_section(i), "tab")
            tab.setCheckable(True)
            self.tabs.append(tab)
            nav.addWidget(tab)
        nav.addWidget(button("Live", self.discover, "tab"))
        nav.addStretch()
        nav.addWidget(action_button("Import", "import", self.import_files, "tab"))
        nav.addWidget(action_button("Settings", "settings", self.settings, "tab"))
        outer.addWidget(header)
        body = QHBoxLayout()
        body.setContentsMargins(16, 12, 10, 9)
        body.setSpacing(14)
        self.build_grid(body)
        self.build_inspector(body)
        outer.addLayout(body, 1)
        self.status = label(name="status", wrap=True)
        self.status.hide()
        self.status_timer = QTimer(self)
        self.status_timer.setSingleShot(True)
        self.status_timer.timeout.connect(self.status.hide)
        outer.addWidget(self.status)
        for keys, action in (("Ctrl+F", self.focus_search), ("F11", self.preview),
                             ("PgDown", self.page.stepUp), ("PgUp", self.page.stepDown),
                             ("Ctrl+R", self.refresh_all)):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.activated.connect(action)
        self.fit_mode.setCurrentIndex(prefs["mode"] if prefs.get("mode") in (0, 1, 2) else 0)
        self.set_density(prefs["density"] if prefs.get("density") in range(4) else 1)
        self.fill_folders()
        self.open_section(0)
        if not offline:
            self.refresh_all()

    def notice(self, message):
        self.status.setText(message)
        self.status.setVisible(bool(message))
        self.status_timer.start(6500)

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def build_grid(self, body):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        body.addLayout(layout, 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search wallpapers")
        self.search.setAccessibleName("Search wallpapers")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(glyph("search", "#bbcad7"), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setMaximumWidth(350)
        self.search.setMinimumWidth(108)
        self.search.textChanged.connect(self.filter_items)
        self.filters = action_button("Filters", "filter", self.filter_menu)
        self.order = Selector()
        self.order.setAccessibleName("Sort wallpapers")
        self.order.addItems(["Default order", "Name", "Smallest first", "Largest first"])
        self.order.currentIndexChanged.connect(self.filter_items)
        segmented = QFrame()
        segmented.setObjectName("seg")
        sizes = QHBoxLayout(segmented)
        sizes.setContentsMargins(3, 2, 3, 2)
        sizes.setSpacing(1)
        self.sizes = []
        for index, size in enumerate(("S", "M", "L", "XL")):
            btn = button(size, lambda checked=False, i=index: self.set_density(i), "size")
            btn.setAccessibleName("Tile size " + size)
            btn.setCheckable(True)
            btn.setFixedSize(32, 28)
            sizes.addWidget(btn)
            self.sizes.append(btn)
        self.refresh = tool("refresh", "Refresh catalog (Ctrl+R)", self.refresh_all)
        self.refresh.setObjectName("")
        self.refresh.setFixedSize(36, 34)
        toolbar = flow(self.search, self.filters, None, self.order, segmented, self.refresh)
        toolbar.setStretch(0, 6)
        toolbar.setStretch(2, 1)
        layout.addLayout(toolbar)
        self.selector = Selector()
        self.selector.setMaxVisibleItems(16)
        self.selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.selector.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.selector.setAccessibleName("Select folder")
        self.selector.currentIndexChanged.connect(self.change_folder)
        layout.addWidget(self.selector)
        self.lists = Selector()
        self.lists.setAccessibleName("Select playlist")
        self.lists.currentIndexChanged.connect(self.change_folder)
        self.manage = QWidget()
        row = flow(self.lists, button("New playlist", self.add_playlist), button("Delete playlist", self.delete_playlist))
        row.setContentsMargins(0, 0, 0, 0)
        row.setStretch(0, 1)
        self.manage.setLayout(row)
        layout.addWidget(self.manage)
        self.deck = QStackedWidget()
        self.empty = label("", "secondary", True)
        self.empty.setAlignment(CENTER)
        self.deck.addWidget(self.empty)
        pane = QWidget()
        self.grid = QGridLayout(pane)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(10)
        self.cards = [Tile(self) for _ in range(20)]
        self.deck.addWidget(pane)
        layout.addWidget(self.deck, 1)
        self.count = label(name="secondary")
        self.previous = tool("left", "Previous page (PgUp)", lambda: self.page.stepDown())
        self.following = tool("right", "Next page (PgDown)", lambda: self.page.stepUp())
        self.page = QSpinBox()
        self.page.setKeyboardTracking(False)
        self.page.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.page.setAlignment(CENTER)
        self.page.setMinimum(1)
        self.page.setAccessibleName("Page number")
        self.page.valueChanged.connect(self.render)
        self.page_count = label(name="secondary")
        bottom = flow(self.count, None, self.previous, self.page, self.page_count, self.following)
        layout.addLayout(bottom)

    def build_inspector(self, body):
        self.side = QFrame()
        self.side.setObjectName("side")
        self.side.setFixedWidth(354)
        body.addWidget(self.side)
        layout = QVBoxLayout(self.side)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        self.picture = Picture()
        self.picture.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.picture.setFixedHeight(185)
        self.expand = tool("expand", "Full screen (F11)", self.preview)
        self.expand.setObjectName("float")
        overlay = QVBoxLayout(self.picture)
        overlay.setContentsMargins(10, 10, 10, 10)
        overlay.addWidget(self.expand, 0, Qt.AlignmentFlag.AlignRight)
        overlay.addStretch()
        layout.addWidget(self.picture)
        self.title = label("", "title")
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.title)
        self.format = label("", "chip")
        self.metadata = label("", "secondary")
        self.weight = label("", "chip")
        layout.addLayout(flow(self.format, self.weight, self.metadata, None))
        self.fit_mode = Selector()
        self.fit_mode.addItems(["Fill screen", "Fit to screen", "Original ratio"])
        self.fit_mode.setAccessibleName("Wallpaper layout")
        self.fit_mode.currentIndexChanged.connect(self.set_fit)
        row = flow(label("Layout"), self.fit_mode)
        row.setStretch(1, 1)
        row.setSpacing(24)
        layout.addLayout(row)
        self.install = button("Set wallpaper", self.confirm, "apply")
        self.trial = action_button("Try for one minute", "time", lambda: self.preview(True))
        self.retry = button("Retry download", lambda: self.select(self.active))
        for widget in (self.retry, self.install, self.trial):
            layout.addWidget(widget)
        self.info = QFrame()
        self.info.setObjectName("line")
        layout.addWidget(self.info)
        self.origin = label("", "secondary")
        self.origin.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.collection = label("Collection", "subhead")
        layout.addWidget(self.collection)
        layout.addWidget(self.origin)
        self.star = action_button("Favorite", "star", lambda: self.toggle(self.active))
        self.add = action_button("Playlist", "list", self.playlist_menu)
        layout.addLayout(flow(self.star, self.add))
        layout.addStretch()

    def resizeEvent(self, event):
        self.side.setFixedWidth(max(280, min(392, int(self.width() * 0.265))))
        compact = self.height() < 645
        for widget in (self.collection, self.origin, self.info):
            widget.setVisible(not compact)
        self.picture.setFixedHeight(min((self.side.width()-30)*9//16, max(115, self.height()-482)))
        self.elide()
        self.side.layout().activate()

    def elide(self):
        title = name(self.active) if self.active else "Select a wallpaper"
        origin = source(self.active) if self.active else "—"
        for widget, text in ((self.title, title), (self.origin, origin)):
            widget.setText(widget.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, self.side.width()-35))
            widget.setToolTip(escape(text))

    def set_fit(self, index):
        self.picture.mode = index
        self.picture.update()
        if hasattr(self, "density"):
            self.persist()

    def set_density(self, index):
        initial = not hasattr(self, "density")
        self.density = index
        cols, rows = SIZES[index]
        self.page_size = cols * rows
        for i, btn in enumerate(self.sizes):
            btn.setChecked(i == index)
        for i, tile in enumerate(self.cards):
            self.grid.removeWidget(tile)
            tile.hide()
            if i < self.page_size:
                self.grid.addWidget(tile, i // cols, i % cols)
        for i in range(5):
            self.grid.setColumnStretch(i, int(i < cols))
            self.grid.setRowStretch(i, int(i < rows))
        if not initial:
            self.filter_items(preserve=True)
            self.persist()

    def cancel(self, *kinds):
        for reply, kind in list(self.requests.items()):
            if kind in kinds:
                reply.abort()

    def get(self, url, limit, kind, done):
        if self.offline and kind != "probe":
            return
        request = QNetworkRequest(QUrl(url))
        request.setRawHeader(b"User-Agent", b"AllWallpaper/2.3.0")
        request.setTransferTimeout(30000)
        if kind == "motion":
            request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                                 QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
            request.setAttribute(QNetworkRequest.Attribute.CacheSaveControlAttribute, False)
        elif kind in ("image", "original"):
            request.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute,
                                 QNetworkRequest.CacheLoadControl.PreferNetwork)
        else:
            request.setRawHeader(b"Accept", b"application/vnd.github+json")
            request.setAttribute(QNetworkRequest.Attribute.CacheSaveControlAttribute, False)
        reply = self.network.get(request)
        self.requests[reply] = kind
        reply.setReadBufferSize(limit + 1)
        data = bytearray()

        def read():
            data.extend(bytes(reply.readAll()))
            if len(data) > limit:
                reply.abort()

        def finished():
            self.requests.pop(reply, None)
            reply.deleteLater()
            if kind == "motion":
                data.extend(bytes(reply.readAll()))
                if (len(data) > limit or reply.error() != QNetworkReply.NetworkError.NoError
                        or reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200):
                    done(None, "Video download failed. Check the connection and retry.")
                else:
                    done(bytes(data), "")
            elif len(data) > limit:
                done(None, "GitHub response exceeds the size limit.")
            elif reply.error() == QNetworkReply.NetworkError.OperationCanceledError:
                return
            elif reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) in (403, 429):
                done(None, "GitHub rate limit reached. Try again later.")
            elif reply.error() != QNetworkReply.NetworkError.NoError:
                done(None, "GitHub unavailable. Check your connection.")
            else:
                data.extend(bytes(reply.readAll()))
                if len(data) > limit:
                    done(None, "Image exceeds the size limit.")
                else:
                    done(bytes(data), "")

        reply.readyRead.connect(read)
        reply.finished.connect(finished)

    def fill_folders(self):
        current = self.selector.currentData()
        self.selector.blockSignals(True)
        self.selector.clear()
        for folder in sorted(self.folders, key=lambda f: f["path"].casefold()):
            path = folder["path"]
            self.selector.addItem(path.replace("--", " / ", 1), path)
        self.selector.setCurrentIndex(max(0, self.selector.findData(current or "")))
        self.selector.blockSignals(False)

    def refresh_all(self):
        if self.offline or not self.refresh.isEnabled():
            return
        self.refresh.setEnabled(False)

        def finish(picks, dirs):
            self.refresh.setEnabled(True)
            self.picks, self.folders = picks, dirs
            self.fill_folders()
            if self.section < 2:
                self.change_folder(preserve=True)

        def fallback(data, error):
            try:
                tree = json.loads(data or b"{}")
                dirs = folders([n for n in tree["tree"] if n["type"] == "tree"])
                roots = parse_tree("", tree)
                if not dirs and not roots:
                    raise ValueError()
                finish(roots + [i for i in self.picks if "/" in i[0]], dirs)
            except (ValueError, TypeError, KeyError):
                self.refresh.setEnabled(True)
                self.notice((error or "Catalog unavailable.") + " Showing the saved catalog.")
                if self.section == 1:
                    self.change_folder(preserve=True)

        def ready(data, error):
            try:
                picks, dirs = catalog(json.loads(data or b"{}"))
            except (ValueError, TypeError, KeyError):
                self.get(API + "main", 4*MIB, "catalog", fallback)
                return
            try:
                save_json(self.catalog_file, {"chosen": picks, "folders": dirs})
            except OSError:
                self.notice("Updated catalog could not be saved for offline use.")
            finish(picks, dirs)

        self.get(RAW + ".wallpaper/catalog.json", 12*MIB, "catalog", ready)

    def open_section(self, index):
        self.section = index
        for i, tab in enumerate(self.tabs):
            tab.setChecked(i == index)
            tab.setIcon(glyph(("photo", "compass", "star", "list")[i], ACCENT if i == index else "#f5f8fa"))
        self.selector.setVisible(index == 1)
        self.manage.setVisible(index == 3)
        if index == 3:
            self.fill_lists()
        self.change_folder()

    def change_folder(self, *_, preserve=False):
        self.cancel("tree")
        self.problem = ""
        if not preserve:
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
        if self.section == 0:
            self.items = list(reversed(self.imported.values())) + self.picks
        elif self.section == 2:
            self.items = list(reversed(self.favorites.values()))
        elif self.section == 3:
            self.items = list(self.playlists.get(self.lists.currentText(), {}).values())
        elif not self.selector.currentData():
            self.items = []
            self.problem = "There are no folders in the current catalog."
        else:
            path = self.selector.currentData()
            sha = next(f["sha"] for f in self.folders if f["path"] == path)
            if (path, sha) in self.trees:
                self.items = self.trees[path, sha]
            else:
                self.items = []
                self.problem = "Loading folder…"
                self.filter_items()

                def received(raw, error):
                    if self.selector.currentData() != path or self.section != 1:
                        return
                    try:
                        data = json.loads(raw or b"{}")
                        self.items = parse_tree(path, data)
                    except (ValueError, TypeError, KeyError):
                        self.problem = (error or "This folder is unavailable.") + " Refresh to try again."
                    else:
                        if len(self.trees) >= 5:
                            del self.trees[next(iter(self.trees))]
                        self.trees[path, sha] = self.items
                        self.problem = ""
                        if data.get("truncated"):
                            self.notice("GitHub returned a partial folder listing.")
                    self.filter_items()

                self.get(API + sha + "?recursive=1", 12*MIB, "tree", received)
                return
        self.filter_items(preserve=preserve)

    def filter_menu(self):
        menu = QMenu(self)
        titles = ("All formats", "JPEG", "PNG", "WebP", "Under 1 MB", "Local files")
        for i, title in enumerate(titles):
            action = menu.addAction(title)
            action.setCheckable(True)
            action.setChecked(i == self.file_filter)
        chosen = menu.exec(self.filters.mapToGlobal(self.filters.rect().bottomLeft()))
        if chosen:
            self.file_filter = menu.actions().index(chosen)
            self.filters.setText("  " + (titles[self.file_filter] if self.file_filter else "Filters"))
            self.filter_items()
        menu.deleteLater()

    def filter_items(self, *_, preserve=False):
        query = self.search.text().strip().casefold()
        self.selected = []
        for it in self.items:
            if query and query not in (it[0] + " " + it[2]).casefold():
                continue
            path = it[0].lower()
            if (True, path.endswith((".jpg", ".jpeg")), path.endswith(".png"),
                    path.endswith(".webp"), it[1] < MIB, path.startswith("local:"))[self.file_filter]:
                self.selected.append(it)
        order = self.order.currentIndex()
        if order == 1:
            self.selected.sort(key=lambda it: name(it).casefold())
        if order in (2, 3):
            self.selected.sort(key=lambda it: it[1], reverse=order == 3)
        page = 1
        if preserve and self.active in self.selected:
            page += self.selected.index(self.active) // self.page_size
        self.page.blockSignals(True)
        self.page.setMaximum(max(1, math.ceil(len(self.selected)/self.page_size)))
        self.page.setValue(page)
        self.page.blockSignals(False)
        self.render()

    def render(self, *_):
        self.revision += 1
        self.cancel("image", "original")
        rev = self.revision
        self.previous.setEnabled(self.page.value() > 1)
        self.following.setEnabled(self.page.value() < self.page.maximum())
        self.page_count.setText(f"of {self.page.maximum()}")
        for widget in (self.previous, self.following, self.page, self.page_count):
            widget.setVisible(self.page.maximum() > 1)
        start = (self.page.value()-1)*self.page_size
        section = self.selected[start:start+self.page_size]
        self.deck.setCurrentIndex(1 if section else 0)
        if not section:
            hint = "No matching wallpapers. Try another search or filter."
            if self.section == 2 and not self.favorites:
                hint = "Select the star on a wallpaper to save it here."
            if self.section == 3 and not self.items:
                hint = "Create a playlist, then use Playlist on any wallpaper to add it here."
            self.empty.setText(self.problem or hint)
        for index, tile in enumerate(self.cards):
            if index >= len(section):
                tile.hide()
                tile.item = None
                tile.show_image()
            else:
                item = section[index]
                tile.bind(item, item[0] in self.favorites)
        chosen = self.active if self.active in section else next(
            (it for it in section if it[1] <= 4*MIB), section[0] if section else None)
        self.select(chosen, automatic=True)
        for tile in self.cards:
            item = tile.item
            if not item or item == chosen:
                continue
            if item[0] in self.thumb_cache:
                tile.show_image(self.thumb_cache[item[0]])
            elif item[1] > 4*MIB:
                tile.show_image(hint=mb(item[1]))
            else:
                def show(image, error, card=tile, path=item[0]):
                    if rev == self.revision:
                        if image is not None:
                            self.remember(path, image)
                        card.show_image(image, "Unavailable" if error else "")
                self.fetch_image(item, True, show)

    def remember(self, path, thumb):
        if len(self.thumb_cache) >= 40 and path not in self.thumb_cache:
            del self.thumb_cache[next(iter(self.thumb_cache))]
        self.thumb_cache[path] = thumb

    def fetch_image(self, item, thumb, done):
        if self.offline:
            image = QImage(640, 360, QImage.Format.Format_RGB32)
            image.fill(QColor("#366f66"))
            done(image, "")
            return

        def received(data, error):
            if not data:
                done(None, error or "File unavailable.")
                return
            try:
                image = decode(data, thumb)
            except ValueError as exc:
                done(None, str(exc))
                return
            done(image, "")

        if item[0].startswith("local:"):
            try:
                with Path(item[0][6:]).open("rb") as handle:
                    data = handle.read(MAX_IMAGE + 1)
                if len(data) > MAX_IMAGE:
                    raise OSError()
            except OSError:
                done(None, "Local file missing or too large.")
                return
            received(data, "")
        else:
            self.get(RAW + quote(item[0], safe="/"), 4*MIB if thumb else MAX_IMAGE,
                     "image" if thumb else "original", received)

    def select(self, item, automatic=False):
        previous = self.active
        self.cancel("original")
        # A fast click may interrupt the original before it fills its tile.
        if not automatic and previous and previous != item:
            for old in self.cards:
                if old.item == previous and old.image.isNull() and previous[1] <= 4*MIB:
                    def complete(image, error, card=old, rev=self.revision):
                        if rev == self.revision and card.item == previous:
                            if image is not None:
                                self.remember(previous[0], image)
                            card.show_image(image, "Unavailable" if error else "")
                    self.fetch_image(previous, True, complete)
        self.active = item
        self.elide()
        n = len(self.selected)
        self.count.setText(f"{n:,} wallpaper{'s' if n != 1 else ''}    ·    {int(bool(item))} selected")
        self.retry.hide()
        self.metadata.clear()
        for widget in (self.trial, self.install, self.expand):
            widget.setEnabled(False)
        for widget in (self.add, self.star, self.fit_mode):
            widget.setEnabled(bool(item))
        card = None
        for tile in self.cards:
            tile.selected = bool(item and tile.item == item)
            tile.update()
            if tile.selected:
                card = tile
        self.star.setIcon(glyph("star", ACCENT if item and item[0] in self.favorites else "white"))
        self.star.setText("  Saved" if item and item[0] in self.favorites else "  Favorite")
        if not item:
            self.picture.show_image(hint="No selection")
            self.weight.clear()
            self.format.clear()
            return
        self.format.setText(Path(item[0]).suffix[1:].upper())
        self.weight.setText(mb(item[1]))
        self.picture.setAccessibleName(name(item))
        self.picture.show_image(self.thumb_cache.get(item[0]), "Loading original…")
        if automatic and item[1] > 4*MIB and not item[0].startswith("local:"):
            self.picture.show_image(hint="Load the original to preview this large image.")
            self.retry.setText("Load original")
            self.retry.show()
            card.show_image(hint=mb(item[1]))
            return
        if card.image.isNull() and item[0] in self.thumb_cache:
            card.show_image(self.thumb_cache[item[0]])

        def loaded(image, error):
            if self.active != item:
                return
            self.picture.show_image(image, error)
            for widget in (self.trial, self.install, self.expand):
                widget.setEnabled(image is not None)
            if image is None:
                card.show_image(hint="Unavailable")
                self.retry.setText("Retry")
                self.retry.show()
                return
            self.metadata.setText(f"{image.width()} × {image.height()}")
            thumb = image.scaled(760, 500, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
            self.remember(item[0], thumb)
            card.show_image(thumb)

        self.fetch_image(item, False, loaded)

    def persist(self):
        if self.offline:
            return
        try:
            save_json(self.prefs_file, {"imports": list(self.imported.values()),
                                       "playlists": {k: list(v.values()) for k, v in self.playlists.items()},
                                       "density": self.density, "mode": self.fit_mode.currentIndex()})
        except OSError:
            self.notice("Changes are available for this session only. Check available disk space.")

    def toggle(self, item):
        if not item:
            return
        key = item[0]
        if key in self.favorites:
            del self.favorites[key]
        else:
            self.favorites[key] = item
        if self.section == 2:
            self.change_folder(preserve=True)
        else:
            starred = key in self.favorites
            for tile in self.cards:
                if tile.item == item:
                    tile.set_star(starred)
            if self.active == item:
                self.star.setIcon(glyph("star", ACCENT if starred else "white"))
                self.star.setText("  Saved" if starred else "  Favorite")
        if not self.offline:
            try:
                save_json(self.fav_file, list(self.favorites.values()))
            except OSError:
                self.notice("Favorites are available for this session only. Check available disk space.")

    def import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Import wallpapers", "", "Wallpapers (*.png *.jpg *.jpeg *.webp)")
        if not paths:
            return
        count = 0
        for path in paths:
            try:
                size = Path(path).stat().st_size
                if 0 < size <= MAX_IMAGE:
                    key = "local:" + path
                    self.imported[key] = [key, size, Path(path).stem]
                    count += 1
            except OSError:
                continue
        self.persist()
        self.file_filter = 0
        self.filters.setText("  Filters")
        self.order.setCurrentIndex(0)
        self.open_section(0)
        self.notice(f"Imported {count} of {len(paths)} files. Keep the originals in place. Maximum size 40 MB.")

    def fill_lists(self, preferred=None):
        current = preferred or self.lists.currentText()
        self.lists.blockSignals(True)
        self.lists.clear()
        self.lists.addItems(list(self.playlists))
        self.lists.setCurrentIndex(max(0, self.lists.findText(current)))
        self.lists.blockSignals(False)

    def add_playlist(self, *_, item=None):
        text, ok = QInputDialog.getText(self, "New playlist", "Playlist name")
        title = text.strip()[:40]
        if not ok or not title:
            return
        if title in self.playlists:
            self.notice("A playlist with that name already exists.")
            return
        self.playlists[title] = {item[0]: item} if item else {}
        self.persist()
        self.fill_lists(title)
        if self.section == 3:
            self.change_folder()
        self.notice("Created playlist “" + title + "”.")

    def delete_playlist(self):
        key = self.lists.currentText()
        if key and QMessageBox.question(self, "Delete playlist", "Remove this playlist? Files will be kept.",
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            del self.playlists[key]
            self.persist()
            self.fill_lists()
            self.change_folder()

    def playlist_menu(self):
        item = self.active
        menu = QMenu(self)
        actions = {}
        for key, entries in self.playlists.items():
            action = menu.addAction(key.replace("&", "&&"))
            action.setCheckable(True)
            action.setChecked(item[0] in entries)
            actions[action] = key
        create = menu.addAction("New playlist…")
        choice = menu.exec(self.add.mapToGlobal(self.add.rect().bottomLeft()))
        if choice == create:
            self.add_playlist(item=item)
        elif choice in actions:
            key = actions[choice]
            target = self.playlists[key]
            if item[0] in target:
                del target[item[0]]
                self.notice("Removed from “" + key + "”.")
            else:
                target[item[0]] = item
                self.notice("Added to “" + key + "”.")
            self.persist()
            if self.section == 3:
                self.change_folder(preserve=True)
        menu.deleteLater()

    def discover(self):
        if not hasattr(self, "motion_library"):
            self.motion_library = motion.Library(self, CATALOG.parent / "motion", RAW)
        dlg = self.motion_library
        dlg.refresh()
        if dlg.pause.text() == "Pause preview":
            dlg.timer.start()
        dlg.exec()
        dlg.timer.stop()

    def live_settings(self):
        if self.offline:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Live wallpapers · frame-rust")
        dlg.setMinimumWidth(420)
        box = QVBoxLayout(dlg)
        box.setSpacing(10)
        info = QLabel("Use an installed copy of frame-rust 3.9.1. Only choose a trusted worker. "
                      "Playback stops when you close All Wallpaper.")
        info.setWordWrap(True)
        box.addWidget(info)
        location = QLabel()
        location.setTextFormat(Qt.TextFormat.PlainText)
        location.setWordWrap(True)
        box.addWidget(location)
        layout = QComboBox()
        layout.addItems(["Fill", "Fit", "Stretch", "Center"])
        layout.setCurrentIndex([0, 1, 3][self.fit_mode.currentIndex()])
        sound = QCheckBox("Play audio for video and scenes")
        message = QLabel()
        message.setWordWrap(True)
        message.setTextFormat(Qt.TextFormat.PlainText)

        def refresh():
            location.setText(str(self.live.tool or "Worker not found. Locate " + frame_live.WORKER))

        def locate():
            selected, _ = QFileDialog.getOpenFileName(dlg, "Locate trusted frame-tools", "",
                                                       f"Frame worker ({frame_live.WORKER})")
            if selected:
                try:
                    self.live.tool = frame_live.application(Path(selected))
                    refresh()
                    message.clear()
                except (OSError, ValueError, RuntimeError) as error:
                    message.setText(str(error))

        def act(kind):
            try:
                if kind == "stop":
                    self.live.stop()
                    message.setText("Playback stopped.")
                    return
                if kind == "manager":
                    self.live.open_manager()
                    message.setText("Frame manager runs separately.")
                    return
                if kind in ("file", "scene"):
                    patterns = " ".join("*." + ext for ext in frame_live.MEDIA)
                    label = "Choose a trusted local scene or model" if kind == "scene" else "Choose local media"
                    types = "Scene or Live2D (*.pkg *.model3.json)" if kind == "scene" else f"Images and video ({patterns})"
                    selected, _ = QFileDialog.getOpenFileName(dlg, label, "", types)
                    if not selected:
                        return
                    path = Path(selected)
                    self.live.start(path, frame_live.SCALES[layout.currentIndex()], sound.isChecked())
                else:
                    self.live.selected(self.picture.image, frame_live.SCALES[layout.currentIndex()], sound.isChecked())
                message.setText("Started. Use Stop to return to the desktop.")
            except (OSError, ValueError, RuntimeError, frame_live.subprocess.TimeoutExpired) as error:
                message.setText(str(error))

        refresh()
        box.addWidget(button("Locate " + frame_live.WORKER + "…", locate))
        box.addWidget(layout)
        box.addWidget(sound)
        local = button("Play local video or image…", lambda: act("file"), "apply")
        current = button("Play selected wallpaper", lambda: act("current"))
        current.setEnabled(self.install.isEnabled() and not self.picture.image.isNull())
        box.addWidget(local)
        box.addWidget(current)
        box.addWidget(button("Play trusted scene or Live2D model…", lambda: act("scene")))
        box.addWidget(button("Stop playback", lambda: act("stop")))
        box.addWidget(button("Open Frame manager · scenes and more", lambda: act("manager")))
        box.addWidget(message)
        box.addWidget(button("Close", dlg.accept))
        self.live_status = message
        dlg.exec()
        self.live_status = None
        dlg.deleteLater()

    def poll_live(self):
        child = self.live.child
        if child is not None and child.poll() is not None:
            self.live.stop()
            note = ("Frame stopped." if child.returncode == 0 else
                    f"Frame exited ({child.returncode}). Check the media and desktop support.")
            self.notice(note)
            if self.live_status is not None:
                self.live_status.setText(note)

    def settings(self):
        menu = QMenu(self)
        live = menu.addAction("Live wallpapers…")
        live.setEnabled(not self.offline)
        menu.addSeparator()
        reset = menu.addAction("Reset layout and filters")
        clear = menu.addAction("Clear cached images")
        forget = menu.addAction("Remove imported files from library")
        forget.setEnabled(bool(self.imported))
        choice = menu.exec(self.sender().mapToGlobal(self.sender().rect().bottomLeft()))
        if choice == live:
            self.live_settings()
        elif choice == clear:
            if self.network.cache() is not None:
                self.network.cache().clear()
            self.thumb_cache.clear()
            self.notice("Image cache cleared. Saved wallpapers are unchanged.")
        elif choice == reset:
            self.file_filter = 0
            self.filters.setText("  Filters")
            self.order.setCurrentIndex(0)
            self.search.clear()
            self.fit_mode.setCurrentIndex(0)
            self.set_density(1)
        elif choice == forget and QMessageBox.question(
                self, "Remove imports", "Forget imported files? Originals will stay on disk.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.imported.clear()
            self.persist()
            self.change_folder()
        menu.deleteLater()

    def preview(self, timed=False):
        if not self.install.isEnabled():
            return
        item = self.active
        image = self.picture.image
        mode = self.fit_mode.currentIndex()
        dialog = Preview(self, image, mode, timed)
        dialog.showFullScreen()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.apply_image(item, image, mode)
        dialog.deleteLater()

    def confirm(self):
        if self.offline or not self.install.isEnabled():
            return
        item = self.active
        image = self.picture.image
        mode = self.fit_mode.currentIndex()
        prompt = QMessageBox(self)
        prompt.setWindowTitle("All Wallpaper")
        prompt.setTextFormat(Qt.TextFormat.PlainText)
        prompt.setText(f"Set “{name(item)}” as your desktop wallpaper?")
        prompt.setInformativeText("This can affect all displays and both light and dark themes.")
        yes = prompt.addButton("Set wallpaper", QMessageBox.ButtonRole.AcceptRole)
        cancel = prompt.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        prompt.setDefaultButton(cancel)
        prompt.exec()
        if prompt.clickedButton() == yes:
            self.apply_image(item, image, mode)

    def apply_image(self, item, image, mode):
        if self.offline or image.isNull():
            return
        self.notice("Preparing wallpaper…")
        self.status.repaint()
        try:
            screen = self.screen()
            size = screen.size() * screen.devicePixelRatio()
            wallpaper = frame(image, size, mode)
            key = f"{item[0]}:{mode}:{size.width()}x{size.height()}"
            digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
            path = self.directory / "Wallpapers" / (digest + ".png")
            path.parent.mkdir(exist_ok=True, parents=True)
            file = QSaveFile(str(path))
            if not file.open(WRITE) or not wallpaper.save(file, "PNG") or not file.commit():
                raise OSError("Could not save the wallpaper. Check available disk space.")
            apply(path)
            self.live.stop()
        except (RuntimeError, OSError, ValueError) as exc:
            self.notice("Could not set wallpaper. " + str(exc)[:200])
        else:
            self.notice("Wallpaper applied.")

    def keyPressEvent(self, event):
        if self.active and event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            index = self.selected.index(self.active) + (1 if event.key() == Qt.Key.Key_Right else -1)
            if 0 <= index < len(self.selected):
                page = index // self.page_size + 1
                if page != self.page.value():
                    self.active = self.selected[index]
                    self.page.setValue(page)
                else:
                    self.select(self.selected[index])
        else:
            super().keyPressEvent(event)


def smoke_test(app, window):
    """Exercise the packaged UI and decoders without external files or system changes."""
    app.processEvents()
    assert window.folders and len(window.selected) >= 12
    assert window.cards[0].isVisible() and not window.windowIcon().isNull()
    window.cards[4].click()
    assert window.active == window.picks[4] and window.install.isEnabled()
    buffer = QBuffer()
    assert buffer.open(WRITE)
    assert window.picture.image.save(buffer, "PNG")
    assert decode(bytes(buffer.data())).width() == 640
    for i, size in enumerate((20, 12, 9, 4)):
        window.sizes[i].click()
        assert window.page_size == size and window.active == window.picks[4]
    window.sizes[1].click()
    window.fit_mode.setCurrentIndex(1)
    assert window.picture.mode == 1
    square = QSize(320, 320)
    assert frame(window.picture.image, square, 0).size() == QSize(360, 360)
    assert frame(window.picture.image, square, 1).size() == square
    assert frame(window.picture.image, square, 2).size() == QSize(640, 360)
    preview = Preview(window, window.picture.image, 1, True)
    preview.showFullScreen()
    app.processEvents()
    preview.deadline = 0
    preview.tick()
    assert not preview.isVisible()
    window.star.click()
    window.tabs[2].click()
    assert len(window.selected) == 1
    window.search.setText("__no_such_result__")
    assert not window.selected
    window.tabs[0].click()
    assert len(window.selected) >= 12
    assert parse_tree("art", {"tree": [
        {"type": "blob", "path": "a b/sun.PNG", "size": 12345},
        {"type": "blob", "path": "../unsafe.png", "size": 1},
        {"type": "blob", "path": "oversized.jpg", "size": MAX_IMAGE + 1},
    ]}) == [["art/a b/sun.PNG", 12345, ""]]
    library = motion.Library(window, CATALOG.parent / "motion", RAW)
    for index in range(len(library.items)):
        library.list.setCurrentRow(index)
        assert library.sheet.size() == QSize(1536, 576)
        assert not library.preview.pixmap().isNull()
        assert not library.apply.isEnabled()
    library.timer.stop()
    from online_motion import Online
    search = Online(window)
    assert search.provider.count() == 6
    assert not search.get.isEnabled()
    search.timer.stop()
    assert not window.requests
    assert window.title.y() >= window.picture.geometry().bottom()
    new = [["nested/coast.png", 1100, "Coast"], ["Beach.jpg", 1100, ""]]
    picks, dirs = catalog({"chosen": new + [["local:/tmp/untrusted.jpg", 3, ""]],
                           "folders": [{"path": "nested", "sha": "f"*40},
                                       {"path": ".github", "sha": "e"*40}]})
    assert picks == new and [f["path"] for f in dirs] == ["nested"]
    assert parse_tree("", {"tree": [{"type": "blob", "path": "Beach.jpg", "size": 1100}]}) == [new[1]]
    window.close()
    return 0


def live_test(app, window):
    """Check HTTPS and a real image. Optional screenshots contain public data only."""
    output = os.environ.get("GALLERY_SCREENSHOT_DIR")
    item = next((it for it in window.picks if it[1] <= 4*MIB), window.picks[0])

    def capture():
        if window.requests:
            QTimer.singleShot(120, capture)
            return
        try:
            directory = Path(output)
            directory.mkdir(exist_ok=True, parents=True)
            if window.picture.image.isNull():
                raise OSError("No image to preview")
            if not window.grab().save(str(directory / "gallery.png")):
                raise OSError("Cannot save gallery screenshot")
            preview = Preview(window, window.picture.image, 0, True)
            preview.resize(window.size())
            preview.show()
            app.processEvents()
            if not preview.grab().save(str(directory / "preview.png")):
                raise OSError("Cannot save preview screenshot")
            preview.reject()
            app.exit(0)
        except Exception:
            app.exit(1)

    def received(data, error):
        try:
            if error or not data or len(data) != item[1]:
                app.exit(1)
                return
            image = decode(data)
            if not output:
                app.exit(0 if image.width() > 0 and image.height() > 0 else 1)
                return
            window.offline = False
            window.thumb_cache.clear()
            window.resize(1420, 660)
            window.active = item
            window.filter_items(preserve=True)
            QTimer.singleShot(200, capture)
        except Exception:
            app.exit(1)

    QTimer.singleShot(85000 if output else 45000, lambda: app.exit(1))
    QTimer.singleShot(0, lambda: window.get(RAW + quote(item[0], safe="/"), MAX_IMAGE, "probe", received))
    return app.exec()


if __name__ == "__main__":
    check = "--smoke-test" in sys.argv
    live = "--live-test" in sys.argv
    app = QApplication(sys.argv[:1])
    # Preserve the 2.0 settings directory. Only the display name changes.
    app.setApplicationName("AllWallpeper")
    app.setApplicationDisplayName("All Wallpaper")
    app.setApplicationVersion(VERSION)
    app.setStyle("Fusion")
    try:
        portable_folder = portable.root()
        if "--portable-check" in sys.argv or "--installed-check" in sys.argv:
            assert bool(portable_folder) == ("--portable-check" in sys.argv)
            if portable_folder:
                portable.check(portable_folder)
            sys.exit(0)
        if portable_folder and not check:
            portable.check(portable_folder)
    except (OSError, UnicodeError) as exc:
        QMessageBox.critical(None, "Portable storage unavailable",
                             "The data folder beside this EXE is not writable. "
                             "Move the portable app to a writable folder. No AppData fallback.\n"+str(exc))
        sys.exit(1)
    win = Gallery(offline=check or live)
    win.show()
    if check:
        sys.exit(smoke_test(app, win))
    if live:
        sys.exit(live_test(app, win))
    sys.exit(app.exec())
