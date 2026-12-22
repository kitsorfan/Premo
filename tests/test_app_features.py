"""The desktop app's estimate, preview, Pause, and what the computer does once the queue is finished.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import video_compressor_app as app_module  # noqa: E402
from test_app_folders import FFMPEG, library, wait_until, window  # noqa: E402, F401
from video_compressor_app import Status  # noqa: E402


def queue(win, folder: Path) -> None:
    win.add_paths([folder])
    wait_until(lambda: not win.scans_pending and all(item.info for item in win.model.items))


# ---------------------------------------------------------------- the estimate


def test_the_estimate_says_how_much_start_saves(window, library: Path) -> None:
    queue(window, library)
    before = {p: p.stat().st_size for p in library.rglob("*") if p.is_file()}

    window._toggle_estimate()
    assert window.btn_estimate.text() == "Cancel"
    assert window.status_detail.text().startswith("Estimating: trying the settings on a few of the files")
    thread = window.estimate_thread
    wait_until(lambda: window.estimate_thread is None)

    assert window.status_detail.text().startswith("Estimate: about ")
    assert "smaller), in about " in window.status_detail.text()
    assert window.btn_estimate.text() == "Estimate"
    assert not thread.folder.exists()  # its samples are gone
    assert {p: p.stat().st_size for p in library.rglob("*") if p.is_file()} == before  # and nothing else changed
    assert all(item.status is Status.WAITING for item in window.model.items)
    before_bytes, after_bytes, seconds = window._estimate_for(window._ready_items(window._settings_now()), window._settings_now())
    assert 0 < after_bytes < before_bytes and seconds > 0

    # Another quality makes other files: the estimate no longer says what Start does.
    window.quality_slider.setValue(window.quality_slider.value() + 1)
    assert not window.status_detail.text().startswith("Estimate")
    # Where they go doesn't change their size.
    window.quality_slider.setValue(window.quality_slider.value() - 1)
    window.out_custom.setChecked(True)
    assert window.status_detail.text().startswith("Estimate: about ")


def test_the_estimate_can_be_cancelled(window, library: Path) -> None:
    queue(window, library)

    window._toggle_estimate()
    thread = window.estimate_thread
    window._toggle_estimate()
    assert window.estimate_thread is None
    assert window.btn_estimate.text() == "Estimate"
    wait_until(lambda: not window.estimate_threads)

    assert window.estimate is None
    assert not thread.folder.exists()


def test_changing_the_settings_cancels_an_estimate_for_the_old_ones(window, library: Path) -> None:
    queue(window, library)

    window._toggle_estimate()
    window.speed_combo.setCurrentIndex(1)
    assert window.estimate_thread is None
    wait_until(lambda: not window.estimate_threads)
    assert window.estimate is None


def test_start_cancels_the_estimate(window, library: Path) -> None:
    queue(window, library)

    window._toggle_estimate()
    window._start_batch()
    assert window.estimate_thread is None
    wait_until(lambda: not window.running)
    assert window.status_title.text().startswith("Done: 2 videos compressed")


# ---------------------------------------------------------------- pausing


@pytest.fixture
def batch(window):
    """Stops a batch a test leaves paused, so its ffmpeg isn't left held when the test fails."""
    yield window
    if window.running:
        window._request_stop()
        wait_until(lambda: not window.running, 30)


def test_pause_holds_the_batch_and_resume_finishes_it(batch, library: Path) -> None:
    window = batch
    queue(window, library)

    window._start_batch()
    window._toggle_pause()
    assert not window.btn_pause.isHidden() and window.btn_estimate.isHidden()  # they take turns
    assert window.btn_pause.text() == "Resume"
    current = window.current
    assert current is not None and current.paused
    time.sleep(1.5)
    wait_until(lambda: window.status_title.text().startswith("Paused"), 5)

    assert window.running and window.current is current  # still on the first file
    assert window.windowTitle().startswith("Paused · ")
    assert app_module.progress_label(current).startswith("Paused")
    if window.thread is not None:
        assert window.thread.job.returncode is None

    window._toggle_pause()
    assert window.btn_pause.text() == "Pause"
    wait_until(lambda: not window.running)
    assert window.status_title.text().startswith("Done: 2 videos compressed")
    assert not current.paused


def test_stop_while_paused_between_files_stops_at_once(batch, library: Path) -> None:
    window = batch
    queue(window, library)

    window._start_batch()
    first = window.current
    window._toggle_pause()
    window.thread.job.set_paused(False)  # let the first file finish, so the batch holds between files
    wait_until(lambda: first.status not in (Status.WAITING, Status.ENCODING))
    wait_until(lambda: window.current is None)
    assert window.status_title.text().startswith("Paused, with 1 of 3 done")

    window._toggle_start()
    assert not window.running
    assert window.status_title.text() == "Stopped."
    assert sum(item.status is Status.WAITING for item in window.model.items) == 2


