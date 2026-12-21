"""Update checks: version numbers, GitHub's answer, when checks run, and what the windows show.

A local web server plays GitHub, so these tests never go online.

Run with:  python -m pytest
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtNetwork import QNetworkProxy  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import compress_mp4  # noqa: E402
import update_check  # noqa: E402
import video_compressor_app as app_module  # noqa: E402
from update_check import Release, Updates, is_newer, parse_release, version_key  # noqa: E402


def release_json(tag: str, **fields) -> bytes:
    """GitHub's answer about the latest release, cut down to what matters."""
    release = {"tag_name": tag, "name": f"Premo {tag[1:]}", "draft": False, "prerelease": False}
    return json.dumps({**release, **fields}).encode()


class FakeGitHub:
    """A local web server that answers like GitHub's latest-release API, and notes every request."""

    def __init__(self) -> None:
        self.status = 200
        self.body = release_json("v1.2.0")
        self.requests: list[dict[str, str]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                fake.requests.append({"path": self.path, **{k.lower(): v for k, v in self.headers.items()}})
                self.send_response(fake.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(fake.body)))
                self.end_headers()
                self.wfile.write(fake.body)

            def log_message(self, *args) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/repos/kitsorfan/Premo/releases/latest"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture
def github(qapp):
    fake = FakeGitHub()
    yield fake
    fake.close()


@pytest.fixture
def settings(tmp_path: Path) -> QSettings:
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


def local(updates: Updates, github: FakeGitHub) -> Updates:
    """Points the checks at the fake GitHub, never through a proxy (which may not reach local addresses)."""
    updates.checker.url = github.url
    updates.checker.manager.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
    return updates


