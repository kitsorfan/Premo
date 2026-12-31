#!/usr/bin/env python3
"""Premo: a desktop app around compress_mp4.py and photo_files.py, for Windows and Linux.

Drop videos, photos or folders onto the window, pick quality and format, press Start.
Each video is re-encoded to H.265 (HEVC) or AV1 by FFmpeg, on the NVIDIA GPU when there is one.
Each photo becomes a smaller JPEG or AVIF, or a smaller JPEG or PNG with the same pixels.
Every file is saved as a copy or in place of the original.

    python video_compressor_app.py [videos or folders ...]
    python video_compressor_app.py --self-test    start up, check FFmpeg, and quit (for CI)

build.py packages this as Premo.exe and its installer on Windows,
and as an AppImage and a .deb package on Linux.
"""

from __future__ import annotations

import ctypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode

from PySide6.QtCore import (
    QAbstractTableModel,
    QDateTime,
    QEvent,
    QFile,
    QLibraryInfo,
    QLocale,
    QModelIndex,
    QObject,
    QPointF,
    QRectF,
    QSettings,
    QStandardPaths,
    Qt,
    QTemporaryDir,
    QThread,
    QTimer,
    QTranslator,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QBrush,
    QColor,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtNetwork import QSslSocket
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
    QSystemTrayIcon,
    QTableView,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import compress_mp4
import photo_files
import translations
import translations_el
import update_install
import update_signing
import video_files
import encode_job
import samples
from compress_mp4 import HardwareEncoder
from encode_job import NO_WINDOW, EncodeJob, GpuEncoders, MediaInfo, Progress, detect_gpus, probe
from file_history import Fate, History, Record
from photo_files import PhotoJob, PhotoSettings
from translations import LANGUAGES, N_, ntr, number, percent, tr
from update_check import Updates
from update_install import Install, UpdateDownload
from video_files import COMPACT_CODECS, Outcome, Verdict, trash_name

APP_NAME = "Premo"  # called Video Space Saver up to 1.8.0
APP_VERSION = "2.2.0"
APP_ID = "kitsorfan.Premo"  # Windows taskbar grouping
DESKTOP_ID = "premo"  # Linux .desktop file name, which ties the window to its menu entry and icon
# Still under the old name, so that settings carry over from Video Space Saver.
SETTINGS_ORG, SETTINGS_APP = "kitsorfan", "VideoSpaceSaver"
AUTHOR = "Kitsos Orfanopoulos"
AUTHOR_SITE = "www.kitsorfan.com"
REPO_URL = "https://github.com/kitsorfan/Premo"
TAGLINE = N_("Make videos and photos smaller. Keep them looking the same.")
AUDIO_BITRATE = "192k"

# (label, libx265 CRF, HEVC NVENC CQ, AV1 NVENC CQ, hint). Lower numbers mean better quality and bigger
# files. The NVENC values assume the "uhq" tune. They were calibrated with VMAF on a 1080p phone video:
# each level gives HEVC and AV1 the same quality, and "Balanced" scored about 93.5 against the original.
QUALITY_LEVELS = [
    (N_("Smallest file"), 30, 37, 45, N_("Visibly softer. Fine for sending in a chat or by email.")),
    (N_("Small"), 28, 34, 41, N_("Much smaller, with slight softening of fine detail.")),
    (N_("Balanced"), 25, 30, 37, N_("Hard to tell from the original in normal viewing.")),
    (N_("High"), 23, 27, 33, N_("For footage you want to edit or archive.")),
    (N_("Near lossless"), 20, 23, 28, N_("Largest files. Hard to tell apart even up close.")),
]
DEFAULT_QUALITY = 2
# The same levels for Intel and AMD graphics cards, by HardwareEncoder.quality_kind: Intel's ICQ, and the
# constant QP of AMD's, which gave an Intel card the same quality. Each was matched with VMAF to libx265's
# level on a 1080p phone video. At the same quality, their files are bigger than libx265's and NVENC's:
# at "Balanced", ICQ's by about 45% and 10% there, and the QP's by a quarter more.
HW_QUALITY = {
    "icq": (25, 23, 21, 19, 16),
    "qp": (35, 32, 29, 27, 25),
}

# (label, JPEG quality, AVIF quality, hint), on the photos' own slider. JPEG's is adjusted to each
# photo's own quality: see photo_files.jpeg_target_quality. Each level gives JPEG and AVIF about the
# same SSIM, measured on photos saved as phones save them; AVIF files come out about a third smaller.
PHOTO_QUALITY_LEVELS = [
    (N_("Smallest file"), 70, 55, N_("Visibly softer. Fine for sharing in a chat.")),
    (N_("Small"), 78, 62, N_("Much smaller, with slight softening of fine detail.")),
    (N_("Balanced"), 85, 70, N_("Hard to tell from the original in normal viewing.")),
    (N_("High"), 90, 78, N_("For photos you want to print or edit.")),
    (N_("Near lossless"), 94, 86, N_("Largest files. Hard to tell apart even up close.")),
]
DEFAULT_PHOTO_QUALITY = 2

# (label, value of JobSettings.photo_format, note)
PHOTO_FORMATS = [
    ("JPEG", "jpeg", N_("JPEG opens everywhere.")),
    ("AVIF", "avif", N_("AVIF is about a third smaller than JPEG, but needs Windows 11, Android 12, iOS 16 or newer.")),
    (
        N_("JPEG, lossless"),
        "lossless",
        N_("Every pixel stays the same, so JPEGs only get 5–10% smaller. The quality doesn't apply."),
    ),
]
PNG_NOTE = N_("PNGs are always made smaller without changing a pixel.")
PHOTO_ENCODER_LABELS = {"jpeg": "JPEG", "avif": "AVIF", "lossless": N_("lossless JPEG"), "png": N_("lossless PNG")}

# (label, value kept in the settings, kinds of file, tooltip)
KIND_CHOICES = [
    (N_("Videos and photos"), "both", frozenset({"video", "photo"}), N_("Compress every video and photo you add.")),
    (N_("Only videos"), "videos", frozenset({"video"}), N_("Leave photos out of the queue, and alone.")),
    (N_("Only photos"), "photos", frozenset({"photo"}), N_("Leave videos out of the queue, and alone.")),
]
KINDS = {value: kinds for _, value, kinds, _ in KIND_CHOICES}
ALL_EXTENSIONS = compress_mp4.SUPPORTED_EXTENSIONS | photo_files.PHOTO_EXTENSIONS

# (label, libx265 preset, libx265 CRF change, NVENC preset, NVENC tune, two-pass, hint).
# The CRF change keeps the quality of each level the same whatever the speed; the "hq" tune
# gets compress_mp4.HQ_TUNE_CQ_OFFSET for the same reason.
SPEED_LEVELS = [
    (N_("Fast"), "medium", -2, "p5", "hq", False, N_("Quickest, but files come out 20–30% bigger.")),
    (N_("Balanced"), "slow", 0, "p5", "uhq", False, N_("Much smaller files; takes 2–3 times as long as Fast.")),
    (N_("Thorough"), "slower", 0, "p7", "uhq", True, N_("A few percent smaller than Balanced with H.265, and slower.")),
]
DEFAULT_SPEED = 1
# The speed levels' settings for Intel and AMD cards, by api: Quick Sync's preset and AMF's quality.
# Quick Sync's "medium" made files 3% bigger than "slower" at the same quality, 40% sooner.
HW_PRESETS = {"qsv": ("medium", "slower", "veryslow"), "amf": ("balanced", "quality", "quality"), "vaapi": ("", "", "")}

# (label, value of compress_mp4.py's --codec)
CODECS = [
    ("H.265 (HEVC)", "hevc"),
    ("AV1", "av1"),
]
ENCODER_LABELS = {
    "hevc_nvenc": N_("NVIDIA GPU · H.265"),
    "av1_nvenc": N_("NVIDIA GPU · AV1"),
    "hevc_qsv": N_("Intel GPU · H.265"),
    "hevc_amf": N_("AMD GPU · H.265"),
    "hevc_vaapi": N_("GPU (VA-API) · H.265"),
    "libx265": N_("CPU · H.265"),
}

# (label, value of compress_mp4.py's --gpu, tooltip): the graphics cards each system can have
ENCODER_MODES = [
    (
        N_("Automatic: GPU when available"),
        "auto",
        N_("Uses the graphics card when there is one that can encode, NVIDIA's first, and the CPU otherwise."),
    ),
    (N_("NVIDIA GPU (NVENC)"), "nvenc", N_("Always the NVIDIA graphics card: by far the fastest.")),
    *(
        [
            (N_("Intel GPU (Quick Sync)"), "qsv", N_("Always the Intel graphics: fast, but files come out bigger than with an NVIDIA card or the CPU.")),
            (N_("AMD GPU (AMF)"), "amf", N_("Always the AMD graphics card: fast, but files come out bigger than with an NVIDIA card or the CPU.")),
        ]
        if sys.platform == "win32"
        else [
            (
                N_("Intel or AMD GPU (VA-API)"),
                "vaapi",
                N_("Always the Intel or AMD graphics card: fast, but files come out bigger than with an NVIDIA card or the CPU."),
            ),
        ]
    ),
    (N_("CPU (x265)"), "off", N_("Works on any PC, but is many times slower than the graphics card.")),
]
GPU_MODES = [value for _, value, _ in ENCODER_MODES if value not in ("auto", "off")]  # "nvenc", then the others
GPU_FOUND = {
    "nvenc": N_("NVIDIA GPU found, so encoding will be fast."),
    "qsv": N_("Intel GPU found, so encoding will be fast."),
    "amf": N_("AMD GPU found, so encoding will be fast."),
    "vaapi": N_("Graphics card found (VA-API), so encoding will be fast."),
}
GPU_MISSING = {  # the encoder list's words for a card that isn't there
    "nvenc": (N_("NVIDIA GPU (not available here)"), N_("No NVIDIA graphics card that can encode H.265 was found on this PC.")),
    "qsv": (N_("Intel GPU (not available here)"), N_("No Intel graphics that can encode H.265 were found on this PC.")),
    "amf": (N_("AMD GPU (not available here)"), N_("No AMD graphics card that can encode H.265 was found on this PC.")),
    "vaapi": (N_("Intel or AMD GPU (not available here)"), N_("No graphics card that encodes H.265 through VA-API was found on this PC.")),
}
FORMATS = [
    ("MP4", "mp4"),
    ("MKV", "mkv"),
]
CODEC_NOTES = {
    "hevc": N_("H.265 plays on almost any recent phone, TV or PC."),
    "av1": N_("AV1 is 15–20% smaller than H.265, but older phones and TVs can't play it."),
}
FORMAT_NOTES = {
    "mp4": N_("MP4 is best for phones and sharing."),
    "mkv": N_("MKV keeps every audio and subtitle track."),
}
SURROUND_TIPS = {
    "mp4": N_(
        "Only matters when turning AVI, MKV and similar files into MP4.\n"
        "Off: surround audio is mixed down to stereo, which plays everywhere."
    ),
    "mkv": N_("MKV always keeps the original audio, surround included."),
}
ADD_FILES_TIP = N_("Pick one or more videos or photos to compress.")
ADD_FOLDER_TIP = N_("Add every video and photo in a folder and its subfolders.")
RESCAN_TIP = N_(
    "Look in the folders you added again, as if you cleared the queue and added them anew:\n"
    "new files join it, files no longer there leave it, and the rest wait to be compressed again.\n"
    "Files that replaced their originals stay done."
)
REPLACE_TIP = N_(  # with {saving} and {lossless} filled in
    "Each video and photo is swapped for its compressed version, which keeps its name and dates.\n"
    "The compressed version is checked first, and must be at least "
    "{saving} smaller ({lossless} when lossless), or the original stays."
)
TRASH_TIP = N_(  # with {trash} filled in
    "On: you can get an original back from the {trash}. The space is freed when you empty it.\n"
    "Off: originals are deleted for good, which frees the space right away."
)
SKIP_COMPACT_TIP = N_(
    "Videos in H.265 or AV1 are compressed well already: compressing them again saves little\n"
    "and costs some quality. This also means you can run the same folder again later,\n"
    "and only the new videos get compressed."
)
SKIP_DONE_TIP = N_(
    "Premo remembers the files it has compressed, and the ones it couldn't make much smaller.\n"
    "So you can run the same folder again later, and only the new and changed files get compressed.\n"
    "Originals are compressed again if you change the settings they were compressed with."
)
KEEP_AWAKE_TIP = N_(
    "Stops the computer from going to sleep until the queue is finished,\n"
    "so a big batch can run overnight, or for days. The screen can still turn off."
)
LOW_PRIORITY_TIP = N_(
    "Compress at low priority: the programs you use get the processor first, so the computer\n"
    "stays quick to respond. When nothing else needs it, compressing still goes at full speed."
)
PAUSE_TIP = N_("Hold the compressing where it is, to have the computer to yourself for a while.\nNothing is lost: Resume goes on from there.")
RESUME_TIP = N_("Go on compressing from where it was paused.")
ESTIMATE_TIP = N_(
    "Compress a few seconds of some of the videos, and some of the photos, to see how much space\n"
    "Start would save, and how long it would take. Nothing is saved, and the queue stays as it is."
)
PREVIEW_TIP = N_("Compress part of it with the settings as they are, and compare it with the original.")
# (label, value, tooltip): what the computer does once the queue is finished, not kept for next time
FINISH_CHOICES = [
    (N_("Do nothing"), "nothing", N_("Leave the computer as it is.")),
    (N_("Sleep"), "sleep", N_("Put the computer to sleep, after a minute in which you can cancel.")),
    (N_("Shut down"), "shutdown", N_("Shut the computer down, after a minute in which you can cancel.")),
]
FINISH_TIP = N_(
    "What the computer does once the queue is finished, unless you stop it first.\n"
    "For this time only: afterwards, and each time the app opens, it's back to Do nothing."
)
POWER_DELAY = 60  # seconds to cancel in, before the computer goes to sleep or shuts down
AUTO_CHECK_TIP = N_(
    "Once a day, ask GitHub which version is the newest, and show a button\n"
    "at the bottom of the window when there's a newer one. Nothing else is sent."
)
# (label, value kept in the settings, color scheme to ask Qt for, tooltip)
THEME_CHOICES = [
    (N_("System"), "system", Qt.ColorScheme.Unknown, N_("Light or dark, as your system is set, and switches when it does.")),
    (N_("Light"), "light", Qt.ColorScheme.Light, N_("Always light, whatever the system's setting.")),
    (N_("Dark"), "dark", Qt.ColorScheme.Dark, N_("Always dark, whatever the system's setting.")),
]
THEME_SCHEMES = {value: scheme for _, value, scheme, _ in THEME_CHOICES}
DROP_HINTS = {
    False: N_("Each file gets a smaller copy; your originals are never changed."),
    True: N_("Each file is replaced by a smaller version of itself."),
}
# What the empty queue says, and what Start, the status bar and the file windows say,
# for each of KIND_CHOICES' values: whole sentences, as other languages need them.
DROP_TITLES = {
    "both": N_("Drop videos, photos or folders here"),
    "videos": N_("Drop videos or folders here"),
    "photos": N_("Drop photos or folders here"),
}
DROP_FORMATS = {
    "both": N_("MP4, MOV, MKV, AVI, MTS, WebM and more; JPEG and PNG photos. Folders include their subfolders."),
    "videos": N_("MP4, MOV, MKV, AVI, MTS, WebM and more. Folders include their subfolders."),
    "photos": N_("JPEG and PNG photos. Folders include their subfolders."),
}
NONE_NEW = {"both": N_("No new videos or photos."), "videos": N_("No new videos."), "photos": N_("No new photos.")}
NONE_FOUND = {
    "both": N_("No videos or photos found in what you added."),
    "videos": N_("No videos found in what you added."),
    "photos": N_("No photos found in what you added."),
}
ADD_FIRST = {
    "both": N_("Add videos or photos to the queue first."),
    "videos": N_("Add videos to the queue first."),
    "photos": N_("Add photos to the queue first."),
}
GET_STARTED = {
    "both": N_("Add some videos or photos to get started."),
    "videos": N_("Add some videos to get started."),
    "photos": N_("Add some photos to get started."),
}
ADD_MORE = {
    "both": N_("Add more videos or photos, or right-click a file to open or show it."),
    "videos": N_("Add more videos, or right-click a file to open or show it."),
    "photos": N_("Add more photos, or right-click a file to open or show it."),
}
LOOKING = {  # with {folder} filled in
    "both": N_("Looking for videos and photos in {folder}…"),
    "videos": N_("Looking for videos in {folder}…"),
    "photos": N_("Looking for photos in {folder}…"),
}
ADD_FILES_TITLES = {"both": N_("Add videos and photos"), "videos": N_("Add videos"), "photos": N_("Add photos")}
ADD_FOLDER_TITLES = {
    "both": N_("Add every one of the videos and photos in a folder"),
    "videos": N_("Add every one of the videos in a folder"),
    "photos": N_("Add every one of the photos in a folder"),
}
# Only the files of the other kind can be hidden from the queue.
ONLY_NOW = {
    "videos": N_("Only videos are compressed now, and the queue has none."),
    "photos": N_("Only photos are compressed now, and the queue has none."),
}
FOUND_HIDDEN = {  # with {files} filled in
    "videos": N_("Found {files}, but only videos are compressed now."),
    "photos": N_("Found {files}, but only photos are compressed now."),
}


@dataclass(frozen=True)
class Theme:
    """The app's colors. There are two, DARK and LIGHT, and the app follows the system's choice."""

    name: str
    bg: str  # the window
    panel: str  # the cards on it
    raised: str  # buttons and fields
    raised_hover: str
    raised_pressed: str
    popup: str  # menus, tooltips and drop-down lists
    track: str  # the empty part of progress bars and the slider
    border: str
    border_hover: str
    row_line: str  # between the queue's rows
    text: str
    muted: str
    disabled: str  # the text of disabled controls
    disabled_bg: str
    disabled_border: str
    box_border: str  # checkboxes and radio buttons
    box_disabled_border: str
    box_disabled_dot: str  # in a disabled radio button that's on
    accent: str
    accent_hover: str
    link: str
    primary_disabled: str  # the Start button while there's nothing to start
    primary_disabled_text: str
    stop: str
    stop_hover: str
    success: str
    danger: str
    warning: str
    drop_border: str
    drop_bg: str
    drop_active_bg: str
    scroll_handle: str
    scroll_handle_hover: str
    slider_handle_border: str


DARK = Theme(
    name="dark",
    bg="#16171b",
    panel="#1f2126",
    raised="#292c33",
    raised_hover="#323640",
    raised_pressed="#262930",
    popup="#292c33",
    track="#30343c",
    border="#353941",
    border_hover="#4a4f5a",
    row_line="#2a2d33",
    text="#e8e9ec",
    muted="#969ca7",
    disabled="#5c616b",
    disabled_bg="#22252a",
    disabled_border="#2c2f35",
    box_border="#5a616d",
    box_disabled_border="#3a3e46",
    box_disabled_dot="#9aa0aa",
    accent="#ec6518",  # a little deeper than the icon's orange, so white text on it stays readable
    accent_hover="#f47c2c",
    link="#ec6518",
    primary_disabled="#45301f",
    primary_disabled_text="#a8978a",
    stop="#c94a44",
    stop_hover="#dc5b55",
    success="#4cc26b",
    danger="#f06b6b",
    warning="#e3b341",
    drop_border="#3b4049",
    drop_bg="#1b1d21",
    drop_active_bg="#2b211b",
    scroll_handle="#3a3e47",
    scroll_handle_hover="#4a4f5a",
    slider_handle_border="#ffffff",
)
LIGHT = Theme(
    name="light",
    bg="#eef0f3",
    panel="#ffffff",
    raised="#f6f7f9",
    raised_hover="#eceef2",
    raised_pressed="#e2e5ea",
    popup="#ffffff",
    track="#e2e5ea",
    border="#d6dae0",
    border_hover="#b3b9c3",
    row_line="#eceef1",
    text="#1d2026",
    muted="#5f6672",
    disabled="#a3a9b3",
    disabled_bg="#f1f2f4",
    disabled_border="#e2e5e9",
    box_border="#9aa1ac",
    box_disabled_border="#d6dae0",
    box_disabled_dot="#ffffff",
    accent="#c2410c",
    accent_hover="#a8360a",
    link="#b4390a",
    primary_disabled="#f3d3bf",
    primary_disabled_text="#fffaf6",
    stop="#d0453f",
    stop_hover="#b93a35",
    success="#1b7f39",
    danger="#c8312f",
    warning="#9a6700",
    drop_border="#c3c9d2",
    drop_bg="#f7f8fa",
    drop_active_bg="#fff1e8",
    scroll_handle="#c7ccd4",
    scroll_handle_hover="#a9b0bb",
    slider_handle_border="#b3b9c3",
)
_theme = DARK  # the one in use: see Appearance


def theme() -> Theme:
    return _theme


class Status(Enum):
    """Where a file is: the values are its words in the queue, in English."""

    WAITING = N_("Waiting")
    ENCODING = N_("Encoding")
    DONE = N_("✓ Done")
    KEPT = N_("Original kept")
    SKIPPED = N_("Skipped")
    FAILED = N_("✕ Failed")
    STOPPED = N_("Stopped")


STATUS_COLORS = {  # names of Theme colors
    Status.WAITING: "muted",
    Status.DONE: "success",
    Status.KEPT: "muted",
    Status.SKIPPED: "muted",
    Status.FAILED: "danger",
    Status.STOPPED: "warning",
}
FINISHED = {Status.DONE, Status.KEPT, Status.SKIPPED, Status.FAILED}
READY = {Status.WAITING, Status.STOPPED}
CLEARABLE = {Status.DONE, Status.KEPT, Status.SKIPPED}


class Skip(Enum):
    EXISTS = "exists"  # the compressed copy, or a file with the name it would take, is already there
    COMPACT = "compact"  # a video already in H.265 or AV1
    EXTRAS = "extras"  # a photo that holds more than the picture: see photo_files.unsuitable
    UNSUITABLE = "unsuitable"  # a photo the chosen format can't hold
    BEFORE = "before"  # done before, maybe when the app was last open: see JobSettings.repeats


@dataclass(frozen=True)
class SkipReason:
    """Why a file was left as it is, found as its turn came: a few words for the queue, and more for a tooltip."""

    skip: Skip
    detail: str
    note: str


@dataclass(eq=False)
class QueueItem:
    path: Path
    base_dir: Path  # the folder the user added, so its subfolders can be mirrored in a custom output folder
    size: int
    media: str = ""  # "video", "jpeg" or "png", from the name: set on creation
    info: MediaInfo | None = None
    status: Status = Status.WAITING
    progress: float | None = None
    speed: float | None = None
    paused: bool = False  # held where it is, with its batch
    output: Path | None = None
    output_size: int | None = None
    writing: Path | None = None  # the unfinished file the current run writes to
    replaced: bool = False  # the compressed video took the original's place
    skip: Skip | None = None
    encoder: str = ""  # the encoder of the current or last run
    cpu_only: bool = False  # set after the GPU encoder failed on this video
    past: Record | None = None  # what was done with it before, once it's probed
    anyway: bool = False  # Try again was chosen: compress it even if it was done before
    ran_with: JobSettings | None = None  # the settings of its last run
    detail: str = ""
    note: str = ""  # more about the result, for its tooltip
    error: str = ""

    def __post_init__(self) -> None:
        self.media = self.media or photo_files.media_of(self.path)

    @property
    def kind(self) -> str:
        """"video" or "photo"."""
        return "video" if self.media == "video" else "photo"

    @property
    def label(self) -> str:
        """The name to show: with its subfolders, for a video found in an added folder."""
        try:
            return str(self.path.relative_to(self.base_dir))
        except ValueError:
            return self.path.name

    def reset(self) -> None:
        self.status, self.detail, self.note, self.error = Status.WAITING, "", "", ""
        self.output = self.output_size = self.writing = self.skip = None
        self.replaced = False

    def left_alone(self, settings: JobSettings) -> bool:
        """Whether Start would skip this file, by what is known of it so far: for its codec, or as it was done before."""
        if self.kind == "video" and self.info is not None and self.info.codec in settings.skip_codecs:
            return True
        return self.past is not None and not self.anyway and settings.repeats(self.past, self.media)

    def worth_redoing(self, now: JobSettings) -> bool:
        """Whether this finished video would turn out differently with the settings now than in its last run.

        Never for a file that took its original's place, as the original is gone, nor for a kind
        of file these settings leave alone.
        """
        before = self.ran_with
        if self.status not in FINISHED or before is None or now == before or self.replaced:
            return False
        if self.kind not in now.kinds:
            return False
        looks_different = now.look(self.media) != before.look(self.media)
        goes_elsewhere = now.destination(self.media) != before.destination(self.media)
        if self.status is Status.SKIPPED and self.skip is Skip.COMPACT:
            return self.info is None or self.info.codec not in now.skip_codecs
        if self.status is Status.SKIPPED and self.skip is Skip.EXTRAS:
            return False  # no setting changes what it holds
        if self.status is Status.SKIPPED and self.skip is Skip.BEFORE:
            return self.past is None or not now.repeats(self.past, self.media)
        if self.status is Status.SKIPPED and self.skip is Skip.UNSUITABLE:
            return looks_different
        if self.status is Status.SKIPPED:  # its compressed copy, or a file with its name, was there already
            return goes_elsewhere or now.overwrite
        if self.status is Status.DONE:  # its copy is there now
            return goes_elsewhere or (now.overwrite and looks_different)
        return looks_different or goes_elsewhere  # kept, or failed


@dataclass(frozen=True)
class JobSettings:
    encoder: str  # "hevc_nvenc", "av1_nvenc", an Intel or AMD card's (see hardware), or "libx265"
    crf: int  # also used when a video falls back from the GPU to the CPU
    cpu_preset: str
    nvenc_cq: int
    nvenc_preset: str
    nvenc_tune: str
    nvenc_multipass: bool
    container: str
    output_dir: Path | None  # None: next to each original, or in its place
    overwrite: bool
    keep_surround: bool
    replace: bool = False  # put each compressed file in place of its original
    trash: bool = True  # when replacing: move originals to the Recycle Bin, rather than delete them
    skip_codecs: frozenset[str] = frozenset()  # leave videos in these codecs alone
    skip_done: bool = False  # leave files alone that were done before: see repeats
    kinds: frozenset[str] = frozenset({"video", "photo"})  # what to compress: see KIND_CHOICES
    photo_format: str = "jpeg"  # what JPEGs become: "jpeg", "avif" or "lossless"
    jpeg_quality: int = 85
    avif_quality: int = 70
    hardware: HardwareEncoder | None = None  # how the Intel or AMD card encodes, when encoder is its
    hw_quality: int = 0  # its quality: see HW_QUALITY
    hw_preset: str = ""  # its speed: see HW_PRESETS

    def photo_settings(self) -> PhotoSettings:
        return PhotoSettings(self.photo_format, self.jpeg_quality, self.avif_quality)

    def extension(self, media: str) -> str:
        """The extension, without the dot, of the compressed version of a "video", "jpeg" or "png"."""
        return self.container if media == "video" else photo_files.output_extension(media, self.photo_format)

    def min_saving(self, media: str) -> float:
        """How much smaller a compressed file must be to replace its original."""
        if media != "video" and photo_files.is_lossless(media, self.photo_format):
            return video_files.LOSSLESS_MIN_SAVING
        return video_files.MIN_SAVING

    def look(self, media: str = "video") -> tuple:
        """What decides how the compressed version of a "video", "jpeg" or "png" turns out."""
        if media == "png":
            return ("png",)  # always lossless
        if media == "jpeg":
            quality = {"jpeg": self.jpeg_quality, "avif": self.avif_quality}.get(self.photo_format)
            return (self.photo_format, quality)
        return (
            self.encoder,
            self.crf,
            self.cpu_preset,
            self.nvenc_cq,
            self.nvenc_preset,
            self.nvenc_tune,
            self.nvenc_multipass,
            self.container,
            self.keep_surround,
            self.hardware,
            self.hw_quality,
            self.hw_preset,
        )

    def destination(self, media: str = "video") -> tuple:
        """What decides where the compressed version of a "video", "jpeg" or "png" goes."""
        return (self.replace, self.extension(media), self.output_dir)

    def recipe(self, media: str) -> str:
        """The look and destination of a "video", "jpeg" or "png", as text to remember them by."""
        return repr((self.look(media), self.destination(media)))

    def repeats(self, past: Record, media: str) -> bool:
        """Whether to leave a file alone for what was done with it before.

        A file the app made always is, as compressing it again costs quality. An original is when these
        settings would do the same to it again, unless its copy is to be made again and replaced.
        """
        if not self.skip_done:
            return False
        if past.fate is Fate.MADE:
            return True
        return past.recipe == self.recipe(media) and not (past.fate is Fate.COPIED and self.overwrite)

    def estimated_alike(self) -> tuple:
        """What decides how much an estimate says Start saves, and how long it takes: see samples."""
        looks = (self.look("video"), self.look("jpeg"), self.look("png"))
        return (self.kinds, looks, self.replace, self.skip_codecs, self.skip_done)


def video_command(
    ffmpeg: str,
    settings: JobSettings,
    encoder: str,
    source: Path,
    output: Path,
    start: float | None = None,
    seconds: float | None = None,
) -> list[str]:
    """The ffmpeg command that compresses a video, or a sample of it, with these settings.

    encoder is the settings' own, or libx265 for a video the graphics card couldn't encode.
    """
    return compress_mp4.build_ffmpeg_cmd(
        ffmpeg_bin=ffmpeg,
        input_path=source,
        output_path=output,
        overwrite=True,  # an unfinished file can only be left over from an earlier run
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
        hardware=settings.hardware if encoder == settings.encoder else None,
        hw_quality=settings.hw_quality,
        hw_preset=settings.hw_preset,
        start=start,
        seconds=seconds,
    )


# ---------------------------------------------------------------- helpers


SIZE_UNITS = (N_("{size} KB"), N_("{size} MB"), N_("{size} GB"), N_("{size} TB"))


def human_size(num: float) -> str:
    if num < 1024:
        return tr("{size} bytes", size=f"{num:.0f}")
    for unit in SIZE_UNITS:
        num /= 1024
        if num < 1024 or unit == SIZE_UNITS[-1]:
            digits = 0 if num >= 100 else 1 if num >= 10 else 2
            return tr(unit, size=number(num, digits, grouping=False))
    return ""


def human_duration(seconds: float) -> str:
    total = round(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def human_elapsed(seconds: float) -> str:
    if seconds < 60:
        return tr("{seconds} s", seconds=f"{seconds:.0f}")
    minutes = round(seconds / 60)
    if minutes < 60:
        return tr("{minutes} min", minutes=minutes)
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return tr("{hours} h {minutes} min", hours=hours, minutes=minutes)
    days, hours = divmod(hours, 24)
    return tr("{days} d {hours} h", days=days, hours=hours)


def human_eta(seconds: float) -> str:
    if seconds < 60:
        return tr("less than a minute left")
    return tr("about {time} left", time=human_elapsed(seconds))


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


remove_quietly = video_files.remove_quietly


def move_to_trash(path: Path) -> bool:
    result = QFile.moveToTrash(str(path))
    return bool(result[0] if isinstance(result, tuple) else result)  # some PySide6 versions add the new path


def host_environment() -> dict[str, str]:
    """The environment for the system's own programs, without the packaged app's library folder."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)  # saved by PyInstaller's bootloader
        if original is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original
    return env


class SleepBlocker:
    """Keeps the computer from going to sleep while on; the screen can still turn off.

    Windows is asked directly. On Linux, systemd-inhibit holds a lock for as long as a `cat` that
    reads from this app runs: if the app ends in any way, the pipe closes and the lock goes with it.
    """

    def __init__(self) -> None:
        self.on = False
        self._inhibitor: subprocess.Popen | None = None

    @staticmethod
    def available() -> bool:
        return sys.platform == "win32" or shutil.which("systemd-inhibit") is not None

    def set(self, on: bool) -> None:
        if on == self.on:
            return
        self.on = on
        if sys.platform == "win32":
            es_continuous, es_system_required = 0x80000000, 0x00000001
            ctypes.windll.kernel32.SetThreadExecutionState(es_continuous | (es_system_required if on else 0))
        elif on:
            tool = shutil.which("systemd-inhibit")
            if tool:
                try:
                    self._inhibitor = subprocess.Popen(
                        [tool, "--what=sleep", f"--who={APP_NAME}", f"--why={tr('Compressing videos and photos')}", "--mode=block", "cat"],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        env=host_environment(),
                    )
                except OSError:
                    self._inhibitor = None
        elif self._inhibitor is not None:
            inhibitor, self._inhibitor = self._inhibitor, None
            try:
                if inhibitor.stdin:
                    inhibitor.stdin.close()
                inhibitor.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                inhibitor.kill()


def power_actions_available() -> bool:
    """Whether the app can put the computer to sleep and shut it down: on Linux, through systemd."""
    return sys.platform == "win32" or shutil.which("systemctl") is not None


def _windows_sleep() -> str:
    """Put Windows to sleep, as its Start menu does. Returns why it didn't, or ""."""
    from ctypes import wintypes

    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

    class Privilege(ctypes.Structure):  # TOKEN_PRIVILEGES with room for one
        _fields_ = [("PrivilegeCount", wintypes.DWORD), ("Luid", LUID), ("Attributes", wintypes.DWORD)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    advapi32.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    advapi32.LookupPrivilegeValueW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.POINTER(LUID))
    advapi32.AdjustTokenPrivileges.argtypes = (
        wintypes.HANDLE, wintypes.BOOL, ctypes.POINTER(Privilege), wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p
    )
    powrprof.SetSuspendState.argtypes = (wintypes.BOOLEAN, wintypes.BOOLEAN, wintypes.BOOLEAN)
    powrprof.SetSuspendState.restype = wintypes.BOOLEAN

    # Users have the right to shut down and sleep, but it's off until a program turns it on.
    token_adjust_privileges, token_query, se_privilege_enabled = 0x20, 0x8, 0x2
    token = wintypes.HANDLE()
    if advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), token_adjust_privileges | token_query, ctypes.byref(token)):
        try:
            luid = LUID()
            if advapi32.LookupPrivilegeValueW(None, "SeShutdownPrivilege", ctypes.byref(luid)):
                privilege = Privilege(1, luid, se_privilege_enabled)
                advapi32.AdjustTokenPrivileges(token, False, ctypes.byref(privilege), 0, None, None)
        finally:
            kernel32.CloseHandle(token)
    if powrprof.SetSuspendState(False, False, False):  # sleep, not hibernate; let programs object
        return ""
    return ctypes.FormatError(ctypes.get_last_error())


