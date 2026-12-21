"""Find out whether a newer Premo has been released, by asking GitHub each time the app starts, and
about once a day while it runs.

Only the newest release's version number and notes are fetched. Nothing about the computer or its
videos is sent. update_install installs a newer version, when asked to.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, QSettings, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from translations import tr

REPO = "kitsorfan/Premo"
LATEST_RELEASE_API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
CHECK_EVERY = 24 * 3600  # seconds between automatic checks
FIRST_CHECK_DELAY_MS = 2_000  # after start-up, so the check never holds up the window
DUE_CHECK_EVERY_MS = 3600_000  # how often a long-running app sees whether a check is due
TIMEOUT_MS = 20_000

# Kept in the app's settings.
ENABLED_KEY = "check_updates"
CHECKED_AT_KEY = "update_checked_at"  # when GitHub last answered, in seconds since 1970
NEWEST_KEY = "newest_version"  # the newest version GitHub knew of then


@dataclass(frozen=True)
class Release:
    version: str  # such as "1.3.0"
    notes: str = field(default="", compare=False)  # what's new, in Markdown: empty when only the version is known

    @property
    def url(self) -> str:
        """Its page on GitHub, with what's new and the downloads."""
        return f"{RELEASES_PAGE}/tag/v{self.version}"


def version_key(text: str) -> tuple[int, int, int] | None:
    """(1, 3, 0) for "v1.3.0", "1.3.0" or "1.3"; None for anything else, such as "v2.0.0-beta"."""
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", text.strip())
    if not match:
        return None
    major, minor, patch = match.groups()
    return int(major), int(minor), int(patch or 0)


def is_newer(version: str, than: str) -> bool:
    new, old = version_key(version), version_key(than)
    return new is not None and old is not None and new > old


def parse_release(payload: bytes) -> Release:
    """The release in GitHub's answer about the latest release; ValueError if it doesn't hold one."""
    try:
        data = json.loads(payload)
        tag = data["tag_name"]
    except (ValueError, KeyError, TypeError) as exc:  # not JSON, or not a release
        raise ValueError(tr("GitHub's answer wasn't a release.")) from exc
    key = version_key(tag) if isinstance(tag, str) else None
    if key is None or data.get("draft") or data.get("prerelease"):
        raise ValueError(tr("GitHub's latest release, {tag}, isn't a version number.", tag=repr(tag)))
    notes = data.get("body")
    return Release(".".join(map(str, key)), notes if isinstance(notes, str) else "")


class UpdateChecker(QObject):
    """Asks GitHub for its latest release, and answers with checked(Release) or failed(reason)."""

    checked = Signal(object)
    failed = Signal(str)

    def __init__(self, user_agent: str, url: str = LATEST_RELEASE_API, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.user_agent = user_agent
        self.url = url
        self.manager = QNetworkAccessManager(self)  # follows the system's proxy settings
        self.reply: QNetworkReply | None = None

    @property
    def busy(self) -> bool:
        return self.reply is not None

    def check(self) -> None:
        if self.reply is not None:
            return
        request = QNetworkRequest(QUrl(self.url))
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", self.user_agent.encode())  # GitHub refuses requests without one
        request.setTransferTimeout(TIMEOUT_MS)
        self.reply = self.manager.get(request)
        self.reply.finished.connect(self._on_finished)

    def _on_finished(self) -> None:
        reply, self.reply = self.reply, None
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.failed.emit(reply.errorString())
            return
        try:
            release = parse_release(bytes(reply.readAll().data()))
        except ValueError as exc:
            self.failed.emit(str(exc))
            return
        self.checked.emit(release)


class Updates(QObject):
    """Checks for a newer version at start-up and when a check is due, and remembers what it found between runs.

    changed is emitted whenever release, checking or error may have changed, and found_at_start when
    the check at start-up finds a newer version.
    """

    changed = Signal()
    found_at_start = Signal(object)  # Release

    def __init__(
        self, current_version: str, settings: QSettings, url: str = LATEST_RELEASE_API, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self.current_version = current_version
        self.settings = settings
        self.checker = UpdateChecker(f"Premo/{current_version}", url, self)
        self.checker.checked.connect(self._on_checked)
        self.checker.failed.connect(self._on_failed)
        self.error = ""  # why the last check failed, if it did
        self.at_start = False  # the check at start-up is still to come, or under way
        newest = str(settings.value(NEWEST_KEY, "") or "")
        self.release: Release | None = Release(newest) if is_newer(newest, current_version) else None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)

    @property
    def enabled(self) -> bool:
        """Whether to check automatically."""
        return self.settings.value(ENABLED_KEY, True, type=bool)

    def set_enabled(self, on: bool) -> None:
        self.settings.setValue(ENABLED_KEY, on)
        self.changed.emit()
        self.check_if_due()

    @property
    def checked_at(self) -> int:
        try:
            return int(self.settings.value(CHECKED_AT_KEY, 0))
        except (TypeError, ValueError):
            return 0

    @property
    def checking(self) -> bool:
        return self.checker.busy

    def start(self) -> None:
        """Check automatically from now on: soon, however recent the last check, then whenever a day has passed."""
        self.at_start = True
        self.timer.start(FIRST_CHECK_DELAY_MS)

    def _on_timer(self) -> None:
        self.timer.setInterval(DUE_CHECK_EVERY_MS)
        if self.at_start and self.enabled:
            self.check()
        else:  # turned off, or a check asked for in the meantime already answered for start-up
            self.at_start = False
            self.check_if_due()

    def check_if_due(self) -> None:
        since = time.time() - self.checked_at
        if self.enabled and not self.checking and not 0 <= since < CHECK_EVERY:  # a clock turned back is due too
            self.check()

    def check(self) -> None:
        """Check now, whether or not a check is due."""
        self.error = ""
        self.checker.check()
        self.changed.emit()

    def _on_checked(self, release: Release) -> None:
        at_start, self.at_start = self.at_start, False
        self.settings.setValue(CHECKED_AT_KEY, int(time.time()))
        self.settings.setValue(NEWEST_KEY, release.version)
        self.release = release if is_newer(release.version, self.current_version) else None
        self.error = ""
        self.changed.emit()
        if at_start and self.release is not None:
            self.found_at_start.emit(self.release)

    def _on_failed(self, reason: str) -> None:
        self.at_start = False
        self.error = reason
        self.changed.emit()
