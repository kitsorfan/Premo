"""The desktop app opened again on a folder it has done before: only what's new or changed is compressed.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import shutil
import sys
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QStandardPaths  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import video_compressor_app as app_module  # noqa: E402
from file_history import Fate, History, Record  # noqa: E402
from test_app_folders import BEFORE, FFMPEG, add_and_run, choose, make_photo, make_video, run, statuses_of, wait_until  # noqa: E402
from test_photo_files import phone_jpeg  # noqa: E402
from video_compressor_app import Skip, Status  # noqa: E402


@pytest.fixture
def open_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Opens the app, as often as need be, with the same settings and history each time."""
    qapp = QApplication.instance() or QApplication([])
    settings_file = str(tmp_path / "settings.ini")  # never the real settings, nor the real history
    monkeypatch.setattr(app_module, "QSettings", lambda *_: QSettings(settings_file, QSettings.Format.IniFormat))
    monkeypatch.setattr(app_module.MainWindow, "_confirm_replacing", lambda self, count, trash: True)
    monkeypatch.setattr(app_module, "move_to_trash", lambda path: path.unlink() is None)

    @contextmanager
    def opened(kinds: str = "photos"):
        win = app_module.MainWindow(FFMPEG, [], History(tmp_path / "data" / "history.sqlite3"))
        choose(win, kinds)
        win.encoder_combo.setCurrentIndex(win.encoder_combo.findData("off"))
        win.speed_combo.setCurrentIndex(0)
        win.chk_awake.setChecked(False)
        try:
            yield win
        finally:
            win.closing.set()
            win.scanner.shutdown(wait=True)
            win.pool.shutdown(wait=True)
            win.close()  # saves the settings
            win.deleteLater()
            qapp.processEvents()

    return opened


@pytest.fixture
def photos(tmp_path: Path) -> Path:
    folder = tmp_path / "Photos"
    make_photo(folder / "a.jpg")
    make_photo(folder / "b.jpg")
    return folder


def contents(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in folder.iterdir()}


def test_photos_that_replaced_their_originals_are_not_compressed_again(open_app, photos: Path) -> None:
    with open_app() as win:
        win.out_replace.setChecked(True)
        add_and_run(win, photos)
        assert statuses_of(win) == {"a.jpg": Status.DONE, "b.jpg": Status.DONE}
    done = contents(photos)
    make_photo(photos / "c.jpg")

    with open_app() as win:
        win.photo_quality_slider.setValue(0)  # a much lower quality would shrink them again, and cost quality again
        add_and_run(win, photos)
        assert statuses_of(win) == {"a.jpg": Status.SKIPPED, "b.jpg": Status.SKIPPED, "c.jpg": Status.DONE}
        assert win.status_title.text().startswith("Done: 1 photo replaced")
        assert "2 skipped, as done before" in win.status_detail.text()
        item = win.model.items[0]
        assert item.detail == "Done before"
        assert item.note.startswith("Premo made this file on ")
        assert not win.btn_start.isEnabled()
    now = contents(photos)
    assert {name: now[name] for name in done} == done

    with open_app() as win:
        add_and_run(win, photos)
        assert win.status_title.text() == "Nothing to do: every file was done before."
        assert win.status_detail.text() == "Untick “Skip files done before” to compress them anyway."


def test_a_file_that_saved_too_little_is_only_tried_again_with_other_settings(open_app, tmp_path: Path) -> None:
    videos = tmp_path / "Videos"
    make_video(videos / "small.mp4", "-c:v", "libx264", "-crf", "45", "-preset", "veryslow", "-c:a", "aac", "-b:a", "32k")
    with open_app("videos") as win:
        win.out_replace.setChecked(True)
        win.quality_slider.setValue(4)
        add_and_run(win, videos)
        assert statuses_of(win) == {"small.mp4": Status.KEPT}

    with open_app("videos") as win:
        win.add_paths([videos])
        wait_until(lambda: not win.scans_pending and all(item.past for item in win.model.items))
        run(win)
        item = win.model.items[0]
        assert (item.status, item.skip, item.detail) == (Status.SKIPPED, Skip.BEFORE, "Saved too little before")
        assert not win.btn_start.isEnabled()

        win.quality_slider.setValue(3)
        assert win.btn_start.isEnabled()
        win.quality_slider.setValue(4)
        assert not win.btn_start.isEnabled()

        win._requeue(item)  # Try again
        run(win)
        assert item.status is Status.KEPT  # it was compressed, not skipped
        win._rescan()
        wait_until(lambda: not win.scans_pending)
        run(win)
        assert item.skip is Skip.BEFORE  # Try again was for that one time