def power_down(action: str) -> str:
    """Put the computer to sleep ("sleep"), or shut it down ("shutdown"). Returns why it didn't, or "".

    Sleeping returns once the computer wakes up again, so call this off the GUI thread.
    """
    try:
        if sys.platform == "win32":
            if action == "sleep":
                return _windows_sleep()
            result = subprocess.run(["shutdown", "/s", "/t", "0"], capture_output=True, text=True, creationflags=NO_WINDOW)
        else:
            tool = shutil.which("systemctl")
            if tool is None:
                return tr("Needs systemctl, which this computer doesn't have.")
            command = [tool, "suspend" if action == "sleep" else "poweroff"]
            result = subprocess.run(command, capture_output=True, text=True, env=host_environment(), timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)
    return "" if result.returncode == 0 else (result.stderr or result.stdout).strip() or str(result.returncode)


def progress_label(item: QueueItem) -> str:
    if item.paused:
        return tr("Paused · {percent}", percent=percent(item.progress)) if item.progress is not None else tr("Paused")
    if item.progress is None:
        return tr("Encoding…")
    text = percent(item.progress)
    if item.speed:
        text += f"  ·  {number(item.speed, 1)}×"
    return text


# How many videos and photos, for count_words: one way of saying it for each adjective it takes.
COUNTED_VIDEOS = {
    "": lambda n: ntr("{n} video", "{n} videos", n),
    "new": lambda n: ntr("{n} new video", "{n} new videos", n),
    "finished": lambda n: ntr("{n} finished video", "{n} finished videos", n),
    "original": lambda n: ntr("{n} original video", "{n} original videos", n),
}
COUNTED_PHOTOS = {
    "": lambda n: ntr("{n} photo", "{n} photos", n),
    "new": lambda n: ntr("{n} new photo", "{n} new photos", n),
    "finished": lambda n: ntr("{n} finished photo", "{n} finished photos", n),
    "original": lambda n: ntr("{n} original photo", "{n} original photos", n),
}


def count_words(videos: int, photos: int, adjective: str = "") -> str:
    """"3 videos and 120 photos", "1 new photo", "0 videos": adjective is one of COUNTED_VIDEOS' keys."""
    if videos and photos:
        return tr(
            "{videos} and {photos}",
            videos=COUNTED_VIDEOS[adjective](videos),
            photos=COUNTED_PHOTOS[adjective](photos),
        )
    return COUNTED_PHOTOS[adjective](photos) if photos else COUNTED_VIDEOS[adjective](videos)


def describe(items, adjective: str = "") -> str:
    """How many videos and photos there are among items, as count_words says it."""
    kinds = Counter(item.kind for item in items)
    return count_words(kinds["video"], kinds["photo"], adjective)


def short_error(error_text: str) -> str:
    lines = [line for line in error_text.splitlines() if line.strip()]
    if not lines:
        return tr("ffmpeg failed")
    line = lines[-1].strip()
    return line if len(line) <= 70 else line[:67] + "…"


# ---------------------------------------------------------------- icon


def _rotate_about(painter: QPainter, x: float, y: float, degrees: float) -> None:
    painter.translate(x, y)
    painter.rotate(degrees)
    painter.translate(-x, -y)


def render_icon(size: int) -> QImage:
    """The app icon: a folder of photos and videos squeezed between two orange chevrons, on a graphite tile.

    Drawn on a 128-unit grid. Below 32 pixels the chevrons go and the folder grows, so it stays clear.
    """
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 128, size / 128)
    orange = QColor("#f97316")

    tile = QRectF(7.68, 7.68, 112.64, 112.64)
    gradient = QLinearGradient(tile.topLeft(), tile.bottomRight())
    gradient.setColorAt(0.0, QColor("#3f3f46"))
    gradient.setColorAt(1.0, QColor("#18181b"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(tile, 29.44, 29.44)

    small = size < 32
    if small:  # no room for the chevrons: a bigger folder instead
        painter.translate(64, 64)
        painter.scale(1.3, 1.3)
        painter.translate(-64, -64)
    white = QColor("white")
    gap = QPen(QBrush(gradient), 3.5)  # the tile's colour around a shape, to part it from the one behind
    gap.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    back = QPainterPath()  # the folder's back, with its tab
    back.moveTo(36, 47)
    back.arcTo(QRectF(36, 42, 10, 10), 180, -90)
    back.lineTo(54, 42)
    back.quadTo(56, 42, 57.5, 43.5)
    back.lineTo(62, 48)
    back.lineTo(87, 48)
    back.arcTo(QRectF(82, 48, 10, 10), 90, -90)
    back.lineTo(92, 87)
    back.arcTo(QRectF(82, 82, 10, 10), 0, -90)
    back.lineTo(41, 92)
    back.arcTo(QRectF(36, 82, 10, 10), -90, -90)
    back.closeSubpath()
    painter.setBrush(QColor(255, 255, 255, 128))
    painter.drawPath(back)

    painter.save()  # a photo, leaning back
    _rotate_about(painter, 55, 51, -8)
    painter.setBrush(white)
    painter.drawRoundedRect(QRectF(42, 36, 27, 31), 4, 4)
    painter.setBrush(orange)
    painter.drawEllipse(QPointF(49.5, 43.5), 3.2, 3.2)
    painter.drawPolygon(QPolygonF([QPointF(45, 61), QPointF(52, 51), QPointF(56.5, 56), QPointF(59.5, 53), QPointF(66, 61)]))
    painter.restore()

    painter.save()  # a video, leaning forward
    _rotate_about(painter, 74, 50, 7)
    painter.setPen(gap)
    painter.setBrush(white)
    painter.drawRoundedRect(QRectF(60, 34, 28, 33), 4, 4)
    play = QPen(orange, 2.5)
    play.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(play)
    painter.setBrush(orange)
    painter.drawPolygon(QPolygonF([QPointF(69, 41.5), QPointF(69, 54.5), QPointF(79, 48)]))
    painter.restore()

    front = QPainterPath()  # the folder's front, which they're tucked into
    front.moveTo(36, 61)
    front.lineTo(92, 61)
    front.lineTo(92, 87)
    front.arcTo(QRectF(82, 82, 10, 10), 0, -90)
    front.lineTo(41, 92)
    front.arcTo(QRectF(36, 82, 10, 10), -90, -90)
    front.closeSubpath()
    painter.setPen(gap)
    painter.setBrush(white)
    painter.drawPath(front)

    if not small:
        chevron = QPen(orange, 7)
        chevron.setCapStyle(Qt.PenCapStyle.RoundCap)
        chevron.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(chevron)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(QPolygonF([QPointF(17, 52), QPointF(27, 64), QPointF(17, 76)]))
        painter.drawPolyline(QPolygonF([QPointF(111, 52), QPointF(101, 64), QPointF(111, 76)]))
    painter.end()
    return image


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(render_icon(size)))
    return icon


# ---------------------------------------------------------------- theme

_appearance: Appearance | None = None


def _write_style_images(folder: Path, t: Theme) -> dict[str, str]:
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
        "arrow": (t.muted, 1.6, chevron),
        "arrow_disabled": (t.disabled, 1.6, chevron),
        "check": ("#ffffff", 1.9, tick),
    }
    paths = {}
    for name, (color, width, points) in recipes.items():
        stroke(color, width, points, 1).save(str(folder / f"{name}.png"))
        stroke(color, width, points, 2).save(str(folder / f"{name}@2x.png"))  # picked up on high-DPI screens
        paths[name] = (folder / f"{name}.png").as_posix()
    return paths


def build_palette(t: Theme) -> QPalette:
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: t.bg,
        QPalette.ColorRole.WindowText: t.text,
        QPalette.ColorRole.Base: t.raised,
        QPalette.ColorRole.AlternateBase: t.panel,
        QPalette.ColorRole.ToolTipBase: t.popup,
        QPalette.ColorRole.ToolTipText: t.text,
        QPalette.ColorRole.Text: t.text,
        QPalette.ColorRole.Button: t.raised,
        QPalette.ColorRole.ButtonText: t.text,
        QPalette.ColorRole.Highlight: t.accent,
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.PlaceholderText: t.muted,
        QPalette.ColorRole.Link: t.link,
        QPalette.ColorRole.Accent: t.accent,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(t.disabled))
    return palette


class Appearance(QObject):
    """Light or dark, as chosen: see THEME_CHOICES. "System" switches as soon as the system does.

    When the system doesn't say, as on some Linux desktops, "System" is dark.
    """

    changed = Signal()  # after a switch: for text that carries its colors, such as links

    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self._app = app
        self._images_dir = QTemporaryDir()  # must outlive the style sheets that point into it
        self._images: dict[str, dict[str, str]] = {}
        self._applied: Theme | None = None
        self.choice = "system"
        hints = app.styleHints()
        self._scheme = hints.colorScheme()  # what Qt reports: the system's, or the one choose() asked it for
        hints.colorSchemeChanged.connect(self._scheme_changed)
        self._apply()

    def choose(self, choice: str) -> None:
        """Use one of THEME_CHOICES, by its value."""
        self.choice = choice
        # Ask Qt too, where it can (as on Windows), so that the title bar matches. Asking it for
        # Unknown, for "System", brings back the system's own: colorSchemeChanged reports it.
        self._app.styleHints().setColorScheme(THEME_SCHEMES[choice])
        self._apply()

    def _scheme_changed(self, scheme: Qt.ColorScheme) -> None:
        self._scheme = scheme
        self._apply()

    def _apply(self) -> None:
        global _theme
        scheme = self._scheme if self.choice == "system" else THEME_SCHEMES[self.choice]
        new = LIGHT if scheme == Qt.ColorScheme.Light else DARK
        if new is self._applied:
            return
        if new.name not in self._images:
            folder = Path(self._images_dir.path()) / new.name
            folder.mkdir(exist_ok=True)
            self._images[new.name] = _write_style_images(folder, new)
        _theme = self._applied = new
        self._app.setPalette(build_palette(new))
        self._app.setStyleSheet(stylesheet(new, self._images[new.name]))
        self.changed.emit()


def apply_theme(app: QApplication) -> Appearance:
    global _appearance
    app.setStyle("Fusion")
    if sys.platform == "win32":
        app.setFont(QFont("Segoe UI", 10))
    if _appearance is None:
        _appearance = Appearance(app)
    return _appearance


def on_theme_change(slot) -> None:
    """Call slot after every switch between dark and light."""
    if _appearance is not None:
        _appearance.changed.connect(slot)


def choose_theme(choice: str) -> None:
    """Use one of THEME_CHOICES, by its value."""
    if _appearance is not None:
        _appearance.choose(choice)