# ---------------------------------------------------------------- when the queue is finished


@pytest.fixture
def power(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record what the app asks the computer to do, instead of doing it; and count down from 1 s."""
    asked: list[str] = []

    def power_down(action: str) -> str:
        asked.append(action)
        return ""

    monkeypatch.setattr(app_module, "power_down", power_down)
    monkeypatch.setattr(app_module, "POWER_DELAY", 1)
    return asked


def test_the_computer_sleeps_once_the_queue_is_finished(window, library: Path, power: list[str]) -> None:
    queue(window, library)
    window.finish_actions["sleep"].trigger()
    assert window.btn_finish.text() == "When finished: Sleep"

    window._start_batch()
    wait_until(lambda: not window.running)
    wait_until(lambda: power == ["sleep"], 10)

    assert window.btn_finish.text() == "When finished: Do nothing"  # for that time only
    assert window.finish_action == "nothing"


def test_cancelling_the_countdown_keeps_the_computer_on(window, library: Path, power: list[str]) -> None:
    queue(window, library)
    window.finish_actions["shutdown"].trigger()

    window._start_batch()
    wait_until(lambda: not window.running)
    countdown = next(w for w in window.findChildren(app_module.PowerCountdown) if w.isVisible())
    assert "shuts down in 1 second" in countdown.text.text()
    countdown.reject()
    time.sleep(1.5)
    app_module.QApplication.processEvents()

    assert power == []


def test_a_stopped_batch_never_puts_the_computer_to_sleep(window, library: Path, power: list[str]) -> None:
    queue(window, library)
    window.finish_actions["sleep"].trigger()

    window._start_batch()
    window._request_stop()
    wait_until(lambda: not window.running)
    time.sleep(1.5)
    app_module.QApplication.processEvents()

    assert power == []
    assert window.finish_action == "sleep"  # still there for the next batch


def test_a_failed_power_down_is_explained(window, monkeypatch: pytest.MonkeyPatch) -> None:
    shown: list[str] = []
    monkeypatch.setattr(app_module.QMessageBox, "warning", lambda parent, title, text: shown.append(text))
    monkeypatch.setattr(app_module, "power_down", lambda action: "Access is denied.")

    window._power_down("sleep")
    wait_until(lambda: shown, 10)

    assert shown == ["The computer couldn't be put to sleep:\n\nAccess is denied."]


def test_the_choice_is_not_kept_for_next_time(window) -> None:
    window.finish_actions["shutdown"].trigger()
    window._save_settings()

    assert not any("finish" in key for key in window.settings.allKeys())


# ---------------------------------------------------------------- the preview


def test_the_preview_compares_a_part_of_the_video_with_the_original(window, library: Path) -> None:
    queue(window, library)
    item = next(item for item in window.model.items if item.path.name == "beach.mp4")

    dialog = app_module.PreviewDialog(FFMPEG, None, item, window._settings_now(), True, window)
    wait_until(lambda: dialog.thread.isFinished())
    app_module.QApplication.processEvents()

    result = dialog.result
    assert result is not None and not result.error, result.error if result else ""
    assert result.encoder == "libx265"
    assert 1 <= len(result.pairs) <= len(app_module.samples.PREVIEW_FRAMES)
    original, compressed = result.pairs[0]
    assert original.size() == compressed.size()
    assert 0 < result.after < item.size
    assert dialog.right_label.text().startswith("Compressed · ")
    assert dialog.btn_part.isEnabled()
    assert item.status is Status.WAITING  # nothing was compressed for real

    folder = dialog.folder
    dialog.reject()
    assert not folder.exists()


def test_the_preview_says_start_would_skip_a_video_in_h265(window, library: Path) -> None:
    queue(window, library)
    item = next(item for item in window.model.items if item.path.name == "already.mp4")

    dialog = app_module.PreviewDialog(FFMPEG, None, item, window._settings_now(), True, window)
    wait_until(lambda: dialog.thread.isFinished())
    app_module.QApplication.processEvents()

    assert "Start skips this video, as it's already in H.265." in dialog.info.text()
    dialog.reject()


def test_the_context_menu_offers_the_preview(window, library: Path) -> None:
    queue(window, library)

    menu = window._context_menu(window.model.items[0])
    preview = next(action for action in menu.actions() if action.text() == "Preview with these settings…")

    assert preview.isEnabled()
    assert preview.toolTip().startswith("Compress part of it")
