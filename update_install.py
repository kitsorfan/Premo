"""Install a newer version from inside the app: download it from GitHub, check it, and swap it in.

How depends on how this copy was installed (see this_install):

- Windows installer: once the app has closed, the new Premo-Setup.exe runs silently,
  and starts the app again (/RELAUNCH=1, in installer.iss).
- AppImage: the new AppImage takes the old one's place, and starts once the app has closed.
- .deb: once the app has closed, apt installs the new package after the system asks for a
  password (pkexec), and the app starts again.

The portable zip, pipx and source copies can't update themselves, so the app opens the release's
page instead. Nothing is installed unless SHA256SUMS.txt's signature matches (see update_signing)
and the download matches its checksum there.
"""

from __future__ import annotations

import errno
import hashlib
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import BinaryIO, Callable, Mapping

from PySide6.QtCore import QCoreApplication, QObject, QStandardPaths, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

import update_signing
from translations import tr

DOWNLOAD_URL = "https://github.com/kitsorfan/Premo/releases/download/{tag}/{name}"
TIMEOUT_MS = 30_000  # a download fails after this long with nothing received
MAX_SMALL_FILE = 64 * 1024  # SHA256SUMS.txt and its signature are a few hundred bytes
PACKAGE_NAME = "premo"  # the .deb package, installed in /opt/premo
# Machine type -> (AppImage architecture, Debian architecture), as build.py names them, for the
# architectures that releases have packages for. Copies built for others open the release's page.
RELEASED_LINUX_ARCHES = {
    "x86_64": ("x86_64", "amd64"),
    "amd64": ("x86_64", "amd64"),
}
APPIMAGE_VARIABLES = ("APPIMAGE", "APPDIR", "ARGV0", "OWD")  # the running AppImage's: the next one sets its own
OLD_APP_NAMES = ("Video Space Saver",)  # the app's names before: its cache folder was named after them


@dataclass(frozen=True)
class Install:
    """How this copy was installed, and so how it updates itself."""

    kind: str  # "setup" (the Windows installer), "appimage" or "deb"
    asset: str  # the file it needs from each release
    target: Path  # setup and deb: the program; appimage: the AppImage file


def detect_install(
    executable: PurePath,
    frozen: bool,
    system: str,
    environ: Mapping[str, str],
    machine: str,
    which: Callable[[str], str | None] = shutil.which,
) -> Install | None:
    """How the copy at executable was installed; None for one that can't update itself."""
    if not frozen:
        return None  # pipx or source
    if system == "win32":
        if Path(executable.parent, "unins000.exe").is_file():  # Inno Setup's uninstaller: an installed copy
            return Install("setup", "Premo-Setup.exe", Path(executable))
        return None  # the portable zip
    if not system.startswith("linux") or machine.lower() not in RELEASED_LINUX_ARCHES:
        return None
    appimage_arch, deb_arch = RELEASED_LINUX_ARCHES[machine.lower()]
    appimage = environ.get("APPIMAGE")
    if appimage and Path(appimage).is_file():
        return Install("appimage", f"Premo-{appimage_arch}.AppImage", Path(appimage))
    if executable.parts[:3] == ("/", "opt", PACKAGE_NAME) and which("pkexec") and which("apt-get"):
        return Install("deb", f"Premo-{deb_arch}.deb", Path(executable))
    return None


def this_install() -> Install | None:
    """How this copy was installed, if it can update itself."""
    return detect_install(
        Path(sys.executable).resolve(), getattr(sys, "frozen", False), sys.platform, os.environ, platform.machine()
    )


def download_folder() -> Path:
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)) / "updates"


def clean_downloads() -> None:
    """Delete downloaded updates: installed ones, and any that never were.

    Also the last one the app downloaded under its old name, which installed this version.
    """
    _empty(download_folder())
    cache = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation))
    clean_old_downloads(cache, QCoreApplication.applicationName())