def wait_until(condition, timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        QApplication.processEvents()
        time.sleep(0.01)


def settle(seconds: float = 0.3) -> None:
    """Runs the event loop for a while, for things that shouldn't happen."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)


# ---------------------------------------------------------------- version numbers and GitHub's answer


@pytest.mark.parametrize(
    "text, key",
    [("v1.3.0", (1, 3, 0)), ("1.3.0", (1, 3, 0)), ("1.3", (1, 3, 0)), (" v10.0.12 ", (10, 0, 12)),
     ("v2.0.0-beta", None), ("nightly", None), ("1", None), ("", None)],
)
def test_reads_version_numbers(text: str, key) -> None:
    assert version_key(text) == key


@pytest.mark.parametrize(
    "version, than, newer",
    [("1.3.0", "1.2.0", True), ("v1.2.1", "1.2.0", True), ("1.10.0", "1.9.0", True), ("2.0", "1.9.9", True),
     ("1.2.0", "1.2.0", False), ("1.2", "1.2.0", False), ("1.1.9", "1.2.0", False),
     ("v2.0.0-beta", "1.2.0", False), ("", "1.2.0", False), ("1.3.0", "dev", False)],
)
def test_compares_versions(version: str, than: str, newer: bool) -> None:
    assert is_newer(version, than) is newer


def test_reads_the_release_from_githubs_answer() -> None:
    release = parse_release(release_json("v1.3.0", html_url="https://example.com/elsewhere"))
    assert release == Release("1.3.0")
    # Always GitHub's own page for the release, whatever the answer says.
    assert release.url == "https://github.com/kitsorfan/Premo/releases/tag/v1.3.0"


@pytest.mark.parametrize(
    "body",
    [b"<html>rate limited</html>", b"[]", b"{}", b'"v1.3.0"', release_json("nightly"),
     json.dumps({"tag_name": 13}).encode(), release_json("v1.3.0", prerelease=True), release_json("v1.3.0", draft=True)],
)
def test_rejects_answers_that_arent_a_release(body: bytes) -> None:
    with pytest.raises(ValueError):
        parse_release(body)


# ---------------------------------------------------------------- checking


def test_finds_a_newer_version(github: FakeGitHub, settings: QSettings) -> None:
    github.body = release_json("v1.3.0")
    updates = local(Updates("1.2.0", settings), github)
    changes = []
    updates.changed.connect(lambda: changes.append(updates.checking))

    updates.check()
    assert updates.checking
    wait_until(lambda: not updates.checking)

    assert updates.release == Release("1.3.0")
    assert updates.error == ""
    assert changes == [True, False]
    assert settings.value(update_check.NEWEST_KEY) == "1.3.0"
    assert abs(updates.checked_at - time.time()) < 60
    [request] = github.requests
    assert request["path"] == "/repos/kitsorfan/Premo/releases/latest"
    assert request["user-agent"] == "Premo/1.2.0"
    assert request["accept"] == "application/vnd.github+json"


def test_finds_nothing_newer_when_up_to_date(github: FakeGitHub, settings: QSettings) -> None:
    github.body = release_json("v1.2.0")
    updates = local(Updates("1.2.0", settings), github)
    updates.check()
    wait_until(lambda: not updates.checking)
    assert updates.release is None
    assert updates.error == ""
    assert updates.checked_at > 0


@pytest.mark.parametrize("status, body", [(404, b'{"message": "Not Found"}'), (200, b"not JSON")])
def test_reports_a_failed_check(github: FakeGitHub, settings: QSettings, status: int, body: bytes) -> None:
    github.status, github.body = status, body
    updates = local(Updates("1.2.0", settings), github)
    updates.check()
    wait_until(lambda: not updates.checking)
    assert updates.error
    assert updates.release is None
    assert updates.checked_at == 0  # so the next start tries again


def test_remembers_a_newer_version_between_runs(settings: QSettings) -> None:
    settings.setValue(update_check.NEWEST_KEY, "1.3.0")
    assert Updates("1.2.0", settings).release == Release("1.3.0")
    assert Updates("1.3.0", settings).release is None  # once it's installed


def test_checks_soon_after_start_up_then_once_a_day(
    github: FakeGitHub, settings: QSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_check, "FIRST_CHECK_DELAY_MS", 0)
    updates = local(Updates("1.2.0", settings), github)
    updates.start()
    wait_until(lambda: len(github.requests) == 1 and not updates.checking)

    updates.check_if_due()  # the next day's check isn't due yet
    settle()
    assert len(github.requests) == 1

    settings.setValue(update_check.CHECKED_AT_KEY, int(time.time()) - update_check.CHECK_EVERY - 1)
    updates.check_if_due()
    wait_until(lambda: len(github.requests) == 2 and not updates.checking)

    settings.setValue(update_check.CHECKED_AT_KEY, int(time.time()) + 7 * 86400)  # the clock was turned back
    updates.check_if_due()
    wait_until(lambda: len(github.requests) == 3 and not updates.checking)


def test_checks_at_every_start_however_recent_the_last_check(
    github: FakeGitHub, settings: QSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_check, "FIRST_CHECK_DELAY_MS", 0)
    settings.setValue(update_check.CHECKED_AT_KEY, int(time.time()) - 60)  # the last run checked a minute ago
    github.body = release_json("v1.3.0", body="### Added\n\n- **Teleporting.**")
    updates = local(Updates("1.2.0", settings), github)
    found = []
    updates.found_at_start.connect(found.append)
    updates.start()
    wait_until(lambda: found)

    assert found == [Release("1.3.0")]
    assert "Teleporting" in found[0].notes
    assert len(github.requests) == 1

    updates.check()  # later checks only show the button
    wait_until(lambda: len(github.requests) == 2 and not updates.checking)
    settle()
    assert len(found) == 1


def test_finds_nothing_at_start_when_up_to_date(
    github: FakeGitHub, settings: QSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_check, "FIRST_CHECK_DELAY_MS", 0)
    github.body = release_json("v1.2.0")
    updates = local(Updates("1.2.0", settings), github)
    found = []
    updates.found_at_start.connect(found.append)
    updates.start()
    wait_until(lambda: len(github.requests) == 1 and not updates.checking)
    settle()
    assert found == []
    assert not updates.at_start


def test_never_checks_by_itself_when_turned_off(
    github: FakeGitHub, settings: QSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_check, "FIRST_CHECK_DELAY_MS", 0)
    settings.setValue(update_check.ENABLED_KEY, False)
    updates = local(Updates("1.2.0", settings), github)
    updates.start()
    settle()
    assert github.requests == []

    updates.check()  # asked for
    wait_until(lambda: not updates.checking)
    assert len(github.requests) == 1


# ---------------------------------------------------------------- in the app


@pytest.fixture
def window(qapp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, github: FakeGitHub):
    settings_file = str(tmp_path / "settings.ini")  # never the real settings
    monkeypatch.setattr(app_module, "QSettings", lambda *_: QSettings(settings_file, QSettings.Format.IniFormat))
    opened: list[str] = []
    monkeypatch.setattr(app_module, "open_url", opened.append)
    win = app_module.MainWindow(compress_mp4.resolve_ffmpeg_binary(), [])
    win.opened = opened
    local(win.updates, github)
    yield win
    win.closing.set()
    win.scanner.shutdown(wait=True)
    win.pool.shutdown(wait=True)
    win.deleteLater()
    qapp.processEvents()


def test_window_offers_a_newer_version(window, github: FakeGitHub) -> None:
    major, minor, _ = version_key(app_module.APP_VERSION)
    newer = f"{major}.{minor + 1}.0"  # whatever the app's own version is
    assert window.btn_update.isHidden()
    github.body = release_json(f"v{newer}")
    window.updates.check()
    wait_until(lambda: not window.updates.checking)

    assert not window.btn_update.isHidden()
    assert window.btn_update.text() == f"Update available: version {newer}"
    window.btn_update.click()
    assert window.opened == [f"https://github.com/kitsorfan/Premo/releases/tag/v{newer}"]

    about = app_module.AboutDialog(window.updates, window)
    assert f"Version {newer} is available" in about.update_status.text()
    about.update_status.linkActivated.emit(window.updates.release.url)
    assert window.opened[-1] == f"https://github.com/kitsorfan/Premo/releases/tag/v{newer}"

    about.chk_auto_check.setChecked(False)  # no more reminders
    assert window.btn_update.isHidden()
    assert window.settings.value(update_check.ENABLED_KEY, type=bool) is False


def newer_version() -> str:
    """A version newer than the app's own, whatever that is."""
    major, minor, _ = version_key(app_module.APP_VERSION)
    return f"{major}.{minor + 1}.0"


def test_window_shows_whats_new_when_it_starts(window, github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(update_check, "FIRST_CHECK_DELAY_MS", 0)
    newer = newer_version()
    github.body = release_json(f"v{newer}", body="### Added\n\n- **Teleporting.**\n\n## Download\n\n| a | table |")
    window.show()
    window.updates.start()
    wait_until(lambda: window.update_dialog is not None and window.update_dialog.isVisible())

    dialog = window.update_dialog
    assert dialog.title.text() == f"Version {newer} is available"
    assert "Teleporting" in dialog.notes.toPlainText()
    # This copy, run from source, can't update itself: the window leads to the version's page.
    assert dialog.btn_update.isHidden()
    assert dialog.btn_page.isDefault()
    assert f"download version {newer} from its page on GitHub" in dialog.status.text()
    dialog.btn_page.click()
    assert window.opened == [f"https://github.com/kitsorfan/Premo/releases/tag/v{newer}"]

    assert dialog.chk_auto_check.isChecked()
    dialog.chk_auto_check.setChecked(False)  # no more reminders
    assert window.settings.value(update_check.ENABLED_KEY, type=bool) is False
    assert window.btn_update.isHidden()
    dialog.btn_later.click()
    assert not dialog.isVisible()


@pytest.mark.parametrize("busy", ["compressing", "another window open"])
def test_window_doesnt_interrupt_with_the_update(
    window, github: FakeGitHub, monkeypatch: pytest.MonkeyPatch, busy: str
) -> None:
    monkeypatch.setattr(update_check, "FIRST_CHECK_DELAY_MS", 0)
    github.body = release_json(f"v{newer_version()}")
    window.show()
    other = app_module.QDialog(window)
    if busy == "compressing":
        window.running = True
    else:
        other.open()
    try:
        window.updates.start()
        wait_until(lambda: not window.updates.checking and window.updates.release is not None)
        settle()
        assert window.update_dialog is None
        assert not window.btn_update.isHidden()  # it waits there instead
    finally:
        window.running = False
        other.close()


def test_about_window_checks_when_asked(window, github: FakeGitHub) -> None:
    about = app_module.AboutDialog(window.updates, window)
    assert about.update_status.text() == ""  # never checked
    assert about.chk_auto_check.isChecked()

    about.btn_check.click()
    assert "Checking" in about.update_status.text()
    assert not about.btn_check.isEnabled()
    wait_until(lambda: not window.updates.checking)
    assert "Up to date" in about.update_status.text()
    assert about.btn_check.isEnabled()
    assert window.btn_update.isHidden()

    github.status, github.body = 503, b"{}"
    about.btn_check.click()
    wait_until(lambda: not window.updates.checking)
    assert "Couldn't check for updates" in about.update_status.text()
    assert about.update_status.toolTip()
