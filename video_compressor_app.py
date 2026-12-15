#!/usr/bin/env python3
"""Video Space Saver: a desktop app around compress_mp4.py, for Windows and Linux.

Drop videos or folders onto the window, pick quality and format, press Start.
Each file is re-encoded to H.265 (HEVC) or AV1 by FFmpeg, on the NVIDIA GPU when there is one.

    python video_compressor_app.py [videos or folders ...]
    python video_compressor_app.py --self-test    start up, check FFmpeg, and quit (for CI)

build.py packages this as VideoSpaceSaver.exe and its installer on Windows,
and as an AppImage and a .deb package on Linux.
"""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from urllib.parse import urlencode

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPointF,
    QRectF,
    QSettings,
    Qt,
    QTemporaryDir,
    QThread,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPalette,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QTableView,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import compress_mp4
from encode_job import NO_WINDOW, EncodeJob, MediaInfo, NvencSupport, Progress, detect_nvenc, probe

APP_NAME = "Video Space Saver"
APP_VERSION = "1.1.0"
APP_ID = "kitsorfan.VideoSpaceSaver"  # Windows taskbar grouping
DESKTOP_ID = "video-space-saver"  # Linux .desktop file name, which ties the window to its menu entry and icon
SETTINGS_ORG, SETTINGS_APP = "kitsorfan", "VideoSpaceSaver"
AUTHOR = "Kitsos Orfanopoulos"
AUTHOR_SITE = "www.kitsorfan.com"
REPO_URL = "https://github.com/kitsorfan/VideoSpaceSaver"
TAGLINE = "Make videos smaller. Keep them looking the same."
AUDIO_BITRATE = "192k"

# (label, libx265 CRF, HEVC NVENC CQ, AV1 NVENC CQ, hint). Lower numbers mean better quality and bigger
# files. The NVENC values assume the "uhq" tune. They were calibrated with VMAF on a 1080p phone video:
# each level gives HEVC and AV1 the same quality, and "Balanced" scored about 93.5 against the original.
QUALITY_LEVELS = [
    ("Smallest file", 30, 37, 45, "Visibly softer. Fine for sending in a chat or by email."),
    ("Small", 28, 34, 41, "Much smaller, with slight softening of fine detail."),
    ("Balanced", 25, 30, 37, "Hard to tell from the original in normal viewing."),
    ("High", 23, 27, 33, "For footage you want to edit or archive."),
    ("Near lossless", 20, 23, 28, "Largest files. Hard to tell apart even up close."),
]
DEFAULT_QUALITY = 2

# (label, libx265 preset, libx265 CRF change, NVENC preset, NVENC tune, two-pass, hint).
# The CRF change keeps the quality of each level the same whatever the speed; the "hq" tune
# gets compress_mp4.HQ_TUNE_CQ_OFFSET for the same reason.
SPEED_LEVELS = [
    ("Fast", "medium", -2, "p5", "hq", False, "Quickest, but files come out 20–30% bigger."),
    ("Balanced", "slow", 0, "p5", "uhq", False, "Much smaller files; takes 2–3 times as long as Fast."),
    ("Thorough", "slower", 0, "p7", "uhq", True, "A few percent smaller than Balanced with H.265, and slower."),
]
DEFAULT_SPEED = 1

# (label, value of compress_mp4.py's --codec)
CODECS = [
    ("H.265 (HEVC)", "hevc"),
    ("AV1", "av1"),
]
ENCODER_LABELS = {"hevc_nvenc": "NVIDIA GPU · H.265", "av1_nvenc": "NVIDIA GPU · AV1", "libx265": "CPU · H.265"}

# (label, value of compress_mp4.py's --gpu, tooltip)
ENCODER_MODES = [
    ("Automatic: GPU when available", "auto", "Uses the NVIDIA graphics card when there is one, and the CPU otherwise."),
    ("NVIDIA GPU (NVENC)", "nvenc", "Always the NVIDIA graphics card: by far the fastest."),
    ("CPU (x265)", "off", "Works on any PC, but is many times slower than the graphics card."),
]
FORMATS = [
    ("MP4", "mp4"),
    ("MKV", "mkv"),
]
CODEC_NOTES = {
    "hevc": "H.265 plays on almost any recent phone, TV or PC.",
    "av1": "AV1 is 15–20% smaller than H.265, but older phones and TVs can't play it.",
}
FORMAT_NOTES = {
    "mp4": "MP4 is best for phones and sharing.",
    "mkv": "MKV keeps every audio and subtitle track.",
}
SURROUND_TIPS = {
    "mp4": "Only matters when turning AVI, MKV and similar files into MP4.\n"
    "Off: surround audio is mixed down to stereo, which plays everywhere.",
    "mkv": "MKV always keeps the original audio, surround included.",
}
ADD_FILES_TIP = "Pick one or more videos to compress."
ADD_FOLDER_TIP = "Add every video in a folder and its subfolders."


class Theme:
    bg = "#16171b"
    panel = "#1f2126"
    raised = "#292c33"
    track = "#30343c"
    border = "#353941"
    text = "#e8e9ec"
    muted = "#969ca7"
    disabled = "#5c616b"
    accent = "#4f8cff"
    accent_hover = "#6d9fff"
    stop = "#c94a44"
    stop_hover = "#dc5b55"
    success = "#4cc26b"
    danger = "#f06b6b"
    warning = "#e3b341"


class Status(Enum):
    WAITING = "Waiting"
    ENCODING = "Encoding"
    DONE = "✓ Done"
    SKIPPED = "Skipped"
    FAILED = "✕ Failed"
    STOPPED = "Stopped"


STATUS_COLORS = {
    Status.WAITING: Theme.muted,
    Status.DONE: Theme.success,
    Status.SKIPPED: Theme.muted,
    Status.FAILED: Theme.danger,
    Status.STOPPED: Theme.warning,
}
FINISHED = {Status.DONE, Status.SKIPPED, Status.FAILED}
READY = {Status.WAITING, Status.STOPPED}


@dataclass(eq=False)
class QueueItem:
    path: Path
    base_dir: Path  # the folder the user added, so its subfolders can be mirrored in a custom output folder
    size: int
    info: MediaInfo | None = None
    status: Status = Status.WAITING
    progress: float | None = None
    speed: float | None = None
    output: Path | None = None
    output_size: int | None = None
    encoder: str = ""  # the encoder of the current or last run
    cpu_only: bool = False  # set after the GPU encoder failed on this video
    detail: str = ""
    error: str = ""


@dataclass(frozen=True)
class JobSettings:
    encoder: str  # "hevc_nvenc", "av1_nvenc" or "libx265"
    crf: int  # also used when a video falls back from the GPU to the CPU
    cpu_preset: str
    nvenc_cq: int
    nvenc_preset: str
    nvenc_tune: str
    nvenc_multipass: bool
    container: str
    output_dir: Path | None  # None: next to each original
    overwrite: bool
    keep_surround: bool


# ---------------------------------------------------------------- helpers


def human_size(num: float) -> str:
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if num < 1024 or unit == "TB":
            if unit == "bytes":
                return f"{num:.0f} bytes"
            digits = 0 if num >= 100 else 1 if num >= 10 else 2
            return f"{num:.{digits}f} {unit}"
        num /= 1024
    return ""


