"""The desktop app on a real folder tree: finds the videos, compresses them, and replaces the originals.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import compress_mp4  # noqa: E402
import video_compressor_app as app_module  # noqa: E402
from encode_job import probe  # noqa: E402

FFMPEG = compress_mp4.resolve_ffmpeg_binary()
OLD = time.time() - 5 * 365 * 86400


def make_video(path: Path, *codec_args: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            *codec_args, str(path),
        ],
        check=True,
    )
    os.utime(path, (OLD, OLD))
    return path


@pytest.fixture
def library(tmp_path: Path) -> Path:
    """Camera videos in subfolders: two worth compressing, one in H.265 already, and some clutter."""
    lib = tmp_path / "Videos"
    make_video(lib / "birthday.avi", "-c:v", "mpeg4", "-q:v", "2", "-c:a", "pcm_s16le")
    make_video(lib / "2019" / "beach.mp4", "-c:v", "libx264", "-crf", "8", "-c:a", "aac")
    make_video(lib / "2019" / "already.mp4", "-c:v", "libx265", "-crf", "35", "-c:a", "aac")
    make_video(lib / ".thumbnails" / "hidden.avi", "-c:v", "mpeg4", "-c:a", "pcm_s16le")
    (lib / "2019" / "notes.txt").write_text("not a video")
    return lib


@pytest.fixture
def window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    app = QApplication.instance() or QApplication([])
    settings_file = str(tmp_path / "settings.ini")  # never the real settings
    monkeypatch.setattr(app_module, "QSettings", lambda *_: QSettings(settings_file, QSettings.Format.IniFormat))
    monkeypatch.setattr(app_module.MainWindow, "_confirm_replacing", lambda self, count, trash: True)
    bin_folder = tmp_path / "Recycle Bin"
    bin_folder.mkdir()

    def move_to_trash(path: Path) -> bool:
        path.rename(bin_folder / path.name)
        return True

    monkeypatch.setattr(app_module, "move_to_trash", move_to_trash)

    win = app_module.MainWindow(FFMPEG, [])
    win.bin_folder = bin_folder
    win.encoder_combo.setCurrentIndex(win.encoder_combo.findData("off"))  # the CPU, so it runs anywhere
    win.speed_combo.setCurrentIndex(0)  # Fast
    win.chk_awake.setChecked(False)
    yield win
    win.closing.set()
    win.scanner.shutdown(wait=True)
    win.pool.shutdown(wait=True)
    win.deleteLater()
    app.processEvents()


def wait_until(condition, timeout: float = 180) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        QApplication.processEvents()
        time.sleep(0.02)


def add_and_run(win, folder: Path) -> None:
    win.add_paths([folder])
    wait_until(lambda: not win.scans_pending)
    win._start_batch()
    wait_until(lambda: not win.running)


def test_finds_every_video_in_the_folder_tree(window, library: Path) -> None:
    window.add_paths([library])
    wait_until(lambda: not window.scans_pending)

    labels = [item.label.replace(os.sep, "/") for item in window.model.items]
    assert labels == ["birthday.avi", "2019/already.mp4", "2019/beach.mp4"]
    assert window.status_title.text().startswith("3 videos ready")


def test_replaces_the_originals(window, library: Path) -> None:
    window.out_replace.setChecked(True)
    window.chk_trash.setChecked(True)
    beach = library / "2019" / "beach.mp4"
    beach_size = beach.stat().st_size

    add_and_run(window, library)

    statuses = {item.label.replace(os.sep, "/"): item.status for item in window.model.items}
    assert statuses == {
        "birthday.avi": app_module.Status.DONE,
        "2019/already.mp4": app_module.Status.SKIPPED,
        "2019/beach.mp4": app_module.Status.DONE,
    }
    assert window.status_title.text().startswith("Done: 2 videos replaced by smaller versions")

    # Same name where the format allows it, and a new extension where it doesn't.
    assert sorted(p.name for p in library.iterdir()) == [".thumbnails", "2019", "birthday.mp4"]
    assert sorted(p.name for p in (library / "2019").iterdir()) == ["already.mp4", "beach.mp4", "notes.txt"]
    for video in (library / "birthday.mp4", beach):
        assert probe(FFMPEG, video).codec == "hevc"
        assert abs(video.stat().st_mtime - OLD) < 1
    assert beach.stat().st_size < beach_size * 0.95
    assert sorted(p.name for p in window.bin_folder.iterdir()) == ["beach.mp4", "birthday.avi"]


def test_makes_copies_and_leaves_the_originals(window, library: Path) -> None:
    window.out_same.setChecked(True)
    before = {p: p.stat().st_size for p in library.rglob("*") if p.is_file()}

    add_and_run(window, library)

    assert {p: p.stat().st_size for p in before} == before
    made = sorted(p.relative_to(library).as_posix() for p in library.rglob("*") if p.is_file() and p not in before)
    assert made == ["2019/beach_smaller.mp4", "birthday_smaller.mp4"]
    assert window.status_title.text().startswith("Done: 2 videos compressed")
    assert "1 skipped, as already in H.265 or AV1" in window.status_detail.text()
