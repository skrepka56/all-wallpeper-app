"""All Wallpeper desktop gallery."""
from __future__ import annotations

from html import escape
import hashlib
import json
import math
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
    QColor, QIcon, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap, QShortcut, QKeySequence,
)
from PySide6.QtNetwork import (
    QNetworkAccessManager, QNetworkDiskCache, QNetworkReply, QNetworkRequest,
)
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QSizePolicy, QSpinBox,
    QStackedWidget, QVBoxLayout, QWidget,
)
from install import apply


BASE = Path(__file__).resolve().parent
CATALOG = BASE / "catalog.json"
if not CATALOG.exists():
    CATALOG = BASE.parent / "catalog.json"
API = "https://api.github.com/repos/skrepka56/all-wallpeper/git/trees/"
RAW = "https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/"
MIB = 1024 * 1024
MAX_IMAGE = 32 * MIB
PAGE_SIZE = 12
ACCENT = "#ff6a00"
CENTER = Qt.AlignmentFlag.AlignCenter
READ = QIODevice.OpenModeFlag.ReadOnly
WRITE = QIODevice.OpenModeFlag.WriteOnly

STYLE = """
QWidget { background: #0d0d0e; color: #f7f7f7; font-size: 14px; }
QLabel#brand { font-size: 19px; font-weight: 650; }
QLabel#secondary { color: #adadb1; font-size: 13px; }
QLabel#status { color: #ffb274; padding: 5px 16px; background: #251c17; }
QLabel#detail { background: #050505; color: #bdbdbd; }
QPushButton, QComboBox, QLineEdit, QSpinBox {
    background: transparent; border: 1px solid transparent; border-radius: 5px;
    padding: 6px 8px; min-height: 20px; selection-background-color: #893d08;
}
QPushButton:hover, QComboBox:hover { background: #262629; }
QLineEdit, QSpinBox { background: #1d1d20; }
QComboBox { padding-right: 25px; }
QComboBox::drop-down { border: none; width: 0; }
QComboBox QAbstractItemView {
    background: #18181a; selection-background-color: #47250f; selection-color: white;
    border: 1px solid #343438; padding: 4px; outline: 0;
}
QComboBox QAbstractItemView::item { min-height: 30px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPushButton:focus { border-color: #ff6a00; }
QPushButton:checked { color: #ff6a00; }
QPushButton#apply { font-weight: 650; color: #080808; background: #ff6a00; padding: 9px 20px; }
QPushButton#apply:hover { background: #ff8939; }
QPushButton:disabled, QPushButton#apply:disabled { color: #757579; background: #19191b; }
QPushButton#tile { padding: 0; background: #1a1a1c; border: none; border-radius: 0; }
QPushButton#tile QLabel { background: transparent; color: #b7b7bc; font-size: 12px; }
QPushButton#expand { background: rgba(0,0,0,125); }
QPushButton#expand:hover { background: rgba(0,0,0,200); }
QFrame#rule { background: #3e3e41; min-width: 1px; max-width: 1px; max-height: 24px; }
QToolTip { color: white; background: #232325; border: 1px solid #404044; padding: 6px; }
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
    elif symbol == "heart":
        path.moveTo(12, 21)
        path.cubicTo(11, 20, 2, 14, 2, 8.5)
        path.cubicTo(2, 3, 8, 1, 12, 6)
        path.cubicTo(16, 1, 22, 3, 22, 8.5)
        path.cubicTo(22, 14, 13, 20, 12, 21)
        if color == ACCENT:
            p.fillPath(path, QColor(color))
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
    widget = button("", action)
    widget.setToolTip(title)
    widget.setAccessibleName(title)
    widget.setIcon(glyph(symbol))
    widget.setIconSize(QSize(22, 22))
    widget.setFixedSize(38, 38)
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


def mb(size):
    return (f"{size / MIB:.1f} МБ" if size >= MIB else f"{max(1, size // 1024)} КБ").replace(".", ",")


def safe_path(path):
    return (isinstance(path, str) and len(path) < 4096
            and path.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
            and all(segment not in ("", ".", "..") for segment in path.split("/"))
            and not any(ord(c) < 32 for c in path))


def name(item):
    return item[2] or Path(item[0]).stem.replace("_", " ")


def source(item):
    return item[0].split("/")[0].replace("--", " / ", 1)


def parse_tree(folder, data):
    result = []
    seen = set()
    for node in data["tree"]:
        path = node["path"]
        size = node.get("size", 0)
        if (node["type"] != "blob" or node.get("mode") == "120000" or
                not safe_path(path) or not 0 < size <= MAX_IMAGE or node.get("sha", path) in seen):
            continue
        seen.add(node.get("sha", path))
        result.append([folder + "/" + path, size, ""])
    return result


def decode(data, thumb=False):
    """Decode raster images only. Refuse decompression bombs before allocation."""
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(READ)
    reader = QImageReader(buf)
    reader.setDecideFormatFromContent(True)
    if bytes(reader.format()).lower() not in (b"jpg", b"jpeg", b"png", b"webp"):
        raise ValueError("Неподдерживаемый файл или указатель Git LFS.")
    dimensions = reader.size()
    if (not dimensions.isValid() or max(dimensions.width(), dimensions.height()) > 16384
            or not 0 < dimensions.width() * dimensions.height() <= 50_000_000):
        raise ValueError("Размер изображения не поддерживается.")
    reader.setAutoTransform(True)
    if thumb and max(dimensions.width(), dimensions.height()) > 800:
        reader.setScaledSize(dimensions.scaled(QSize(760, 500), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        raise ValueError("Не получилось прочитать изображение.")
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
        raise ValueError("Не хватает памяти для создания фона.")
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


class Picture(QLabel):
    def __init__(self, crop=False):
        super().__init__()
        self.crop = crop
        self.mode = 0
        self.image = QImage()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setAlignment(CENTER)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)

    def show_image(self, image=None, hint=""):
        self.image = image if image is not None else QImage()
        self.setText(hint)
        self.update()

    def paintEvent(self, event):
        if self.image.isNull():
            return super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        area = QRectF(self.rect())
        crop = self.crop
        if not self.crop:
            painter.fillRect(area, QColor("#050505"))
            if self.mode != 2:
                screen = self.screen().size()
                area = fit(screen.width(), screen.height(), area)
                painter.setClipRect(area)
                painter.fillRect(area, QColor("#000000"))
                crop = self.mode == 0
        painter.drawImage(fit(self.image.width(), self.image.height(), area, crop), self.image)
        painter.end()


class Tile(QPushButton):
    def __init__(self, open_item):
        super().__init__()
        self.setObjectName("tile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.pic = Picture(True)
        self.pic.setParent(self)
        self.pic.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.item = None
        self.clicked.connect(lambda: open_item(self.item))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place()

    def place(self):
        border = 3 if self.isChecked() or self.underMouse() or self.hasFocus() else 0
        self.pic.setGeometry(self.rect().adjusted(border, border, -border, -border))

    def paintEvent(self, event):
        self.place()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(ACCENT if self.isChecked() or self.hasFocus()
                                      else "#eeeeee" if self.underMouse() else "#1d1d20"))
        p.end()

    def bind(self, item, starred):
        self.item = item
        self.pic.show_image(hint="…")
        title = ("★ " if starred else "") + name(item)
        self.setToolTip("<b>" + escape(title) + "</b><br>" + escape(source(item)) + "  ·  " + mb(item[1]))
        self.setAccessibleName("Открыть " + title)
        self.show()


class Gallery(QWidget):
    def __init__(self, offline=False):
        super().__init__()
        self.offline = offline
        self.setWindowTitle("All Wallpeper · Галерея обоев")
        self.setMinimumSize(820, 600)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.resize(1160, 780)
        self.setWindowIcon(QIcon(str(BASE / "icon.png")))
        self.setStyleSheet(STYLE)
        self.directory = Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation))
        self.fav_file = self.directory / "favorites.json"
        self.favorites = {}
        if not offline and self.fav_file.is_file():
            try:
                for item in json.loads(self.fav_file.read_text("utf-8")):
                    if (isinstance(item, list) and len(item) == 3 and safe_path(item[0])
                            and isinstance(item[1], int) and 0 < item[1] <= MAX_IMAGE
                            and isinstance(item[2], str)):
                        self.favorites[item[0]] = item
            except (OSError, TypeError, ValueError):
                pass
        self.network = QNetworkAccessManager(self)
        if not offline:
            cache = QNetworkDiskCache(self.network)
            cache.setCacheDirectory(str(Path(QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.CacheLocation)) / "images"))
            cache.setMaximumCacheSize(128 * MIB)
            self.network.setCache(cache)
        self.requests = {}
        self.revision = 0
        self.trees = {}
        self.active = None
        self.items = []
        self.selected = []
        self.problem = ""
        data = json.loads(CATALOG.read_text("utf-8"))
        self.picks = data["chosen"]
        self.folders = data["folders"]
        self.thumb_cache = {}
        self.full_preview = False
        self.current = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.header = QWidget()
        header = QHBoxLayout(self.header)
        header.setContentsMargins(12, 7, 12, 7)
        header.setSpacing(6)
        self.back = tool("back", "Вернуться к галерее (Esc)", self.go_back)
        self.home = tool("grid", "Открыть список подборок", self.collections)
        self.saved = tool("heart", "Избранное", lambda checked: self.open_section(checked))
        self.saved.setCheckable(True)
        self.refresh = tool("refresh", "Обновить каталог", self.refresh_all)
        self.star = tool("heart", "В избранное", self.toggle)
        self.selector = Selector()
        self.selector.setMaxVisibleItems(15)
        self.selector.setMinimumContentsLength(9)
        self.selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.selector.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.selector.setAccessibleName("Коллекция")
        self.selector.currentIndexChanged.connect(self.change_folder)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Поиск в подборке")
        self.search.setAccessibleName("Поиск в подборке")
        self.search.setMinimumWidth(130)
        self.search.setMaximumWidth(280)
        self.search.textChanged.connect(self.filter_items)
        self.find = tool("search", "Найти обои (Ctrl+F)", self.focus_search)
        self.order = Selector()
        self.order.setAccessibleName("Сортировка")
        self.order.addItems(["По умолчанию", "Сначала лёгкие", "По названию"])
        self.order.currentIndexChanged.connect(self.filter_items)
        rule = QFrame()
        rule.setObjectName("rule")
        self.saved_label = label("Избранное")
        self.saved_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        for widget in (self.back, label("All Wallpeper", "brand"), rule, self.home, self.selector,
                       self.saved_label, self.find, self.search, self.order, self.refresh, self.saved, self.star):
            header.addWidget(widget)
        header.setStretchFactor(self.selector, 3)
        header.setStretchFactor(self.search, 2)
        outer.addWidget(self.header)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        self.build_grid()
        self.build_preview()
        self.status = label(name="status", wrap=True)
        self.status.hide()
        self.status_timer = QTimer(self)
        self.status_timer.setSingleShot(True)
        self.status_timer.timeout.connect(self.status.hide)
        outer.addWidget(self.status)
        for keys, action in (("Ctrl+F", self.focus_search), ("F11", self.fullscreen),
                             ("PgDown", self.page.stepUp), ("PgUp", self.page.stepDown)):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.activated.connect(action)
            if keys.startswith("Pg"):
                shortcut.setParent(self.deck)
                shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.fill_folders()
        self.open_section(False)
        self.setFocus()
        if not offline:
            self.refresh_all()

    def notice(self, message):
        self.status.setText(message)
        self.status.setVisible(bool(message))
        self.status_timer.start(6500)

    def collections(self):
        if self.saved.isChecked():
            self.open_section(False)
        elif self.active:
            self.go_back()
        self.selector.showPopup()

    def focus_search(self):
        if self.active:
            self.go_back()
        self.search.setFocus()
        self.search.selectAll()

    def update_header(self):
        preview = self.active is not None
        saved = self.saved.isChecked()
        self.back.setVisible(preview)
        self.star.setVisible(preview)
        self.selector.setVisible(not saved)
        self.saved_label.setVisible(saved)
        for widget in (self.search, self.order, self.refresh, self.saved):
            widget.setVisible(not preview)
        self.saved.setIcon(glyph("heart", ACCENT if saved else "#f6f6f6"))
        self.saved.setToolTip("Галерея" if saved else f"Избранное ({len(self.favorites)})")
        if preview:
            starred = self.active[0] in self.favorites
            self.star.setIcon(glyph("heart", ACCENT if starred else "#f6f6f6"))
            text = "Убрать из избранного" if starred else "В избранное"
            self.star.setToolTip(text)
            self.star.setAccessibleName(text)

    def build_grid(self):
        gallery = QWidget()
        layout = QVBoxLayout(gallery)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.deck = QStackedWidget()
        self.empty = label("Загружаем список…", "secondary", True)
        self.empty.setAlignment(CENTER)
        self.deck.addWidget(self.empty)
        pane = QWidget()
        grid = QGridLayout(pane)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(3)
        self.cards = []
        for i in range(PAGE_SIZE):
            tile = Tile(self.open_item)
            self.cards.append(tile)
            grid.addWidget(tile, i // 4, i % 4)
            grid.setColumnStretch(i % 4, 1)
            grid.setRowStretch(i // 4, 1)
        self.deck.addWidget(pane)
        layout.addWidget(self.deck, 1)
        self.count = label(name="secondary")
        self.previous = tool("left", "Предыдущая страница (PgUp)", lambda: self.page.stepDown())
        self.following = tool("right", "Следующая страница (PgDown)", lambda: self.page.stepUp())
        self.page = QSpinBox()
        self.page.setKeyboardTracking(False)
        self.page.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.page.setAlignment(CENTER)
        self.page.setMinimum(1)
        self.page.setAccessibleName("Номер страницы")
        self.page.valueChanged.connect(self.render)
        self.page_count = label(name="secondary")
        bottom = flow(self.count, None, self.previous, self.page, self.page_count, self.following)
        bottom.setContentsMargins(18, 6, 12, 6)
        layout.addLayout(bottom)
        self.pages.addWidget(gallery)

    def build_preview(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.picture = Picture()
        self.picture.setObjectName("detail")
        self.expand = tool("expand", "Во весь экран (F11)", self.fullscreen)
        self.expand.setObjectName("expand")
        overlay = QVBoxLayout(self.picture)
        overlay.setContentsMargins(12, 12, 12, 12)
        overlay.addStretch()
        overlay.addWidget(self.expand, 0, Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.picture, 1)
        self.tray = QWidget()
        bottom = QVBoxLayout(self.tray)
        bottom.setContentsMargins(12, 10, 12, 10)
        bottom.setSpacing(10)
        reel = QWidget()
        reel.setFixedHeight(80)
        strip = QHBoxLayout(reel)
        strip.setContentsMargins(0, 0, 0, 0)
        strip.setSpacing(5)
        self.film = []
        for _ in range(PAGE_SIZE):
            tile = Tile(self.open_item)
            tile.setCheckable(True)
            tile.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
            self.film.append(tile)
            strip.addWidget(tile, 1)
        bottom.addWidget(reel)
        self.metadata = label(name="secondary")
        self.position = label()
        self.prev_item = tool("left", "Предыдущий кадр (←)", lambda: self.advance(-1))
        self.next_item = tool("right", "Следующий кадр (→)", lambda: self.advance(1))
        self.fit_mode = Selector()
        for item in ("Заполнить", "Вписать", "Оригинал"):
            self.fit_mode.addItem(glyph("crop"), item)
        self.fit_mode.setAccessibleName("Размещение обоев")
        self.fit_mode.setToolTip("Заполнить или вписать под формат текущего экрана. Оригинал сохранит исходные пропорции.")
        self.fit_mode.currentIndexChanged.connect(self.set_fit)
        self.install = button("Установить обои", self.confirm, "apply")
        self.retry = button("Повторить", lambda: self.open_item(self.active))
        bottom.addLayout(flow(self.prev_item, self.position, self.next_item, self.metadata,
                              self.fit_mode, None, self.retry, self.install))
        layout.addWidget(self.tray)
        self.pages.addWidget(pane)

    def set_fit(self, index):
        self.picture.mode = index
        self.picture.update()

    def advance(self, offset):
        index = self.current + offset
        if self.active and 0 <= index < len(self.selected):
            self.open_item(self.selected[index])

    def fullscreen(self):
        if not self.active:
            return
        self.full_preview = not self.full_preview
        self.tray.setVisible(not self.full_preview)
        self.header.setVisible(not self.full_preview)
        if self.full_preview:
            self.was_maximized = self.isMaximized()
            self.showFullScreen()
            self.expand.setToolTip("Выйти из полноэкранного режима (Esc)")
        else:
            self.showMaximized() if self.was_maximized else self.showNormal()
            self.expand.setToolTip("Во весь экран (F11)")

    def cancel_images(self):
        self.revision += 1
        for reply, kind in list(self.requests.items()):
            if kind == "image":
                reply.abort()

    def get(self, url, limit, kind, done):
        if self.offline and kind != "probe":
            return
        request = QNetworkRequest(QUrl(url))
        request.setRawHeader(b"User-Agent", b"AllWallpeper/1.2")
        request.setTransferTimeout(30000)
        if kind == "image":
            request.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute,
                                 QNetworkRequest.CacheLoadControl.PreferCache)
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
            if len(data) > limit:
                done(None, "Слишком большой ответ GitHub.")
            elif reply.error() == QNetworkReply.NetworkError.OperationCanceledError:
                return
            elif reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) in (403, 429):
                done(None, "GitHub ограничил запросы. Повторите позже.")
            elif reply.error() != QNetworkReply.NetworkError.NoError:
                done(None, "Нет ответа GitHub. Проверьте подключение и повторите.")
            else:
                data.extend(bytes(reply.readAll()))
                if len(data) > limit:
                    done(None, "Слишком большой файл.")
                else:
                    done(bytes(data), "")

        reply.readyRead.connect(read)
        reply.finished.connect(finished)

    def fill_folders(self):
        current = self.selector.currentData()
        self.selector.blockSignals(True)
        self.selector.clear()
        self.selector.addItem("Все обои", "")
        for folder in sorted(self.folders, key=lambda f: f["path"].casefold()):
            path = folder["path"]
            self.selector.addItem(path.replace("--", " / ", 1), path)
        self.selector.setCurrentIndex(max(0, self.selector.findData(current or "")))
        self.selector.blockSignals(False)

    def refresh_all(self):
        self.refresh.setEnabled(False)

        def ready(raw, error):
            self.refresh.setEnabled(True)
            try:
                fresh = [f for f in json.loads(raw or b"{}")["tree"]
                         if f["type"] == "tree" and "--" in f["path"]
                         and re.fullmatch(r"[0-9a-f]{40,64}", f["sha"])]
                if not fresh:
                    raise ValueError()
            except (ValueError, KeyError, TypeError):
                self.notice((error or "Список недоступен.") + " Используется сохранённый каталог.")
                if self.problem and self.selector.currentData():
                    self.change_folder()
                return
            self.folders = fresh
            self.fill_folders()
            self.count.setText(f"Изображений: {len(self.selected)}    ·    Коллекций: {len(fresh)}")
            if not self.saved.isChecked() and self.active is None and self.selector.currentData():
                self.change_folder()

        self.get(API + "main", 2 * MIB, "catalog", ready)

    def open_section(self, saved):
        self.saved.setChecked(saved)
        self.selector.setEnabled(not saved)
        self.pages.setCurrentIndex(0)
        self.picture.show_image()
        self.active = None
        self.change_folder()

    def change_folder(self, *_):
        if self.full_preview:
            self.fullscreen()
        self.active = None
        self.picture.show_image()
        self.pages.setCurrentIndex(0)
        self.update_header()
        self.cancel_images()
        for reply, kind in list(self.requests.items()):
            if kind == "tree":
                reply.abort()
        self.problem = ""
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.status.hide()
        if self.saved.isChecked():
            self.items = list(reversed(list(self.favorites.values())))
        elif not self.selector.currentData():
            self.items = self.picks
        else:
            path = self.selector.currentData()
            sha = next(f["sha"] for f in self.folders if f["path"] == path)
            if (path, sha) in self.trees:
                self.items = self.trees[path, sha]
            else:
                self.items = []
                self.problem = "Открываем коллекцию…"
                self.filter_items()

                def received(raw, error):
                    if self.selector.currentData() != path or self.saved.isChecked():
                        return
                    try:
                        data = json.loads(raw or b"{}")
                        self.items = parse_tree(path, data)
                    except (ValueError, TypeError, KeyError):
                        self.problem = (error or "Не получилось прочитать каталог.") + " Нажмите «Обновить»."
                    else:
                        if len(self.trees) >= 5:
                            del self.trees[next(iter(self.trees))]
                        self.trees[path, sha] = self.items
                        self.problem = ""
                        if data.get("truncated"):
                            self.notice("GitHub вернул только часть файлов этой подборки.")
                    self.filter_items()

                self.get(API + sha + "?recursive=1", 12 * MIB, "tree", received)
                return
        self.filter_items()

    def filter_items(self, *_):
        query = self.search.text().strip().casefold()
        self.selected = [it for it in self.items if not query or query in (it[0]+" "+it[2]).casefold()]
        if self.order.currentIndex() == 1:
            self.selected.sort(key=lambda it: it[1])
        if self.order.currentIndex() == 2:
            self.selected.sort(key=lambda it: name(it).casefold())
        self.page.blockSignals(True)
        self.page.setMaximum(max(1, math.ceil(len(self.selected) / PAGE_SIZE)))
        self.page.setValue(1)
        self.page.blockSignals(False)
        self.render()

    def render(self, *_):
        self.cancel_images()
        rev = self.revision
        self.update_header()
        self.count.setText(f"Изображений: {len(self.selected)}    ·    Коллекций: {len(self.folders)}")
        self.previous.setEnabled(self.page.value() > 1)
        self.following.setEnabled(self.page.value() < self.page.maximum())
        self.page_count.setText(f"из {self.page.maximum()}")
        for widget in (self.previous, self.following, self.page, self.page_count):
            widget.setVisible(self.page.maximum() > 1)
        start = (self.page.value()-1)*PAGE_SIZE
        section = self.selected[start:start+PAGE_SIZE]
        self.deck.setCurrentIndex(1 if section else 0)
        if not section:
            hint = "Подходящих файлов нет. Измените поиск или выберите другую подборку."
            if self.saved.isChecked() and not self.favorites:
                hint = "Откройте обои в галерее и нажмите «В избранное»."
            self.empty.setText(self.problem or hint)
        self.thumbnails(self.cards, section, rev)

    def thumbnails(self, tiles, section, rev):
        for i, tile in enumerate(tiles):
            if i >= len(section):
                tile.hide()
                tile.item = None
                tile.pic.show_image()
                continue
            item = section[i]
            tile.bind(item, item[0] in self.favorites)
            if tile.isCheckable():
                tile.setChecked(item == self.active)
            if item[0] in self.thumb_cache:
                tile.pic.show_image(self.thumb_cache[item[0]])
                continue
            if item[1] > 4 * MIB:
                tile.pic.show_image(hint=mb(item[1]) if self.active else "Открыть оригинал · " + mb(item[1]))
                continue
            if item == self.active:
                # The full image request will populate this tile.
                continue

            def show(image, error, card=tile, path=item[0]):
                if rev == self.revision:
                    if image is not None:
                        self.remember(path, image)
                    card.pic.show_image(image, "×" if self.active and error else error)

            self.fetch_image(item, True, show)

    def remember(self, path, thumb):
        if len(self.thumb_cache) >= 2*PAGE_SIZE and path not in self.thumb_cache:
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
                done(None, error or "Файл недоступен.")
                return
            try:
                image = decode(data, thumb)
            except ValueError as exc:
                done(None, str(exc))
                return
            done(image, "")

        self.get(RAW + quote(item[0], safe="/"), 4 * MIB if thumb else MAX_IMAGE, "image", received)

    def open_item(self, item):
        if not item or item not in self.selected:
            return
        self.cancel_images()
        rev = self.revision
        self.active = item
        self.current = self.selected.index(item)
        self.pages.setCurrentIndex(1)
        self.update_header()
        self.setFocus()
        self.picture.setAccessibleName(name(item))
        self.picture.show_image(self.thumb_cache.get(item[0]), "Открываем оригинал…")
        self.install.setEnabled(False)
        self.retry.hide()
        self.status.hide()
        self.metadata.setText(mb(item[1]))
        self.metadata.setToolTip(escape(name(item) + " · " + source(item)))
        self.position.setText(f"{self.current+1:02}  /  {len(self.selected):02}")
        self.prev_item.setEnabled(self.current > 0)
        self.next_item.setEnabled(self.current+1 < len(self.selected))
        start = max(0, min(self.current-PAGE_SIZE//2, len(self.selected)-PAGE_SIZE))

        def loaded(image, error):
            if rev != self.revision:
                return
            self.picture.show_image(image, error)
            self.install.setEnabled(image is not None)
            self.retry.setVisible(image is None)
            if image is not None:
                self.metadata.setText(f"{image.width()} × {image.height()}")
                thumb = image.scaled(480, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
                self.remember(item[0], thumb)
                self.film[self.current-start].pic.show_image(thumb)
            else:
                self.film[self.current-start].pic.show_image(hint="×")

        self.fetch_image(item, False, loaded)
        self.thumbnails(self.film, self.selected[start:start+PAGE_SIZE], rev)

    def go_back(self):
        if self.full_preview:
            self.fullscreen()
        self.pages.setCurrentIndex(0)
        self.active = None
        self.picture.show_image()
        if self.saved.isChecked():
            self.items = list(reversed(list(self.favorites.values())))
            self.filter_items()
        self.page.blockSignals(True)
        self.page.setValue(1 + self.current//PAGE_SIZE)
        self.page.blockSignals(False)
        self.render()
        self.cards[self.current % PAGE_SIZE].setFocus()
        self.status.hide()

    def toggle(self):
        key = self.active[0]
        if key in self.favorites:
            del self.favorites[key]
        else:
            self.favorites[key] = self.active
        self.update_header()
        if not self.offline:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                file = QSaveFile(str(self.fav_file))
                body = json.dumps(list(self.favorites.values()), ensure_ascii=False).encode("utf-8")
                if not file.open(WRITE) or file.write(body) != len(body) or not file.commit():
                    raise OSError()
            except OSError:
                self.notice("Избранное доступно только до закрытия окна. Проверьте свободное место.")

    def confirm(self):
        if self.offline or self.picture.image.isNull() or self.active is None or not self.install.isEnabled():
            return
        prompt = QMessageBox(self)
        prompt.setWindowTitle("All Wallpeper")
        prompt.setTextFormat(Qt.TextFormat.PlainText)
        prompt.setText(f"Установить «{name(self.active)}» фоном рабочего стола?")
        prompt.setInformativeText("Настройка может измениться для всех мониторов и обеих тем оформления.")
        yes = prompt.addButton("Установить", QMessageBox.ButtonRole.AcceptRole)
        cancel = prompt.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
        prompt.setDefaultButton(cancel)
        prompt.exec()
        if prompt.clickedButton() != yes:
            return
        self.install.setDisabled(True)
        self.notice("Сохраняем изображение и применяем фон…")
        self.status.repaint()
        try:
            screen = self.screen()
            size = screen.size() * screen.devicePixelRatio()
            mode = self.fit_mode.currentIndex()
            wallpaper = frame(self.picture.image, size, mode)
            key = f"{self.active[0]}:{mode}:{size.width()}x{size.height()}"
            digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
            path = self.directory / "Wallpapers" / (digest + ".png")
            path.parent.mkdir(exist_ok=True, parents=True)
            file = QSaveFile(str(path))
            if not file.open(WRITE) or not wallpaper.save(file, "PNG") or not file.commit():
                raise OSError("Не удалось записать обои. Проверьте свободное место.")
            apply(path)
        except (RuntimeError, OSError, ValueError) as exc:
            self.notice("Ошибка установки. " + str(exc)[:180])
        else:
            self.notice("Готово. Система приняла новый фон рабочего стола.")
        finally:
            self.install.setEnabled(True)

    def keyPressEvent(self, event):
        if self.active and event.key() == Qt.Key.Key_Escape:
            self.fullscreen() if self.full_preview else self.go_back()
        elif self.active and event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.advance(1 if event.key() == Qt.Key.Key_Right else -1)
        else:
            super().keyPressEvent(event)


def smoke_test(app, window):
    """Exercise the packaged catalog, Qt image plugins and buttons without network or OS changes."""
    app.processEvents()
    assert len(window.folders) >= 1 and len(window.selected) >= PAGE_SIZE
    assert window.cards[0].isVisible() and not window.windowIcon().isNull()
    window.cards[0].click()
    app.processEvents()
    assert window.pages.currentIndex() == 1 and window.install.isEnabled()
    buffer = QBuffer()
    assert buffer.open(WRITE)
    assert window.picture.image.save(buffer, "PNG")
    assert decode(bytes(buffer.data())).width() == 640
    assert window.film[0].isChecked() and not window.prev_item.isEnabled()
    assert window.film[0].height() >= 60
    window.next_item.click()
    assert window.current == 1 and window.film[1].isChecked()
    window.film[4].click()
    assert window.current == 4 and window.active == window.picks[4]
    window.fit_mode.setCurrentIndex(1)
    assert window.picture.mode == 1
    square = QSize(320, 320)
    assert frame(window.picture.image, square, 0).size() == QSize(360, 360)
    assert frame(window.picture.image, square, 1).size() == square
    assert frame(window.picture.image, square, 2).size() == QSize(640, 360)
    window.star.click()
    window.go_back()
    window.saved.click()
    assert len(window.selected) == 1
    window.search.setText("__no_such_result__")
    assert not window.selected
    window.saved.click()
    assert len(window.selected) >= PAGE_SIZE
    assert parse_tree("a--b", {"tree": [
        {"type": "blob", "path": "a b/фон.PNG", "size": 12345},
        {"type": "blob", "path": "../unsafe.png", "size": 1},
        {"type": "blob", "path": "oversized.jpg", "size": MAX_IMAGE + 1},
    ]}) == [["a--b/a b/фон.PNG", 12345, ""]]
    assert not window.requests
    window.close()
    return 0


def live_test(app, window):
    """Check actual TLS, GitHub access and the bundled JPEG decoder without applying anything."""
    path, size, _ = window.picks[0]
    output = os.environ.get("GALLERY_SCREENSHOT_DIR")
    # Test starts offline: no saved favorites, system wallpaper or personal files are read.
    def capture():
        if window.requests:
            QTimer.singleShot(120, capture)
            return
        try:
            directory = Path(output)
            directory.mkdir(exist_ok=True, parents=True)
            if not window.active:
                if not window.grab().save(str(directory / "gallery.png")):
                    raise OSError("Cannot save gallery screenshot")
                index = 4 if window.picks[4][0] in window.thumb_cache else 0
                window.cards[index].click()
                QTimer.singleShot(120, capture)
                return
            if not window.grab().save(str(directory / "preview.png")):
                raise OSError("Cannot save preview screenshot")
            app.exit(0)
        except Exception:
            app.exit(1)


    def received(data, error):
        try:
            if error or not data or len(data) != size:
                app.exit(1)
                return
            image = decode(data)
            if not output:
                app.exit(0 if image.width() > 0 and image.height() > 0 else 1)
                return
            window.offline = False
            window.thumb_cache.clear()
            window.remember(path, image.scaled(760, 500, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
            window.resize(1200, 850)
            window.render()
            QTimer.singleShot(150, capture)
        except Exception:
            app.exit(1)

    QTimer.singleShot(85000 if output else 45000, lambda: app.exit(1))
    QTimer.singleShot(0, lambda: window.get(RAW + quote(path, safe="/"), MAX_IMAGE, "probe", received))
    return app.exec()


if __name__ == "__main__":
    check = "--smoke-test" in sys.argv
    live = "--live-test" in sys.argv
    app = QApplication(sys.argv[:1])
    app.setApplicationName("AllWallpeper")
    app.setApplicationVersion("1.2.1")
    app.setStyle("Fusion")
    win = Gallery(offline=check or live)
    win.show()
    if check:
        sys.exit(smoke_test(app, win))
    if live:
        sys.exit(live_test(app, win))
    sys.exit(app.exec())
