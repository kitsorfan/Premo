"""Dark and light: the app follows the system's setting or the user's choice, and stays easy to read in both.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QColor, QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import compress_mp4  # noqa: E402
import video_compressor_app as app_module  # noqa: E402
from video_compressor_app import DARK, LIGHT, QueueModel, Status, Theme  # noqa: E402


@pytest.fixture
def system():
    """Plays the system's setting: system(Qt.ColorScheme.Light) is the user switching to light."""
    qapp = QApplication.instance() or QApplication([])
    app_module.apply_theme(qapp)
    hints = qapp.styleHints()
    yield hints.colorSchemeChanged.emit
    app_module.choose_theme("system")
    hints.colorSchemeChanged.emit(hints.colorScheme())  # back to what the system really says


def new_window() -> app_module.MainWindow:
    return app_module.MainWindow(compress_mp4.resolve_ffmpeg_binary(), [])


def close(win: app_module.MainWindow) -> None:
    win.closing.set()
    win.scanner.shutdown(wait=True)
    win.pool.shutdown(wait=True)
    win.deleteLater()
    QApplication.processEvents()


@pytest.fixture
def window(system, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    settings_file = str(tmp_path / "settings.ini")  # never the real settings
    monkeypatch.setattr(app_module, "QSettings", lambda *_: QSettings(settings_file, QSettings.Format.IniFormat))
    win = new_window()
    yield win
    close(win)


@pytest.mark.parametrize(
    "scheme, expected",
    [(Qt.ColorScheme.Light, LIGHT), (Qt.ColorScheme.Dark, DARK), (Qt.ColorScheme.Unknown, DARK)],
    ids=["light", "dark", "system doesn't say"],
)
def test_follows_the_system(system, scheme: Qt.ColorScheme, expected: Theme) -> None:
    system(Qt.ColorScheme.Dark if expected is LIGHT else Qt.ColorScheme.Light)  # start from the other one
    system(scheme)

    qapp = QApplication.instance()
    assert app_module.theme() is expected
    assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(expected.bg)
    assert f"QFrame#card {{ background: {expected.panel};" in qapp.styleSheet()


def test_a_chosen_theme_stays_whatever_the_system_does(system) -> None:
    system(Qt.ColorScheme.Light)
    app_module.choose_theme("dark")
    assert app_module.theme() is DARK

    system(Qt.ColorScheme.Dark)
    system(Qt.ColorScheme.Light)
    assert app_module.theme() is DARK

    app_module.choose_theme("system")
    assert app_module.theme() is LIGHT


def test_the_theme_menu(window, system) -> None:
    system(Qt.ColorScheme.Dark)
    assert window.btn_theme.text() == "Theme: System"
    assert window.theme_actions["system"].isChecked()

    window.theme_actions["light"].trigger()

    assert app_module.theme() is LIGHT
    assert window.btn_theme.text() == "Theme: Light"
    assert window.theme_actions["light"].isChecked() and not window.theme_actions["system"].isChecked()
    assert LIGHT.link in window.about_link.text()


def test_remembers_the_theme(window, system) -> None:
    system(Qt.ColorScheme.Dark)
    window.theme_actions["light"].trigger()
    window._save_settings()  # as when the app closes
    app_module.choose_theme("system")

    again = new_window()  # as at the next start
    try:
        assert app_module.theme() is LIGHT
        assert again.btn_theme.text() == "Theme: Light"
    finally:
        close(again)

    window.settings.setValue("theme", "purple")  # a setting this version doesn't know
    window._load_settings()
    assert window.theme_choice == "system"
    assert app_module.theme() is DARK


def test_open_windows_switch_with_the_system(window, system) -> None:
    system(Qt.ColorScheme.Dark)
    about = app_module.AboutDialog(window.updates, window)
    item = window.model.add([(Path("clip.mp4"), Path("."), 1000)])[0]
    item.status = Status.DONE
    done = window.model.index(0, QueueModel.STATUS_COLUMN)
    assert window.model.data(done, Qt.ItemDataRole.ForegroundRole) == QColor(DARK.success)

    system(Qt.ColorScheme.Light)

    assert window.model.data(done, Qt.ItemDataRole.ForegroundRole) == QColor(LIGHT.success)
    # Links keep the color they were written with, so they must have been written again.
    for text in (window.about_link.text(), about.credit.text(), about.license_text.toHtml()):
        assert LIGHT.link in text
        assert DARK.link not in text


def test_switching_after_the_about_window_closed(window, system, capfd: pytest.CaptureFixture) -> None:
    about = app_module.AboutDialog(window.updates, window)
    about.deleteLater()  # as when it's closed
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    capfd.readouterr()

    system(Qt.ColorScheme.Light)

    assert "Traceback" not in capfd.readouterr().err  # PySide prints a failing slot's error rather than raise it
    assert LIGHT.link in window.about_link.text()


def contrast(a: str, b: str) -> float:
    """The contrast ratio of two colors, as WCAG defines it: from 1 (none) to 21."""

    def luminance(color: str) -> float:
        c = QColor(color)
        channels = [v / 255 for v in (c.red(), c.green(), c.blue())]
        r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("t", [DARK, LIGHT], ids=lambda t: t.name)
def test_text_is_easy_to_read(t: Theme) -> None:
    """At least 4.5:1, which WCAG asks of normal text, and 3:1 for the big buttons' white text."""
    for color in (t.text, t.muted, t.link, t.accent, t.success, t.danger, t.warning):
        assert contrast(color, t.panel) >= 4.5, color
    for color in (t.text, t.muted, t.link):  # hints and the About link sit on the window itself
        assert contrast(color, t.bg) >= 4.5, color
    for color in (t.accent, t.stop):
        assert contrast("#ffffff", color) >= 3, color