def tint(color: str, alpha: float) -> str:
    c = QColor(color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


def stylesheet(t: Theme, images: dict[str, str]) -> str:
    return f"""
QMainWindow, QWidget#central {{ background: {t.bg}; }}
QFrame#card {{ background: {t.panel}; border: 1px solid {t.border}; border-radius: 12px; }}
QFrame#card[active="true"] {{ border: 1px solid {t.accent}; }}
QLabel {{ background: transparent; }}
QScrollArea#settingsScroll, QScrollArea#settingsScroll > QWidget, QWidget#settingsBody {{ background: transparent; }}
QLabel#cardTitle {{ font-size: 13pt; font-weight: 600; }}
QLabel#sectionTitle {{ font-size: 11pt; font-weight: 600; padding-top: 6px; }}
QLabel#sectionTitle:disabled {{ color: {t.disabled}; }}
QLabel#fieldLabel {{ color: {t.muted}; font-weight: 600; }}
QLabel#fieldLabel:disabled, QLabel#hint:disabled {{ color: {t.disabled}; }}
QLabel#hint, QLabel#count {{ color: {t.muted}; font-size: 9pt; }}
QLabel#hint[error="true"] {{ color: {t.danger}; }}
QLabel#valueLabel {{ color: {t.accent}; font-weight: 600; }}
QLabel#valueLabel:disabled {{ color: {t.disabled}; }}
QLabel#statusTitle {{ font-size: 11pt; font-weight: 600; }}
QLabel#dropTitle {{ font-size: 16pt; font-weight: 600; }}
QLabel#aboutTitle {{ font-size: 18pt; font-weight: 700; }}
QTextBrowser {{ background: {t.panel}; border: 1px solid {t.border}; border-radius: 8px; padding: 6px 8px; }}

QPushButton {{
    background: {t.raised}; border: 1px solid {t.border}; border-radius: 7px; padding: 6px 14px;
}}
QPushButton:hover {{ background: {t.raised_hover}; border-color: {t.border_hover}; }}
QPushButton:pressed {{ background: {t.raised_pressed}; }}
QPushButton:checked {{ background: {tint(t.accent, 0.18)}; border-color: {t.accent}; }}
QPushButton:disabled {{ color: {t.disabled}; background: {t.disabled_bg}; border-color: {t.disabled_border}; }}
QPushButton#primary {{
    background: {t.accent}; border: none; color: white; font-size: 11pt; font-weight: 600;
    padding: 10px 30px; border-radius: 9px;
}}
QPushButton#primary:hover {{ background: {t.accent_hover}; }}
QPushButton#primary[running="true"] {{ background: {t.stop}; }}
QPushButton#primary[running="true"]:hover {{ background: {t.stop_hover}; }}
QPushButton#primary:disabled {{ background: {t.primary_disabled}; color: {t.primary_disabled_text}; }}
QPushButton#updateNotice {{
    background: {tint(t.accent, 0.14)}; border: 1px solid {tint(t.accent, 0.45)}; border-radius: 10px;
    color: {t.accent_hover}; font-size: 9pt; font-weight: 600; padding: 1px 12px;
}}
QPushButton#updateNotice:hover {{ background: {tint(t.accent, 0.26)}; border-color: {t.accent}; }}
QPushButton#footerButton {{
    background: transparent; border: none; color: {t.muted}; font-size: 9pt; padding: 1px 18px 1px 4px;
}}
QPushButton#footerButton:hover, QPushButton#footerButton:open {{ color: {t.text}; }}
QPushButton#footerButton::menu-indicator {{
    image: url({images["arrow"]}); subcontrol-origin: padding; subcontrol-position: center right;
    width: 12px; height: 12px;
}}

QComboBox, QLineEdit {{
    background: {t.raised}; border: 1px solid {t.border}; border-radius: 7px; padding: 6px 10px;
}}
QComboBox:hover, QLineEdit:hover {{ border-color: {t.border_hover}; }}
QComboBox:focus, QLineEdit:focus {{ border-color: {t.accent}; }}
QComboBox:disabled, QLineEdit:disabled {{ color: {t.disabled}; background: {t.disabled_bg}; border-color: {t.disabled_border}; }}
QComboBox QAbstractItemView {{
    background: {t.popup}; border: 1px solid {t.border}; padding: 4px; outline: 0;
    selection-background-color: {t.accent}; selection-color: white;
}}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 28px; border: none; }}
QComboBox::down-arrow {{ image: url({images["arrow"]}); width: 12px; height: 12px; }}
QComboBox::down-arrow:disabled {{ image: url({images["arrow_disabled"]}); }}

QTableView {{
    background: transparent; border: none; outline: 0;
    selection-background-color: {tint(t.accent, 0.20)}; selection-color: {t.text};
}}
QTableView::item {{ padding: 0 8px; border-bottom: 1px solid {t.row_line}; }}
QHeaderView::section {{
    background: transparent; color: {t.muted}; border: none; border-bottom: 1px solid {t.border};
    padding: 6px 8px; font-weight: 600;
}}
QTableCornerButton::section {{ background: transparent; border: none; }}

QProgressBar {{ background: {t.track}; border: none; border-radius: 4px; }}
QProgressBar::chunk {{ background: {t.accent}; border-radius: 4px; }}

QSlider::groove:horizontal {{ height: 6px; background: {t.track}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {t.accent}; border-radius: 3px; }}
QSlider::sub-page:horizontal:disabled {{ background: {t.disabled}; }}
QSlider::handle:horizontal {{
    background: white; border: 1px solid {t.slider_handle_border}; width: 14px; height: 14px; margin: -5px 0;
    border-radius: 8px;
}}
QSlider::handle:horizontal:disabled {{ background: {t.disabled}; border-color: {t.disabled}; }}

QCheckBox, QRadioButton {{ spacing: 9px; background: transparent; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {t.disabled}; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px; height: 16px; border: 1px solid {t.box_border}; background: {t.raised};
}}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {t.accent}; }}
QCheckBox::indicator:checked {{ background: {t.accent}; border-color: {t.accent}; image: url({images["check"]}); }}
QRadioButton::indicator:checked {{
    border-color: {t.accent};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                                stop:0 white, stop:0.36 white, stop:0.46 {t.accent}, stop:1 {t.accent});
}}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
    border-color: {t.box_disabled_border}; background: {t.disabled_bg};
}}
QCheckBox::indicator:checked:disabled {{ background: {t.disabled}; border-color: {t.disabled}; }}
QRadioButton::indicator:checked:disabled {{
    border-color: {t.disabled};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                                stop:0 {t.box_disabled_dot}, stop:0.36 {t.box_disabled_dot},
                                stop:0.46 {t.disabled}, stop:1 {t.disabled});
}}

QFrame#dropZone {{ border: 2px dashed {t.drop_border}; border-radius: 12px; background: {t.drop_bg}; }}
QFrame#dropZone[active="true"] {{ border-color: {t.accent}; background: {t.drop_active_bg}; }}

QMenu {{ background: {t.popup}; border: 1px solid {t.border}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 5px; }}
QMenu::item:selected {{ background: {t.accent}; color: white; }}
QMenu::item:disabled {{ color: {t.disabled}; }}
QMenu::separator {{ height: 1px; background: {t.border}; margin: 4px 6px; }}
QToolTip {{ background: {t.popup}; color: {t.text}; border: 1px solid {t.border}; padding: 6px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.scroll_handle}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {t.scroll_handle_hover}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t.scroll_handle}; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {t.scroll_handle_hover}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: none; }}
"""


# ---------------------------------------------------------------- queue model


class QueueModel(QAbstractTableModel):
    """The queue: every file added, in all_items, and the rows shown, in items: the kinds chosen."""

    COLUMNS = (N_("File"), N_("Details"), N_("Size"), N_("Status"), N_("Result"))
    COLUMN_TIPS = (
        N_("The original file, in its subfolder of the folder you added. Hover over a name to see where it is."),
        N_("Length and resolution of a video; width and height of a photo."),
        N_("Size of the original."),
        N_("Hover over a file that failed or was skipped to see why."),
        N_("Size of the compressed file, and how it compares with the original."),
    )
    STATUS_COLUMN = 3
    RESULT_COLUMN = 4

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.all_items: list[QueueItem] = []
        self.items: list[QueueItem] = []  # the shown ones
        self.kinds: frozenset[str] = frozenset({"video", "photo"})
        self._keys: set[str] = set()
        self._rows: dict[int, int] = {}  # id(item) -> its row, for the shown ones

    def set_kinds(self, kinds: frozenset[str]) -> list[QueueItem]:
        """Show only these kinds of file; returns the ones that weren't shown before."""
        if kinds == self.kinds:
            return []
        before = {id(item) for item in self.items}
        self.beginResetModel()
        self.kinds = kinds
        self.items = [item for item in self.all_items if item.kind in kinds]
        self._index_rows()
        self.endResetModel()
        return [item for item in self.items if id(item) not in before]

    def _index_rows(self) -> None:
        self._rows = {id(item): row for row, item in enumerate(self.items)}

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return tr(self.COLUMNS[section])
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.ToolTipRole:
            return tr(self.COLUMN_TIPS[section])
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
                return QColor(theme().warning)
            color = STATUS_COLORS.get(item.status)
            return QColor(getattr(theme(), color)) if color else None
        if role == Qt.ItemDataRole.UserRole:
            return item
        return None

    def _display(self, item: QueueItem, column: int) -> str:
        if column == 0:
            return item.label
        if column == 1:
            if item.info is None:
                return "…"
            if item.kind == "photo":
                return f"{item.info.width} × {item.info.height}" if item.info.width else "–"
            parts = [human_duration(item.info.duration) if item.info.duration else "", resolution_label(item.info)]
            return "  ·  ".join(p for p in parts if p) or "–"
        if column == 2:
            return human_size(item.size)
        if column == self.STATUS_COLUMN:
            return progress_label(item) if item.status is Status.ENCODING else tr(item.status.value)
        return item.detail

    def _tooltip(self, item: QueueItem, column: int) -> str | None:
        if column == 0:
            return str(item.path)
        if column == 1 and item.info and item.info.codec:
            return f"{item.info.codec.upper() if item.kind == 'photo' else item.info.codec}, {item.info.width} × {item.info.height}"
        if column in (self.STATUS_COLUMN, self.RESULT_COLUMN):
            if item.error:
                return item.error
            lines = []
            if item.output:
                lines.append(tr("Replaced by {path}", path=item.output) if item.replaced else str(item.output))
            if item.note:
                lines.append(item.note)
            if item.status is Status.DONE and item.output_size is not None and item.output_size > item.size:
                lines.append(tr("This copy is bigger than the original. Try a lower quality, or keep the original."))
            return "\n\n".join(lines) or None
        return None

    def add(self, entries: list[tuple[Path, Path, int]]) -> list[QueueItem]:
        """Add (path, folder it was found in, size) entries; returns the ones not already queued,
        shown or not."""
        new: list[QueueItem] = []
        for path, base_dir, size in entries:
            key = path_key(path)
            if key in self._keys:
                continue
            self._keys.add(key)
            new.append(QueueItem(path=path, base_dir=base_dir, size=size))
        self.all_items.extend(new)
        shown = [item for item in new if item.kind in self.kinds]
        if shown:
            first = len(self.items)
            self.beginInsertRows(QModelIndex(), first, first + len(shown) - 1)
            self.items.extend(shown)
            self._rows.update((id(item), first + n) for n, item in enumerate(shown))
            self.endInsertRows()
        return new

    def remove(self, doomed: list[QueueItem]) -> None:
        doomed_ids = {id(item) for item in doomed}
        rows = [row for row, item in enumerate(self.items) if id(item) in doomed_ids]
        if len(rows) <= 50:
            for row in reversed(rows):
                self.beginRemoveRows(QModelIndex(), row, row)
                del self.items[row]
                self.endRemoveRows()
        else:  # one reset is far quicker than removing thousands of rows one by one
            self.beginResetModel()
            self.items = [item for item in self.items if id(item) not in doomed_ids]
            self.endResetModel()
        self.all_items = [item for item in self.all_items if id(item) not in doomed_ids]
        self._index_rows()
        self._keys = {path_key(item.path) for item in self.all_items}

    def refresh(self, item: QueueItem) -> None:
        row = self._rows.get(id(item))
        if row is not None and row < len(self.items) and self.items[row] is item:
            self.dataChanged.emit(self.index(row, 0), self.index(row, len(self.COLUMNS) - 1))

    def refresh_all(self) -> None:
        if self.items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.items) - 1, len(self.COLUMNS) - 1))