def human_duration(seconds: float) -> str:
    total = round(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def human_elapsed(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f} s"
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min"


def human_eta(seconds: float) -> str:
    if seconds < 60:
        return "less than a minute left"
    return f"about {human_elapsed(seconds)} left"


def resolution_label(info: MediaInfo) -> str:
    if not info.width or not info.height:
        return ""
    short = min(info.width, info.height)
    return "4K" if short >= 2160 else f"{short}p"


def path_key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


def show_in_explorer(path: Path) -> None:
    if sys.platform == "win32":
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def open_file(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def remove_quietly(path: Path | None) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def keep_awake(on: bool) -> None:
    """Stop Windows from going to sleep in the middle of an encode."""
    if sys.platform != "win32":
        return
    es_continuous, es_system_required = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(es_continuous | (es_system_required if on else 0))


def progress_label(item: QueueItem) -> str:
    if item.progress is None:
        return "Encoding…"
    text = f"{item.progress * 100:.0f}%"
    if item.speed:
        text += f"  ·  {item.speed:.1f}×"
    return text


def short_error(error_text: str) -> str:
    lines = [line for line in error_text.splitlines() if line.strip()]
    if not lines:
        return "ffmpeg failed"
    line = lines[-1].strip()
    return line if len(line) <= 70 else line[:67] + "…"


# ---------------------------------------------------------------- icon


def render_icon(size: int) -> QImage:
    """The app icon: a play symbol squeezed between two chevrons, on a blue-violet tile."""
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    s = float(size)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    margin = s * 0.06
    tile = QRectF(margin, margin, s - 2 * margin, s - 2 * margin)
    gradient = QLinearGradient(tile.topLeft(), tile.bottomRight())
    gradient.setColorAt(0.0, QColor("#4f8cff"))
    gradient.setColorAt(1.0, QColor("#8b5cf6"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(tile, s * 0.23, s * 0.23)

    white = QColor("white")
    outline = QPen(white, max(1.0, s * 0.035))
    outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(outline)
    painter.setBrush(white)
    painter.drawPolygon(QPolygonF([QPointF(s * 0.39, s * 0.32), QPointF(s * 0.39, s * 0.68), QPointF(s * 0.66, s * 0.50)]))

    if size >= 32:
        chevron = QPen(QColor(255, 255, 255, 220), s * 0.055)
        chevron.setCapStyle(Qt.PenCapStyle.RoundCap)
        chevron.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(chevron)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(QPolygonF([QPointF(s * 0.17, s * 0.39), QPointF(s * 0.27, s * 0.50), QPointF(s * 0.17, s * 0.61)]))
        painter.drawPolyline(QPolygonF([QPointF(s * 0.83, s * 0.39), QPointF(s * 0.73, s * 0.50), QPointF(s * 0.83, s * 0.61)]))
    painter.end()
    return image


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(render_icon(size)))
    return icon


# ---------------------------------------------------------------- theme

_style_images_dir: QTemporaryDir | None = None  # must outlive the stylesheet that points into it


def _write_style_images(folder: Path) -> dict[str, str]:
    """Write the few images the stylesheet needs; Qt style sheets can only draw images from files."""

    def canvas(size: int) -> tuple[QImage, QPainter]:
        image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        return image, painter

    def stroke(color: str, width: float, points: list[tuple[float, float]], scale: int) -> QImage:
        image, painter = canvas(12 * scale)
        pen = QPen(QColor(color), width * scale)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline(QPolygonF([QPointF(x * scale, y * scale) for x, y in points]))
        painter.end()
        return image

    chevron = [(2.5, 4.5), (6.0, 8.0), (9.5, 4.5)]
    tick = [(2.5, 6.5), (5.0, 9.0), (9.5, 3.5)]
    recipes = {
        "arrow": (Theme.muted, 1.6, chevron),
        "arrow_disabled": (Theme.disabled, 1.6, chevron),
        "check": ("#ffffff", 1.9, tick),
    }
    paths = {}
    for name, (color, width, points) in recipes.items():
        stroke(color, width, points, 1).save(str(folder / f"{name}.png"))
        stroke(color, width, points, 2).save(str(folder / f"{name}@2x.png"))  # picked up on high-DPI screens
        paths[name] = (folder / f"{name}.png").as_posix()
    return paths


def apply_theme(app: QApplication) -> None:
    global _style_images_dir
    app.setStyle("Fusion")
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: Theme.bg,
        QPalette.ColorRole.WindowText: Theme.text,
        QPalette.ColorRole.Base: Theme.raised,
        QPalette.ColorRole.AlternateBase: Theme.panel,
        QPalette.ColorRole.ToolTipBase: Theme.raised,
        QPalette.ColorRole.ToolTipText: Theme.text,
        QPalette.ColorRole.Text: Theme.text,
        QPalette.ColorRole.Button: Theme.raised,
        QPalette.ColorRole.ButtonText: Theme.text,
        QPalette.ColorRole.Highlight: Theme.accent,
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.PlaceholderText: Theme.muted,
        QPalette.ColorRole.Link: Theme.accent,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(Theme.disabled))
    app.setPalette(palette)
    if sys.platform == "win32":
        app.setFont(QFont("Segoe UI", 10))
    _style_images_dir = QTemporaryDir()
    images = _write_style_images(Path(_style_images_dir.path()))
    app.setStyleSheet(STYLESHEET + STYLESHEET_IMAGES.format(**images))


T = Theme
STYLESHEET_IMAGES = """
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 28px; border: none; }}
QComboBox::down-arrow {{ image: url({arrow}); width: 12px; height: 12px; }}
QComboBox::down-arrow:disabled {{ image: url({arrow_disabled}); }}
QCheckBox::indicator:checked {{ image: url({check}); }}
"""
STYLESHEET = f"""
QMainWindow, QWidget#central {{ background: {T.bg}; }}
QFrame#card {{ background: {T.panel}; border: 1px solid {T.border}; border-radius: 12px; }}
QFrame#card[active="true"] {{ border: 1px solid {T.accent}; }}
QLabel {{ background: transparent; }}
QScrollArea#settingsScroll, QScrollArea#settingsScroll > QWidget, QWidget#settingsBody {{ background: transparent; }}
QLabel#cardTitle {{ font-size: 13pt; font-weight: 600; }}
QLabel#fieldLabel {{ color: {T.muted}; font-weight: 600; }}
QLabel#fieldLabel:disabled, QLabel#hint:disabled {{ color: {T.disabled}; }}
QLabel#hint, QLabel#count {{ color: {T.muted}; font-size: 9pt; }}
QLabel#valueLabel {{ color: {T.accent}; font-weight: 600; }}
QLabel#valueLabel:disabled {{ color: {T.disabled}; }}
QLabel#statusTitle {{ font-size: 11pt; font-weight: 600; }}
QLabel#dropTitle {{ font-size: 16pt; font-weight: 600; }}
QLabel#aboutTitle {{ font-size: 18pt; font-weight: 700; }}
QTextBrowser {{ background: {T.panel}; border: 1px solid {T.border}; border-radius: 8px; padding: 6px 8px; }}

QPushButton {{
    background: {T.raised}; border: 1px solid {T.border}; border-radius: 7px; padding: 6px 14px;
}}
QPushButton:hover {{ background: #323640; border-color: #464b56; }}
QPushButton:pressed {{ background: #262930; }}
QPushButton:disabled {{ color: {T.disabled}; background: #22252a; border-color: #2c2f35; }}
QPushButton#primary {{
    background: {T.accent}; border: none; color: white; font-size: 11pt; font-weight: 600;
    padding: 10px 30px; border-radius: 9px;
}}
QPushButton#primary:hover {{ background: {T.accent_hover}; }}
QPushButton#primary[running="true"] {{ background: {T.stop}; }}
QPushButton#primary[running="true"]:hover {{ background: {T.stop_hover}; }}
QPushButton#primary:disabled {{ background: #2b3550; color: #8892a6; }}

QComboBox, QLineEdit {{
    background: {T.raised}; border: 1px solid {T.border}; border-radius: 7px; padding: 6px 10px;
}}
QComboBox:hover, QLineEdit:hover {{ border-color: #4a4f5a; }}
QComboBox:focus, QLineEdit:focus {{ border-color: {T.accent}; }}
QComboBox:disabled, QLineEdit:disabled {{ color: {T.disabled}; background: #22252a; border-color: #2c2f35; }}
QComboBox QAbstractItemView {{
    background: {T.raised}; border: 1px solid {T.border}; padding: 4px; outline: 0;
    selection-background-color: {T.accent}; selection-color: white;
}}

QTableView {{
    background: transparent; border: none; outline: 0;
    selection-background-color: rgba(79, 140, 255, 0.20); selection-color: {T.text};
}}
QTableView::item {{ padding: 0 8px; border-bottom: 1px solid #2a2d33; }}
QHeaderView::section {{
    background: transparent; color: {T.muted}; border: none; border-bottom: 1px solid {T.border};
    padding: 6px 8px; font-weight: 600;
}}
QTableCornerButton::section {{ background: transparent; border: none; }}

QProgressBar {{ background: {T.track}; border: none; border-radius: 4px; }}
QProgressBar::chunk {{ background: {T.accent}; border-radius: 4px; }}

QSlider::groove:horizontal {{ height: 6px; background: {T.track}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {T.accent}; border-radius: 3px; }}
QSlider::sub-page:horizontal:disabled {{ background: {T.disabled}; }}
QSlider::handle:horizontal {{ background: white; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; }}
QSlider::handle:horizontal:disabled {{ background: {T.disabled}; }}

QCheckBox, QRadioButton {{ spacing: 9px; background: transparent; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {T.disabled}; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px; height: 16px; border: 1px solid #5a616d; background: {T.raised};
}}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {T.accent}; }}
QCheckBox::indicator:checked {{ background: {T.accent}; border-color: {T.accent}; }}
QRadioButton::indicator:checked {{
    border-color: {T.accent};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                                stop:0 white, stop:0.36 white, stop:0.46 {T.accent}, stop:1 {T.accent});
}}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ border-color: #3a3e46; background: #22252a; }}
QCheckBox::indicator:checked:disabled {{ background: {T.disabled}; border-color: {T.disabled}; }}
QRadioButton::indicator:checked:disabled {{
    border-color: {T.disabled};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                                stop:0 #9aa0aa, stop:0.36 #9aa0aa, stop:0.46 {T.disabled}, stop:1 {T.disabled});
}}

QFrame#dropZone {{ border: 2px dashed #3b4049; border-radius: 12px; background: #1b1d21; }}
QFrame#dropZone[active="true"] {{ border-color: {T.accent}; background: #1d2433; }}

QMenu {{ background: {T.raised}; border: 1px solid {T.border}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 5px; }}
QMenu::item:selected {{ background: {T.accent}; color: white; }}
QMenu::item:disabled {{ color: {T.disabled}; }}
QMenu::separator {{ height: 1px; background: {T.border}; margin: 4px 6px; }}
QToolTip {{ background: {T.raised}; color: {T.text}; border: 1px solid {T.border}; padding: 6px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #3a3e47; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #4a4f5a; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #3a3e47; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: #4a4f5a; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: none; }}
"""


# ---------------------------------------------------------------- queue model


class QueueModel(QAbstractTableModel):
    COLUMNS = ("File", "Video", "Size", "Status", "Result")
    COLUMN_TIPS = (
        "The original video. Hover over a name to see where it is.",
        "Length and resolution.",
        "Size of the original.",
        "Hover over a failed video to see what went wrong.",
        "Size of the compressed copy, and how it compares with the original.",
    )
    STATUS_COLUMN = 3
    RESULT_COLUMN = 4

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.items: list[QueueItem] = []

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.COLUMNS[section]
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.ToolTipRole:
            return self.COLUMN_TIPS[section]
        return None

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        item = self.items[index.row()]
        column = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return self._display(item, column)
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._tooltip(item, column)
        if role == Qt.ItemDataRole.ForegroundRole and column in (self.STATUS_COLUMN, self.RESULT_COLUMN):
            if item.status is Status.DONE and item.output_size is not None and item.output_size > item.size:
                return QColor(Theme.warning)
            color = STATUS_COLORS.get(item.status)
            return QColor(color) if color else None
        if role == Qt.ItemDataRole.UserRole:
            return item
        return None

    def _display(self, item: QueueItem, column: int) -> str:
        if column == 0:
            return item.path.name
        if column == 1:
            if item.info is None:
                return "…"
            parts = [human_duration(item.info.duration) if item.info.duration else "", resolution_label(item.info)]
            return "  ·  ".join(p for p in parts if p) or "–"
        if column == 2:
            return human_size(item.size)
        if column == self.STATUS_COLUMN:
            return progress_label(item) if item.status is Status.ENCODING else item.status.value
        return item.detail

    def _tooltip(self, item: QueueItem, column: int) -> str | None:
        if column == 0:
            return str(item.path)
        if column == 1 and item.info and item.info.codec:
            return f"{item.info.codec}, {item.info.width} × {item.info.height}"
        if column in (self.STATUS_COLUMN, self.RESULT_COLUMN):
            if item.error:
                return item.error
            if item.status is Status.DONE and item.output and item.output_size is not None and item.output_size > item.size:
                return f"{item.output}\n\nThis copy is bigger than the original. Try a lower quality, or keep the original."
            if item.output:
                return str(item.output)
        return None

    def add(self, entries: list[tuple[Path, Path]]) -> list[QueueItem]:
        known = {path_key(item.path) for item in self.items}
        new: list[QueueItem] = []
        for path, base_dir in entries:
            key = path_key(path)
            if key in known:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            known.add(key)
            new.append(QueueItem(path=path, base_dir=base_dir, size=size))
        if new:
            first = len(self.items)
            self.beginInsertRows(QModelIndex(), first, first + len(new) - 1)
            self.items.extend(new)
            self.endInsertRows()
        return new

    def remove(self, doomed: list[QueueItem]) -> None:
        rows = sorted((self.items.index(item) for item in doomed if item in self.items), reverse=True)
        for row in rows:
            self.beginRemoveRows(QModelIndex(), row, row)
            del self.items[row]
            self.endRemoveRows()

    def refresh(self, item: QueueItem) -> None:
        for row, candidate in enumerate(self.items):
            if candidate is item:
                self.dataChanged.emit(self.index(row, 0), self.index(row, len(self.COLUMNS) - 1))
                return


class StatusDelegate(QStyledItemDelegate):
    """Draws a progress bar in the Status cell of the video being encoded."""

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        item: QueueItem | None = index.data(Qt.ItemDataRole.UserRole)
        if item is None or item.status is not Status.ENCODING:
            super().paint(painter, option, index)
            return
        style = option.widget.style() if option.widget else QApplication.style()
        style.drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter, option.widget)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bar = QRectF(option.rect).adjusted(6, 8, -8, -8)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(Theme.track))
        painter.drawRoundedRect(bar, 5, 5)
        if item.progress:
            filled = QRectF(bar)
            filled.setWidth(max(bar.height(), bar.width() * item.progress))
            painter.setBrush(QColor(Theme.accent))
            painter.drawRoundedRect(filled, 5, 5)
        painter.setPen(QColor("white"))
        painter.drawText(bar, Qt.AlignmentFlag.AlignCenter, progress_label(item))
        painter.restore()