def test_an_original_is_not_copied_again_once_its_copy_has_moved(open_app, photos: Path, tmp_path: Path) -> None:
    with open_app() as win:
        win.out_same.setChecked(True)
        add_and_run(win, photos)
    copies = sorted(photos.glob("*_smaller.jpg"))
    assert [copy.name for copy in copies] == ["a_smaller.jpg", "b_smaller.jpg"]
    shutil.move(copies[0], tmp_path / "elsewhere.jpg")

    with open_app() as win:
        add_and_run(win, photos)
        assert {item.label: item.skip for item in win.model.items} == {
            "a.jpg": Skip.BEFORE,  # its copy has moved
            "b.jpg": Skip.EXISTS,
            "b_smaller.jpg": Skip.BEFORE,  # a copy: not copied to b_smaller_smaller.jpg
        }
        assert str(copies[0]) in win.model.items[0].note
        assert sorted(contents(photos)) == ["a.jpg", "b.jpg", "b_smaller.jpg"]

        win.chk_skip_done.setChecked(False)
        assert win.status_title.text().startswith("2 finished photos to compress again")
        win.chk_skip_done.setChecked(True)
        assert not win.btn_start.isEnabled()

    phone_jpeg(photos / "a.jpg", quality=94, orientation=1)  # edited since
    with open_app() as win:
        add_and_run(win, photos)
        assert statuses_of(win)["a.jpg"] is Status.DONE


def test_the_estimate_leaves_out_files_done_before(open_app, photos: Path) -> None:
    with open_app() as win:
        win.out_replace.setChecked(True)
        add_and_run(win, photos)
    with open_app() as win:
        win.add_paths([photos])
        wait_until(lambda: not win.scans_pending and all(item.past for item in win.model.items))
        win._toggle_estimate()
        wait_until(lambda: win.estimate_thread is None)
        assert win.status_detail.text().startswith("Estimate: hardly any space saved")

        make_photo(photos / "c.jpg")
        win.add_paths([photos])
        wait_until(lambda: not win.scans_pending and all(item.info for item in win.model.items))
        win._toggle_estimate()
        wait_until(lambda: win.estimate_thread is None)
        before, after, _ = win._estimate_for(win.model.items, win._settings_now())
        new = (photos / "c.jpg").stat().st_size
        assert before == sum(path.stat().st_size for path in photos.iterdir())
        assert 0 < before - after < new  # only the new one gets smaller


NOW = replace(BEFORE, skip_done=True)


@pytest.mark.parametrize(
    "fate, change, expected",
    [
        (Fate.MADE, {"crf": 23, "replace": True, "overwrite": True}, True),
        (Fate.MADE, {"skip_done": False}, False),
        (Fate.KEPT, {}, True),
        (Fate.KEPT, {"jpeg_quality": 90, "trash": False}, True),  # nothing that changes a video
        (Fate.KEPT, {"crf": 23}, False),
        (Fate.COPIED, {}, True),
        (Fate.COPIED, {"overwrite": True}, False),  # asked to make its copy again
        (Fate.COPIED, {"container": "mkv"}, False),
        (Fate.COPIED, {"output_dir": Path("elsewhere")}, False),
        (Fate.COPIED, {"replace": True}, False),
    ],
)
def test_only_the_same_work_is_left_out(fate: Fate, change: dict, expected: bool) -> None:
    past = Record(fate, "" if fate is Fate.MADE else NOW.recipe("video"))
    assert replace(NOW, **change).repeats(past, "video") is expected


def test_the_choice_is_kept(open_app) -> None:
    with open_app() as win:
        assert win.chk_skip_done.isChecked()
        win.chk_skip_done.setChecked(False)
    with open_app() as win:
        assert not win.chk_skip_done.isChecked()


def test_the_history_is_kept_in_the_users_own_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda location: f"/data/{location.name}")
    assert app_module.history_path() == Path("/data/AppLocalDataLocation/history.sqlite3")