class StatusDelegate(QStyledItemDelegate):
    """Draws a progress bar in the Status cell of the video being encoded."""

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        item: QueueItem | None = index.data(Qt.ItemDataRole.UserRole)
        if item is None or item.status is not Status.ENCODING:
            super().paint(painter, option, index)
            return
        style = option.widget.style() if option.widget else QApplication.style()
        style.drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter, option.widget)

        t = theme()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bar = QRectF(option.rect).adjusted(6, 8, -8, -8)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t.track))
        painter.drawRoundedRect(bar, 5, 5)
        filled = QRectF(bar)
        filled.setWidth(max(bar.height(), bar.width() * item.progress) if item.progress else 0.0)
        if item.progress:
            painter.setBrush(QColor(t.accent))
            painter.drawRoundedRect(filled, 5, 5)
        # The text is white where it crosses the filled part, and the theme's text color elsewhere.
        empty = QRectF(bar)
        empty.setLeft(filled.right())
        label = progress_label(item)
        for color, part in ((t.text, empty), ("#ffffff", filled)):
            painter.setClipRect(part)
            painter.setPen(QColor(color))
            painter.drawText(bar, Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()


class ElideRightDelegate(QStyledItemDelegate):
    """Cut long result and error texts at the end rather than in the middle like file names."""

    def initStyleOption(self, option, index: QModelIndex) -> None:
        super().initStyleOption(option, index)
        option.textElideMode = Qt.TextElideMode.ElideRight


# ---------------------------------------------------------------- background work


class Bridge(QObject):
    """Carries results from worker threads back to the GUI thread."""

    probed = Signal(object, object, object)  # QueueItem, MediaInfo, and its Record or None
    gpu_checked = Signal(object)  # GpuEncoders
    jpegtran_checked = Signal(object)  # its path, or None when there's no working jpegtran
    found = Signal(object)  # list of (path, folder added, size)
    scan_finished = Signal(object)  # the folder
    power_failed = Signal(str, str)  # "sleep" or "shutdown", and why it didn't happen


@dataclass
class Rescan:
    """A search of the queue's folders again: the files queued from them, and which of those it has found."""

    rows: dict[str, QueueItem]  # by path_key
    seen: set[str] = field(default_factory=set)
    gone: list[QueueItem] = field(default_factory=list)  # files added on their own that were no longer there
    started: float = field(default_factory=time.monotonic)


@dataclass(frozen=True)
class Placement:
    """Where a finished encode goes: a copy at output, or in place of the original as final."""

    partial: Path  # what ffmpeg writes
    output: Path | None = None
    final: Path | None = None
    trash: bool = True


class Memory:
    """What was done with one file before, to skip it for, and where to note what becomes of it now."""

    def __init__(self, history: History, item: QueueItem, settings: JobSettings) -> None:
        self.past: Record | None = item.past
        self._history = history
        self._settings = settings
        self._source, self._media, self._anyway = item.path, item.media, item.anyway

    def skip_reason(self) -> SkipReason | None:
        """Why to leave the file alone, if it was done before: looked up again, as it may have changed since it was added."""
        past = self.past = self._history.find(self._source)
        if past is None or self._anyway or not self._settings.repeats(past, self._media):
            return None
        date = QLocale().toString(QDateTime.fromSecsSinceEpoch(int(past.finished)).date(), QLocale.FormatType.ShortFormat)
        detail = tr("Done before")
        if past.fate is Fate.MADE:
            what = tr("Premo made this file on {date}. Compressing it again would save little, and could cost quality.", date=date)
        elif past.fate is Fate.COPIED:
            what = tr(
                "Premo compressed this file with these settings on {date}, and saved the copy as {path}.",
                date=date,
                path=past.copy,
            )
        else:
            detail = tr("Saved too little before")
            what = tr(
                "Premo compressed this file with these settings on {date}, but it saved too little, so the original was kept.",
                date=date,
            )
        how = tr("To compress it anyway, right-click it and choose “Try again”, or untick “Skip files done before”.")
        return SkipReason(Skip.BEFORE, detail, f"{what}\n\n{how}")

    def note(self, outcome: Outcome) -> None:
        """Remember what became of the file. One that failed is worth trying again, so that isn't noted."""
        recipe = self._settings.recipe(self._media)
        if outcome.verdict is Verdict.SAVED and outcome.path is not None:
            self._history.remember(outcome.path, Fate.MADE)
            if not self._settings.replace:
                self._history.remember(self._source, Fate.COPIED, recipe, outcome.path)
        elif outcome.verdict is Verdict.KEPT:
            self._history.remember(self._source, Fate.KEPT, recipe)
        self.past = self._history.find(self._source)


class EncodeThread(QThread):
    """Probes a video if need be, encodes it, then checks the result and puts it in place.

    Afterwards, skip says why it wasn't encoded, or outcome what became of the files.
    With neither, the encode failed or was cancelled, and the unfinished file is still there.
    """

    progressed = Signal(object)  # Progress

    def __init__(
        self,
        job: EncodeJob,
        ffmpeg: str,
        source: Path,
        info: MediaInfo | None,
        placement: Placement,
        skip_codecs: frozenset[str],
        memory: Memory,
    ) -> None:
        super().__init__()
        self.job = job
        self.info = info
        self.memory = memory
        self.skip: SkipReason | None = None
        self.outcome: Outcome | None = None
        self._ffmpeg = ffmpeg
        self._source = source
        self._placement = placement
        self._skip_codecs = skip_codecs

    def run(self) -> None:
        if self.info is None:
            self.info = probe(self._ffmpeg, self._source)
        if self.info.codec in self._skip_codecs:
            codec = COMPACT_CODECS[self.info.codec]
            self.skip = SkipReason(
                Skip.COMPACT,
                tr("Already {codec}", codec=codec),
                tr(
                    "This video is already compressed with {codec}. Untick "
                    "“Skip videos already in H.265 or AV1” to compress it anyway.",
                    codec=codec,
                ),
            )
            return
        self.skip = self.memory.skip_reason()
        if self.skip is not None:
            return
        if self.job.duration is None:
            self.job.duration = self.info.duration
        self.job.run(self.progressed.emit)
        if self.job.returncode == 0 and not self.job.cancelled:
            self.outcome = self._put_in_place()
            self.memory.note(self.outcome)

    def _put_in_place(self) -> Outcome:
        place = self._placement
        if place.final is None:
            assert place.output is not None
            return video_files.save_copy(place.partial, place.output)
        return video_files.replace_original(
            original=self._source,
            partial=place.partial,
            final=place.final,
            original_info=self.info or MediaInfo(None, None, None, None),
            copy_info=probe(self._ffmpeg, place.partial),
            trash=move_to_trash if place.trash else None,
        )


class PhotoThread(QThread):
    """Compresses a photo, unless it's better left alone, then puts the result in place.

    The same afterwards as EncodeThread: skip, or outcome, or neither when it failed or was cancelled.
    """

    progressed = Signal(object)  # Progress

    def __init__(
        self, job: PhotoJob, source: Path, info: MediaInfo | None, placement: Placement, min_saving: float, memory: Memory
    ) -> None:
        super().__init__()
        self.job = job
        self.info = info
        self.memory = memory
        self.skip: SkipReason | None = None
        self.outcome: Outcome | None = None
        self._source = source
        self._placement = placement
        self._min_saving = min_saving

    def run(self) -> None:
        if self.info is None:
            self.info = photo_files.probe_photo(self._source)
        self.skip = self.memory.skip_reason()
        if self.skip is not None:
            return
        unsuitable = photo_files.unsuitable(self._source, self.job.settings.format)
        if unsuitable is not None:
            self.skip = SkipReason(Skip.EXTRAS if unsuitable.extras else Skip.UNSUITABLE, unsuitable.detail, unsuitable.note)
            return
        self.job.run(self.progressed.emit)
        if self.job.returncode == 0 and not self.job.cancelled:
            self.outcome = self._put_in_place()
            self.memory.note(self.outcome)

    def _put_in_place(self) -> Outcome:
        place = self._placement
        if place.final is None:
            assert place.output is not None
            return video_files.save_copy(place.partial, place.output, noun="photo")
        return video_files.replace_original(
            original=self._source,
            partial=place.partial,
            final=place.final,
            original_info=None,
            copy_info=None,
            trash=move_to_trash if place.trash else None,
            problem="",  # PhotoJob checked it as it made it
            min_saving=self._min_saving,
            noun="photo",
        )


def scan_folder(folder: Path, found, stop: threading.Event) -> None:
    """Find the videos and photos in folder, passing them to found in batches, so the queue fills as it goes."""
    batch: list[tuple[Path, Path, int]] = []
    last_sent = time.monotonic()
    for path, size in video_files.find_videos(folder, ALL_EXTENSIONS, stop.is_set):
        batch.append((path, folder, size))
        if len(batch) >= 500 or time.monotonic() - last_sent > 0.3:
            found(batch)
            batch, last_sent = [], time.monotonic()
    if batch:
        found(batch)


def remove_folder(folder: Path) -> None:
    """Delete a folder of the app's own temporary files, as far as it can: a player may still hold one open."""
    shutil.rmtree(folder, ignore_errors=True)


def encode_sample(
    ffmpeg: str,
    settings: JobSettings,
    encoder: str,
    source: Path,
    output: Path,
    start: float,
    seconds: float | None,
    length: float | None,
    low_priority: bool,
    started: Callable[[EncodeJob], None],
    on_progress: Callable[[Progress], None] | None = None,
) -> tuple[EncodeJob, str]:
    """Compress a sample of a video; if the graphics card can't, on the CPU. Gives the job, and the encoder used.

    started is called with each job as it starts, so it can be cancelled.
    """
    while True:
        job = EncodeJob(
            video_command(ffmpeg, settings, encoder, source, output, start or None, seconds), seconds or length, low_priority
        )
        started(job)
        job.run(on_progress or (lambda _: None))
        if job.returncode == 0 or job.cancelled or encoder not in compress_mp4.GPU_ENCODERS:
            return job, encoder
        encoder = "libx265"


@dataclass
class PreviewResult:
    """What the preview found: pairs of the same picture, before and after, and the sizes."""

    pairs: list[tuple[QImage, QImage]] = field(default_factory=list)  # original, compressed
    before: int = 0  # the original's size
    after: int | None = None  # the compressed size: worked out for the whole video from its part
    encoder: str = ""  # an ENCODER_LABELS key, or PHOTO_ENCODER_LABELS'
    sample: Path | None = None  # a video's compressed part, to play
    start: float = 0.0  # where in the video that part starts
    seconds: float | None = None  # how long it is
    note: str = ""  # why Start would leave it as it is, if it would
    error: str = ""


def qimage_of(width: int, height: int, pixels: bytes) -> QImage:
    return QImage(pixels, width, height, 3 * width, QImage.Format.Format_RGB888).copy()  # its own copy of the bytes


class PreviewThread(QThread):
    """Compresses part of a video, or a whole photo, with the settings as they are, for PreviewDialog."""

    progressed = Signal(object)  # the share done, or None while it isn't known

    def __init__(
        self, ffmpeg: str, jpegtran: str | None, item: QueueItem, settings: JobSettings, folder: Path, low_priority: bool
    ) -> None:
        super().__init__()
        self.result = PreviewResult()
        self._ffmpeg, self._jpegtran, self._item = ffmpeg, jpegtran, item
        self._settings, self._folder, self._low_priority = settings, folder, low_priority
        self._job: EncodeJob | PhotoJob | None = None
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True
        if self._job is not None:
            self._job.cancel()

    def _started(self, job) -> None:
        self._job = job
        if self._cancelled:
            job.cancel()

    def run(self) -> None:
        try:
            self.result = self._video() if self._item.kind == "video" else self._photo()
        except (OSError, ValueError, MemoryError, subprocess.SubprocessError) as exc:
            self.result = PreviewResult(before=self._item.size, error=str(exc))

    def _video(self) -> PreviewResult:
        item, settings = self._item, self._settings
        info = item.info or probe(self._ffmpeg, item.path)
        result = PreviewResult(before=item.size)
        if info.codec in settings.skip_codecs:
            codec = COMPACT_CODECS[info.codec]
            result.note = tr("Start skips this video, as it's already in {codec}. This is what it would be like anyway.", codec=codec)
        start, seconds = samples.sample_window(info.duration, samples.PREVIEW_SECONDS)
        sample = self._folder / f"part.{settings.container}"
        job, encoder = encode_sample(
            self._ffmpeg,
            settings,
            "libx265" if item.cpu_only else settings.encoder,
            item.path,
            sample,
            start,
            seconds,
            info.duration,
            self._low_priority,
            self._started,
            lambda progress: self.progressed.emit(progress.fraction),
        )
        if job.cancelled:
            return result
        if job.returncode != 0:
            result.error = job.error_text or tr("ffmpeg stopped with exit code {code}", code=job.returncode)
            return result
        result.encoder, result.sample, result.start = encoder, sample, start
        result.seconds = seconds or info.duration
        part = sample.stat().st_size
        result.after = round(part * info.duration / result.seconds) if info.duration and result.seconds else part
        if settings.replace and result.after > item.size * (1 - video_files.MIN_SAVING):
            result.note = tr("Replacing would keep this original: compressing it wouldn't save enough space.")
        self.progressed.emit(None)  # the frames, which take a moment
        for original, compressed in samples.matching_frames(self._ffmpeg, item.path, start, seconds, sample, self._folder):
            pair = QImage(str(original)), QImage(str(compressed))
            if not pair[0].isNull() and not pair[1].isNull():
                result.pairs.append(pair)
        if not result.pairs:
            result.error = tr("The frames to compare couldn't be read.")
        return result

    def _photo(self) -> PreviewResult:
        item, settings = self._item, self._settings
        result = PreviewResult(before=item.size)
        unsuitable = photo_files.unsuitable(item.path, settings.photo_format)
        if unsuitable is not None:
            result.note = unsuitable.note
            return result
        output = self._folder / f"photo.{settings.extension(item.media)}"
        job = PhotoJob(item.path, output, settings.photo_settings(), self._jpegtran, self._low_priority)
        self._started(job)
        job.run(lambda _: None)
        if job.cancelled:
            return result
        if job.returncode != 0:
            result.error = job.error_text
            return result
        result.encoder = "png" if item.media == "png" else settings.photo_format
        result.after = output.stat().st_size
        if settings.replace and result.after > item.size * (1 - settings.min_saving(item.media)):
            result.note = tr("Replacing would keep this original: compressing it wouldn't save enough space.")
        result.pairs.append((qimage_of(*samples.photo_pixels(item.path)), qimage_of(*samples.photo_pixels(output))))
        return result


@dataclass(frozen=True)
class EstimateFile:
    """A file for the estimate to stand for: what it needs of a QueueItem, which only the GUI thread changes."""

    path: Path
    kind: str
    media: str
    size: int
    info: MediaInfo | None
    cpu_only: bool

    @classmethod
    def of(cls, item: QueueItem) -> EstimateFile:
        return cls(item.path, item.kind, item.media, item.size, item.info, item.cpu_only)


class EstimateThread(QThread):
    """Tries the settings on a few of the files, to tell how much space Start saves and how long it takes."""

    progressed = Signal(int, int)  # files tried, of how many

    def __init__(
        self,
        ffmpeg: str,
        jpegtran: str | None,
        files: list[EstimateFile],
        settings: JobSettings,
        folder: Path,
        low_priority: bool,
    ) -> None:
        super().__init__()
        self.settings = settings
        self.folder = folder  # for the samples, which are deleted as they're measured
        self.estimate: samples.Estimate | None = None
        self._ffmpeg, self._jpegtran, self._files = ffmpeg, jpegtran, files
        self._low_priority = low_priority
        self._job: EncodeJob | PhotoJob | None = None
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True
        if self._job is not None:
            self._job.cancel()

    def _started(self, job) -> None:
        self._job = job
        if self.cancelled:
            job.cancel()

    def run(self) -> None:
        settings = self.settings
        files = []
        for file in self._files:  # videos only probed since they were added, or not yet
            if file.kind == "video" and file.info is None:
                file = replace(file, info=probe(self._ffmpeg, file.path))
            if file.kind != "video" or file.info.codec not in settings.skip_codecs:
                files.append(file)
        kinds = [
            ("video", samples.groups([f for f in files if f.kind == "video"], samples.ESTIMATE_VIDEOS, lambda f: f.size), self._video),
            ("photo", samples.groups([f for f in files if f.kind == "photo"], samples.ESTIMATE_PHOTOS, lambda f: f.size), self._photo),
        ]
        total, done = sum(len(grouped) for _, grouped, _ in kinds), 0
        estimate = samples.Estimate()
        self.progressed.emit(0, total)
        for kind, grouped, attempt in kinds:
            tried = []
            for one, group in grouped:
                if self.cancelled:
                    return
                try:
                    result = attempt(one)
                except (OSError, ValueError, MemoryError, subprocess.SubprocessError):
                    result = None
                done += 1
                self.progressed.emit(done, total)
                if result is not None:
                    tried.append((result, [(f.size, f.info.duration if f.info else None) for f in group]))
            rates = samples.rates_from(tried)
            if rates is not None:
                estimate.rates[kind] = rates
                estimate.tried[kind] = len(tried)
        if not self.cancelled:
            self.estimate = estimate

    def _video(self, file: EstimateFile) -> samples.Tried | None:
        settings, info = self.settings, file.info
        if info is None or not info.duration:
            return None
        start, seconds = samples.sample_window(info.duration, samples.ESTIMATE_SECONDS)
        output = self.folder / f"sample.{settings.container}"
        began = time.monotonic()
        job, _ = encode_sample(
            self._ffmpeg,
            settings,
            "libx265" if file.cpu_only else settings.encoder,
            file.path,
            output,
            start,
            seconds,
            info.duration,
            self._low_priority,
            self._started,
        )
        took = time.monotonic() - began
        try:
            if job.returncode != 0 or job.cancelled:
                return None
            part = seconds or info.duration
            speed = job.speed or part / max(took, 0.01)
            after = round(output.stat().st_size * info.duration / part)
        finally:
            remove_quietly(output)
        # Starting ffmpeg and seeking take as long for each file, however long it is.
        overhead = max(0.0, took - part / speed)
        if settings.replace and after > file.size * (1 - video_files.MIN_SAVING):
            after = file.size  # the original would be kept
        return samples.Tried(file.size, after, info.duration / speed + overhead, info.duration)

    def _photo(self, file: EstimateFile) -> samples.Tried | None:
        settings = self.settings
        if photo_files.unsuitable(file.path, settings.photo_format) is not None:
            return samples.Tried(file.size, file.size, 0.0)  # left alone
        output = self.folder / f"sample.{settings.extension(file.media)}"
        job = PhotoJob(file.path, output, settings.photo_settings(), self._jpegtran, self._low_priority)
        self._started(job)
        began = time.monotonic()
        job.run(lambda _: None)
        took = time.monotonic() - began
        try:
            if job.returncode != 0:
                return None
            after = output.stat().st_size
        finally:
            remove_quietly(output)
        if settings.replace and after > file.size * (1 - settings.min_saving(file.media)):
            after = file.size
        return samples.Tried(file.size, after, took)


# ---------------------------------------------------------------- widgets


class DropZone(QFrame):
    def __init__(self, on_add_files, on_add_folder) -> None:
        super().__init__(objectName="dropZone")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        icon = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(app_icon().pixmap(88, 88))
        self.title = title = QLabel(objectName="dropTitle", alignment=Qt.AlignmentFlag.AlignCenter)
        self.subtitle = subtitle = QLabel(objectName="hint", alignment=Qt.AlignmentFlag.AlignCenter)
        self.set_text("both", False)
        buttons = QHBoxLayout()
        buttons.addStretch()
        for text, tip, slot in (
            (tr("Add files…"), ADD_FILES_TIP, on_add_files),
            (tr("Add folder…"), ADD_FOLDER_TIP, on_add_folder),
        ):
            button = QPushButton(text)
            button.setToolTip(tr(tip))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        buttons.addStretch()

        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(6)
        layout.addLayout(buttons)

    def set_text(self, choice: str, replacing: bool) -> None:
        """Say what can be dropped: choice is one of KIND_CHOICES' values."""
        self.title.setText(tr(DROP_TITLES[choice]))
        self.subtitle.setText(f"{tr(DROP_FORMATS[choice])}\n{tr(DROP_HINTS[replacing])}")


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
    license_text = read_license_file("LICENSE.txt", "LICENSE") or tr(
        "{app} is under the [MIT License]({url}).", app=APP_NAME, url=f"{REPO_URL}/blob/main/LICENSE"
    )
    notices = read_license_file("THIRD-PARTY-NOTICES.md", "THIRD-PARTY-NOTICES.md") or tr(
        "It uses FFmpeg, Qt, PySide6, Pillow and libjpeg-turbo, each under its own license: see [{file}]({url}).",
        file="THIRD-PARTY-NOTICES.md",
        url=f"{REPO_URL}/blob/main/THIRD-PARTY-NOTICES.md",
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


def link(text: str, url: str) -> str:
    """A link for rich text. It keeps the theme's color from when it was set: see on_theme_change."""
    return f'<a href="{url}" style="color: {theme().link}; text-decoration: none;">{text}</a>'


class AboutDialog(QDialog):
    def __init__(self, updates: Updates, parent: QWidget | None = None, in_app_updates: bool = False) -> None:
        super().__init__(parent)
        self.updates = updates
        self.in_app_updates = in_app_updates  # whether this copy can install a newer version itself
        self.update_requested = False  # closed to install the newer version: see MainWindow._show_about
        self.setWindowTitle(tr("About {app}", app=APP_NAME))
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
        version_row = QHBoxLayout()
        version_row.setSpacing(0)
        version_row.addWidget(QLabel(tr("Version {version}", version=APP_VERSION), objectName="hint"))
        self.update_status = QLabel(objectName="hint")
        self.update_status.setTextFormat(Qt.TextFormat.RichText)
        self.update_status.linkActivated.connect(self._on_update_link)
        version_row.addWidget(self.update_status)
        version_row.addStretch()
        titles.addLayout(version_row)
        titles.addSpacing(4)
        titles.addWidget(QLabel(tr(TAGLINE)))
        self.credit = QLabel()
        self.credit.setTextFormat(Qt.TextFormat.RichText)
        self.credit.setOpenExternalLinks(True)
        titles.addWidget(self.credit)
        header.addLayout(titles, 1)
        layout.addLayout(header)

        layout.addSpacing(6)
        links = QHBoxLayout()
        for text, tip, url in (
            (
                tr("Report a bug"),
                tr("Tell us what went wrong, on GitHub. The version and system are filled in for you."),
                bug_report_url(),
            ),
            (tr("Source code"), tr("See the code, ask for a feature, or contribute, on GitHub."), REPO_URL),
        ):
            button = QPushButton(text)
            button.setToolTip(tip)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, url=url: open_url(url))
            links.addWidget(button)
        self.btn_check = QPushButton(tr("Check for updates"))
        self.btn_check.setToolTip(tr("Ask GitHub now whether there's a newer version."))
        self.btn_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_check.clicked.connect(updates.check)
        links.addWidget(self.btn_check)
        links.addStretch()
        layout.addLayout(links)
        self.chk_auto_check = QCheckBox(tr("Check for updates automatically"))
        self.chk_auto_check.setToolTip(tr(AUTO_CHECK_TIP))
        self.chk_auto_check.setChecked(updates.enabled)
        self.chk_auto_check.toggled.connect(updates.set_enabled)
        layout.addWidget(self.chk_auto_check)

        layout.addSpacing(8)
        layout.addWidget(QLabel(tr("License"), objectName="fieldLabel"))
        layout.addWidget(
            QLabel(
                tr(
                    "{app} is free and open source under the MIT License. It includes FFmpeg (GPL v3), "
                    "Qt (LGPL v3), Pillow and libjpeg-turbo, each under its own license.",
                    app=APP_NAME,
                ),
                objectName="hint",
                wordWrap=True,
            )
        )
        self.license_text = QTextBrowser()
        self.license_text.setOpenLinks(False)  # relative links point into the repository; open every link in the browser
        self.license_text.anchorClicked.connect(self._open_link)
        layout.addWidget(self.license_text, 1)

        buttons = QHBoxLayout()
        if folder := licenses_folder():
            show_folder = QPushButton(tr("Open licenses folder"))
            show_folder.setToolTip(tr("The full license texts of everything included:\n{folder}", folder=folder))
            show_folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
            buttons.addWidget(show_folder)
        buttons.addStretch()
        close = QPushButton(tr("Close"))
        close.setDefault(True)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        updates.changed.connect(self._show_update_status)
        on_theme_change(self._show_links)
        self._show_links()

    def _show_links(self) -> None:
        """Fill in the texts with links, which take the theme's link color when they're set."""
        made_by = tr("Made by {author}", author=AUTHOR)
        self.credit.setText(f"{made_by}&nbsp; · &nbsp;{link(AUTHOR_SITE, f'https://{AUTHOR_SITE}')}")
        self.license_text.setMarkdown(license_markdown())
        self._show_update_status()

    def _show_update_status(self) -> None:
        updates = self.updates
        self.btn_check.setEnabled(not updates.checking)
        tip = ""
        if updates.checking:
            text = tr("Checking for updates…")
        elif updates.release is not None:
            text = link(tr("Version {version} is available", version=updates.release.version), updates.release.url)
            tip = (
                tr("See what's new, and install it.")
                if self.in_app_updates
                else tr("Open its page on GitHub, with what's new and the downloads.")
            )
        elif updates.error:
            text = tr("Couldn't check for updates")
            tip = updates.error
        elif updates.checked_at:
            text = tr("Up to date")
        else:
            text = ""
        self.update_status.setText(f"&nbsp; · &nbsp;{text}" if text else "")
        self.update_status.setToolTip(tip)

    def _on_update_link(self, url: str) -> None:
        if self.in_app_updates:
            self.update_requested = True
            self.accept()
        else:
            open_url(url)

    def _open_link(self, url: QUrl) -> None:
        if url.isRelative():
            url = QUrl(f"{REPO_URL}/blob/main/{url.toString()}")
        QDesktopServices.openUrl(url)


# ---------------------------------------------------------------- preview


class CompareView(QWidget):
    """The same picture twice, one over the other: the original left of a line, the compressed one right
    of it. Drag the line, or click, to move it. At actual size, a pixel of the picture is a pixel of the
    screen, and the view scrolls."""

    def __init__(self) -> None:
        super().__init__()
        self.original: QImage | None = None
        self.compressed: QImage | None = None
        self.split = 0.5  # where the line is, across the picture
        self.actual_size = False
        self.setCursor(Qt.CursorShape.SplitHCursor)
        self.setMinimumSize(480, 300)

    def set_images(self, original: QImage, compressed: QImage) -> None:
        self.original, self.compressed = original, compressed
        self._fit()
        self.update()

    def set_actual_size(self, on: bool) -> None:
        self.actual_size = on
        self._fit()
        self.update()

    def _fit(self) -> None:
        if self.actual_size and self.original is not None:
            ratio = self.devicePixelRatioF() or 1.0
            self.setFixedSize(round(self.original.width() / ratio), round(self.original.height() / ratio))
        else:
            self.setMinimumSize(480, 300)
            self.setMaximumSize(16777215, 16777215)  # QWIDGETSIZE_MAX

    def _target(self) -> QRectF:
        """Where the picture goes: the whole view at actual size, or as big as fits, in the middle."""
        area = QRectF(self.rect())
        if self.original is None or self.actual_size:
            return area
        scale = min(area.width() / self.original.width(), area.height() / self.original.height())
        width, height = self.original.width() * scale, self.original.height() * scale
        return QRectF(area.center().x() - width / 2, area.center().y() - height / 2, width, height)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme().bg))
        if self.original is None or self.compressed is None:
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, not self.actual_size)
        target = self._target()
        x = target.left() + target.width() * self.split
        source = QRectF(self.original.rect())
        painter.save()
        painter.setClipRect(QRectF(target.left(), target.top(), x - target.left(), target.height()))
        painter.drawImage(target, self.original, source)
        painter.setClipRect(QRectF(x, target.top(), target.right() - x, target.height()))
        painter.drawImage(target, self.compressed, QRectF(self.compressed.rect()))
        painter.restore()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("white"), 2))
        painter.drawLine(QPointF(x, target.top()), QPointF(x, target.bottom()))
        middle = QPointF(x, target.center().y())  # a handle, so the line looks like it can be dragged
        painter.setBrush(QColor(theme().accent))
        painter.drawEllipse(middle, 11, 11)
        painter.setPen(QPen(QColor("white"), 2))
        for direction in (-1, 1):
            painter.drawPolyline(
                QPolygonF([middle + QPointF(direction * 3, -4), middle + QPointF(direction * 7, 0), middle + QPointF(direction * 3, 4)])
            )

    def _move_line(self, event) -> None:
        target = self._target()
        if target.width() > 0:
            self.split = min(max((event.position().x() - target.left()) / target.width(), 0.0), 1.0)
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._move_line(event)

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._move_line(event)