class ElideRightDelegate(QStyledItemDelegate):
    """Cut long result and error texts at the end rather than in the middle like file names."""

    def initStyleOption(self, option, index: QModelIndex) -> None:
        super().initStyleOption(option, index)
        option.textElideMode = Qt.TextElideMode.ElideRight


# ---------------------------------------------------------------- background work


class Bridge(QObject):
    """Carries results from worker threads back to the GUI thread."""

    probed = Signal(object, object)  # QueueItem, MediaInfo
    gpu_checked = Signal(object)  # NvencSupport


class EncodeThread(QThread):
    progressed = Signal(object)  # Progress

    def __init__(self, job: EncodeJob, ffmpeg: str, source: Path) -> None:
        super().__init__()
        self.job = job
        self._ffmpeg = ffmpeg
        self._source = source

    def run(self) -> None:
        if self.job.duration is None:
            self.job.duration = probe(self._ffmpeg, self._source).duration
        self.job.run(self.progressed.emit)


# ---------------------------------------------------------------- widgets


class DropZone(QFrame):
    def __init__(self, on_add_files, on_add_folder) -> None:
        super().__init__(objectName="dropZone")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        icon = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(app_icon().pixmap(88, 88))
        title = QLabel("Drop videos or folders here", objectName="dropTitle", alignment=Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel(
            "MP4, MOV, MKV, AVI, WebM, WMV and more.\n"
            "Each video gets a smaller copy; your originals are never changed.",
            objectName="hint",
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        buttons = QHBoxLayout()
        buttons.addStretch()
        for text, tip, slot in (
            ("Add files…", ADD_FILES_TIP, on_add_files),
            ("Add folder…", ADD_FOLDER_TIP, on_add_folder),
        ):
            button = QPushButton(text)
            button.setToolTip(tip)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        buttons.addStretch()

        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(6)
        layout.addLayout(buttons)


def set_active(widget: QWidget, active: bool) -> None:
    widget.setProperty("active", active)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


# ---------------------------------------------------------------- about


def licenses_folder() -> Path | None:
    """The folder of license texts next to the packaged app, if this is one."""
    if not getattr(sys, "frozen", False):
        return None
    folder = Path(sys.executable).resolve().parent / "licenses"
    return folder if folder.is_dir() else None


def read_license_file(packaged_name: str, source_name: str) -> str | None:
    """A license file from the packaged app (folder or one-file build), or from a source checkout."""
    candidates = [Path(__file__).resolve().parent / source_name]
    if folder := licenses_folder():
        candidates.insert(0, folder / packaged_name)
    if bundle_dir := getattr(sys, "_MEIPASS", None):
        candidates.insert(0, Path(bundle_dir) / "licenses" / packaged_name)
    for path in candidates:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            continue
    return None


def license_markdown() -> str:
    license_text = read_license_file("LICENSE.txt", "LICENSE") or (
        f"{APP_NAME} is under the [MIT License]({REPO_URL}/blob/main/LICENSE)."
    )
    notices = read_license_file("THIRD-PARTY-NOTICES.md", "THIRD-PARTY-NOTICES.md") or (
        f"It uses FFmpeg, Qt and PySide6, each under its own license: "
        f"see [THIRD-PARTY-NOTICES.md]({REPO_URL}/blob/main/THIRD-PARTY-NOTICES.md)."
    )
    # Shrink the notices' headings to fit a small window.
    notices = re.sub(r"^(#+) ", lambda m: "#" * min(6, len(m.group(1)) + 3) + " ", notices, flags=re.MULTILINE)
    return f"{license_text}\n\n---\n\n{notices}"


def install_kind() -> str:
    """How this copy runs, in the words of the bug report form's System list."""
    if not getattr(sys, "frozen", False):
        return "Running from source / pipx"
    if sys.platform == "win32":
        return "Windows 11" if sys.getwindowsversion().build >= 22000 else "Windows 10"
    return "Linux (AppImage)" if os.environ.get("APPIMAGE") else "Linux (.deb)"


def bug_report_url() -> str:
    """GitHub's bug report form, with the version and system already filled in."""
    query = urlencode({"template": "bug_report.yml", "version": APP_VERSION, "system": install_kind()})
    return f"{REPO_URL}/issues/new?{query}"


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_NAME}")
        self.resize(600, 640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(16)
        icon = QLabel()
        icon.setPixmap(app_icon().pixmap(80, 80))
        header.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(QLabel(APP_NAME, objectName="aboutTitle"))
        titles.addWidget(QLabel(f"Version {APP_VERSION}", objectName="hint"))
        titles.addSpacing(4)
        titles.addWidget(QLabel(TAGLINE))
        credit = QLabel(
            f'Made by {AUTHOR}&nbsp; · &nbsp;<a href="https://{AUTHOR_SITE}" '
            f'style="color: {Theme.accent}; text-decoration: none;">{AUTHOR_SITE}</a>'
        )
        credit.setTextFormat(Qt.TextFormat.RichText)
        credit.setOpenExternalLinks(True)
        titles.addWidget(credit)
        header.addLayout(titles, 1)
        layout.addLayout(header)

        layout.addSpacing(6)
        links = QHBoxLayout()
        for text, tip, url in (
            ("Report a bug", "Tell us what went wrong, on GitHub. The version and system are filled in for you.", bug_report_url()),
            ("Source code", "See the code, ask for a feature, or contribute, on GitHub.", REPO_URL),
            ("Latest version", "Open the downloads page, to see if there's a newer version.", f"{REPO_URL}/releases/latest"),
        ):
            button = QPushButton(text)
            button.setToolTip(tip)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, url=url: open_url(url))
            links.addWidget(button)
        links.addStretch()
        layout.addLayout(links)

        layout.addSpacing(8)
        layout.addWidget(QLabel("License", objectName="fieldLabel"))
        layout.addWidget(
            QLabel(
                f"{APP_NAME} is free and open source under the MIT License. "
                "It includes FFmpeg (GPL v3) and Qt (LGPL v3), each under its own license.",
                objectName="hint",
                wordWrap=True,
            )
        )
        text = QTextBrowser()
        text.setOpenLinks(False)  # relative links point into the repository; open every link in the browser
        text.anchorClicked.connect(self._open_link)
        text.setMarkdown(license_markdown())
        layout.addWidget(text, 1)

        buttons = QHBoxLayout()
        if folder := licenses_folder():
            show_folder = QPushButton("Open licenses folder")
            show_folder.setToolTip(f"The full license texts of everything included:\n{folder}")
            show_folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
            buttons.addWidget(show_folder)
        buttons.addStretch()
        close = QPushButton("Close")
        close.setDefault(True)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def _open_link(self, url: QUrl) -> None:
        if url.isRelative():
            url = QUrl(f"{REPO_URL}/blob/main/{url.toString()}")
        QDesktopServices.openUrl(url)


# ---------------------------------------------------------------- main window


class MainWindow(QMainWindow):
    def __init__(self, ffmpeg: str, initial_paths: list[Path]) -> None:
        super().__init__()
        self.ffmpeg = ffmpeg
        self.settings = QSettings(SETTINGS_ORG, SETTINGS_APP)
        self.model = QueueModel(self)
        self.bridge = Bridge(self)
        self.bridge.probed.connect(self._on_probed)
        self.bridge.gpu_checked.connect(self._on_gpu_checked)
        self.pool = ThreadPoolExecutor(max_workers=3)

        self.nvenc: NvencSupport | None = None  # None until the start-up check reports
        self.running = False
        self.stop_requested = False
        self.showing_summary = False
        self.thread: EncodeThread | None = None
        self.current: QueueItem | None = None
        self.batch: list[QueueItem] = []
        self.batch_started = 0.0
        self.job_settings: JobSettings | None = None
        self.claimed_outputs: set[str] = set()
        self.last_output_dir: Path | None = None

        self.setWindowTitle(APP_NAME)
        self.setAcceptDrops(True)
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.resize(min(1200, screen.width() - 40), min(780, screen.height() - 40))
        self.setMinimumHeight(520)  # the minimum width comes from the layout, so buttons never get clipped
        self._build_ui()
        self._load_settings()
        self._refresh()

        self.pool.submit(lambda: self.bridge.gpu_checked.emit(detect_nvenc(self.ffmpeg)))
        if initial_paths:
            self.add_paths(initial_paths)

    # ------------------------------------------------------------ layout

    def _build_ui(self) -> None:
        central = QWidget(objectName="central")
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 16, 18, 10)
        root.setSpacing(14)
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self._build_queue_card(), 1)
        body.addWidget(self._build_settings_card())
        root.addLayout(body, 1)
        bottom = QVBoxLayout()
        bottom.setSpacing(6)
        bottom.addWidget(self._build_bottom_bar())
        bottom.addWidget(self._build_footer())
        root.addLayout(bottom)
        self.setCentralWidget(central)

        start_shortcut = QAction(self)
        start_shortcut.setShortcut(QKeySequence("Ctrl+Return"))
        start_shortcut.triggered.connect(self._toggle_start)
        self.addAction(start_shortcut)
        about_shortcut = QAction(self)
        about_shortcut.setShortcut(QKeySequence(QKeySequence.StandardKey.HelpContents))
        about_shortcut.triggered.connect(self._show_about)
        self.addAction(about_shortcut)

    def _build_queue_card(self) -> QFrame:
        self.queue_card = QFrame(objectName="card")
        layout = QVBoxLayout(self.queue_card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(QLabel("Queue", objectName="cardTitle"))
        self.queue_count = QLabel(objectName="count")
        header.addWidget(self.queue_count)
        header.addStretch()
        self.btn_add_files = QPushButton("Add files…")
        self.btn_add_folder = QPushButton("Add folder…")
        self.btn_remove = QPushButton("Remove")
        self.btn_clear = QPushButton("Clear completed")
        self.btn_add_files.setToolTip(ADD_FILES_TIP)
        self.btn_add_folder.setToolTip(ADD_FOLDER_TIP)
        self.btn_remove.setToolTip("Take the selected videos out of the queue (Delete key). The files stay on disk.")
        self.btn_clear.setToolTip("Take compressed and skipped videos out of the list. The files stay on disk.")
        self.btn_add_files.clicked.connect(self._choose_files)
        self.btn_add_folder.clicked.connect(self._choose_folder)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear.clicked.connect(self._clear_completed)
        self.queue_buttons = (self.btn_add_files, self.btn_add_folder, self.btn_remove, self.btn_clear)
        for button in self.queue_buttons:
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            header.addWidget(button)
        layout.addLayout(header)

        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setItemDelegateForColumn(QueueModel.STATUS_COLUMN, StatusDelegate(self.table))
        self.table.setItemDelegateForColumn(QueueModel.RESULT_COLUMN, ElideRightDelegate(self.table))
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        header_view = self.table.horizontalHeader()
        header_view.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header_view.setHighlightSections(False)
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        widths = {1: 130, 2: 80, 3: 140, 4: 140}
        for column, width in widths.items():
            header_view.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            self.table.setColumnWidth(column, width)
        self.table.setMinimumWidth(sum(widths.values()) + 180)  # always room for file names
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.doubleClicked.connect(self._on_double_click)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._refresh())
        delete = QAction(self.table)
        delete.setShortcut(QKeySequence(QKeySequence.StandardKey.Delete))
        delete.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        delete.triggered.connect(self._remove_selected)
        self.table.addAction(delete)

        self.drop_zone = DropZone(self._choose_files, self._choose_folder)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.drop_zone)
        self.stack.addWidget(self.table)
        layout.addWidget(self.stack, 1)
        self.table_hint = QLabel(
            "Double-click a video to play it, or to find its compressed copy once it's done. "
            "Right-click for more.",
            objectName="hint",
            wordWrap=True,
        )
        layout.addWidget(self.table_hint)
        return self.queue_card

    def _build_settings_card(self) -> QFrame:
        self.settings_card = QFrame(objectName="card")
        self.settings_card.setFixedWidth(340)
        card_layout = QVBoxLayout(self.settings_card)
        card_layout.setContentsMargins(18, 14, 6, 14)
        card_layout.addWidget(QLabel("Settings", objectName="cardTitle"))

        # The settings scroll on short screens instead of squashing together.
        body = QWidget(objectName="settingsBody")
        scroll = QScrollArea(objectName="settingsScroll")
        scroll.setWidget(body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        card_layout.addWidget(scroll, 1)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 12, 4)
        layout.setSpacing(5)

        def field(label: str, value: QLabel | None = None) -> None:
            layout.addSpacing(8)
            row = QHBoxLayout()
            row.addWidget(QLabel(label, objectName="fieldLabel"))
            row.addStretch()
            if value is not None:
                row.addWidget(value)
            layout.addLayout(row)

        field("Encoder")
        tip_role = Qt.ItemDataRole.ToolTipRole
        self.encoder_combo = QComboBox()
        for label, value, tip in ENCODER_MODES:
            self.encoder_combo.addItem(label, value)
            self.encoder_combo.setItemData(self.encoder_combo.count() - 1, tip, tip_role)
        self.encoder_combo.currentIndexChanged.connect(self._update_encoder_hint)
        self.encoder_hint = QLabel(objectName="hint", wordWrap=True)
        layout.addWidget(self.encoder_combo)
        layout.addWidget(self.encoder_hint)

        self.quality_value = QLabel(objectName="valueLabel")
        field("Quality", self.quality_value)
        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(0, len(QUALITY_LEVELS) - 1)
        self.quality_slider.setPageStep(1)
        self.quality_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quality_slider.valueChanged.connect(self._update_quality_label)
        slider_row = QHBoxLayout()
        slider_row.addWidget(QLabel("Smaller", objectName="hint"))
        slider_row.addWidget(self.quality_slider, 1)
        slider_row.addWidget(QLabel("Better", objectName="hint"))
        self.quality_hint = QLabel(objectName="hint", wordWrap=True)
        layout.addLayout(slider_row)
        layout.addWidget(self.quality_hint)

        field("Speed")
        self.speed_combo = QComboBox()
        for label, *_, hint in SPEED_LEVELS:
            self.speed_combo.addItem(label)
            self.speed_combo.setItemData(self.speed_combo.count() - 1, hint, tip_role)
        self.speed_combo.currentIndexChanged.connect(self._update_speed_hint)
        self.speed_hint = QLabel(objectName="hint", wordWrap=True)
        layout.addWidget(self.speed_combo)
        layout.addWidget(self.speed_hint)

        layout.addSpacing(8)
        codec_format = QGridLayout()
        codec_format.setHorizontalSpacing(10)
        codec_format.setVerticalSpacing(5)
        codec_format.addWidget(QLabel("Codec", objectName="fieldLabel"), 0, 0)
        codec_format.addWidget(QLabel("Format", objectName="fieldLabel"), 0, 1)
        self.codec_combo = QComboBox()
        for label, value in CODECS:
            self.codec_combo.addItem(label, value)
            self.codec_combo.setItemData(self.codec_combo.count() - 1, CODEC_NOTES[value], tip_role)
        self.format_combo = QComboBox()
        for label, value in FORMATS:
            self.format_combo.addItem(label, value)
            self.format_combo.setItemData(self.format_combo.count() - 1, FORMAT_NOTES[value], tip_role)
        codec_format.addWidget(self.codec_combo, 1, 0)
        codec_format.addWidget(self.format_combo, 1, 1)
        codec_format.setColumnStretch(0, 3)
        codec_format.setColumnStretch(1, 2)
        self.codec_hint = QLabel(objectName="hint", wordWrap=True)
        self.codec_combo.currentIndexChanged.connect(self._update_codec_hint)
        self.format_combo.currentIndexChanged.connect(self._update_codec_hint)
        self.format_combo.currentIndexChanged.connect(self._update_output_labels)
        layout.addLayout(codec_format)
        layout.addWidget(self.codec_hint)

        field("Save to")
        self.out_same = QRadioButton()
        self.out_same.setToolTip("Each compressed copy goes in the same folder as its original.")
        self.out_custom = QRadioButton("This folder:")
        self.out_custom.setToolTip("All compressed copies go in one folder of your choice.")
        self.out_edit = QLineEdit(placeholderText="Choose a folder…")
        self.out_edit.setAcceptDrops(False)  # dropped videos go to the queue instead
        self.out_browse = QPushButton("Browse…")
        self.out_browse.setToolTip("Choose the folder to save the compressed videos in.")
        self.out_browse.clicked.connect(self._choose_output_dir)
        self.out_custom.toggled.connect(self._update_output_labels)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self.out_edit, 1)
        folder_row.addWidget(self.out_browse)
        self.output_hint = QLabel(objectName="hint", wordWrap=True)
        layout.addWidget(self.out_same)
        layout.addWidget(self.out_custom)
        layout.addLayout(folder_row)
        layout.addWidget(self.output_hint)

        layout.addSpacing(10)
        self.chk_overwrite = QCheckBox("Replace outputs that already exist")
        self.chk_overwrite.setToolTip(
            "Off: a video whose compressed copy already exists is skipped.\n"
            "On: that copy is made again and replaced."
        )
        self.chk_surround = QCheckBox("Keep 5.1 surround sound")
        layout.addWidget(self.chk_overwrite)
        layout.addWidget(self.chk_surround)
        layout.addStretch()
        return self.settings_card

    def _build_bottom_bar(self) -> QFrame:
        bar = QFrame(objectName="card")
        grid = QGridLayout(bar)
        grid.setContentsMargins(18, 14, 18, 14)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        self.status_title = QLabel(objectName="statusTitle")
        self.status_detail = QLabel(objectName="hint")
        self.overall = QProgressBar()
        self.overall.setRange(0, 1000)
        self.overall.setTextVisible(False)
        self.overall.setFixedHeight(8)
        self.btn_open = QPushButton("Open output folder")
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open.clicked.connect(self._open_output_folder)
        self.btn_start = QPushButton("Start", objectName="primary")
        self.btn_start.setMinimumWidth(150)
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.clicked.connect(self._toggle_start)

        grid.addWidget(self.status_title, 0, 0)
        grid.addWidget(self.status_detail, 1, 0)
        grid.addWidget(self.overall, 2, 0)
        grid.addWidget(self.btn_open, 0, 1, 3, 1, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.btn_start, 0, 2, 3, 1, Qt.AlignmentFlag.AlignVCenter)
        grid.setColumnStretch(0, 1)
        return bar

    def _build_footer(self) -> QLabel:
        about = QLabel(
            f'<a href="#about" style="color: {Theme.accent}; text-decoration: none;">About {APP_NAME}</a>',
            objectName="hint",
            alignment=Qt.AlignmentFlag.AlignRight,
        )
        about.setTextFormat(Qt.TextFormat.RichText)
        about.linkActivated.connect(lambda _: self._show_about())
        about.setToolTip("Version, license, and how to report a bug (F1).")
        return about

    def _show_about(self) -> None:
        AboutDialog(self).exec()

    # ------------------------------------------------------------ settings

    def _load_settings(self) -> None:
        s = self.settings

        def pick(combo: QComboBox, value) -> None:
            index = combo.findData(value)
            if index >= 0:
                combo.setCurrentIndex(index)

        def bounded(key: str, default: int, upper: int) -> int:
            try:
                return min(max(int(s.value(key, default)), 0), upper)
            except (TypeError, ValueError):
                return default

        pick(self.encoder_combo, s.value("encoder", "auto"))
        self.quality_slider.setValue(bounded("quality", DEFAULT_QUALITY, len(QUALITY_LEVELS) - 1))
        self.speed_combo.setCurrentIndex(bounded("speed", DEFAULT_SPEED, len(SPEED_LEVELS) - 1))
        pick(self.codec_combo, s.value("codec", "hevc"))
        pick(self.format_combo, s.value("container", "mp4"))
        output_dir = str(s.value("output_dir", "") or "")
        self.out_edit.setText(output_dir)
        use_custom = s.value("custom_output", False, type=bool) and bool(output_dir)
        (self.out_custom if use_custom else self.out_same).setChecked(True)
        self.chk_overwrite.setChecked(s.value("overwrite", False, type=bool))
        self.chk_surround.setChecked(s.value("keep_surround", False, type=bool))
        geometry = s.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        self._update_quality_label()
        self._update_speed_hint()
        self._update_codec_hint()
        self._update_output_labels()
        self._update_encoder_hint()

    def _save_settings(self) -> None:
        s = self.settings
        s.setValue("encoder", self.encoder_combo.currentData())
        s.setValue("quality", self.quality_slider.value())
        s.setValue("speed", self.speed_combo.currentIndex())
        s.setValue("codec", self.codec_combo.currentData())
        s.setValue("container", self.format_combo.currentData())
        s.setValue("output_dir", self.out_edit.text().strip())
        s.setValue("custom_output", self.out_custom.isChecked())
        s.setValue("overwrite", self.chk_overwrite.isChecked())
        s.setValue("keep_surround", self.chk_surround.isChecked())
        s.setValue("geometry", self.saveGeometry())

    def _update_quality_label(self) -> None:
        label, crf, hevc_cq, av1_cq, hint = QUALITY_LEVELS[self.quality_slider.value()]
        self.quality_value.setText(label)
        self.quality_hint.setText(hint)
        self.quality_slider.setToolTip(f"x265 CRF {crf}  ·  NVENC CQ {hevc_cq} (H.265), {av1_cq} (AV1)")

    def _update_speed_hint(self) -> None:
        self.speed_hint.setText(SPEED_LEVELS[self.speed_combo.currentIndex()][-1])

    def _update_codec_hint(self) -> None:
        codec = self.codec_combo.currentData()
        text = f"{CODEC_NOTES[codec]} {FORMAT_NOTES[self.format_combo.currentData()]}"
        if codec == "av1" and self.encoder_combo.currentData() == "off":
            text = "AV1 needs the NVIDIA GPU: set the encoder to Automatic or NVIDIA GPU."
        self.codec_hint.setText(text)

    def _update_output_labels(self) -> None:
        ext = self.format_combo.currentData() or "mp4"
        self.out_same.setText(f"Next to each original, as name_smaller.{ext}")
        custom = self.out_custom.isChecked()
        self.out_edit.setEnabled(custom)
        self.out_browse.setEnabled(custom)
        self.output_hint.setText(
            "Videos from an added folder keep their subfolders in here."
            if custom
            else "Your original videos are kept as they are."
        )
        self.chk_surround.setEnabled(ext == "mp4")
        self.chk_surround.setToolTip(SURROUND_TIPS[ext])

    def _update_encoder_hint(self) -> None:
        mode = self.encoder_combo.currentData()
        if mode == "off":
            text = "Many times slower than the GPU, for files that are barely smaller."
        elif self.nvenc is None:
            text = "Looking for an NVIDIA GPU…"
        elif not self.nvenc.hevc:
            text = "No NVIDIA GPU found, so the CPU will encode. This is much slower."
        else:
            text = "NVIDIA GPU found, so encoding will be fast."
        self.encoder_hint.setText(text)
        self._update_codec_hint()

    def _on_gpu_checked(self, support: NvencSupport) -> None:
        self.nvenc = support
        if not support.hevc:
            nvenc_item = self.encoder_combo.model().item(1)
            nvenc_item.setEnabled(False)
            nvenc_item.setText("NVIDIA GPU (not available here)")
            nvenc_item.setToolTip("No NVIDIA graphics card that can encode H.265 was found on this PC.")
            if self.encoder_combo.currentData() == "nvenc":
                self.encoder_combo.setCurrentIndex(0)
        if not support.av1:
            av1_item = self.codec_combo.model().item(1)
            av1_item.setEnabled(False)
            av1_item.setText("AV1 (needs an RTX 40 GPU)")
            av1_item.setToolTip("Encoding AV1 needs an NVIDIA RTX 40-series graphics card or newer.")
            if self.codec_combo.currentData() == "av1":
                self.codec_combo.setCurrentIndex(0)
        self._update_encoder_hint()

    def _current_job_settings(self) -> JobSettings | None:
        mode = self.encoder_combo.currentData()
        codec = self.codec_combo.currentData()
        if mode != "off" and self.nvenc is None:
            self._on_gpu_checked(detect_nvenc(self.ffmpeg))  # the start-up check has not reported yet
        nvenc = self.nvenc or NvencSupport()
        if mode == "nvenc" and not nvenc.hevc:
            QMessageBox.warning(self, APP_NAME, "No usable NVIDIA GPU was found. Choose Automatic or CPU.")
            return None
        if codec == "av1" and (mode == "off" or not nvenc.av1):
            QMessageBox.warning(
                self, APP_NAME, "AV1 needs an NVIDIA RTX 40 GPU. Set the encoder to Automatic, or choose H.265."
            )
            return None

        output_dir = None
        if self.out_custom.isChecked():
            text = self.out_edit.text().strip()
            if not text:
                QMessageBox.information(self, APP_NAME, "Choose the folder to save the compressed videos in.")
                self._choose_output_dir()
                text = self.out_edit.text().strip()
                if not text:
                    return None
            output_dir = Path(text)

        _, crf, hevc_cq, av1_cq, _ = QUALITY_LEVELS[self.quality_slider.value()]
        _, cpu_preset, crf_change, nvenc_preset, tune, multipass, _ = SPEED_LEVELS[self.speed_combo.currentIndex()]
        if tune == "uhq" and not nvenc.uhq:
            tune = "hq"  # older GPUs and drivers lack it
        cq = (av1_cq if codec == "av1" else hevc_cq) + (compress_mp4.HQ_TUNE_CQ_OFFSET if tune == "hq" else 0)
        if codec == "av1":
            # Measured: the slower p7 preset and two-pass make AV1 no smaller, only slower.
            nvenc_preset, multipass = "p5", False
        use_gpu = mode != "off" and nvenc.hevc
        return JobSettings(
            encoder=compress_mp4.NVENC_ENCODERS[codec] if use_gpu else "libx265",
            crf=crf + crf_change,
            cpu_preset=cpu_preset,
            nvenc_cq=cq,
            nvenc_preset=nvenc_preset,
            nvenc_tune=tune,
            nvenc_multipass=multipass,
            container=self.format_combo.currentData(),
            output_dir=output_dir,
            overwrite=self.chk_overwrite.isChecked(),
            keep_surround=self.chk_surround.isChecked(),
        )

    # ------------------------------------------------------------ adding and removing

    def add_paths(self, paths: list[Path]) -> None:
        entries: list[tuple[Path, Path]] = []
        for path in paths:
            if path.is_dir():
                for found in sorted(path.rglob("*")):
                    if found.is_file() and found.suffix.lower() in compress_mp4.SUPPORTED_EXTENSIONS:
                        entries.append((found, path))
            elif path.is_file() and path.suffix.lower() in compress_mp4.SUPPORTED_EXTENSIONS:
                entries.append((path, path.parent))

        added = self.model.add(entries)
        for item in added:
            self.pool.submit(self._probe_item, item)
        if self.running:
            self.batch.extend(added)
        self.showing_summary = False
        self._refresh()
        if not added and not self.running:
            if entries:
                self.status_title.setText("Those videos are already in the queue.")
            else:
                self.status_title.setText("No supported videos found in what you added.")
                self.status_detail.setText("Supported: " + ", ".join(sorted(e[1:] for e in compress_mp4.SUPPORTED_EXTENSIONS)))

    def _probe_item(self, item: QueueItem) -> None:
        self.bridge.probed.emit(item, probe(self.ffmpeg, item.path))

    def _on_probed(self, item: QueueItem, info: MediaInfo) -> None:
        item.info = info
        self.model.refresh(item)

    def _choose_files(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in sorted(compress_mp4.SUPPORTED_EXTENSIONS))
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add videos", self.settings.value("last_dir", ""), f"Videos ({patterns});;All files (*)"
        )
        if files:
            self.settings.setValue("last_dir", str(Path(files[0]).parent))
            self.add_paths([Path(f) for f in files])

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Add every video in a folder", self.settings.value("last_dir", ""))
        if folder:
            self.settings.setValue("last_dir", folder)
            self.add_paths([Path(folder)])

    def _choose_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Save compressed videos in", self.out_edit.text())
        if folder:
            self.out_edit.setText(str(Path(folder)))
            self.out_custom.setChecked(True)

    def _selected_items(self) -> list[QueueItem]:
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        return [self.model.items[row] for row in rows]

    def _remove_items(self, items: list[QueueItem]) -> None:
        doomed = [item for item in items if item is not self.current]
        self.model.remove(doomed)
        self.batch = [item for item in self.batch if item not in doomed]
        self.showing_summary = False
        self._refresh()

    def _remove_selected(self) -> None:
        self._remove_items(self._selected_items())

    def _clear_completed(self) -> None:
        self._remove_items([i for i in self.model.items if i.status in (Status.DONE, Status.SKIPPED)])

    def _requeue(self, item: QueueItem) -> None:
        item.status, item.detail, item.error = Status.WAITING, "", ""
        item.output = item.output_size = None
        if self.running and item not in self.batch:
            self.batch.append(item)
        self.model.refresh(item)
        self._refresh()

    # ------------------------------------------------------------ drag and drop

    def dragEnterEvent(self, event) -> None:
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()
            set_active(self.queue_card, True)
            set_active(self.drop_zone, True)

    def dragMoveEvent(self, event) -> None:
        event.acceptProposedAction()

    def dragLeaveEvent(self, event) -> None:
        set_active(self.queue_card, False)
        set_active(self.drop_zone, False)

    def dropEvent(self, event) -> None:
        set_active(self.queue_card, False)
        set_active(self.drop_zone, False)
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        event.acceptProposedAction()
        self.add_paths(paths)

    # ------------------------------------------------------------ table actions

    def _show_context_menu(self, pos) -> None:
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        if not self.table.selectionModel().isRowSelected(index.row(), QModelIndex()):
            self.table.selectRow(index.row())
        item = self.model.items[index.row()]
        menu = QMenu(self)
        if item.status is Status.DONE and item.output and item.output.exists():
            output = item.output
            menu.addAction("Play compressed video", lambda: open_file(output))
            menu.addAction("Show compressed video in folder", lambda: show_in_explorer(output))
            menu.addSeparator()
        menu.addAction("Play original", lambda: open_file(item.path))
        menu.addAction("Show original in folder", lambda: show_in_explorer(item.path))
        if item.status in (Status.FAILED, Status.SKIPPED):
            menu.addSeparator()
            menu.addAction("Try again", lambda: self._requeue(item))
            if item.error:
                menu.addAction("Copy error details", lambda: QApplication.clipboard().setText(item.error))
        menu.addSeparator()
        remove = menu.addAction("Remove from queue", self._remove_selected)
        remove.setEnabled(item is not self.current)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _on_double_click(self, index: QModelIndex) -> None:
        item = self.model.items[index.row()]
        if item.status is Status.DONE and item.output and item.output.exists():
            show_in_explorer(item.output)
        else:
            open_file(item.path)

    def _output_folder(self) -> Path | None:
        if self.out_custom.isChecked() and self.out_edit.text().strip():
            folder = Path(self.out_edit.text().strip())
            return folder if folder.is_dir() else None
        if self.last_output_dir and self.last_output_dir.is_dir():
            return self.last_output_dir
        selected = self._selected_items() if self.model.items else []
        source = (selected or self.model.items or [None])[0]
        return source.path.parent if source else None

    def _open_output_folder(self) -> None:
        folder = self._output_folder()
        if folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ------------------------------------------------------------ encoding

    def _toggle_start(self) -> None:
        if self.running:
            self._request_stop()
        else:
            self._start_batch()

    def _start_batch(self) -> None:
        ready = [item for item in self.model.items if item.status in READY]
        if not ready:
            return
        settings = self._current_job_settings()
        if settings is None:
            return
        for item in ready:
            item.status, item.detail, item.error = Status.WAITING, "", ""
            item.output = item.output_size = None
            self.model.refresh(item)
        self.job_settings = settings
        self.batch = ready
        self.claimed_outputs = set()
        self.batch_started = time.monotonic()
        self.running = True
        self.stop_requested = False
        self.showing_summary = False
        self.overall.setValue(0)
        keep_awake(True)
        self._refresh()
        self._start_next()

    def _output_path_for(self, item: QueueItem, settings: JobSettings) -> Path:
        ext = f".{settings.container}"
        if settings.output_dir is None:
            out = item.path.with_name(f"{item.path.stem}_smaller{ext}")
        else:
            try:
                subfolder = item.path.parent.relative_to(item.base_dir)
            except ValueError:
                subfolder = Path()
            out = settings.output_dir / subfolder / f"{item.path.stem}{ext}"
            if path_key(out) == path_key(item.path):
                out = out.with_name(f"{item.path.stem}_smaller{ext}")
        # Two queued videos (say clip.mov and clip.avi) must never write to the same file.
        candidate, n = out, 2
        while path_key(candidate) in self.claimed_outputs:
            candidate = out.with_name(f"{out.stem} ({n}){ext}")
            n += 1
        return candidate

    def _start_next(self) -> None:
        settings = self.job_settings
        assert settings is not None
        while True:
            if self.stop_requested:
                self._finish_batch()
                return
            item = next((i for i in self.batch if i.status is Status.WAITING), None)
            if item is None:
                self._finish_batch()
                return
            out = self._output_path_for(item, settings)
            item.output = out
            if out.exists() and not settings.overwrite:
                item.status, item.detail = Status.SKIPPED, "Output already exists"
                self.model.refresh(item)
                continue
            try:
                out.parent.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                item.status, item.detail, item.error = Status.FAILED, "Can't create the output folder", str(exc)
                self.model.refresh(item)
                continue
            break

        self.claimed_outputs.add(path_key(out))
        encoder = "libx265" if item.cpu_only else settings.encoder
        cmd = compress_mp4.build_ffmpeg_cmd(
            ffmpeg_bin=self.ffmpeg,
            input_path=item.path,
            output_path=out,
            overwrite=settings.overwrite,
            video_encoder=encoder,
            cpu_preset=settings.cpu_preset,
            crf=settings.crf,
            nvenc_preset=settings.nvenc_preset,
            nvenc_cq=settings.nvenc_cq,
            audio_bitrate=AUDIO_BITRATE,
            keep_surround=settings.keep_surround,
            container=settings.container,
            progress=True,
            nvenc_tune=settings.nvenc_tune,
            nvenc_multipass=settings.nvenc_multipass,
        )
        item.status, item.progress, item.speed, item.error = Status.ENCODING, 0.0, None, ""
        item.encoder = encoder
        item.detail = ""
        if encoder != settings.encoder:
            item.detail = f"On {ENCODER_LABELS[encoder]}: the GPU couldn't encode this video"
        self.current = item
        self.thread = EncodeThread(EncodeJob(cmd, item.info.duration if item.info else None), self.ffmpeg, item.path)
        self.thread.progressed.connect(self._on_progress)
        self.thread.finished.connect(self._on_job_finished)
        self.thread.start()
        self.model.refresh(item)
        self._update_running_status()

    def _on_progress(self, progress: Progress) -> None:
        item = self.current
        if item is None:
            return
        if progress.fraction is not None:
            item.progress = progress.fraction
        item.speed = progress.speed or item.speed
        self.model.refresh(item)
        self._update_running_status()

    def _on_job_finished(self) -> None:
        thread, item = self.thread, self.current
        self.thread = self.current = None
        if thread is None or item is None:
            return
        job = thread.job
        thread.deleteLater()

        if job.cancelled:
            item.status, item.detail = Status.STOPPED, ""
            remove_quietly(item.output)
        elif job.returncode != 0 and item.encoder in compress_mp4.NVENC_ENCODERS.values():
            # Some videos are beyond the GPU encoder (4:2:2 colour, huge frames, ...): redo them on the CPU.
            remove_quietly(item.output)
            if item.output:
                self.claimed_outputs.discard(path_key(item.output))
            item.cpu_only = True
            item.status, item.detail, item.error = Status.WAITING, "GPU couldn't encode this video; CPU is next", job.error_text
        elif job.returncode == 0 and item.output and item.output.exists():
            item.status = Status.DONE
            item.output_size = item.output.stat().st_size
            change = (item.output_size - item.size) / item.size * 100 if item.size else 0.0
            item.detail = f"{human_size(item.output_size)}  ({change:+.0f}%)".replace("-", "−")
            self.last_output_dir = item.output.parent
        else:
            item.status = Status.FAILED
            item.error = job.error_text or f"ffmpeg stopped with exit code {job.returncode}"
            item.detail = short_error(item.error)
            remove_quietly(item.output)
        item.progress = item.speed = None
        self.model.refresh(item)
        self._start_next()

    def _request_stop(self) -> None:
        self.stop_requested = True
        if self.thread is not None:
            self.thread.job.cancel()
        self.btn_start.setText("Stopping…")
        self.btn_start.setEnabled(False)

    def _update_running_status(self) -> None:
        batch = self.batch
        total = sum(i.size for i in batch) or 1
        finished = sum(i.size for i in batch if i.status in FINISHED)
        skipped = sum(i.size for i in batch if i.status is Status.SKIPPED)
        current = self.current
        partial = current.size * (current.progress or 0.0) if current else 0.0
        fraction = min(1.0, (finished + partial) / total)
        self.overall.setValue(round(fraction * 1000))
        self.setWindowTitle(f"{fraction * 100:.0f}%  ·  {APP_NAME}")
        if current is None or self.job_settings is None:
            return

        position = sum(1 for i in batch if i.status is not Status.WAITING)
        self.status_title.setText(f"Compressing {position} of {len(batch)}:  {current.path.name}")
        parts = [ENCODER_LABELS[current.encoder]] if current.encoder in ENCODER_LABELS else []
        if current.speed:
            parts.append(f"{current.speed:.1f}× real time")
        elapsed = time.monotonic() - self.batch_started
        encoded = finished - skipped + partial  # skipped files took no time, so leave them out of the rate
        if elapsed > 8 and encoded > 0:
            parts.append(human_eta((total - finished - partial) * elapsed / encoded))
        self.status_detail.setText("  ·  ".join(parts))

    def _finish_batch(self) -> None:
        stopped = self.stop_requested
        self.running = self.stop_requested = False
        keep_awake(False)
        self.setWindowTitle(APP_NAME)

        done = [i for i in self.batch if i.status is Status.DONE]
        failed = [i for i in self.batch if i.status is Status.FAILED]
        skipped = [i for i in self.batch if i.status is Status.SKIPPED]
        before = sum(i.size for i in done)
        after = sum(i.output_size or 0 for i in done)
        elapsed = time.monotonic() - self.batch_started

        details = []
        if stopped:
            title = "Stopped."
            details.append("The unfinished file was deleted. Press Start to continue with the rest.")
        elif done:
            title = f"Done: {len(done)} video{'s' if len(done) != 1 else ''} compressed"
            if before > after:
                title += f", {human_size(before - after)} saved ({(before - after) / before * 100:.0f}% smaller)"
            details.append(f"Took {human_elapsed(elapsed)}")
        elif failed:
            title = "Compression failed."
        else:
            title = "Nothing to do: every output already exists."
            details.append("Tick “Replace outputs that already exist” to redo them.")
        if failed and not stopped:
            details.append(f"{len(failed)} failed (hover over it to see why)")
        if skipped and (done or failed):
            details.append(f"{len(skipped)} skipped because the output already exists")

        self.status_title.setText(title)
        self.status_detail.setText("  ·  ".join(details))
        if stopped or not done:
            self.overall.setValue(0)
        self.showing_summary = True
        self._refresh()
        QApplication.alert(self)

    # ------------------------------------------------------------ state

    def _refresh(self) -> None:
        items = self.model.items
        ready = [i for i in items if i.status in READY]
        count = len(items)
        self.queue_count.setText(f"{count} video{'s' if count != 1 else ''}" if count else "")
        self.stack.setCurrentWidget(self.table if count else self.drop_zone)
        for button in self.queue_buttons:  # the empty queue shows its own Add buttons
            button.setVisible(bool(count))

        self.settings_card.setEnabled(not self.running)
        self.btn_start.setProperty("running", self.running)
        self.btn_start.style().unpolish(self.btn_start)
        self.btn_start.style().polish(self.btn_start)
        if self.running:
            if not self.stop_requested:
                self.btn_start.setText("Stop")
                self.btn_start.setEnabled(True)
            self.btn_start.setToolTip("Stop compressing (Ctrl+Enter). The unfinished file is deleted.")
        else:
            self.btn_start.setText("Start")
            self.btn_start.setEnabled(bool(ready))
            self.btn_start.setToolTip(
                "Compress every waiting video (Ctrl+Enter)." if ready else "Add videos to the queue first."
            )

        selected = self._selected_items() if count else []
        self.btn_remove.setEnabled(any(item is not self.current for item in selected))
        self.btn_clear.setEnabled(any(i.status in (Status.DONE, Status.SKIPPED) for i in items))
        output_folder = self._output_folder()
        self.btn_open.setEnabled(output_folder is not None)
        self.btn_open.setToolTip(f"Open {output_folder}" if output_folder else "")
        self.table_hint.setVisible(bool(count))

        if not self.running and not self.showing_summary:
            if not count:
                self.status_title.setText("Add some videos to get started.")
                self.status_detail.setText("Drag them onto this window, or use Add files.")
            elif ready:
                total = sum(i.size for i in ready)
                self.status_title.setText(f"{len(ready)} video{'s' if len(ready) != 1 else ''} ready, {human_size(total)} in total.")
                self.status_detail.setText("Press Start when you're ready.")
            else:
                self.status_title.setText("Everything in the queue is finished.")
                self.status_detail.setText("Add more videos, or right-click a file to play or show it.")

    def closeEvent(self, event) -> None:
        if self.running:
            answer = QMessageBox.question(
                self,
                APP_NAME,
                "A video is still being compressed.\n\nStop and quit? The unfinished file will be deleted.",
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.stop_requested = True
            if self.thread is not None:
                self.thread.job.cancel()
                self.thread.wait(15000)
                if self.current is not None:
                    remove_quietly(self.current.output)
            keep_awake(False)
        self._save_settings()
        self.pool.shutdown(wait=False, cancel_futures=True)
        event.accept()


# ---------------------------------------------------------------- entry point


def _show_unexpected_error(exc_type, exc, tb) -> None:
    box = QMessageBox(QMessageBox.Icon.Critical, APP_NAME, f"Something went wrong:\n\n{exc}")
    box.setDetailedText("".join(traceback.format_exception(exc_type, exc, tb)))
    box.exec()


def main() -> int:
    if sys.platform == "win32":
        try:  # own taskbar button and icon, even when started from python.exe
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(SETTINGS_ORG)
    app.setDesktopFileName(DESKTOP_ID)
    apply_theme(app)
    app.setWindowIcon(app_icon())
    sys.excepthook = _show_unexpected_error

    try:
        ffmpeg = compress_mp4.resolve_ffmpeg_binary()
    except SystemExit:
        QMessageBox.critical(None, APP_NAME, "FFmpeg could not be found.\n\nInstall FFmpeg, or run:  pip install imageio-ffmpeg")
        return 2

    if "--self-test" in sys.argv[1:]:
        return self_test(ffmpeg)

    window = MainWindow(ffmpeg, [Path(arg) for arg in sys.argv[1:] if not arg.startswith("-")])
    window.show()
    return app.exec()


def self_test(ffmpeg: str) -> int:
    """Build the main window and the About window, and run the bundled FFmpeg, then quit:
    proves a packaged build works."""
    window = MainWindow(ffmpeg, [])
    AboutDialog(window)
    QApplication.processEvents()
    window.pool.shutdown(wait=True)
    result = subprocess.run([ffmpeg, "-hide_banner", "-version"], capture_output=True, text=True, creationflags=NO_WINDOW)
    first_line = (result.stdout.splitlines() or ["no output"])[0]
    print(f"{APP_NAME} {APP_VERSION}: window OK; FFmpeg at {ffmpeg}: {first_line}", flush=True)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