def clean_old_downloads(cache: Path, app_name: str) -> None:
    """Delete the updates downloaded under the app's old names, and their folders once they're empty.

    cache is the app's cache folder, which is named after app_name: such as
    AppData/Local/kitsorfan/Premo/cache on Windows, or .cache/kitsorfan/Premo on Linux.
    """
    if app_name not in cache.parts:
        return
    at = len(cache.parts) - 1 - cache.parts[::-1].index(app_name)
    for old_name in OLD_APP_NAMES:
        app_folder = Path(*cache.parts[:at], old_name)
        folder = Path(app_folder, *cache.parts[at + 1 :], "updates")
        _empty(folder)
        while True:
            try:
                folder.rmdir()
            except OSError:
                break  # not empty, or not there
            if folder == app_folder:
                break
            folder = folder.parent


def _empty(folder: Path) -> None:
    for path in folder.iterdir() if folder.is_dir() else []:
        try:
            path.unlink()
        except OSError:
            pass  # such as an installer that's still running


class UpdateDownload(QObject):
    """Downloads one file of a release, and checks it against the release's signed checksums.

    Emits progress(received, total) as it goes (total is -1 while unknown), then ready(Path) with
    the checked file, or failed(reason). Nothing is emitted after cancel().

    Only its own methods are connected to the replies' signals, never lambdas that hold it: when Qt
    deletes a reply, nothing the reply lets go of may delete this object, which would delete the
    reply a second time.
    """

    progress = Signal(int, int)
    ready = Signal(object)
    failed = Signal(str)

    def __init__(self, version: str, asset: str, folder: Path, user_agent: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.version = version
        self.asset = asset
        self.folder = folder
        self.user_agent = user_agent
        self.manager = QNetworkAccessManager(self)  # follows redirects, as GitHub's downloads need
        self.manager.finished.connect(self._on_finished)
        self.reply: QNetworkReply | None = None
        self.fetching = ""  # the name of the file self.reply brings
        self.cancelled = False
        self._sums = b""
        self._expected = ""  # the asset's SHA-256, from the signed checksums
        self._file: BinaryIO | None = None
        self._hash = hashlib.sha256()

    @property
    def tag(self) -> str:
        return f"v{self.version}"

    @property
    def path(self) -> Path:
        return self.folder / self.asset

    @property
    def partial(self) -> Path:
        return self.folder / f"{self.asset}.download"

    def start(self) -> None:
        self._get(update_signing.SUMS_NAME)

    def cancel(self) -> None:
        self.cancelled = True
        if self.reply is not None:
            self.reply.abort()  # finished comes at once, and _on_finished lets it go
        self._discard()

    def _get(self, name: str) -> QNetworkReply:
        request = QNetworkRequest(QUrl(DOWNLOAD_URL.format(tag=self.tag, name=name)))
        request.setRawHeader(b"User-Agent", self.user_agent.encode())
        request.setTransferTimeout(TIMEOUT_MS)
        self.fetching = name
        self.reply = self.manager.get(request)
        return self.reply

    def _on_finished(self, reply: QNetworkReply) -> None:
        reply.deleteLater()
        if reply is not self.reply:
            return
        self.reply = None
        if self.cancelled:
            return
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self._fail(tr("Couldn't download it: {error}", error=reply.errorString()))
        elif self.fetching == update_signing.SUMS_NAME:
            self._on_sums(reply)
        elif self.fetching == update_signing.SIGNATURE_NAME:
            self._on_signature(reply)
        else:
            self._on_asset(reply)

    def _read_small(self, reply: QNetworkReply) -> bytes | None:
        data = bytes(reply.read(MAX_SMALL_FILE + 1).data())
        if len(data) > MAX_SMALL_FILE:
            self._fail(tr("GitHub's {file} for version {version} is too big.", file=update_signing.SUMS_NAME, version=self.version))
            return None
        return data

    def _on_sums(self, reply: QNetworkReply) -> None:
        sums = self._read_small(reply)
        if sums is not None:
            self._sums = sums
            self._get(update_signing.SIGNATURE_NAME)

    def _on_signature(self, reply: QNetworkReply) -> None:
        signature = self._read_small(reply)
        if signature is None:
            return
        try:
            genuine = update_signing.verify(update_signing.signed_message(self.tag, self._sums), signature)
        except ImportError:  # a packaged build always has it: its self-test makes sure
            self._fail(tr("This copy can't check signatures, as the cryptography package is missing."))
            return
        if not genuine:
            self._fail(
                tr(
                    "Version {version}'s signature doesn't match, so it may not come from Premo's own releases. "
                    "Nothing was installed.",
                    version=self.version,
                )
            )
            return
        self._expected = update_signing.parse_sums(self._sums).get(self.asset, "")
        if not self._expected:
            self._fail(tr("Version {version} has no {file} to install.", version=self.version, file=self.asset))
            return
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self._file = open(self.partial, "wb")
        except OSError as exc:
            self._fail(tr("Couldn't save it in {folder}: {error}", folder=self.folder, error=exc.strerror or exc))
            return
        self._hash = hashlib.sha256()
        reply = self._get(self.asset)
        reply.readyRead.connect(self._on_ready_read)
        reply.downloadProgress.connect(self._on_progress)

    def _on_ready_read(self) -> None:
        if self.reply is not None:
            self._write(self.reply)

    def _on_progress(self, received: int, total: int) -> None:
        if not self.cancelled:
            self.progress.emit(received, total)

    def _write(self, reply: QNetworkReply) -> None:
        if self._file is None:
            return
        data = bytes(reply.readAll().data())
        try:
            self._file.write(data)
        except OSError as exc:
            self.reply = None  # so that _on_finished ignores the finished that abort() brings
            reply.abort()
            self._fail(tr("Couldn't save it in {folder}: {error}", folder=self.folder, error=exc.strerror or exc))
            return
        self._hash.update(data)

    def _on_asset(self, reply: QNetworkReply) -> None:
        self._write(reply)  # whatever readyRead left
        if self._file is None:
            return
        try:
            self._file.close()
        except OSError as exc:
            self._fail(tr("Couldn't save it in {folder}: {error}", folder=self.folder, error=exc.strerror or exc))
            return
        self._file = None
        if self._hash.hexdigest() != self._expected:
            self._fail(tr("The download doesn't match its checksum: it may be damaged. Nothing was installed."))
            return
        try:
            os.replace(self.partial, self.path)
        except OSError as exc:
            self._fail(tr("Couldn't save it in {folder}: {error}", folder=self.folder, error=exc.strerror or exc))
            return
        self.ready.emit(self.path)

    def _discard(self) -> None:
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
            self._file = None
        try:
            self.partial.unlink(missing_ok=True)
        except OSError:
            pass

    def _fail(self, reason: str) -> None:
        self._discard()
        self.failed.emit(reason)


def install_now(install: Install, download: Path) -> None:
    """Do what can be done while the app still runs: put a new AppImage in the old one's place.

    The running app is unaffected, as it keeps the old file open. OSError if it can't, such as
    when the AppImage's folder is read-only.
    """
    if install.kind != "appimage":
        return
    target = install.target
    os.chmod(download, target.stat().st_mode | 0o111)
    try:
        os.replace(download, target)
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
        swap = target.with_name(f".{target.name}.new")  # on the target's own disk, so the swap is atomic
        try:
            shutil.copy2(download, swap)
            os.replace(swap, target)
        finally:
            swap.unlink(missing_ok=True)


def restart_command(install: Install, download: Path, environ: Mapping[str, str]) -> list[str]:
    """What to start once the app has closed: it finishes installing, then starts the app again."""
    if install.kind == "setup":
        local = environ.get("LOCALAPPDATA")
        just_me = bool(local) and install.target.is_relative_to(local)
        return [
            str(download),
            "/SILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            "/CLOSEAPPLICATIONS",
            "/CURRENTUSER" if just_me else "/ALLUSERS",  # update the copy that's there
            "/RELAUNCH=1",
        ]
    if install.kind == "appimage":
        return [str(install.target)]
    # apt needs root, so pkexec asks for a password. The app starts again either way: the new
    # version, or the one that was there if the password was refused.
    return ["sh", "-c", 'pkexec apt-get install -y -- "$1"; exec "$2"', "sh", str(download), str(install.target)]


def start_detached(command: list[str], environ: Mapping[str, str]) -> None:
    """Start command on its own, to carry on after the app has closed. OSError if it can't."""
    if sys.platform == "win32":
        # Through the shell, so that Windows asks to elevate an installer that needs to.
        os.startfile(command[0], "open", subprocess.list2cmdline(command[1:]))
        return
    env = {key: value for key, value in environ.items() if key not in APPIMAGE_VARIABLES}
    subprocess.Popen(
        command,
        env=env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