class PreviewDialog(QDialog):
    """Compresses part of a video, or a whole photo, with the settings as they are, and shows it beside the original."""

    def __init__(
        self, ffmpeg: str, jpegtran: str | None, item: QueueItem, settings: JobSettings, low_priority: bool, parent: QWidget
    ) -> None:
        super().__init__(parent)
        self.item = item
        self.result: PreviewResult | None = None
        self.folder = Path(tempfile.mkdtemp(prefix="premo-preview-"))
        self.setWindowTitle(tr("Preview: {name}", name=item.path.name))
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.resize(min(1100, screen.width() - 80), min(760, screen.height() - 80))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)

        self.title = QLabel(objectName="cardTitle")
        layout.addWidget(self.title)
        names = QHBoxLayout()
        self.left_label = QLabel(objectName="fieldLabel")
        self.right_label = QLabel(objectName="fieldLabel")
        names.addWidget(self.left_label)
        names.addStretch()
        names.addWidget(self.right_label)
        layout.addLayout(names)

        self.view = CompareView()
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.view)
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.waiting = QWidget()  # what shows until there's something to compare
        waiting = QVBoxLayout(self.waiting)
        waiting.addStretch()
        self.status = QLabel(objectName="hint", alignment=Qt.AlignmentFlag.AlignCenter, wordWrap=True)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress.setRange(0, 0)
        waiting.addWidget(self.status)
        waiting.addWidget(self.progress)
        waiting.addStretch()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.waiting)
        self.stack.addWidget(self.scroll)
        layout.addWidget(self.stack, 1)

        controls = QHBoxLayout()
        self.frame_buttons: list[QPushButton] = []
        for n in range(len(samples.PREVIEW_FRAMES)):
            button = QPushButton(tr("Frame {number}", number=n + 1))
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, n=n: self._show_pair(n))
            button.hide()
            controls.addWidget(button)
            self.frame_buttons.append(button)
        self.chk_actual = QCheckBox(tr("Actual size"))
        self.chk_actual.setToolTip(tr("Show a pixel of the picture as a pixel of the screen, to see the finest detail."))
        self.chk_actual.toggled.connect(self._set_actual_size)
        self.chk_actual.setEnabled(False)
        controls.addWidget(self.chk_actual)
        controls.addStretch()
        layout.addLayout(controls)
        self.info = QLabel(objectName="hint", wordWrap=True)
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.info)

        buttons = QHBoxLayout()
        video = item.kind == "video"
        self.btn_original = QPushButton(tr("Play original") if video else tr("Open original"))
        self.btn_original.clicked.connect(lambda: open_file(item.path))
        self.btn_part = QPushButton(tr("Play compressed part"))
        self.btn_part.setToolTip(tr("The part that was compressed, in your video player. Its sound is compressed as Start would."))
        self.btn_part.clicked.connect(lambda: self.result and self.result.sample and open_file(self.result.sample))
        self.btn_part.setVisible(video)
        self.btn_part.setEnabled(False)
        buttons.addWidget(self.btn_original)
        buttons.addWidget(self.btn_part)
        buttons.addStretch()
        close = QPushButton(tr("Close"))
        close.setDefault(True)
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        for button in (self.btn_original, self.btn_part, close):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addLayout(buttons)

        self.title.setText(item.label)
        self.status.setText(
            tr("Compressing {seconds} seconds of the video with the settings as they are…", seconds=number(samples.PREVIEW_SECONDS))
            if video
            else tr("Compressing the photo with the settings as they are…")
        )
        self.thread = PreviewThread(ffmpeg, jpegtran, item, settings, self.folder, low_priority)
        self.thread.progressed.connect(self._on_progress)
        self.thread.finished.connect(self._on_finished)
        self.thread.start()

    def _on_progress(self, fraction: float | None) -> None:
        if fraction is None:
            self.progress.setRange(0, 0)
            self.status.setText(tr("Finding the same frames in the original and the compressed part…"))
        else:
            self.progress.setRange(0, 1000)
            self.progress.setValue(round(fraction * 1000))

    def _on_finished(self) -> None:
        result = self.result = self.thread.result
        if result.error or not result.pairs:
            self.progress.hide()
            message = result.note or tr("The preview couldn't be made.")
            if result.error:
                message += f"\n\n{result.error}"
            self.status.setText(message)
            return
        self.stack.setCurrentWidget(self.scroll)
        self.chk_actual.setEnabled(True)
        self.btn_part.setEnabled(result.sample is not None)
        for button, _ in zip(self.frame_buttons, result.pairs):
            button.setVisible(len(result.pairs) > 1)
        self._show_pair(len(result.pairs) // 2)
        labels = {**ENCODER_LABELS, **PHOTO_ENCODER_LABELS}
        made_with = tr(labels.get(result.encoder, result.encoder))
        self.left_label.setText(tr("Original · {size}", size=human_size(result.before)))
        lines = []
        if result.after is not None:
            change = percent((result.after - result.before) / result.before, signed=True) if result.before else ""
            self.right_label.setText(tr("Compressed · {size} ({change})", size=human_size(result.after), change=change))
            if self.item.kind == "video" and result.seconds:
                lines.append(
                    tr(
                        "{seconds} seconds from {start} on, compressed on {encoder}. The whole video would come to "
                        "about {size}, against {original} now.",
                        seconds=number(result.seconds),
                        start=human_duration(result.start),
                        encoder=made_with,
                        size=human_size(result.after),
                        original=human_size(result.before),
                    )
                )
            else:
                lines.append(tr("Compressed as {format}.", format=made_with))
        if result.note:
            lines.append(result.note)
        lines.append(tr("Drag the line to compare the two. Nothing is saved: Start compresses for real."))
        self.info.setText(" ".join(lines))

    def _show_pair(self, n: int) -> None:
        if self.result is None or not self.result.pairs:
            return
        for i, button in enumerate(self.frame_buttons):
            button.setChecked(i == n)
        self.view.set_images(*self.result.pairs[n])

    def _set_actual_size(self, on: bool) -> None:
        self.scroll.setWidgetResizable(not on)
        self.view.set_actual_size(on)

    def done(self, result: int) -> None:  # Close, Esc, or the window's close button
        self.thread.cancel()
        self.thread.wait(15000)
        remove_folder(self.folder)
        super().done(result)


class PowerCountdown(QDialog):
    """Says the computer is about to sleep or shut down, counting down, with a way out."""

    def __init__(self, action: str, parent: QWidget) -> None:
        super().__init__(parent)
        self.action = action
        self.remaining = POWER_DELAY
        self.setWindowTitle(APP_NAME)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(12)
        self.text = QLabel(wordWrap=True)
        self.text.setMinimumWidth(380)
        layout.addWidget(self.text)
        buttons = QHBoxLayout()
        buttons.addStretch()
        now = QPushButton(tr("Sleep now") if action == "sleep" else tr("Shut down now"))
        now.clicked.connect(self.accept)
        cancel = QPushButton(tr("Cancel"))
        cancel.setDefault(True)  # a key pressed by chance never shuts the computer down
        cancel.clicked.connect(self.reject)
        buttons.addWidget(now)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self._show()

    def _show(self) -> None:
        if self.action == "sleep":
            text = ntr(
                "The queue is finished. The computer goes to sleep in {n} second.",
                "The queue is finished. The computer goes to sleep in {n} seconds.",
                self.remaining,
            )
        else:
            text = ntr(
                "The queue is finished. The computer shuts down in {n} second.",
                "The queue is finished. The computer shuts down in {n} seconds.",
                self.remaining,
            )
        self.text.setText(text)

    def _tick(self) -> None:
        self.remaining -= 1
        if self.remaining <= 0:
            self.timer.stop()
            self.accept()
        else:
            self._show()


# ---------------------------------------------------------------- updating


@dataclass(frozen=True)
class StagedUpdate:
    """A newer version, downloaded and checked, waiting for the app to restart."""

    version: str
    path: Path  # the download
    prepared: bool = False  # update_install.install_now has run: only the restart is left


INSTALL_HINTS = {  # how each kind of install updates itself: see update_install
    "setup": N_("Premo closes, installs version {version}, and opens again."),
    "appimage": N_("Your AppImage is replaced with version {version}, and the app opens again."),
    "deb": N_("Premo closes and asks for your password to install version {version}, then opens again."),
}
CHECKED_HINT = N_("The download is only installed if it's signed by Premo's own releases.")
MANUAL_HINT = N_("This copy of Premo doesn't update itself: download version {version} from its page on GitHub.")


def release_notes_markdown(notes: str) -> str:
    """A release's notes, without the download table at their end, and with headings to fit a small window."""
    notes = notes.split("\n## Download", 1)[0].strip()
    return re.sub(r"^(#+) ", lambda m: "#" * min(6, len(m.group(1)) + 2) + " ", notes, flags=re.MULTILINE)


class UpdateDialog(QDialog):
    """Shows what's new in the newer version, then downloads it, checks it, and hands it over (ready).

    With no install, this copy can't update itself, and the window only leads to the version's page.
    """

    ready = Signal(object)  # StagedUpdate

    def __init__(self, updates: Updates, install: Install | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.updates = updates
        self.install = install
        self.release = updates.release
        self.download: UpdateDownload | None = None
        self.asked_for_notes = False
        self.setWindowTitle(tr("Update {app}", app=APP_NAME))
        self.resize(560, 520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(16)
        icon = QLabel()
        icon.setPixmap(app_icon().pixmap(64, 64))
        header.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.title = QLabel(objectName="cardTitle")
        titles.addWidget(self.title)
        titles.addWidget(QLabel(tr("You have version {version}.", version=APP_VERSION), objectName="hint"))
        titles.addStretch()
        header.addLayout(titles, 1)
        layout.addLayout(header)

        layout.addSpacing(4)
        layout.addWidget(QLabel(tr("What's new"), objectName="fieldLabel"))
        self.notes = QTextBrowser()
        self.notes.setOpenLinks(False)
        self.notes.anchorClicked.connect(lambda url: open_url(url.toString()))
        layout.addWidget(self.notes, 1)

        self.status = QLabel(objectName="hint", wordWrap=True)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.chk_auto_check = QCheckBox(tr("Check for updates automatically"))
        self.chk_auto_check.setToolTip(tr(AUTO_CHECK_TIP))
        self.chk_auto_check.setChecked(updates.enabled)
        self.chk_auto_check.toggled.connect(updates.set_enabled)
        layout.addWidget(self.chk_auto_check)

        buttons = QHBoxLayout()
        self.btn_page = QPushButton(tr("See it on GitHub"))
        self.btn_page.setToolTip(tr("Open this version's page on GitHub, with what's new and the downloads."))
        self.btn_page.setDefault(install is None)
        self.btn_page.clicked.connect(lambda: self.release and open_url(self.release.url))
        buttons.addWidget(self.btn_page)
        buttons.addStretch()
        self.btn_later = QPushButton(tr("Later"))
        self.btn_later.clicked.connect(self.reject)
        buttons.addWidget(self.btn_later)
        self.btn_update = QPushButton(tr("Update and restart"))
        self.btn_update.setDefault(install is not None)
        self.btn_update.clicked.connect(self._start)
        buttons.addWidget(self.btn_update)
        for button in (self.btn_page, self.btn_later, self.btn_update):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addLayout(buttons)

        updates.changed.connect(self._show_release)
        on_theme_change(self._show_release)  # its links carry their color
        self._show_release()
        self._show_status(self._hint())

    def _hint(self) -> str:
        version = self.release.version if self.release else ""
        if self.install is None:
            return tr(MANUAL_HINT, version=version)
        return f"{tr(INSTALL_HINTS[self.install.kind], version=version)} {tr(CHECKED_HINT)}"

    def _show_release(self) -> None:
        if self.download is None:  # never switch versions in the middle of a download
            self.release = self.updates.release
        release = self.release
        self.btn_update.setVisible(release is not None and self.install is not None)
        self.btn_page.setVisible(release is not None)
        if release is None:
            self.title.setText(tr("You have the newest version"))
            self.notes.clear()
            return
        self.title.setText(tr("Version {version} is available", version=release.version))
        if release.notes:
            self.notes.setMarkdown(release_notes_markdown(release.notes))
        elif not self.asked_for_notes and not self.updates.checking:
            self.asked_for_notes = True
            self.updates.check()  # an earlier run only kept the version number: this gets the notes
        elif self.updates.checking:
            self.notes.setMarkdown(f"*{tr('Getting the list of changes…')}*")
        else:
            self.notes.setMarkdown(
                tr("See [what's new in version {version}]({url}) on GitHub.", version=release.version, url=release.url)
            )

    def _show_status(self, text: str, error: bool = False) -> None:
        self.status.setText(text)
        self.status.setProperty("error", error)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def _start(self) -> None:
        release = self.release
        if release is None or self.install is None:
            return
        update_install.clean_downloads()
        self.download = UpdateDownload(
            release.version,
            self.install.asset,
            update_install.download_folder(),
            f"Premo/{APP_VERSION}",
            self,
        )
        self.download.progress.connect(self._on_progress)
        self.download.ready.connect(self._on_ready)
        self.download.failed.connect(self._on_failed)
        self.btn_update.setEnabled(False)
        self.btn_update.setText(tr("Downloading…"))
        self.btn_later.setText(tr("Cancel"))
        self._show_status(tr("Downloading version {version}…", version=release.version))
        self.progress.setRange(0, 0)  # busy, until the size is known
        self.progress.show()
        self.download.start()

    def _on_progress(self, received: int, total: int) -> None:
        if total > 0 and self.release is not None:
            self.progress.setRange(0, total)
            self.progress.setValue(received)
            self._show_status(
                tr(
                    "Downloading version {version}…  {received} of {total}",
                    version=self.release.version,
                    received=human_size(received),
                    total=human_size(total),
                )
            )

    def _drop_download(self) -> None:
        if self.download is not None:
            self.download.deleteLater()  # once it has finished telling us
            self.download = None

    def _on_ready(self, path: Path) -> None:
        assert self.release is not None
        staged = StagedUpdate(self.release.version, path)
        self._drop_download()
        self._show_status(tr("Downloaded and checked."))
        self.accept()
        self.ready.emit(staged)

    def _on_failed(self, reason: str) -> None:
        self._drop_download()
        self.progress.hide()
        self._show_status(tr("The update wasn't installed. {reason}", reason=reason), error=True)
        self.btn_update.setEnabled(True)
        self.btn_update.setText(tr("Try again"))
        self.btn_later.setText(tr("Later"))

    def reject(self) -> None:  # Later, Cancel, Esc or the window's close button
        if self.download is not None:
            self.download.cancel()
            self._drop_download()
        super().reject()


# ---------------------------------------------------------------- main window


def working_jpegtran() -> str | None:
    jpegtran = photo_files.find_jpegtran()
    return jpegtran if photo_files.jpegtran_works(jpegtran) else None


@dataclass
class BatchSizes:
    """Running totals for the progress bar, so a batch of many thousands of photos doesn't add them all up per photo."""

    total: int = 0  # bytes in the batch
    finished: int = 0  # bytes of its finished files
    skipped: int = 0  # bytes of those that were skipped, which took no time
    count: int = 0  # how many files have finished

    @classmethod
    def of(cls, batch: list[QueueItem]) -> BatchSizes:
        sizes = cls(total=sum(item.size for item in batch))
        for item in batch:
            if item.status in FINISHED:
                sizes.add_finished(item)
        return sizes

    def add_finished(self, item: QueueItem) -> None:
        self.finished += item.size
        self.count += 1
        if item.status is Status.SKIPPED:
            self.skipped += item.size


class MainWindow(QMainWindow):
    def __init__(self, ffmpeg: str, initial_paths: list[Path], history: History | None = None) -> None:
        super().__init__()
        self.ffmpeg = ffmpeg
        self.history = history or History()  # without one, files are only remembered until the window closes
        self.settings = QSettings(SETTINGS_ORG, SETTINGS_APP)
        self.model = QueueModel(self)
        self.bridge = Bridge(self)
        self.bridge.probed.connect(self._on_probed)
        self.bridge.gpu_checked.connect(self._on_gpu_checked)
        self.bridge.jpegtran_checked.connect(self._on_jpegtran_checked)
        self.bridge.found.connect(self._on_found_in_folder)
        self.bridge.scan_finished.connect(self._on_scan_finished)
        self.bridge.power_failed.connect(self._on_power_failed)
        self.pool = ThreadPoolExecutor(max_workers=3)
        # Folders are searched one at a time, apart from the probes, so a search never waits behind them.
        self.scanner = ThreadPoolExecutor(max_workers=1)
        self.closing = threading.Event()
        self.scans_pending: list[Path] = []
        self.scan_found = 0  # files the searches found, queued already or not
        self.scan_new: Counter[str] = Counter()  # the ones they added, by kind, shown or not
        self.added_folders: dict[str, Path] = {}  # by path_key: the folders Rescan can search again
        self.rescan: Rescan | None = None  # while one runs
        self.outputs_made: set[str] = set()  # path_keys of the compressed videos made since the app opened
        self.sleep_blocker = SleepBlocker()
        self.updates = Updates(APP_VERSION, self.settings, parent=self)  # main() starts its checks
        self.install: Install | None = update_install.this_install()  # None: this copy can't update itself
        self.staged_update: StagedUpdate | None = None
        self.update_dialog: UpdateDialog | None = None
        self.restart_command: list[str] | None = None  # started once the window has closed, to finish an update

        self.gpus: GpuEncoders | None = None  # None until the start-up check reports
        self.jpegtran: str | None = None  # for lossless JPEGs: see _on_jpegtran_checked
        self.jpegtran_checked = False
        self.running = False
        self.stop_requested = False
        self.paused = False
        self.paused_since = 0.0
        self.paused_for = 0.0  # seconds the batch has spent paused, which aren't compressing time
        self.finish_action = "nothing"  # one of FINISH_CHOICES' values
        self.estimate_thread: EstimateThread | None = None  # the one running for the settings as they are
        self.estimate_threads: list[EstimateThread] = []  # every one not finished yet, cancelled ones too
        self.estimate_progress: tuple[int, int] = (0, 0)  # files tried, of how many
        self.estimate: tuple[tuple, samples.Estimate] | None = None  # by JobSettings.estimated_alike
        self.tray: QSystemTrayIcon | None = None  # only while it says the queue is finished
        self.showing_summary = False
        self.thread: EncodeThread | None = None
        self.current: QueueItem | None = None
        self.batch: list[QueueItem] = []
        self.batch_cursor = 0  # where to look for the next waiting file in batch
        self.batch_sizes = BatchSizes()
        self.batch_started = 0.0
        self.job_settings: JobSettings | None = None
        self.claimed_outputs: set[str] = set()
        self.last_output_dir: Path | None = None
        self.theme_choice = "system"  # one of THEME_CHOICES' values
        self.language_choice = translations.SYSTEM  # translations.SYSTEM, or one of LANGUAGES

        self.setWindowTitle(APP_NAME)
        self.setAcceptDrops(True)
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.resize(min(1200, screen.width() - 40), min(780, screen.height() - 40))
        self.setMinimumHeight(520)  # the minimum width comes from the layout, so buttons never get clipped
        self._build_ui()
        on_theme_change(self._show_theme)
        self._show_theme()
        self._load_settings()
        self._watch_settings()
        self._refresh()
        self.updates.changed.connect(self._show_update_notice)
        self.updates.found_at_start.connect(self._offer_update)
        self._show_update_notice()

        self.pool.submit(lambda: self.bridge.gpu_checked.emit(detect_gpus(self.ffmpeg)))
        self.pool.submit(lambda: self.bridge.jpegtran_checked.emit(working_jpegtran()))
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
        header.addWidget(QLabel(tr("Queue"), objectName="cardTitle"))
        self.queue_count = QLabel(objectName="count")
        header.addWidget(self.queue_count)
        header.addStretch()
        self.btn_add_files = QPushButton(tr("Add files…"))
        self.btn_add_folder = QPushButton(tr("Add folder…"))
        self.btn_rescan = QPushButton(tr("Rescan"))
        self.btn_remove = QPushButton(tr("Remove"))
        self.btn_clear = QPushButton(tr("Clear completed"))
        self.btn_add_files.setToolTip(tr(ADD_FILES_TIP))
        self.btn_add_folder.setToolTip(tr(ADD_FOLDER_TIP))
        self.btn_rescan.setToolTip(tr(RESCAN_TIP))
        self.btn_remove.setToolTip(tr("Take the selected files out of the queue (Delete key). The files stay on disk."))
        self.btn_clear.setToolTip(tr("Take compressed and skipped files out of the list. The files stay on disk."))
        self.btn_add_files.clicked.connect(self._choose_files)
        self.btn_add_folder.clicked.connect(self._choose_folder)
        self.btn_rescan.clicked.connect(self._rescan)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear.clicked.connect(self._clear_completed)
        self.queue_buttons = (self.btn_add_files, self.btn_add_folder, self.btn_rescan, self.btn_remove, self.btn_clear)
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
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)  # quick with many thousands of rows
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
            tr("Double-click a file to open it, or to find its compressed copy once it's done. Right-click for more."),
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
        card_layout.addWidget(QLabel(tr("Settings"), objectName="cardTitle"))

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
        tip_role = Qt.ItemDataRole.ToolTipRole

        def field(target: QVBoxLayout, label: str, value: QLabel | None = None) -> None:
            target.addSpacing(8)
            row = QHBoxLayout()
            row.addWidget(QLabel(label, objectName="fieldLabel"))
            row.addStretch()
            if value is not None:
                row.addWidget(value)
            target.addLayout(row)

        def section(title: str) -> tuple[QWidget, QVBoxLayout]:
            """A part of the settings with its own title, which can be turned off as a whole."""
            widget = QWidget()
            box = QVBoxLayout(widget)
            box.setContentsMargins(0, 10, 0, 0)
            box.setSpacing(5)
            box.addWidget(QLabel(title, objectName="sectionTitle"))
            layout.addWidget(widget)
            return widget, box

        def quality_slider(target: QVBoxLayout, levels: int) -> QSlider:
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, levels - 1)
            slider.setPageStep(1)
            slider.setCursor(Qt.CursorShape.PointingHandCursor)
            row = QHBoxLayout()
            row.addWidget(QLabel(tr("Smaller"), objectName="hint"))
            row.addWidget(slider, 1)
            row.addWidget(QLabel(tr("Better"), objectName="hint"))
            target.addLayout(row)
            return slider

        field(layout, tr("Compress"))
        self.kinds_combo = QComboBox()
        for label, value, _, tip in KIND_CHOICES:
            self.kinds_combo.addItem(tr(label), value)
            self.kinds_combo.setItemData(self.kinds_combo.count() - 1, tr(tip), tip_role)
        self.kinds_combo.setToolTip(tr("Which files in what you add get compressed: videos, photos, or both."))
        self.kinds_combo.currentIndexChanged.connect(self._update_kinds)
        layout.addWidget(self.kinds_combo)
        layout.addSpacing(4)
        self.chk_skip_done = QCheckBox(tr("Skip files done before"))
        self.chk_skip_done.setToolTip(tr(SKIP_DONE_TIP))
        layout.addWidget(self.chk_skip_done)

        # ---- videos
        self.video_section, videos = section(tr("Videos"))
        field(videos, tr("Encoder"))
        self.encoder_combo = QComboBox()
        for label, value, tip in ENCODER_MODES:
            self.encoder_combo.addItem(tr(label), value)
            self.encoder_combo.setItemData(self.encoder_combo.count() - 1, tr(tip), tip_role)
        self.encoder_combo.currentIndexChanged.connect(self._update_encoder_hint)
        self.encoder_hint = QLabel(objectName="hint", wordWrap=True)
        videos.addWidget(self.encoder_combo)
        videos.addWidget(self.encoder_hint)

        self.quality_value = QLabel(objectName="valueLabel")
        field(videos, tr("Quality"), self.quality_value)
        self.quality_slider = quality_slider(videos, len(QUALITY_LEVELS))
        self.quality_slider.valueChanged.connect(self._update_quality_label)
        self.quality_hint = QLabel(objectName="hint", wordWrap=True)
        videos.addWidget(self.quality_hint)

        field(videos, tr("Speed"))
        self.speed_combo = QComboBox()
        for label, *_, hint in SPEED_LEVELS:
            self.speed_combo.addItem(tr(label))
            self.speed_combo.setItemData(self.speed_combo.count() - 1, tr(hint), tip_role)
        self.speed_combo.currentIndexChanged.connect(self._update_speed_hint)
        self.speed_hint = QLabel(objectName="hint", wordWrap=True)
        videos.addWidget(self.speed_combo)
        videos.addWidget(self.speed_hint)

        videos.addSpacing(8)
        codec_format = QGridLayout()
        codec_format.setHorizontalSpacing(10)
        codec_format.setVerticalSpacing(5)
        codec_format.addWidget(QLabel(tr("Codec"), objectName="fieldLabel"), 0, 0)
        codec_format.addWidget(QLabel(tr("Format"), objectName="fieldLabel"), 0, 1)
        self.codec_combo = QComboBox()
        for label, value in CODECS:
            self.codec_combo.addItem(label, value)
            self.codec_combo.setItemData(self.codec_combo.count() - 1, tr(CODEC_NOTES[value]), tip_role)
        self.format_combo = QComboBox()
        for label, value in FORMATS:
            self.format_combo.addItem(label, value)
            self.format_combo.setItemData(self.format_combo.count() - 1, tr(FORMAT_NOTES[value]), tip_role)
        codec_format.addWidget(self.codec_combo, 1, 0)
        codec_format.addWidget(self.format_combo, 1, 1)
        codec_format.setColumnStretch(0, 3)
        codec_format.setColumnStretch(1, 2)
        self.codec_hint = QLabel(objectName="hint", wordWrap=True)
        self.codec_combo.currentIndexChanged.connect(self._update_codec_hint)
        self.format_combo.currentIndexChanged.connect(self._update_codec_hint)
        self.format_combo.currentIndexChanged.connect(self._update_output_labels)
        videos.addLayout(codec_format)
        videos.addWidget(self.codec_hint)

        videos.addSpacing(8)
        self.chk_skip_compact = QCheckBox(tr("Skip videos already in H.265 or AV1"))
        self.chk_skip_compact.setToolTip(tr(SKIP_COMPACT_TIP))
        self.chk_surround = QCheckBox(tr("Keep 5.1 surround sound"))
        videos.addWidget(self.chk_skip_compact)
        videos.addWidget(self.chk_surround)

        # ---- photos
        self.photo_section, photos = section(tr("Photos"))
        field(photos, tr("Format"))
        self.photo_format_combo = QComboBox()
        for label, value, note in PHOTO_FORMATS:
            self.photo_format_combo.addItem(tr(label), value)
            self.photo_format_combo.setItemData(self.photo_format_combo.count() - 1, tr(note), tip_role)
        self.photo_format_combo.currentIndexChanged.connect(self._update_photo_hints)
        self.photo_format_combo.currentIndexChanged.connect(self._update_output_labels)
        self.photo_format_hint = QLabel(objectName="hint", wordWrap=True)
        photos.addWidget(self.photo_format_combo)
        photos.addWidget(self.photo_format_hint)

        self.photo_quality_box = QWidget()  # off for lossless JPEGs, which have no quality to choose
        photo_quality = QVBoxLayout(self.photo_quality_box)
        photo_quality.setContentsMargins(0, 0, 0, 0)
        photo_quality.setSpacing(5)
        self.photo_quality_value = QLabel(objectName="valueLabel")
        field(photo_quality, tr("Quality"), self.photo_quality_value)
        self.photo_quality_slider = quality_slider(photo_quality, len(PHOTO_QUALITY_LEVELS))
        self.photo_quality_slider.valueChanged.connect(self._update_photo_hints)
        self.photo_quality_hint = QLabel(objectName="hint", wordWrap=True)
        photo_quality.addWidget(self.photo_quality_hint)
        photos.addWidget(self.photo_quality_box)

        # ---- where the compressed files go
        _, saving = section(tr("Save to"))
        self.out_same = QRadioButton(tr("Next to each original"))
        self.out_same.setToolTip(tr("Each compressed copy goes in the same folder as its original."))
        self.out_custom = QRadioButton(tr("This folder:"))
        self.out_custom.setToolTip(tr("All compressed copies go in one folder of your choice."))
        self.out_edit = QLineEdit(placeholderText=tr("Choose a folder…"))
        self.out_edit.setAcceptDrops(False)  # dropped files go to the queue instead
        self.out_browse = QPushButton(tr("Browse…"))
        self.out_browse.setToolTip(tr("Choose the folder to save the compressed files in."))
        self.out_browse.clicked.connect(self._choose_output_dir)
        self.out_custom.toggled.connect(self._update_output_labels)
        self.out_replace = QRadioButton(tr("Replace the originals"))
        self.out_replace.setToolTip(
            tr(REPLACE_TIP, saving=percent(video_files.MIN_SAVING), lossless=percent(video_files.LOSSLESS_MIN_SAVING))
        )
        self.out_replace.toggled.connect(self._update_output_labels)
        self.chk_trash = QCheckBox(tr("Move the originals to the {trash}", trash=trash_name()))
        self.chk_trash.setToolTip(tr(TRASH_TIP, trash=trash_name()))
        folder_row = QHBoxLayout()
        folder_row.addWidget(self.out_edit, 1)
        folder_row.addWidget(self.out_browse)
        trash_row = QHBoxLayout()
        trash_row.addSpacing(26)  # under the radio button's text
        trash_row.addWidget(self.chk_trash, 1)
        self.output_hint = QLabel(objectName="hint", wordWrap=True)
        saving.addWidget(self.out_same)
        saving.addWidget(self.out_custom)
        saving.addLayout(folder_row)
        saving.addWidget(self.out_replace)
        saving.addLayout(trash_row)
        saving.addWidget(self.output_hint)

        saving.addSpacing(8)
        self.chk_overwrite = QCheckBox(tr("Replace outputs that already exist"))
        self.chk_overwrite.setToolTip(
            tr("Off: a file whose compressed copy already exists is skipped.\nOn: that copy is made again and replaced.")
        )
        saving.addWidget(self.chk_overwrite)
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
        # Outside the settings, so they can be changed while a batch runs.
        self.chk_awake = QCheckBox(tr("Keep the computer awake"))
        self.chk_awake.setToolTip(tr(KEEP_AWAKE_TIP))
        self.chk_awake.toggled.connect(self._update_sleep_blocker)
        if not SleepBlocker.available():
            self.chk_awake.setEnabled(False)
            self.chk_awake.setToolTip(tr("Needs systemd-inhibit, which this computer doesn't have."))
        self.chk_low_priority = QCheckBox(tr("Let other programs go first"))
        self.chk_low_priority.setToolTip(tr(LOW_PRIORITY_TIP))
        self.chk_low_priority.toggled.connect(self._update_priority)
        self.btn_finish = QPushButton(objectName="footerButton")
        self.btn_finish.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_finish.setToolTip(tr(FINISH_TIP))
        menu = QMenu(self.btn_finish)
        menu.setToolTipsVisible(True)
        choices = QActionGroup(menu)
        self.finish_actions: dict[str, QAction] = {}
        for label, value, tip in FINISH_CHOICES:
            action = menu.addAction(tr(label))
            action.setCheckable(True)
            action.setToolTip(tr(tip))
            action.triggered.connect(lambda _=False, value=value: self._choose_finish(value))
            if value != "nothing" and not power_actions_available():
                action.setEnabled(False)
                action.setToolTip(tr("Needs systemctl, which this computer doesn't have."))
            choices.addAction(action)
            self.finish_actions[value] = action
        self.btn_finish.setMenu(menu)
        self._choose_finish("nothing")
        options = QVBoxLayout()
        options.setSpacing(2)
        options.addWidget(self.chk_awake)
        options.addWidget(self.chk_low_priority)
        finish_row = QHBoxLayout()
        finish_row.setContentsMargins(0, 0, 0, 0)
        finish_row.addWidget(self.btn_finish)
        finish_row.addStretch()
        options.addLayout(finish_row)

        self.btn_open = QPushButton(tr("Open output folder"))
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open.clicked.connect(self._open_output_folder)
        self.btn_estimate = QPushButton(tr("Estimate"))
        self.btn_estimate.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_estimate.clicked.connect(self._toggle_estimate)
        self.btn_pause = QPushButton(tr("Pause"))
        self.btn_pause.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pause.clicked.connect(self._toggle_pause)
        self.btn_pause.hide()
        self.btn_start = QPushButton(tr("Start"), objectName="primary")
        self.btn_start.setMinimumWidth(150)
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.clicked.connect(self._toggle_start)
        side = QHBoxLayout()  # Estimate while nothing runs, Pause while a batch does
        side.setSpacing(0)
        side.addWidget(self.btn_estimate)
        side.addWidget(self.btn_pause)
        widest = 0  # one width for all their words, so nothing moves as they change
        for button, text in (
            (self.btn_estimate, tr("Estimate")),
            (self.btn_estimate, tr("Cancel")),
            (self.btn_pause, tr("Pause")),
            (self.btn_pause, tr("Resume")),
        ):
            button.ensurePolished()
            button.setText(text)
            widest = max(widest, button.sizeHint().width())
        for button in (self.btn_estimate, self.btn_pause):
            button.setMinimumWidth(widest)

        grid.addWidget(self.status_title, 0, 0)
        grid.addWidget(self.status_detail, 1, 0)
        grid.addWidget(self.overall, 2, 0)
        grid.addLayout(options, 0, 1, 3, 1, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.btn_open, 0, 2, 3, 1, Qt.AlignmentFlag.AlignVCenter)
        grid.addLayout(side, 0, 3, 3, 1, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.btn_start, 0, 4, 3, 1, Qt.AlignmentFlag.AlignVCenter)
        grid.setColumnStretch(0, 1)
        return bar

    def _build_footer(self) -> QWidget:
        footer = QWidget()
        row = QHBoxLayout(footer)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)
        row.addStretch()
        self.btn_update = QPushButton(objectName="updateNotice")
        self.btn_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_update.clicked.connect(self._on_update_clicked)
        footer.setMinimumHeight(self.btn_update.sizeHint().height())  # no jump when it appears
        self.btn_update.hide()
        row.addWidget(self.btn_update)
        self.btn_theme = QPushButton(objectName="footerButton")
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme.setToolTip(tr("Light or dark. System follows your computer's setting."))
        menu = QMenu(self.btn_theme)
        menu.setToolTipsVisible(True)
        choices = QActionGroup(menu)  # one at a time
        self.theme_actions: dict[str, QAction] = {}
        for label, value, _, tip in THEME_CHOICES:
            action = menu.addAction(tr(label))
            action.setCheckable(True)
            action.setToolTip(tr(tip))
            action.triggered.connect(lambda _=False, value=value: self._choose_theme(value))
            choices.addAction(action)
            self.theme_actions[value] = action
        self.btn_theme.setMenu(menu)
        row.addWidget(self.btn_theme)
        row.addWidget(self._build_language_button())
        self.about_link = QLabel(objectName="hint")
        self.about_link.setTextFormat(Qt.TextFormat.RichText)
        self.about_link.linkActivated.connect(lambda _: self._show_about())
        self.about_link.setToolTip(tr("Version, license, updates, and how to report a bug (F1)."))
        row.addWidget(self.about_link)
        return footer

    def _build_language_button(self) -> QPushButton:
        """The language in use, with a menu to choose another, for the next time the app opens."""
        self.btn_language = QPushButton(objectName="footerButton")
        self.btn_language.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_language.setText(tr("Language: {language}", language=LANGUAGES[translations.language()]))
        self.btn_language.setToolTip(tr("The language of this window. System uses your computer's language."))
        menu = QMenu(self.btn_language)
        choices = QActionGroup(menu)
        self.language_actions: dict[str, QAction] = {}
        system = tr("System ({language})", language=LANGUAGES[translations.system_language()])
        for value, label in ((translations.SYSTEM, system), *LANGUAGES.items()):
            action = menu.addAction(label)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, value=value: self._choose_language(value))
            choices.addAction(action)
            self.language_actions[value] = action
        self.btn_language.setMenu(menu)
        return self.btn_language

    def _choose_language(self, choice: str) -> None:
        """Keep the choice for the next start: the window's words are only set as it's built."""
        self.language_actions[choice].setChecked(True)
        if choice == self.language_choice:
            return
        self.language_choice = choice
        self.settings.setValue("language", choice)
        language = translations.resolve(choice)
        if language != translations.language():
            # In the language chosen, which the user can read, rather than the one in use.
            QMessageBox.information(
                self,
                APP_NAME,
                translations.tr_in(language, "Premo will be in English the next time you open it."),
            )

    def _choose_theme(self, choice: str) -> None:
        self.theme_choice = choice
        choose_theme(choice)
        self.theme_actions[choice].setChecked(True)
        label = next(label for label, value, *_ in THEME_CHOICES if value == choice)
        self.btn_theme.setText(tr("Theme: {theme}", theme=tr(label)))

    def _choose_finish(self, choice: str) -> None:
        """What the computer does once the queue is finished: for this time only, so it's never a surprise."""
        self.finish_action = choice
        self.finish_actions[choice].setChecked(True)
        label = next(label for label, value, _ in FINISH_CHOICES if value == choice)
        self.btn_finish.setText(tr("When finished: {action}", action=tr(label)))

    def _show_theme(self) -> None:
        """Redo what keeps the colors it was drawn with: the About link, and the queue's status colors."""
        self.about_link.setText(link(tr("About {app}", app=APP_NAME), "#about"))
        self.table.viewport().update()

    def _show_about(self) -> None:
        dialog = AboutDialog(self.updates, self, in_app_updates=self.install is not None)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()
        if dialog.update_requested:
            self._on_update_clicked()

    # ------------------------------------------------------------ updating

    def _ready_update(self) -> StagedUpdate | None:
        """The downloaded update, if it's still the newest version."""
        staged, release = self.staged_update, self.updates.release
        return staged if staged is not None and release is not None and staged.version == release.version else None

    def _show_update_notice(self) -> None:
        """The update button: while there's a newer version and automatic checks are on, or once it's downloaded."""
        release, staged = self.updates.release, self._ready_update()
        self.btn_update.setVisible(release is not None and (self.updates.enabled or staged is not None))
        if staged is not None:
            self.btn_update.setText(tr("Restart to update to version {version}", version=staged.version))
            self.btn_update.setToolTip(
                tr("Version {version} is downloaded and checked. Restart to install it.", version=staged.version)
            )
        elif release is not None:
            self.btn_update.setText(tr("Update available: version {version}", version=release.version))
            self.btn_update.setToolTip(
                tr(
                    "You have version {current}. See what's new in version {version}, and install it.",
                    current=APP_VERSION,
                    version=release.version,
                )
                if self.install is not None
                else tr(
                    "You have version {current}. Open version {version}'s page on GitHub,\n"
                    "with what's new and the downloads.",
                    current=APP_VERSION,
                    version=release.version,
                )
            )

    def _on_update_clicked(self) -> None:
        release = self.updates.release
        if release is None:
            return
        if self._ready_update() is not None:
            self._restart_to_update()
        elif self.install is None:  # the portable zip, pipx or source: updated by hand
            open_url(release.url)
        else:
            self._open_update_dialog()

    def _offer_update(self, _release: object) -> None:
        """The check at start-up found a newer version: show what's new in it, unless that would interrupt."""
        if self.running or not self.isVisible() or QApplication.activeModalWidget() is not None:
            return  # the update button still offers it
        self._open_update_dialog()

    def _open_update_dialog(self) -> None:
        dialog = self.update_dialog = UpdateDialog(self.updates, self.install, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.ready.connect(self._on_update_ready)
        dialog.open()

    def _on_update_ready(self, staged: StagedUpdate) -> None:
        self.staged_update = staged
        self._show_update_notice()
        QTimer.singleShot(0, self._restart_to_update)  # once the update window has closed

    def _restart_to_update(self) -> None:
        """Close, and let the downloaded version take this one's place: see update_install."""
        staged, install = self._ready_update(), self.install
        if staged is None or install is None:
            return
        try:
            if not staged.prepared:
                if not staged.path.is_file():
                    raise FileNotFoundError(tr("The download isn't there anymore: {path}", path=staged.path))
                update_install.install_now(install, staged.path)
                self.staged_update = staged = replace(staged, prepared=True)
            command = update_install.restart_command(install, staged.path, os.environ)
        except OSError as exc:
            self.staged_update = None
            self._show_update_notice()
            QMessageBox.warning(
                self,
                APP_NAME,
                tr(
                    "Version {version} couldn't be installed:\n\n{error}\n\n"
                    "Click the update button to try again, or download it from GitHub.",
                    version=staged.version,
                    error=exc,
                ),
            )
            return
        self.restart_command = command
        if not self.close():  # the user would rather let the queue finish
            self.restart_command = None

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

        # Copies from before photos came along keep compressing only videos until told otherwise.
        pick(self.kinds_combo, s.value("kinds", "videos" if s.contains("quality") else "both"))
        pick(self.encoder_combo, s.value("encoder", "auto"))
        self.quality_slider.setValue(bounded("quality", DEFAULT_QUALITY, len(QUALITY_LEVELS) - 1))
        pick(self.photo_format_combo, s.value("photo_format", "jpeg"))
        self.photo_quality_slider.setValue(bounded("photo_quality", DEFAULT_PHOTO_QUALITY, len(PHOTO_QUALITY_LEVELS) - 1))
        self.speed_combo.setCurrentIndex(bounded("speed", DEFAULT_SPEED, len(SPEED_LEVELS) - 1))
        pick(self.codec_combo, s.value("codec", "hevc"))
        pick(self.format_combo, s.value("container", "mp4"))
        output_dir = str(s.value("output_dir", "") or "")
        self.out_edit.setText(output_dir)
        use_custom = s.value("custom_output", False, type=bool) and bool(output_dir)
        replace = s.value("replace_originals", False, type=bool)
        (self.out_replace if replace else self.out_custom if use_custom else self.out_same).setChecked(True)
        self.chk_trash.setChecked(s.value("trash_originals", True, type=bool))
        self.chk_overwrite.setChecked(s.value("overwrite", False, type=bool))
        self.chk_skip_done.setChecked(s.value("skip_done", True, type=bool))
        self.chk_skip_compact.setChecked(s.value("skip_compact", True, type=bool))
        self.chk_surround.setChecked(s.value("keep_surround", False, type=bool))
        self.chk_awake.setChecked(self.chk_awake.isEnabled() and s.value("keep_awake", True, type=bool))
        self.chk_low_priority.setChecked(s.value("low_priority", True, type=bool))
        theme = str(s.value("theme", "system"))
        self._choose_theme(theme if theme in THEME_SCHEMES else "system")
        language = str(s.value("language", translations.SYSTEM))
        self.language_choice = language if language in LANGUAGES else translations.SYSTEM
        self.language_actions[self.language_choice].setChecked(True)
        geometry = s.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        self._update_quality_label()
        self._update_speed_hint()
        self._update_codec_hint()
        self._update_photo_hints()
        self._update_kinds()
        self._update_encoder_hint()

    def _save_settings(self) -> None:
        s = self.settings
        s.setValue("kinds", self.kinds_combo.currentData())
        s.setValue("encoder", self.encoder_combo.currentData())
        s.setValue("quality", self.quality_slider.value())
        s.setValue("photo_format", self.photo_format_combo.currentData())
        s.setValue("photo_quality", self.photo_quality_slider.value())
        s.setValue("speed", self.speed_combo.currentIndex())
        s.setValue("codec", self.codec_combo.currentData())
        s.setValue("container", self.format_combo.currentData())
        s.setValue("output_dir", self.out_edit.text().strip())
        s.setValue("custom_output", self.out_custom.isChecked())
        s.setValue("replace_originals", self.out_replace.isChecked())
        s.setValue("trash_originals", self.chk_trash.isChecked())
        s.setValue("overwrite", self.chk_overwrite.isChecked())
        s.setValue("skip_done", self.chk_skip_done.isChecked())
        s.setValue("skip_compact", self.chk_skip_compact.isChecked())
        s.setValue("keep_surround", self.chk_surround.isChecked())
        if self.chk_awake.isEnabled():
            s.setValue("keep_awake", self.chk_awake.isChecked())
        s.setValue("low_priority", self.chk_low_priority.isChecked())
        s.setValue("theme", self.theme_choice)
        s.setValue("geometry", self.saveGeometry())

    def _update_quality_label(self) -> None:
        level = self.quality_slider.value()
        label, crf, hevc_cq, av1_cq, hint = QUALITY_LEVELS[level]
        self.quality_value.setText(tr(label))
        self.quality_hint.setText(tr(hint))
        self.quality_slider.setToolTip(
            f"x265 CRF {crf}  ·  NVENC CQ {hevc_cq} (H.265), {av1_cq} (AV1)\n"
            f"Intel ICQ {HW_QUALITY['icq'][level]}  ·  AMD QP {HW_QUALITY['qp'][level]}"
        )

    def _update_speed_hint(self) -> None:
        self.speed_hint.setText(tr(SPEED_LEVELS[self.speed_combo.currentIndex()][-1]))

    def _update_codec_hint(self) -> None:
        codec = self.codec_combo.currentData()
        text = f"{tr(CODEC_NOTES[codec])} {tr(FORMAT_NOTES[self.format_combo.currentData()])}"
        if codec == "av1" and self.encoder_combo.currentData() not in ("auto", "nvenc"):
            text = tr("AV1 needs the NVIDIA GPU: set the encoder to Automatic or NVIDIA GPU.")
        self.codec_hint.setText(text)

    def _kind_choice(self) -> str:
        return self.kinds_combo.currentData() or "both"

    def _update_kinds(self) -> None:
        """Show the kinds of file chosen in the queue, and turn the settings for the others off."""
        choice = self._kind_choice()
        kinds = KINDS[choice]
        self.video_section.setEnabled("video" in kinds)
        self.photo_section.setEnabled("photo" in kinds)
        for item in self.model.set_kinds(kinds):
            if item.info is None:
                self.pool.submit(self._probe_item, item)
        self._update_output_labels()

    def _update_photo_hints(self) -> None:
        photo_format = self.photo_format_combo.currentData() or "jpeg"
        label, jpeg_q, avif_q, hint = PHOTO_QUALITY_LEVELS[self.photo_quality_slider.value()]
        self.photo_quality_value.setText(tr(label))
        self.photo_quality_hint.setText(tr(hint))
        self.photo_quality_slider.setToolTip(
            tr("JPEG quality {jpeg} (adjusted to each photo's own)  ·  AVIF quality {avif}", jpeg=jpeg_q, avif=avif_q)
        )
        self.photo_quality_box.setEnabled(photo_format != photo_files.LOSSLESS)
        note = tr(next(note for _, value, note in PHOTO_FORMATS if value == photo_format))
        if photo_format == photo_files.LOSSLESS and self.jpegtran_checked and not self.jpegtran:
            note = tr("This copy of the app has no jpegtran, which lossless JPEGs need.")
        self.photo_format_hint.setText(f"{note} {tr(PNG_NOTE)}")

    def _update_output_labels(self) -> None:
        kinds = KINDS[self._kind_choice()]
        container = self.format_combo.currentData() or "mp4"
        photo_format = self.photo_format_combo.currentData() or "jpeg"
        custom = self.out_custom.isChecked()
        replace = self.out_replace.isChecked()
        self.out_edit.setEnabled(custom)
        self.out_browse.setEnabled(custom)
        self.chk_trash.setEnabled(replace)
        self.chk_overwrite.setEnabled(not replace)
        if replace:
            names = []
            if "video" in kinds:  # see video_files.SAME_FORMAT
                names.append(
                    tr("MP4, MOV and M4V videos keep their names; other videos become name.mp4.")
                    if container == "mp4"
                    else tr("MKV videos keep their names; other videos become name.mkv.")
                )
            if "photo" in kinds:
                names.append(
                    tr("JPEGs become name.avif, and PNGs keep their names.")
                    if photo_format == "avif"
                    else tr("Photos keep their names.")
                )
            names.append(tr("Each original is only replaced once its compressed version is checked."))
            hint = " ".join(names)
        elif custom:
            hint = tr("Files from an added folder keep their subfolders in here.")
        else:
            # The names go here rather than in the radio button, whose text can't wrap.
            endings = [f".{container}"] if "video" in kinds else []
            if "photo" in kinds:
                endings += [f".{photo_files.output_extension('jpeg', photo_format)}", ".png"]
            named = endings[-1] if len(endings) == 1 else tr("{list} or {last}", list=", ".join(endings[:-1]), last=endings[-1])
            hint = tr("Copies are named name_smaller{endings}. Your originals are kept as they are.", endings=named)
        self.output_hint.setText(hint)
        self.drop_zone.set_text(self._kind_choice(), replace)
        self.chk_surround.setEnabled(container == "mp4")
        self.chk_surround.setToolTip(tr(SURROUND_TIPS[container]))

    def _watch_settings(self) -> None:
        """Changing a setting can make finished videos worth compressing again: see QueueItem.worth_redoing."""
        for combo in (
            self.kinds_combo,
            self.encoder_combo,
            self.speed_combo,
            self.codec_combo,
            self.format_combo,
            self.photo_format_combo,
        ):
            combo.currentIndexChanged.connect(self._on_settings_changed)
        self.quality_slider.valueChanged.connect(self._on_settings_changed)
        self.photo_quality_slider.valueChanged.connect(self._on_settings_changed)
        self.out_edit.textChanged.connect(self._on_settings_changed)
        for button in (
            self.out_same,
            self.out_custom,
            self.out_replace,
            self.chk_trash,
            self.chk_overwrite,
            self.chk_skip_done,
            self.chk_skip_compact,
            self.chk_surround,
        ):
            button.toggled.connect(self._on_settings_changed)

    def _on_settings_changed(self) -> None:
        if not self.running:
            thread = self.estimate_thread
            if thread is not None and thread.settings.estimated_alike() != self._settings_now().estimated_alike():
                self._cancel_estimate()  # it no longer says what Start would do
            self.showing_summary = False  # say what Start does now instead
            self._refresh()

    def _update_sleep_blocker(self) -> None:
        self.sleep_blocker.set(self.running and not self.paused and self.chk_awake.isChecked())

    def _update_priority(self) -> None:
        """Put the running file's compressing at the priority chosen, and on Windows the app too, for photos."""
        low = self.chk_low_priority.isChecked()
        if sys.platform == "win32":
            encode_job.set_priority(os.getpid(), low and self.running)
        if self.thread is not None:
            self.thread.job.set_low_priority(low)

    def _usable_gpu(self, mode: str, codec: str) -> str | None:
        """The graphics card the encoder setting gives for a codec: "nvenc", "qsv", "amf", "vaapi", or None for the CPU."""
        gpus = self.gpus or GpuEncoders()
        if codec == "av1":
            return "nvenc" if mode in ("auto", "nvenc") and gpus.nvenc.av1 else None
        if mode == "auto":
            return next((gpu for gpu in GPU_MODES if self._gpu_found(gpu)), None)
        return mode if mode in GPU_MODES and self._gpu_found(mode) else None

    def _gpu_found(self, gpu: str) -> bool:
        gpus = self.gpus or GpuEncoders()
        return gpus.nvenc.hevc if gpu == "nvenc" else gpus.find(gpu) is not None

    def _update_encoder_hint(self) -> None:
        mode = self.encoder_combo.currentData()
        gpu = self._usable_gpu(mode, "hevc")
        if mode == "off":
            text = tr("Many times slower than the GPU, for files that are barely smaller.")
        elif self.gpus is None:
            text = tr("Looking for a graphics card…")
        elif gpu is None:
            text = tr("No graphics card that can encode was found, so the CPU will encode. This is much slower.")
        else:
            text = tr(GPU_FOUND[gpu])
        self.encoder_hint.setText(text)
        self._update_codec_hint()

    def _on_gpu_checked(self, gpus: GpuEncoders) -> None:
        self.gpus = gpus
        for gpu in GPU_MODES:
            if self._gpu_found(gpu):
                continue
            index = self.encoder_combo.findData(gpu)
            missing = self.encoder_combo.model().item(index)
            missing.setEnabled(False)
            text, tip = GPU_MISSING[gpu]
            missing.setText(tr(text))
            missing.setToolTip(tr(tip))
            if self.encoder_combo.currentData() == gpu:
                self.encoder_combo.setCurrentIndex(0)
        if not gpus.nvenc.av1:
            av1_item = self.codec_combo.model().item(1)
            av1_item.setEnabled(False)
            av1_item.setText(tr("AV1 (needs an RTX 40 GPU)"))
            av1_item.setToolTip(tr("Encoding AV1 needs an NVIDIA RTX 40-series graphics card or newer."))
            if self.codec_combo.currentData() == "av1":
                self.codec_combo.setCurrentIndex(0)
        self._update_encoder_hint()

    def _on_jpegtran_checked(self, jpegtran: str | None) -> None:
        self.jpegtran, self.jpegtran_checked = jpegtran, True
        if jpegtran is None:
            index = self.photo_format_combo.findData(photo_files.LOSSLESS)
            lossless_item = self.photo_format_combo.model().item(index)
            lossless_item.setEnabled(False)
            lossless_item.setText(tr("JPEG, lossless (not available here)"))
            lossless_item.setToolTip(tr("Lossless JPEGs need jpegtran, from libjpeg-turbo, which wasn't found."))
            if self.photo_format_combo.currentData() == photo_files.LOSSLESS:
                self.photo_format_combo.setCurrentIndex(self.photo_format_combo.findData("jpeg"))
        self._update_photo_hints()

    def _current_job_settings(self) -> JobSettings | None:
        """The settings to start a batch with, once they're checked: None if they can't be used as they are."""
        if not self._settings_usable():
            return None
        if self.out_custom.isChecked() and not self.out_edit.text().strip():
            QMessageBox.information(self, APP_NAME, tr("Choose the folder to save the compressed files in."))
            self._choose_output_dir()
            if not self.out_edit.text().strip():
                return None
        return self._settings_now()

    def _settings_usable(self) -> bool:
        """Whether the encoders the settings need are here; if not, say so. Waits for the start-up checks if need be."""
        kinds = KINDS[self._kind_choice()]
        if "video" in kinds:
            if self.encoder_combo.currentData() != "off" and self.gpus is None:
                self._on_gpu_checked(detect_gpus(self.ffmpeg))  # the start-up check has not reported yet
            mode = self.encoder_combo.currentData()  # Automatic now, if the card chosen isn't there
            codec = self.codec_combo.currentData()
            if codec == "av1" and self._usable_gpu(mode, codec) is None:
                QMessageBox.warning(
                    self, APP_NAME, tr("AV1 needs an NVIDIA RTX 40 GPU. Set the encoder to Automatic, or choose H.265.")
                )
                return False
            if mode in GPU_MODES and self._usable_gpu(mode, codec) is None:
                QMessageBox.warning(self, APP_NAME, tr("No usable graphics card of that kind was found. Choose Automatic or CPU."))
                return False
        if "photo" in kinds and self.photo_format_combo.currentData() == photo_files.LOSSLESS:
            if not self.jpegtran_checked:
                self._on_jpegtran_checked(working_jpegtran())  # the start-up check has not reported yet
            if self.jpegtran is None:
                QMessageBox.warning(
                    self,
                    APP_NAME,
                    tr("Lossless JPEGs need jpegtran, which this copy of the app doesn't have. Choose JPEG or AVIF."),
                )
                return False
        return True

    def _settings_now(self) -> JobSettings:
        """The settings as the controls show them, unchecked: see _current_job_settings."""
        mode = self.encoder_combo.currentData()
        codec = self.codec_combo.currentData()
        nvenc = (self.gpus or GpuEncoders()).nvenc
        replace = self.out_replace.isChecked()
        folder = self.out_edit.text().strip()
        output_dir = Path(folder) if self.out_custom.isChecked() and folder else None

        level, speed = self.quality_slider.value(), self.speed_combo.currentIndex()
        _, crf, hevc_cq, av1_cq, _ = QUALITY_LEVELS[level]
        _, cpu_preset, crf_change, nvenc_preset, tune, multipass, _ = SPEED_LEVELS[speed]
        if tune == "uhq" and not nvenc.uhq:
            tune = "hq"  # older GPUs and drivers lack it
        cq = (av1_cq if codec == "av1" else hevc_cq) + (compress_mp4.HQ_TUNE_CQ_OFFSET if tune == "hq" else 0)
        if codec == "av1":
            # Measured: the slower p7 preset and two-pass make AV1 no smaller, only slower.
            nvenc_preset, multipass = "p5", False
        gpu = self._usable_gpu(mode, codec)
        hardware = (self.gpus or GpuEncoders()).find(gpu) if gpu not in (None, "nvenc") else None
        if gpu == "nvenc":
            encoder = compress_mp4.NVENC_ENCODERS[codec]
        elif hardware is not None:
            encoder = hardware.encoder
        else:
            encoder = "libx265"
        _, jpeg_quality, avif_quality, _ = PHOTO_QUALITY_LEVELS[self.photo_quality_slider.value()]
        return JobSettings(
            encoder=encoder,
            crf=crf + crf_change,
            cpu_preset=cpu_preset,
            nvenc_cq=cq,
            nvenc_preset=nvenc_preset,
            nvenc_tune=tune,
            nvenc_multipass=multipass,
            container=self.format_combo.currentData(),
            output_dir=output_dir,
            overwrite=self.chk_overwrite.isChecked() and not replace,
            keep_surround=self.chk_surround.isChecked(),
            replace=replace,
            trash=self.chk_trash.isChecked(),
            skip_codecs=frozenset(COMPACT_CODECS) if self.chk_skip_compact.isChecked() else frozenset(),
            skip_done=self.chk_skip_done.isChecked(),
            kinds=KINDS[self._kind_choice()],
            photo_format=self.photo_format_combo.currentData() or "jpeg",
            jpeg_quality=jpeg_quality,
            avif_quality=avif_quality,
            hardware=hardware,
            hw_quality=HW_QUALITY[hardware.quality_kind][level] if hardware else 0,
            hw_preset=HW_PRESETS[hardware.api][speed] if hardware else "",
        )

    # ------------------------------------------------------------ adding and removing

    def add_paths(self, paths: list[Path]) -> None:
        """Queue videos and photos, and every one in folders. Folders are searched in the background."""
        if not self.scans_pending:
            self.scan_found, self.scan_new = 0, Counter()
        files: list[tuple[Path, Path, int]] = []
        for path in paths:
            if path.is_dir():
                self._search(path)
            elif path.is_file() and video_files.is_video_name(path.name, ALL_EXTENSIONS):
                try:
                    files.append((path, path.parent, path.stat().st_size))
                except OSError:
                    continue
        self.showing_summary = False
        if files:
            self._on_found(files)
        if not self.scans_pending:
            self._report_added()
        else:
            self._refresh()

    def _search(self, folder: Path) -> None:
        """Look for the videos and photos in a folder, in the background: see _on_found_in_folder."""
        self.added_folders.setdefault(path_key(folder), folder)
        self.scans_pending.append(folder)
        self.scanner.submit(self._scan, folder)

    def _scan(self, folder: Path) -> None:
        try:
            scan_folder(folder, self.bridge.found.emit, self.closing)
        finally:
            if not self.closing.is_set():
                self.bridge.scan_finished.emit(folder)

    def _rescan(self) -> None:
        """Look in the queue's folders again, as if the queue were cleared and they were added anew.

        Each file keeps its row: one still there goes back to waiting, and one no longer there
        leaves once the search ends. New files join at the end. Files that took their original's
        place stay done, and the app's own compressed files are never queued: see _on_found_in_folder.
        Files of a kind not shown are searched for again too, so they're up to date when shown.
        """
        if self.running or self.scans_pending:
            return
        rows: dict[str, QueueItem] = {}  # the ones the search must find again
        gone: list[QueueItem] = []
        for item in self.model.all_items:
            if item.replaced:
                continue
            if path_key(item.base_dir) in self.added_folders:
                rows[path_key(item.path)] = item
            else:  # added on its own
                try:
                    self._note_size(item, item.path.stat().st_size)
                except OSError:
                    gone.append(item)
                    continue
            item.reset()
            item.anyway = False
        wanted = {path_key(item.base_dir) for item in self.model.all_items}
        folders = [folder for key, folder in self.added_folders.items() if key in wanted]
        self._remove_items(gone)
        self.model.refresh_all()
        self.overall.setValue(0)  # the last batch's progress no longer applies
        self.rescan = Rescan(rows, gone=gone)
        self.scan_found, self.scan_new = 0, Counter()
        for folder in folders:
            self._search(folder)
        if folders:
            self._refresh()
        else:
            self._finish_rescan()

    def _finish_rescan(self) -> None:
        rescan, self.rescan = self.rescan, None
        if rescan is None:
            return
        queued = {id(item) for item in self.model.all_items}
        missing = [  # but a file that ran in the meantime keeps its row, to show what happened
            item
            for key, item in rescan.rows.items()
            if key not in rescan.seen and id(item) in queued and item.status in READY
        ]
        self._remove_items(missing)
        if self.batch_started > rescan.started:  # Start was pressed during the search: say how that goes
            return
        kinds = self.model.kinds
        new = self.scan_new
        shown_new = count_words(new["video"] * ("video" in kinds), new["photo"] * ("photo" in kinds), "new")
        added = self._added_shown()
        found = tr("Found {files}.", n=added, files=shown_new) if added else tr(NONE_NEW[self._kind_choice()])
        gone = [item for item in rescan.gone + missing if item.kind in kinds]
        if gone:
            found += " " + ntr(
                "{files} is no longer there, so it left the queue.",
                "{files} are no longer there, so they left the queue.",
                len(gone),
                files=describe(gone),
            )
        settings = self._settings_now()
        title, detail = self._idle_status(self._ready_items(settings), settings)
        self.status_title.setText(title)
        self.status_detail.setText(f"{found} {detail}")
        self.showing_summary = True  # keep the message until something changes

    def _on_found_in_folder(self, entries: list[tuple[Path, Path, int]]) -> None:
        """Files a folder search found. The app's own compressed files are left out, and during a rescan,
        files already queued are ticked off instead of added again."""
        rescan, new = self.rescan, []
        for entry in entries:
            key = path_key(entry[0])
            if rescan is not None and key in rescan.rows:
                rescan.seen.add(key)
                self._note_size(rescan.rows[key], entry[2])
            elif key not in self.outputs_made:
                new.append(entry)
        self.scan_found += len(entries) - len(new)
        self._on_found(new)

    def _note_size(self, item: QueueItem, size: int) -> None:
        """A queued file's size, as found again: if it changed, so did the file, so probe it again."""
        if size != item.size and item is not self.current:
            item.size, item.info = size, None
            if item.kind in self.model.kinds:
                self.pool.submit(self._probe_item, item)
            self.model.refresh(item)

    def _added_shown(self) -> int:
        """How many files the searches since the last add or rescan queued, of the kinds shown."""
        return sum(self.scan_new[kind] for kind in self.model.kinds)

    def _on_found(self, entries: list[tuple[Path, Path, int]]) -> None:
        added = self.model.add(entries)
        self.scan_found += len(entries)
        self.scan_new.update(item.kind for item in added)
        shown = [item for item in added if item.kind in self.model.kinds]  # the others are probed once shown
        for item in shown:
            self.pool.submit(self._probe_item, item)
        if self.running and self.job_settings is not None:
            joining = [item for item in shown if item.kind in self.job_settings.kinds]
            self.batch.extend(joining)
            self.batch_sizes.total += sum(item.size for item in joining)
            self._update_running_status()
        self._refresh()

    def _on_scan_finished(self, folder: Path) -> None:
        if folder in self.scans_pending:
            self.scans_pending.remove(folder)
        if not self.scans_pending:
            self._report_added()

    def _report_added(self) -> None:
        if self.rescan is not None:
            self._finish_rescan()
            return
        self._refresh()
        if self.running or self._added_shown():
            return
        choice = self._kind_choice()
        hidden = self.scan_new["video"] + self.scan_new["photo"]
        if hidden:  # only kinds of file that aren't shown
            files = count_words(self.scan_new["video"], self.scan_new["photo"])
            self.status_title.setText(tr(FOUND_HIDDEN[choice], n=hidden, files=files))
            self.status_detail.setText(
                tr("Choose “Videos and photos” under Compress, in the settings, to add them to the queue.")
            )
        elif self.scan_found:
            self.status_title.setText(tr("Those files are already in the queue."))
            self.status_detail.setText("")
        else:
            extensions = set()
            if "video" in KINDS[choice]:
                extensions |= compress_mp4.SUPPORTED_EXTENSIONS
            if "photo" in KINDS[choice]:
                extensions |= photo_files.PHOTO_EXTENSIONS
            self.status_title.setText(tr(NONE_FOUND[choice]))
            self.status_detail.setText(tr("Supported: {formats}", formats=", ".join(sorted(e[1:] for e in extensions))))
        self.showing_summary = True  # keep the message until something changes

    def _probe_item(self, item: QueueItem) -> None:
        if not self.closing.is_set():
            info = probe(self.ffmpeg, item.path) if item.kind == "video" else photo_files.probe_photo(item.path)
            self.bridge.probed.emit(item, info, self.history.find(item.path))

    def _on_probed(self, item: QueueItem, info: MediaInfo, past: Record | None) -> None:
        item.info, item.past = info, past
        self.model.refresh(item)

    def _choose_files(self) -> None:
        def patterns(extensions: set[str]) -> str:
            return " ".join(f"*{ext}" for ext in sorted(extensions))

        filters = {
            "video": tr("Videos ({patterns})", patterns=patterns(compress_mp4.SUPPORTED_EXTENSIONS)),
            "photo": tr("Photos ({patterns})", patterns=patterns(photo_files.PHOTO_EXTENSIONS)),
        }
        choice = self._kind_choice()
        wanted = [filters[kind] for kind in ("video", "photo") if kind in KINDS[choice]]
        if len(wanted) > 1:
            wanted.insert(0, tr("Videos and photos ({patterns})", patterns=patterns(ALL_EXTENSIONS)))
        files, _ = QFileDialog.getOpenFileNames(
            self,
            tr(ADD_FILES_TITLES[choice]),
            self.settings.value("last_dir", ""),
            ";;".join([*wanted, tr("All files (*)")]),
        )
        if files:
            self.settings.setValue("last_dir", str(Path(files[0]).parent))
            self.add_paths([Path(f) for f in files])

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, tr(ADD_FOLDER_TITLES[self._kind_choice()]), self.settings.value("last_dir", "")
        )
        if folder:
            self.settings.setValue("last_dir", folder)
            self.add_paths([Path(folder)])

    def _choose_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Save compressed files in"), self.out_edit.text())
        if folder:
            self.out_edit.setText(str(Path(folder)))
            self.out_custom.setChecked(True)

    def _selected_items(self) -> list[QueueItem]:
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        return [self.model.items[row] for row in rows]

    def _remove_items(self, items: list[QueueItem]) -> None:
        doomed = [item for item in items if item is not self.current]
        if not doomed:
            self._refresh()
            return
        doomed_ids = {id(item) for item in doomed}
        self.model.remove(doomed)
        self.batch = [item for item in self.batch if id(item) not in doomed_ids]
        self.batch_cursor = 0
        if self.running:
            self.batch_sizes = BatchSizes.of(self.batch)
        self.showing_summary = False
        self._refresh()

    def _remove_selected(self) -> None:
        self._remove_items(self._selected_items())

    def _clear_completed(self) -> None:
        self._remove_items([i for i in self.model.items if i.status in CLEARABLE])

    def _requeue(self, item: QueueItem) -> None:
        item.reset()
        item.anyway = True
        if self.running:
            if item not in self.batch:
                self.batch.append(item)
            self.batch_cursor = 0
            self.batch_sizes = BatchSizes.of(self.batch)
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
        self._context_menu(self.model.items[index.row()]).exec(self.table.viewport().mapToGlobal(pos))

    def _context_menu(self, item: QueueItem) -> QMenu:
        menu = QMenu(self)
        video = item.kind == "video"
        if item.status is Status.DONE and item.output and item.output.exists():
            output = item.output
            menu.addAction(tr("Play compressed video") if video else tr("Open compressed photo"), lambda: open_file(output))
            menu.addAction(
                tr("Show compressed video in folder") if video else tr("Show compressed photo in folder"),
                lambda: show_in_explorer(output),
            )
            menu.addSeparator()
        if not item.replaced:
            menu.addAction(tr("Play original") if video else tr("Open original"), lambda: open_file(item.path))
            menu.addAction(tr("Show original in folder"), lambda: show_in_explorer(item.path))
            menu.addSeparator()
            preview = menu.addAction(tr("Preview with these settings…"), lambda: self._preview(item))
            preview.setToolTip(tr(PREVIEW_TIP))
            preview.setEnabled(not self.running)  # it would take the graphics card and processor from the batch
            menu.setToolTipsVisible(True)
        if item.status in (Status.FAILED, Status.SKIPPED, Status.KEPT):
            menu.addSeparator()
            menu.addAction(tr("Try again"), lambda: self._requeue(item))
            if item.error:
                menu.addAction(tr("Copy error details"), lambda: QApplication.clipboard().setText(item.error))
        menu.addSeparator()
        remove = menu.addAction(tr("Remove from queue"), self._remove_selected)
        remove.setEnabled(item is not self.current)
        return menu

    def _preview(self, item: QueueItem) -> None:
        if self.running or not self._settings_usable():
            return
        dialog = PreviewDialog(self.ffmpeg, self.jpegtran, item, self._settings_now(), self.chk_low_priority.isChecked(), self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()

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

    def _ready_items(self, settings: JobSettings) -> list[QueueItem]:
        """What Start compresses: the waiting files of the kinds chosen, and the finished ones these settings would change."""
        return [
            item
            for item in self.model.items
            if item.kind in settings.kinds and (item.status in READY or item.worth_redoing(settings))
        ]

    def _start_batch(self) -> None:
        if not self._ready_items(self._settings_now()):
            return
        settings = self._current_job_settings()
        if settings is None:
            return
        ready = self._ready_items(settings)
        if not ready:
            return
        if settings.replace and not self._confirm_replacing(ready, settings.trash):
            return
        self._cancel_estimate()  # it would slow the batch down, and the batch says how it goes anyway
        self._hide_tray()
        for item in ready:
            item.reset()
        self.model.refresh_all()
        self.job_settings = settings
        self.batch = ready
        self.batch_cursor = 0
        self.batch_sizes = BatchSizes.of(ready)
        self.claimed_outputs = set()
        self.batch_started = time.monotonic()
        self.running = True
        self.stop_requested = False
        self.paused, self.paused_for = False, 0.0
        self.showing_summary = False
        self.overall.setValue(0)
        self._update_sleep_blocker()
        self._update_priority()
        self._refresh()
        self._start_next()

    def _confirm_replacing(self, items: list[QueueItem], trash: bool) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(APP_NAME)
        box.setText(tr("Replace {files} with compressed versions?", n=len(items), files=describe(items, "original")))
        where = (
            tr("The originals go to the {trash}, so you can get them back until you empty it.", trash=trash_name())
            if trash
            else tr(
                "The originals are deleted for good: you can't get them back. To keep them in the "
                "{trash} instead, tick “{setting}”.",
                trash=trash_name(),
                setting=self.chk_trash.text(),
            )
        )
        how = []
        kinds = Counter(item.kind for item in items)
        if kinds["video"]:
            quality = tr(QUALITY_LEVELS[self.quality_slider.value()][0])
            codec = self.codec_combo.currentText().split(" (")[0]
            how.append(
                tr(
                    "Videos are compressed at “{quality}” quality, as {codec} {format}.",
                    quality=quality,
                    codec=codec,
                    format=self.format_combo.currentText(),
                )
            )
        if kinds["photo"]:
            photo_format = self.photo_format_combo.currentData()
            quality = tr(PHOTO_QUALITY_LEVELS[self.photo_quality_slider.value()][0])
            if photo_format == photo_files.LOSSLESS:
                how.append(tr("Photos are made smaller without changing a pixel."))
            elif photo_format == "avif":
                how.append(tr("JPEG photos become AVIF at “{quality}” quality, so photo.jpg becomes photo.avif.", quality=quality))
            else:
                how.append(tr("JPEG photos are compressed at “{quality}” quality.", quality=quality))
        checked = tr(
            "Each compressed version is checked before it takes its original's place, and keeps its name and dates. "
            "Originals that wouldn't get at least {saving} smaller ({lossless} when nothing is lost) stay as they are.",
            saving=percent(video_files.MIN_SAVING),
            lossless=percent(video_files.LOSSLESS_MIN_SAVING),
        )
        box.setInformativeText(f"{' '.join(how)} {checked}\n\n{where}")
        replace = box.addButton(tr("Replace originals"), QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(box.addButton(QMessageBox.StandardButton.Cancel))
        box.exec()
        return box.clickedButton() is replace

    def _output_path_for(self, item: QueueItem, settings: JobSettings) -> Path:
        ext = f".{settings.extension(item.media)}"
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
        # Two queued files (say clip.mov and clip.avi, or photo.jpg and photo.jpeg) must never write to the same file.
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
            if self.paused:  # between files: Resume starts the next one
                self._update_running_status()
                self._refresh()
                return
            item = self._next_waiting()
            if item is None:
                self._finish_batch()
                return
            item.ran_with = settings
            placement = self._place(item, settings)
            self.model.refresh(item)
            if placement is not None:
                break
            self.batch_sizes.add_finished(item)  # skipped or failed as it was placed

        if placement.output is not None:
            self.claimed_outputs.add(path_key(placement.output))
        item.writing = placement.partial
        if item.kind == "photo":
            self._start_photo(item, placement, settings)
            return
        encoder = "libx265" if item.cpu_only else settings.encoder
        cmd = video_command(self.ffmpeg, settings, encoder, item.path, placement.partial)
        item.status, item.progress, item.speed, item.error = Status.ENCODING, 0.0, None, ""
        item.encoder = encoder
        item.detail = ""
        if encoder != settings.encoder:
            item.detail = tr("On {encoder}: the GPU couldn't encode this video", encoder=tr(ENCODER_LABELS[encoder]))
        self.current = item
        self.thread = EncodeThread(
            EncodeJob(cmd, item.info.duration if item.info else None, self.chk_low_priority.isChecked()),
            self.ffmpeg,
            item.path,
            item.info,
            placement,
            settings.skip_codecs,
            Memory(self.history, item, settings),
        )
        self.thread.progressed.connect(self._on_progress)
        self.thread.finished.connect(self._on_job_finished)
        self.thread.start()
        self.model.refresh(item)
        self._update_running_status()

    def _start_photo(self, item: QueueItem, placement: Placement, settings: JobSettings) -> None:
        item.status, item.progress, item.speed, item.error, item.detail = Status.ENCODING, None, None, "", ""
        item.encoder = "png" if item.media == "png" else settings.photo_format
        self.current = item
        job = PhotoJob(item.path, placement.partial, settings.photo_settings(), self.jpegtran, self.chk_low_priority.isChecked())
        memory = Memory(self.history, item, settings)
        self.thread = PhotoThread(job, item.path, item.info, placement, settings.min_saving(item.media), memory)
        self.thread.progressed.connect(self._on_progress)
        self.thread.finished.connect(self._on_job_finished)
        self.thread.start()
        self.model.refresh(item)
        self._update_running_status()

    def _next_waiting(self) -> QueueItem | None:
        """The next file in the batch to compress. Files only stop waiting in the batch's order,
        so the search goes on from where the last one ended; _requeue starts it over."""
        while self.batch_cursor < len(self.batch):
            item = self.batch[self.batch_cursor]
            if item.status is Status.WAITING:
                return item
            self.batch_cursor += 1
        return None

    def _place(self, item: QueueItem, settings: JobSettings) -> Placement | None:
        """Where the item's compressed version goes, or None after marking it skipped or failed."""
        if not item.path.is_file():
            item.status, item.detail = Status.FAILED, tr("The original isn't there anymore")
            item.error = tr("{path} was moved, renamed or deleted after it was added.", path=item.path)
            return None
        ext = settings.extension(item.media)
        if settings.replace:
            final = video_files.replacement_path(item.path, ext)
            if not video_files.same_file_name(final, item.path) and final.exists():
                item.status, item.skip = Status.SKIPPED, Skip.EXISTS
                item.detail = tr("{name} already exists", name=final.name)
                item.note = (
                    tr("There's already a different file named {name} here, so this video was left alone.", name=final.name)
                    if item.kind == "video"
                    else tr("There's already a different file named {name} here, so this photo was left alone.", name=final.name)
                )
                return None
            return Placement(partial=video_files.partial_path(final, ext), final=final, trash=settings.trash)

        out = self._output_path_for(item, settings)
        item.output = out
        if out.exists() and not settings.overwrite:
            item.status, item.skip, item.detail = Status.SKIPPED, Skip.EXISTS, tr("Output already exists")
            return None
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            item.status, item.detail, item.error = Status.FAILED, tr("Can't create the output folder"), str(exc)
            return None
        return Placement(partial=video_files.partial_path(out, ext), output=out)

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
        if thread.info is not None:
            item.info = thread.info
        item.past = thread.memory.past

        # Once there is an outcome, video_files has dealt with the files: never touch them here.
        if thread.skip is not None:
            item.status, item.skip = Status.SKIPPED, thread.skip.skip
            item.detail, item.note = thread.skip.detail, thread.skip.note
            remove_quietly(item.writing)  # never started, but an earlier run may have left one
            if item.output:
                self.claimed_outputs.discard(path_key(item.output))
            item.output = None
        elif thread.outcome is not None:
            self._apply_outcome(item, thread.outcome)
        elif job.cancelled:
            item.status, item.detail = Status.STOPPED, ""
            remove_quietly(item.writing)
        elif job.returncode != 0 and item.encoder in compress_mp4.GPU_ENCODERS:
            # Some videos are beyond the GPU encoder (4:2:2 colour, huge frames, ...): redo them on the CPU.
            remove_quietly(item.writing)
            if item.output:
                self.claimed_outputs.discard(path_key(item.output))
            item.cpu_only = True
            item.status, item.detail, item.error = Status.WAITING, tr("GPU couldn't encode this video; CPU is next"), job.error_text
        else:
            item.status = Status.FAILED
            item.error = job.error_text or tr("ffmpeg stopped with exit code {code}", code=job.returncode)
            item.detail = short_error(item.error)
            remove_quietly(item.writing)
        item.writing = None
        item.progress = item.speed = None
        item.paused = False
        if item.status in FINISHED:
            item.anyway = False
            self.batch_sizes.add_finished(item)
        self.model.refresh(item)
        self._start_next()

    def _apply_outcome(self, item: QueueItem, outcome: Outcome) -> None:
        item.note = outcome.details if outcome.verdict is not Verdict.FAILED else ""
        if outcome.verdict is Verdict.SAVED and outcome.path is not None:
            item.status, item.output = Status.DONE, outcome.path
            self.outputs_made.add(path_key(outcome.path))
            item.replaced = self.job_settings is not None and self.job_settings.replace
            try:
                item.output_size = outcome.path.stat().st_size
            except OSError:
                item.output_size = None
            if item.output_size is not None:
                change = (item.output_size - item.size) / item.size if item.size else 0.0
                item.detail = f"{human_size(item.output_size)}  ({percent(change, signed=True)})"
            self.last_output_dir = outcome.path.parent
        elif outcome.verdict is Verdict.KEPT:
            item.status, item.detail, item.output = Status.KEPT, outcome.reason, None
        else:
            item.status, item.detail, item.output = Status.FAILED, outcome.reason, None
            item.error = outcome.details or outcome.reason

    def _request_stop(self) -> None:
        self.stop_requested = True
        if self.thread is not None:
            self.thread.job.cancel()
        elif self.paused:  # between files: nothing to wait for
            self._finish_batch()
            return
        self.btn_start.setText(tr("Stopping…"))
        self.btn_start.setEnabled(False)
        self.btn_pause.setEnabled(False)

    def _toggle_pause(self) -> None:
        """Hold the batch where it is, or go on with it. A photo being compressed is finished first: it takes a moment."""
        if not self.running or self.stop_requested:
            return
        self.paused = not self.paused
        now = time.monotonic()
        if self.paused:
            self.paused_since = now
        else:
            self.paused_for += now - self.paused_since
        self._update_sleep_blocker()
        if self.thread is not None:
            self.thread.job.set_paused(self.paused)
            if self.current is not None:
                self.current.paused = self.paused and self.current.kind == "video"  # a photo is finished first
                self.model.refresh(self.current)
        elif not self.paused:
            self._start_next()
            return
        self._update_running_status()
        self._refresh()

    def _paused_time(self) -> float:
        """How long the batch has been paused, all told."""
        return self.paused_for + (time.monotonic() - self.paused_since if self.paused else 0.0)

    def _update_running_status(self) -> None:
        sizes = self.batch_sizes
        total = sizes.total or 1
        finished, skipped = sizes.finished, sizes.skipped
        current = self.current
        partial = current.size * (current.progress or 0.0) if current else 0.0
        fraction = min(1.0, (finished + partial) / total)
        self.overall.setValue(round(fraction * 1000))
        paused = self.paused and not self.stop_requested
        if paused:
            self.setWindowTitle(tr("Paused · {percent}  ·  {app}", percent=percent(fraction), app=APP_NAME))
        else:
            self.setWindowTitle(f"{percent(fraction)}  ·  {APP_NAME}")
        if self.job_settings is None:
            return
        if paused and current is None:  # between files
            self.status_title.setText(
                tr("Paused, with {done} of {total} done.", done=number(sizes.count), total=number(len(self.batch)))
            )
            self.status_detail.setText(tr("Press Resume to go on with the next file."))
            return
        if current is None:
            return

        position = min(sizes.count + 1, len(self.batch))
        name, of, files = current.path.name, number(position), number(len(self.batch))
        self.status_title.setText(
            tr("Paused at {position} of {total}:  {name}", position=of, total=files, name=name)
            if paused
            else tr("Compressing {position} of {total}:  {name}", position=of, total=files, name=name)
        )
        if current.kind == "photo":
            parts = [tr("Photo · {format}", format=tr(PHOTO_ENCODER_LABELS.get(current.encoder, current.encoder)))]
        else:
            parts = [tr(ENCODER_LABELS[current.encoder])] if current.encoder in ENCODER_LABELS else []
        if paused:
            parts.append(
                tr("The photo is being finished first.")
                if current.kind == "photo"
                else tr("Press Resume to go on from where it is.")
            )
            self.status_detail.setText("  ·  ".join(parts))
            return
        if current.speed:
            parts.append(tr("{speed}× real time", speed=number(current.speed, 1)))
        elapsed = time.monotonic() - self.batch_started - self._paused_time()
        encoded = finished - skipped + partial  # skipped files took no time, so leave them out of the rate
        if elapsed > 8 and encoded > 0:
            parts.append(human_eta((total - finished - partial) * elapsed / encoded))
        self.status_detail.setText("  ·  ".join(parts))

    def _finish_batch(self) -> None:
        stopped = self.stop_requested
        paused_for = self._paused_time()
        self.running = self.stop_requested = self.paused = False
        self.btn_pause.setEnabled(True)
        self._update_sleep_blocker()
        self._update_priority()
        self.setWindowTitle(APP_NAME)

        settings = self.job_settings
        replacing = settings is not None and settings.replace
        done = [i for i in self.batch if i.status is Status.DONE]
        failed = [i for i in self.batch if i.status is Status.FAILED]
        kept = [i for i in self.batch if i.status is Status.KEPT]
        exists = [i for i in self.batch if i.status is Status.SKIPPED and i.skip is Skip.EXISTS]
        compact = [i for i in self.batch if i.status is Status.SKIPPED and i.skip is Skip.COMPACT]
        extras = [i for i in self.batch if i.status is Status.SKIPPED and i.skip is Skip.EXTRAS]
        unsuitable = [i for i in self.batch if i.status is Status.SKIPPED and i.skip is Skip.UNSUITABLE]
        earlier = [i for i in self.batch if i.status is Status.SKIPPED and i.skip is Skip.BEFORE]
        left_alone = compact + extras + unsuitable + earlier  # skipped for what they are, or were done before
        before = sum(i.size for i in done)
        after = sum(i.output_size or 0 for i in done)
        elapsed = time.monotonic() - self.batch_started - paused_for

        details = []
        if stopped:
            title = tr("Stopped.")
            details.append(tr("The unfinished file was deleted. Press Start to continue with the rest."))
        elif done:
            files, n = describe(done), len(done)
            if before > after:
                saved, smaller = human_size(before - after), percent((before - after) / before)
                if replacing:
                    title = tr(
                        "Done: {files} replaced by smaller versions, {size} saved ({percent} smaller)",
                        n=n,
                        files=files,
                        size=saved,
                        percent=smaller,
                    )
                else:
                    title = tr(
                        "Done: {files} compressed, {size} saved ({percent} smaller)", n=n, files=files, size=saved, percent=smaller
                    )
            elif replacing:
                title = tr("Done: {files} replaced by smaller versions", n=n, files=files)
            else:
                title = tr("Done: {files} compressed", n=n, files=files)
            details.append(tr("Took {time}", time=human_elapsed(elapsed)))
            if replacing and settings.trash:
                details.append(tr("Empty the {trash} to free the space", trash=trash_name()))
        elif failed:
            title = tr("Compression failed.")
        elif kept and not (exists or left_alone):
            title = tr("Nothing replaced: compressing wouldn't have saved enough space.")
        elif earlier and len(earlier) == len(left_alone) and not (exists or kept):
            title = tr("Nothing to do: every file was done before.")
            details.append(tr("Untick “Skip files done before” to compress them anyway."))
        elif compact and not (exists or kept or extras or unsuitable or earlier):
            title = tr("Nothing to do: every video is already in H.265 or AV1.")
            details.append(tr("Untick “Skip videos already in H.265 or AV1” to compress them anyway."))
        elif extras and not (exists or kept or compact or unsuitable or earlier):
            title = tr("Nothing to do: every photo holds more than the picture, which compressing would lose.")
        elif exists and not (left_alone or kept):
            title = tr("Nothing to do: every output already exists.")
            if not replacing:
                details.append(tr("Tick “Replace outputs that already exist” to redo them."))
        else:
            title = tr("Nothing to do.")
        others = bool(done or failed or kept or exists or earlier)
        if failed and not stopped:
            details.append(ntr("{n} failed (hover over it to see why)", "{n} failed (hover over them to see why)", len(failed)))
        if kept and (done or failed or exists or left_alone):
            details.append(tr("{n} kept, as compressing saved too little", n=len(kept)))
        if earlier and (done or failed or kept or exists or len(left_alone) > len(earlier)):
            details.append(tr("{n} skipped, as done before", n=len(earlier)))
        if compact and (others or extras or unsuitable):
            details.append(tr("{n} skipped, as already in H.265 or AV1", n=len(compact)))
        if extras and (others or compact or unsuitable):
            details.append(tr("{n} skipped, as they hold more than a photo", n=len(extras)))
        if unsuitable:
            details.append(tr("{n} skipped, as the photo format can't hold them", n=len(unsuitable)))
        if exists and (done or failed or left_alone or kept):
            details.append(tr("{n} skipped, as the output already exists", n=len(exists)))

        self.status_title.setText(title)
        self.status_detail.setText("  ·  ".join(details))
        if stopped or not done:
            self.overall.setValue(0)
        self.showing_summary = True
        self._refresh()
        if stopped:
            return
        self._notify(title, "  ·  ".join(details))
        if self.finish_action != "nothing":
            self._count_down_to(self.finish_action)

    def _notify(self, title: str, text: str) -> None:
        """Say the queue is finished: the taskbar button flashes, and, unless the window is in front, a notification shows."""
        QApplication.alert(self)
        if self.isActiveWindow() or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        if self.tray is None:
            self.tray = QSystemTrayIcon(app_icon(), self)
            self.tray.setToolTip(APP_NAME)
            self.tray.activated.connect(lambda _reason: self._come_forward())
            self.tray.messageClicked.connect(self._come_forward)
        self.tray.show()  # a notification needs an icon in the tray, which goes once the window is seen
        self.tray.showMessage(title, text or APP_NAME, app_icon(), 15000)

    def _come_forward(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        self._hide_tray()

    def _hide_tray(self) -> None:
        if self.tray is not None:
            self.tray.hide()

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self._hide_tray()
        super().changeEvent(event)

    def _count_down_to(self, action: str) -> None:
        """Sleep or shut down once the queue is finished, after a minute in which it can be cancelled."""
        self._choose_finish("nothing")  # once only: a later batch doesn't do it again unless asked
        dialog = PowerCountdown(action, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.accepted.connect(lambda: self._power_down(action))
        dialog.open()

    def _power_down(self, action: str) -> None:
        self._save_settings()  # shutting down may not give the window time to close
        self.settings.sync()

        def run() -> None:
            error = power_down(action)
            if error:
                self.bridge.power_failed.emit(action, error)

        threading.Thread(target=run, daemon=True).start()  # sleeping only returns once the computer wakes up

    def _on_power_failed(self, action: str, error: str) -> None:
        message = (
            tr("The computer couldn't be put to sleep:\n\n{error}", error=error)
            if action == "sleep"
            else tr("The computer couldn't be shut down:\n\n{error}", error=error)
        )
        QMessageBox.warning(self, APP_NAME, message)

    # ------------------------------------------------------------ estimating

    def _toggle_estimate(self) -> None:
        if self.estimate_thread is not None:
            self._cancel_estimate()
            self._refresh()
            return
        if self.running or not self._settings_usable():
            return
        settings = self._settings_now()
        ready = self._ready_items(settings)
        if not ready:
            return
        folder = Path(tempfile.mkdtemp(prefix="premo-estimate-"))
        files = [EstimateFile.of(item) for item in ready if not item.left_alone(settings)]
        thread = EstimateThread(self.ffmpeg, self.jpegtran, files, settings, folder, self.chk_low_priority.isChecked())
        thread.progressed.connect(self._on_estimate_progress)
        thread.finished.connect(self._on_estimate_finished)  # a method, so it's called on the GUI thread
        self.estimate_thread = thread
        self.estimate_threads.append(thread)
        self.estimate_progress = (0, 0)
        self.showing_summary = False
        thread.start()
        self._refresh()

    def _cancel_estimate(self) -> None:
        """Stop the estimate running, if one is: it cleans up after itself as it ends."""
        if self.estimate_thread is not None:
            self.estimate_thread.cancel()
            self.estimate_thread = None

    def _on_estimate_progress(self, done: int, total: int) -> None:
        if self.sender() is self.estimate_thread:
            self.estimate_progress = (done, total)
            if not self.running and not self.showing_summary:
                self._refresh()

    def _on_estimate_finished(self) -> None:
        thread = self.sender()
        if not isinstance(thread, EstimateThread) or thread not in self.estimate_threads:
            return
        self.estimate_threads.remove(thread)
        thread.wait()  # it's at its very end
        remove_folder(thread.folder)
        thread.deleteLater()
        if thread is not self.estimate_thread:
            return  # cancelled
        self.estimate_thread = None
        if thread.estimate is not None:
            self.estimate = (thread.settings.estimated_alike(), thread.estimate)
        self.showing_summary = False
        self._refresh()

    def _estimate_text(self, ready: list[QueueItem], settings: JobSettings) -> str:
        """What the estimate says, or how it's going, for the status bar: "" without one."""
        if self.estimate_thread is not None:
            done, total = self.estimate_progress
            return tr("Estimating: trying the settings on a few of the files, {done} of {total}…", done=done, total=total)
        result = self._estimate_for(ready, settings)
        if result is None:
            return ""
        before, after, seconds = result
        took = human_elapsed(max(seconds, 1.0))
        if before - after >= before * 0.01:
            return tr(
                "Estimate: about {size} saved ({percent} smaller), in about {time}.",
                size=human_size(before - after),
                percent=percent((before - after) / before),
                time=took,
            )
        return tr("Estimate: hardly any space saved, in about {time}.", time=took)

    def _estimate_for(self, ready: list[QueueItem], settings: JobSettings) -> tuple[int, int, float] | None:
        """What the estimate says Start would come to with these settings: (bytes before, after, seconds).
        None without an estimate for them, or one that tried none of the kinds of file Start compresses."""
        if self.estimate is None or self.estimate[0] != settings.estimated_alike():
            return None
        estimate = self.estimate[1]
        tried = [item for item in ready if not item.left_alone(settings)]
        if tried and not any(item.kind in estimate.rates for item in tried):
            return None
        return estimate.apply(
            (
                item.kind,
                item.size,
                item.info.duration if item.info else None,
                item.left_alone(settings),
            )
            for item in ready
        )

    # ------------------------------------------------------------ state

    def _refresh(self) -> None:
        items = self.model.items
        settings = self._settings_now()
        ready = [] if self.running else self._ready_items(settings)
        count = len(items)
        self.queue_count.setText(describe(items) if count else "")
        self.stack.setCurrentWidget(self.table if count else self.drop_zone)
        for button in self.queue_buttons:  # the empty queue shows its own Add buttons
            button.setVisible(bool(count))

        self.settings_card.setEnabled(not self.running)
        self.btn_start.setProperty("running", self.running)
        self.btn_start.style().unpolish(self.btn_start)
        self.btn_start.style().polish(self.btn_start)
        if self.running:
            if not self.stop_requested:
                self.btn_start.setText(tr("Stop"))
                self.btn_start.setEnabled(True)
            self.btn_start.setToolTip(tr("Stop compressing (Ctrl+Enter). The unfinished file is deleted."))
        else:
            self.btn_start.setText(tr("Start"))
            self.btn_start.setEnabled(bool(ready))
            if any(item.status in FINISHED for item in ready):
                tip = tr("Compress every waiting file, and the finished ones the settings you changed affect (Ctrl+Enter).")
            elif ready:
                tip = tr("Compress every waiting file (Ctrl+Enter).")
            else:
                tip = tr("Everything in the queue is finished.") if count else tr(ADD_FIRST[self._kind_choice()])
            self.btn_start.setToolTip(tip)
        # Estimate while nothing runs, Pause while a batch does: they take turns in one place.
        self.btn_estimate.setVisible(not self.running)
        self.btn_pause.setVisible(self.running)
        if self.estimate_thread is not None:
            self.btn_estimate.setText(tr("Cancel"))
            self.btn_estimate.setToolTip(tr("Stop estimating."))
            self.btn_estimate.setEnabled(True)
        else:
            self.btn_estimate.setText(tr("Estimate"))
            self.btn_estimate.setToolTip(tr(ESTIMATE_TIP))
            self.btn_estimate.setEnabled(bool(ready))
        self.btn_pause.setText(tr("Resume") if self.paused else tr("Pause"))
        self.btn_pause.setToolTip(tr(RESUME_TIP) if self.paused else tr(PAUSE_TIP))

        selected = self._selected_items() if count else []
        self.btn_rescan.setEnabled(not self.running and not self.scans_pending)
        self.btn_remove.setEnabled(any(item is not self.current for item in selected))
        self.btn_clear.setEnabled(any(i.status in CLEARABLE for i in items))
        output_folder = self._output_folder()
        self.btn_open.setEnabled(output_folder is not None)
        self.btn_open.setToolTip(tr("Open {folder}", folder=output_folder) if output_folder else "")
        self.table_hint.setVisible(bool(count))

        if not self.running and not self.showing_summary:
            if self.scans_pending:
                folder = self.scans_pending[0].name or self.scans_pending[0]
                self.status_title.setText(tr(LOOKING[self._kind_choice()], folder=folder))
                kinds = self.model.kinds
                videos, photos = self.scan_new["video"] * ("video" in kinds), self.scan_new["photo"] * ("photo" in kinds)
                shown = count_words(videos, photos, "new" if self.rescan else "")
                self.status_detail.setText(
                    tr(
                        "{files} found so far. You can press Start already: the rest join the queue as they're found.",
                        n=videos + photos,
                        files=shown,
                    )
                )
            else:
                title, detail = self._idle_status(ready, settings)
                self.status_title.setText(title)
                self.status_detail.setText(detail)

    def _idle_status(self, ready: list[QueueItem], settings: JobSettings) -> tuple[str, str]:
        """The status bar's title and detail while nothing runs: what Start would do."""
        items = self.model.items
        choice = self._kind_choice()
        if not items:
            hidden = len(self.model.all_items)
            if hidden:
                return (
                    tr(ONLY_NOW[choice]),
                    ntr(
                        "Choose “Videos and photos” under Compress to see the {n} file it has.",
                        "Choose “Videos and photos” under Compress to see the {n} files it has.",
                        hidden,
                    ),
                )
            return tr(GET_STARTED[choice]), tr("Drag them onto this window, or use Add files.")
        if ready:
            again = [item for item in ready if item.status in FINISHED]
            total = human_size(sum(item.size for item in ready))
            estimate = self._estimate_text(ready, settings)  # in place of the hint, so the line stays short
            if len(again) == len(ready):
                return (
                    tr("{files} to compress again, {size} in total.", n=len(again), files=describe(again, "finished"), size=total),
                    estimate or tr("The settings you changed affect them. Press Start when you're ready."),
                )
            title = tr("{files} ready, {size} in total.", n=len(ready), files=describe(ready), size=total)
            if estimate:
                return title, estimate
            if again:
                return title, tr(
                    "{n} of them finished before, and the settings you changed affect them. Press Start when you're ready.",
                    n=len(again),
                )
            return title, tr("Press Start when you're ready.")
        title = tr("Everything in the queue is finished.")
        if not settings.replace:  # are copies only held back by being there already?
            overwriting = replace(settings, overwrite=True)
            blocked = [item for item in items if item.worth_redoing(overwriting)]
            if blocked:
                return title, tr(
                    "Tick “Replace outputs that already exist” to compress {files} again with these settings.",
                    n=len(blocked),
                    files=describe(blocked),
                )
        return title, tr(ADD_MORE[choice])

    def closeEvent(self, event) -> None:
        if self.running:
            staged = self._ready_update() if self.restart_command else None
            kind = self.current.kind if self.current else ""
            if staged:
                question = {
                    "video": N_(
                        "A video is still being compressed.\n\nStop it, and restart with version {version}? "
                        "The unfinished file will be deleted."
                    ),
                    "photo": N_(
                        "A photo is still being compressed.\n\nStop it, and restart with version {version}? "
                        "The unfinished file will be deleted."
                    ),
                }.get(
                    kind,
                    N_(
                        "A file is still being compressed.\n\nStop it, and restart with version {version}? "
                        "The unfinished file will be deleted."
                    ),
                )
            else:
                question = {
                    "video": N_("A video is still being compressed.\n\nStop and quit? The unfinished file will be deleted."),
                    "photo": N_("A photo is still being compressed.\n\nStop and quit? The unfinished file will be deleted."),
                }.get(kind, N_("A file is still being compressed.\n\nStop and quit? The unfinished file will be deleted."))
            answer = QMessageBox.question(self, APP_NAME, tr(question, version=staged.version if staged else ""))
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.stop_requested = True
            if self.thread is not None:
                self.thread.job.cancel()
                # With an outcome, the finished file is already where it belongs (or must stay where it is).
                if self.thread.wait(15000) and self.thread.outcome is None and self.current is not None:
                    remove_quietly(self.current.writing)
        self.running = False
        self._update_sleep_blocker()
        self._save_settings()
        self.closing.set()
        self._cancel_estimate()
        for thread in self.estimate_threads:
            thread.cancel()
            thread.wait(15000)
            remove_folder(thread.folder)
        self.estimate_threads.clear()
        self._hide_tray()
        self.scanner.shutdown(wait=False, cancel_futures=True)
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.history.close()
        if self.restart_command:
            self.settings.sync()  # before the next version reads them
            try:
                update_install.start_detached(self.restart_command, host_environment())
            except OSError as exc:
                QMessageBox.warning(self, APP_NAME, tr("The update couldn't be started:\n\n{error}", error=exc))
        event.accept()


# ---------------------------------------------------------------- language


class QtWords(QTranslator):
    """Qt's own words, such as its standard buttons', in a language Qt has no translation for."""

    def __init__(self, words: dict[tuple[str, str], str], parent: QObject) -> None:
        super().__init__(parent)
        self._words = words

    def translate(self, context: str, source_text: str, disambiguation: str | None = None, n: int = -1) -> str | None:
        return self._words.get((context, source_text))  # None: not here, so Qt asks the next one, or keeps the English

    def isEmpty(self) -> bool:
        return not self._words


QT_WORDS = {"el": translations_el.QT_TRANSLATIONS}  # Qt translates itself into French, but not Greek


def qt_translation(language: str, parent: QObject | None = None) -> QTranslator | None:
    """Qt's own translation into language, such as qtbase_fr.qm, if Qt has one and it's here."""
    folders = [QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)]
    if bundle := getattr(sys, "_MEIPASS", None):  # where PyInstaller puts it on Windows, and on Linux
        folders += [str(Path(bundle) / "PySide6" / "translations"), str(Path(bundle) / "PySide6" / "Qt" / "translations")]
    for folder in folders:
        translator = QTranslator(parent)
        if translator.load(f"qtbase_{language}", folder):
            return translator
    return None


def use_language(app: QApplication, choice: str) -> list[QTranslator]:
    """Put the app, and Qt's own words, in the language chosen in the settings: see translations.resolve.

    Gives the translators it installed in app, for Qt's own words.
    """
    language = translations.resolve(choice)
    translations.set_language(language)
    QLocale.setDefault(QLocale(language))
    installed = []
    if language != "en":
        if qt := qt_translation(language, app):
            installed.append(qt)
        if words := QT_WORDS.get(language):
            installed.append(QtWords(words, app))
    for translator in installed:
        app.installTranslator(translator)
    return installed


# ---------------------------------------------------------------- entry point


def _show_unexpected_error(exc_type, exc, tb) -> None:
    box = QMessageBox(QMessageBox.Icon.Critical, APP_NAME, tr("Something went wrong:\n\n{error}", error=exc))
    box.setDetailedText("".join(traceback.format_exception(exc_type, exc, tb)))
    box.exec()


def history_path() -> Path:
    """Where the files done before are remembered, between one time the app is open and the next."""
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    return Path(folder) / "history.sqlite3"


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
    use_language(app, str(QSettings(SETTINGS_ORG, SETTINGS_APP).value("language", translations.SYSTEM)))
    apply_theme(app)
    app.setWindowIcon(app_icon())
    sys.excepthook = _show_unexpected_error
    update_install.clean_downloads()

    try:
        ffmpeg = compress_mp4.resolve_ffmpeg_binary()
    except SystemExit:
        QMessageBox.critical(
            None, APP_NAME, tr("FFmpeg could not be found.\n\nInstall FFmpeg, or run:  pip install imageio-ffmpeg")
        )
        return 2

    if "--self-test" in sys.argv[1:]:
        return self_test(ffmpeg)

    paths = [Path(arg) for arg in sys.argv[1:] if not arg.startswith("-")]
    window = MainWindow(ffmpeg, paths, History(history_path()))
    window.show()
    window.updates.start()
    return app.exec()


def photo_codecs_work() -> bool:
    """Whether Pillow can write JPEG, AVIF and PNG here: a packaged build must carry all three."""
    import io

    from PIL import Image

    try:
        for fmt in ("JPEG", "AVIF", "PNG"):
            Image.new("RGB", (16, 16), "gray").save(io.BytesIO(), fmt)
    except (OSError, KeyError, ValueError):
        return False
    return True


def self_test(ffmpeg: str) -> int:
    """Build the main window and the About window, check that HTTPS works for update checks, that
    update signatures can be checked, photos written and Qt's French found, and run the bundled
    FFmpeg and jpegtran, then quit: proves a packaged build works."""
    window = MainWindow(ffmpeg, [])
    AboutDialog(window.updates, window)
    QApplication.processEvents()
    window.pool.shutdown(wait=True)
    tls = QSslSocket.activeBackend() if QSslSocket.supportsSsl() else None
    signatures = update_signing.available()  # a packaged build needs it to update itself
    photos = photo_codecs_work()
    jpegtran = working_jpegtran()
    qt_french = qt_translation("fr") is not None  # the packaged build keeps it: see build.py
    packaged = getattr(sys, "frozen", False)
    result = subprocess.run([ffmpeg, "-hide_banner", "-version"], capture_output=True, text=True, creationflags=NO_WINDOW)
    first_line = (result.stdout.splitlines() or ["no output"])[0]
    print(
        f"{APP_NAME} {APP_VERSION}: window OK; HTTPS: {tls or 'missing'}; "
        f"update signatures: {'OK' if signatures else 'missing'}; photos: {'OK' if photos else 'missing'}; "
        f"Qt's French: {'OK' if qt_french else 'missing'}; "
        f"jpegtran: {jpegtran or 'missing'}; FFmpeg at {ffmpeg}: {first_line}",
        flush=True,
    )
    if result.returncode:
        return result.returncode
    complete = tls and photos and (not packaged or (signatures and jpegtran and qt_french))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
