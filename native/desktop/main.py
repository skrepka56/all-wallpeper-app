"""Native gallery for the public skrepka56/all-wallpeper repository."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import quote

from PySide6.QtCore import (
    QBuffer, QByteArray, QIODevice, QRectF, QSaveFile, QSize, QStandardPaths,
    Qt, QTimer, QUrl,
)
from PySide6.QtGui import (
    QColor, QIcon, QImage, QImageReader, QPainter, QPainterPath,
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
PAGE_SIZE = 6
CENTER = Qt.AlignmentFlag.AlignCenter
READ = QIODevice.OpenModeFlag.ReadOnly
WRITE = QIODevice.OpenModeFlag.WriteOnly

STYLE = """
QWidget { background: #101416; color: #eff4f2; font-size: 14px; }
QLabel#brand { font-size: 22px; font-weight: 700; }
QLabel#title { font-size: 24px; font-weight: 700; }
QLabel#secondary { color: #a7b4ba; font-size: 13px; }
QLabel#status { color: #b5e8c3; }
QLabel#detail { background: #090b0d; border-radius: 16px; }
QPushButton, QComboBox, QLineEdit, QSpinBox {
    background: #1b2125; border: 1px solid #323b40; border-radius: 10px;
    padding: 8px 14px; min-height: 22px; selection-background-color: #307957;
}
QComboBox { padding-right: 24px; }
QComboBox QAbstractItemView {
    selection-background-color: #315541; selection-color: #f1fbf4;
    border: 1px solid #334442; padding: 5px; outline: 0;
}
QComboBox QAbstractItemView::item { min-height: 30px; }
QPushButton:hover, QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QPushButton:focus { border-color: #adebc1; }
QPushButton:checked { color: #b9f3ca; background: #1d362b; border-color: #3b6450; }
QPushButton#apply { font-weight: 700; color: #132d21; background: #b9f3ca; padding: 12px 22px; }
QPushButton#apply:hover { background: #ceffdc; }
QPushButton:disabled, QPushButton#apply:disabled { color: #75827f; background: #191e22; }
QPushButton#tile { background: #191f23; border: 1px solid #283236; border-radius: 14px; }
QPushButton#tile:hover, QPushButton#tile:focus { border-color: #b9f3ca; background: #202932; }
QPushButton#tile QLabel { background: transparent; border: none; color: #f0f5f6; }
QPushButton#tile QLabel#secondary { color: #abb8c0; font-size: 12px; }
QPushButton#tile QLabel#name { font-size: 15px; font-weight: 600; }
QFrame#rule { background: #273238; max-height: 1px; }
QToolTip { color: #f5fbfa; background: #23322b; border: 1px solid #477057; padding: 5px; }
"""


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
    layout.setSpacing(12)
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


class Picture(QLabel):
    def __init__(self, crop=False):
        super().__init__()
        self.crop = crop
        self.image = QImage()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setAlignment(CENTER)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setMinimumSize(100, 70)

    def show_image(self, image=None, hint=""):
        self.image = image if image is not None else QImage()
        self.setText(hint)
        self.update()

    def paintEvent(self, event):
        if self.image.isNull():
            return super().paintEvent(event)
        width, height = self.width(), self.height()
        iw, ih = self.image.width(), self.image.height()
        scale = (max if self.crop else min)(width / iw, height / ih)
        w, h = iw * scale, ih * scale
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 11, 11)
        painter.setClipPath(clip)
        painter.fillRect(self.rect(), QColor("#090d0e"))
        painter.drawImage(QRectF((width-w)/2, (height-h)/2, w, h), self.image,
                          QRectF(0, 0, iw, ih))
        painter.end()


class Tile(QPushButton):
    def __init__(self, open_item):
        super().__init__()
        self.setObjectName("tile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 11)
        layout.setSpacing(6)
        self.pic = Picture(True)
        layout.addWidget(self.pic, 1)
        self.caption = label(name="name")
        self.caption.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.bytes = label(name="secondary")
        self.credit = label(name="secondary")
        self.credit.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        row = flow(self.caption, self.bytes)
        row.setStretch(0, 1)
        layout.addLayout(row)
        layout.addWidget(self.credit)
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.item = None
        self.clicked.connect(lambda: open_item(self.item))

    def bind(self, item, starred):
        self.item = item
        self.pic.show_image(hint="Загружаем…")
        self.caption.setText(("★  " if starred else "") + name(item))
        self.credit.setText(source(item))
        self.bytes.setText(mb(item[1]))
        self.setToolTip(item[0])
        self.setAccessibleName("Открыть " + name(item))
        self.show()


class Gallery(QWidget):
    def __init__(self, offline=False):
        super().__init__()
        self.offline = offline
        self.setWindowTitle("All Wallpeper · Галерея обоев")
        self.setMinimumSize(820, 600)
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
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 16, 24, 18)
        outer.setSpacing(15)
        logo = label()
        logo.setPixmap(self.windowIcon().pixmap(38, 38))
        self.home = button("Галерея", lambda: self.open_section(False))
        self.saved = button("Избранное", lambda: self.open_section(True))
        for tab in (self.home, self.saved):
            tab.setCheckable(True)
        self.refresh = button("Обновить", self.refresh_all)
        outer.addLayout(flow(logo, label("All Wallpeper", "brand"), None,
                             self.home, self.saved, self.refresh))
        rule = QFrame()
        rule.setObjectName("rule")
        outer.addWidget(rule)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        self.build_grid()
        self.build_preview()
        self.status = label(name="status", wrap=True)
        self.status.setMinimumHeight(20)
        outer.addWidget(self.status)
        self.fill_folders()
        self.open_section(False)
        if not offline:
            self.refresh_all()

    def build_grid(self):
        gallery = QWidget()
        layout = QVBoxLayout(gallery)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        self.selector = QComboBox()
        self.selector.setMaxVisibleItems(15)
        self.selector.setMinimumContentsLength(15)
        self.selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.selector.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.selector.setAccessibleName("Коллекция")
        self.selector.currentIndexChanged.connect(self.change_folder)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Поиск в подборке")
        self.search.textChanged.connect(self.filter_items)
        self.order = QComboBox()
        self.order.addItems(["По умолчанию", "Сначала лёгкие", "По названию"])
        self.order.currentIndexChanged.connect(self.filter_items)
        layout.addLayout(flow(self.selector, self.search, self.order))
        self.deck = QStackedWidget()
        self.empty = label("Загружаем список…", "secondary", True)
        self.empty.setAlignment(CENTER)
        self.deck.addWidget(self.empty)
        pane = QWidget()
        grid = QGridLayout(pane)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        self.cards = []
        for i in range(PAGE_SIZE):
            tile = Tile(self.open_item)
            self.cards.append(tile)
            grid.addWidget(tile, i // 3, i % 3)
            grid.setColumnStretch(i % 3, 1)
            grid.setRowStretch(i // 3, 1)
        self.deck.addWidget(pane)
        layout.addWidget(self.deck, 1)
        self.count = label(name="secondary")
        self.previous = button("Назад", lambda: self.page.stepDown())
        self.following = button("Дальше", lambda: self.page.stepUp())
        self.page = QSpinBox()
        self.page.setKeyboardTracking(False)
        self.page.setMinimum(1)
        self.page.setAccessibleName("Номер страницы")
        self.page.valueChanged.connect(self.render)
        self.page_count = label(name="secondary")
        layout.addLayout(flow(self.count, None, self.previous, self.page, self.page_count, self.following))
        self.pages.addWidget(gallery)

    def build_preview(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        self.title = label(name="title")
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.star = button("В избранное", self.toggle)
        layout.addLayout(flow(button("К подборке", self.go_back), self.title, self.star))
        self.picture = Picture()
        self.picture.setObjectName("detail")
        layout.addWidget(self.picture, 1)
        self.metadata = label(name="secondary", wrap=True)
        self.install = button("Установить обои", self.confirm, "apply")
        self.retry = button("Повторить загрузку", lambda: self.open_item(self.active))
        layout.addLayout(flow(self.metadata, None, self.retry, self.install))
        self.pages.addWidget(pane)

    def cancel_images(self):
        self.revision += 1
        for reply, kind in list(self.requests.items()):
            if kind == "image":
                reply.abort()

    def get(self, url, limit, kind, done):
        if self.offline and kind != "probe":
            return
        request = QNetworkRequest(QUrl(url))
        request.setRawHeader(b"User-Agent", b"AllWallpeper/1.0")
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
        self.selector.addItem("Выбор галереи", "")
        for folder in sorted(self.folders, key=lambda f: f["path"].casefold()):
            path = folder["path"]
            self.selector.addItem(path.replace("--", " / ", 1), path)
        self.selector.setCurrentIndex(max(0, self.selector.findData(current or "")))
        self.selector.blockSignals(False)

    def refresh_all(self):
        self.refresh.setEnabled(False)
        self.status.setText("Сверяем каталог с GitHub…")

        def ready(raw, error):
            self.refresh.setEnabled(True)
            try:
                fresh = [f for f in json.loads(raw or b"{}")["tree"]
                         if f["type"] == "tree" and "--" in f["path"]
                         and re.fullmatch(r"[0-9a-f]{40,64}", f["sha"])]
                if not fresh:
                    raise ValueError()
            except (ValueError, KeyError, TypeError):
                self.status.setText((error or "Список недоступен.") + " Используется сохранённый каталог.")
                if self.problem and self.selector.currentData():
                    self.change_folder()
                return
            self.folders = fresh
            self.fill_folders()
            self.status.setText(f"Коллекций на GitHub: {len(fresh)}. Откройте изображение для установки.")
            if not self.saved.isChecked() and self.active is None and self.selector.currentData():
                self.change_folder()

        self.get(API + "main", 2 * MIB, "catalog", ready)

    def open_section(self, saved):
        self.home.setChecked(not saved)
        self.saved.setChecked(saved)
        self.selector.setEnabled(not saved)
        self.pages.setCurrentIndex(0)
        self.picture.show_image()
        self.active = None
        self.change_folder()

    def change_folder(self, *_):
        self.cancel_images()
        for reply, kind in list(self.requests.items()):
            if kind == "tree":
                reply.abort()
        self.problem = ""
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.status.setText("Откройте изображение для просмотра и установки.")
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
                            self.status.setText("GitHub вернул только часть файлов этой подборки.")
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
        self.saved.setText(f"Избранное  {len(self.favorites)}")
        self.count.setText(f"Изображений: {len(self.selected)}    ·    Коллекций: {len(self.folders)}")
        self.previous.setEnabled(self.page.value() > 1)
        self.following.setEnabled(self.page.value() < self.page.maximum())
        self.page_count.setText(f"из {self.page.maximum()}")
        start = (self.page.value()-1)*PAGE_SIZE
        section = self.selected[start:start+PAGE_SIZE]
        self.deck.setCurrentIndex(1 if section else 0)
        if not section:
            hint = "Подходящих файлов нет. Измените поиск или выберите другую подборку."
            if self.saved.isChecked() and not self.favorites:
                hint = "Откройте обои в галерее и нажмите «В избранное»."
            self.empty.setText(self.problem or hint)
        for i, tile in enumerate(self.cards):
            if i >= len(section):
                tile.hide()
                continue
            item = section[i]
            tile.bind(item, item[0] in self.favorites)
            if item[1] > 4 * MIB:
                tile.pic.show_image(hint="Открыть оригинал · " + mb(item[1]))
                continue

            def show(image, error, card=tile):
                if rev == self.revision:
                    card.pic.show_image(image, error)

            self.fetch_image(item, True, show)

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
        if not item:
            return
        self.cancel_images()
        rev = self.revision
        self.active = item
        self.pages.setCurrentIndex(1)
        self.title.setText(name(item))
        self.title.setToolTip(item[0])
        self.star.setText("Убрать из избранного" if item[0] in self.favorites else "В избранное")
        self.picture.show_image(hint="Открываем оригинал…")
        self.install.setEnabled(False)
        self.retry.hide()
        self.metadata.setText(source(item) + "   ·   " + mb(item[1]))
        self.status.setText("Загружаем выбранное изображение…")

        def loaded(image, error):
            if rev != self.revision:
                return
            self.picture.show_image(image, error)
            self.install.setEnabled(image is not None)
            self.retry.setVisible(image is None)
            if image is not None:
                self.metadata.setText(f"{source(item)}   ·   {image.width()} × {image.height()}   ·   {mb(item[1])}")
                self.status.setText("При установке обои сохранятся на этом компьютере.")
            else:
                self.status.setText("Не удалось открыть оригинал.")

        self.fetch_image(item, False, loaded)

    def go_back(self):
        self.pages.setCurrentIndex(0)
        self.active = None
        self.picture.show_image()
        if self.saved.isChecked():
            self.items = list(reversed(list(self.favorites.values())))
            self.filter_items()
        else:
            self.render()
        self.status.setText("Откройте изображение для просмотра и установки.")

    def toggle(self):
        key = self.active[0]
        if key in self.favorites:
            del self.favorites[key]
            self.star.setText("В избранное")
        else:
            self.favorites[key] = self.active
            self.star.setText("Убрать из избранного")
        self.saved.setText(f"Избранное  {len(self.favorites)}")
        if not self.offline:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                file = QSaveFile(str(self.fav_file))
                body = json.dumps(list(self.favorites.values()), ensure_ascii=False).encode("utf-8")
                if not file.open(WRITE) or file.write(body) != len(body) or not file.commit():
                    raise OSError()
                self.status.setText("Избранное обновлено.")
            except OSError:
                self.status.setText("Избранное доступно только до закрытия окна. Проверьте свободное место.")

    def confirm(self):
        if self.offline or self.picture.image.isNull() or self.active is None:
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
        self.status.setText("Сохраняем изображение и применяем фон…")
        self.status.repaint()
        try:
            digest = hashlib.sha256(self.active[0].encode("utf-8")).hexdigest()[:24]
            path = self.directory / "Wallpapers" / (digest + ".png")
            path.parent.mkdir(exist_ok=True, parents=True)
            file = QSaveFile(str(path))
            if not file.open(WRITE) or not self.picture.image.save(file, "PNG") or not file.commit():
                raise OSError("Не удалось записать обои. Проверьте свободное место.")
            apply(path)
        except (RuntimeError, OSError, ValueError) as exc:
            self.status.setText("Ошибка установки. " + str(exc)[:180])
        else:
            self.status.setText("Готово. Система приняла новый фон рабочего стола.")
        finally:
            self.install.setEnabled(True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.active:
            self.go_back()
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
    window.star.click()
    window.go_back()
    window.saved.click()
    assert len(window.selected) == 1
    window.search.setText("__no_such_result__")
    assert not window.selected
    window.home.click()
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

    def received(data, error):
        try:
            if error or not data or len(data) != size:
                app.exit(1)
                return
            image = decode(data)
            window.picture.show_image(image)
            app.exit(0 if image.width() > 0 and image.height() > 0 else 1)
        except Exception:
            app.exit(1)

    QTimer.singleShot(45000, lambda: app.exit(1))
    QTimer.singleShot(0, lambda: window.get(RAW + quote(path, safe="/"), MAX_IMAGE, "probe", received))
    return app.exec()


if __name__ == "__main__":
    check = "--smoke-test" in sys.argv
    live = "--live-test" in sys.argv
    app = QApplication(sys.argv[:1])
    app.setApplicationName("AllWallpeper")
    app.setApplicationVersion("1.1.0")
    app.setStyle("Fusion")
    win = Gallery(offline=check or live)
    win.show()
    if check:
        sys.exit(smoke_test(app, win))
    if live:
        sys.exit(live_test(app, win))
    sys.exit(app.exec())
