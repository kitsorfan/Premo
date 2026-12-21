"""In-app updates: how a copy was installed, signed checksums, the download, the swap and the restart.

A local web server plays GitHub's release downloads, so these tests never go online, and a key of
the tests' own signs the releases.

Run with:  python -m pytest
"""

from __future__ import annotations

import base64
import errno
import hashlib
import os
import stat
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath

import pytest
import shiboken6

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtNetwork import QNetworkProxy  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import compress_mp4  # noqa: E402
import update_install  # noqa: E402
import update_signing  # noqa: E402
import video_compressor_app as app_module  # noqa: E402
from update_check import Release  # noqa: E402
from update_install import Install, UpdateDownload, detect_install, install_now, restart_command  # noqa: E402

APPIMAGE = "Premo-x86_64.AppImage"
NEW_APP = b"the new version " * 50_000  # big enough to arrive in several parts


def new_key() -> tuple[str, str]:
    """A (private, public) key pair, in base64."""
    key = Ed25519PrivateKey.generate()
    raw = serialization.Encoding.Raw
    private = key.private_bytes(raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    public = key.public_key().public_bytes(raw, serialization.PublicFormat.Raw)
    return base64.b64encode(private).decode(), base64.b64encode(public).decode()


@pytest.fixture
def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture
def key(monkeypatch: pytest.MonkeyPatch) -> str:
    """The private key the releases are signed with: the app trusts it in place of the real one."""
    private, public = new_key()
    monkeypatch.setattr(update_signing, "UPDATE_KEYS", (public,))
    return private


class FakeReleases:
    """A local web server with releases' files, at /releases/download/TAG/NAME like GitHub.

    Like GitHub, it answers each with a redirect to where the file really is.
    """

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}  # "TAG/NAME" -> contents
        self.requests: list[str] = []
        self.slow = False  # send files a bit at a time, as over a real connection
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                fake.requests.append(self.path)
                if self.path.startswith("/releases/download/"):
                    self.send_response(302)
                    self.send_header("Location", f"{fake.base}/storage/{self.path.removeprefix('/releases/download/')}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = fake.files.get(self.path.removeprefix("/storage/"))
                self.send_response(200 if body is not None else 404)
                body = body if body is not None else b"Not Found"
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                chunk = 64 * 1024 if fake.slow else len(body)
                try:
                    for start in range(0, len(body), chunk):
                        self.wfile.write(body[start : start + chunk])
                        self.wfile.flush()
                        if fake.slow:
                            time.sleep(0.02)
                except OSError:
                    pass  # the app hung up, as when a download is cancelled

            def log_message(self, *args) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def publish(self, version: str, files: dict[str, bytes], key: str, signed_tag: str | None = None) -> None:
        """A release with files, its SHA256SUMS.txt, and that file's signature by key."""
        tag = f"v{version}"
        sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files.items()).encode()
        self.files[f"{tag}/{update_signing.SUMS_NAME}"] = sums
        self.files[f"{tag}/{update_signing.SIGNATURE_NAME}"] = update_signing.sign(
            update_signing.signed_message(signed_tag or tag, sums), key
        )
        for name, data in files.items():
            self.files[f"{tag}/{name}"] = data

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def releases(qapp, monkeypatch: pytest.MonkeyPatch):
    fake = FakeReleases()
    monkeypatch.setattr(update_install, "DOWNLOAD_URL", fake.base + "/releases/download/{tag}/{name}")
    QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))  # a proxy may not reach it
    yield fake
    QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.DefaultProxy))
    fake.close()


def wait_until(condition, timeout: float = 15) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        QApplication.processEvents()
        time.sleep(0.01)


def download(folder: Path, version: str = "9.0.0", asset: str = APPIMAGE) -> tuple[dict, list]:
    """Download asset from the fake releases: ({"path": ...} or {"reason": ...}, progress reports)."""
    job = UpdateDownload(version, asset, folder, "Premo/test")
    outcome: dict = {}
    progress: list = []
    job.ready.connect(lambda path: outcome.update(path=path))
    job.failed.connect(lambda reason: outcome.update(reason=reason))
    job.progress.connect(lambda received, total: progress.append((received, total)))
    job.start()
    wait_until(lambda: outcome)
    return outcome, progress


# ---------------------------------------------------------------- how a copy was installed


def test_tells_how_a_copy_was_installed(tmp_path: Path) -> None:
    installed, portable = tmp_path / "Programs" / "Premo", tmp_path / "portable"
    renamed = tmp_path / "Programs" / "Video Space Saver"  # updated from before the rename: same folder
    for folder in (installed, portable, renamed):
        folder.mkdir(parents=True)
    for folder in (installed, renamed):
        (folder / "unins000.exe").write_bytes(b"")
    appimage = tmp_path / "Premo-x86_64.AppImage"
    appimage.write_bytes(b"")
    deb_program = PurePosixPath("/opt/premo/Premo")
    linux_program = PurePosixPath("/home/me/build/Premo")
    tools = {"pkexec": "/usr/bin/pkexec", "apt-get": "/usr/bin/apt-get"}

    def detect(executable, system="linux", environ=None, machine="x86_64", frozen=True, which=tools.get):
        return detect_install(executable, frozen, system, environ or {}, machine, which)

    assert detect(installed / "Premo.exe", "win32") == Install(
        "setup", "Premo-Setup.exe", installed / "Premo.exe"
    )
    assert detect(renamed / "Premo.exe", "win32") == Install("setup", "Premo-Setup.exe", renamed / "Premo.exe")
    assert detect(portable / "Premo.exe", "win32") is None
    assert detect(installed / "Premo.exe", "win32", frozen=False) is None  # pipx or source
    assert detect(linux_program, environ={"APPIMAGE": str(appimage)}) == Install("appimage", APPIMAGE, appimage)
    assert detect(linux_program, environ={"APPIMAGE": str(tmp_path / "gone.AppImage")}) is None
    assert detect(deb_program) == Install("deb", "Premo-amd64.deb", Path(deb_program))
    assert detect(deb_program, which={"apt-get": "/usr/bin/apt-get"}.get) is None  # no pkexec to ask for a password
    assert detect(linux_program) is None
    for no_releases_for_it in ("aarch64", "riscv64"):  # built from source: updated by hand
        assert detect(linux_program, environ={"APPIMAGE": str(appimage)}, machine=no_releases_for_it) is None
        assert detect(deb_program, machine=no_releases_for_it) is None


# ---------------------------------------------------------------- signed checksums


def test_reads_checksums() -> None:
    digest = "ab" * 32
    sums = f"{digest}  Premo-Setup.exe\n{digest.upper()} *with space.zip\nnot a checksum\n".encode()
    assert update_signing.parse_sums(sums) == {"Premo-Setup.exe": digest, "with space.zip": digest}


def test_signatures_still_cover_the_old_name() -> None:
    # Copies of Video Space Saver 1.8.0 and older check exactly this before they install Premo.
    assert update_signing.signed_message("v9.0.0", b"checksums\n") == b"Video Space Saver v9.0.0\nchecksums\n"


def test_a_signature_covers_the_tag_and_the_checksums(key: str) -> None:
    sums = b"checksums\n"
    signature = update_signing.sign(update_signing.signed_message("v9.0.0", sums), key)
    assert update_signing.verify(update_signing.signed_message("v9.0.0", sums), signature)
    assert not update_signing.verify(update_signing.signed_message("v9.0.1", sums), signature)
    assert not update_signing.verify(update_signing.signed_message("v9.0.0", b"other checksums\n"), signature)
    assert not update_signing.verify(update_signing.signed_message("v9.0.0", sums), b"not a signature")
    someone_else, _ = new_key()
    assert not update_signing.verify(
        update_signing.signed_message("v9.0.0", sums),
        update_signing.sign(update_signing.signed_message("v9.0.0", sums), someone_else),
    )


def test_the_real_key_checks_its_own_signature() -> None:
    assert update_signing.available()


# ---------------------------------------------------------------- downloading


def test_downloads_and_checks_an_update(releases: FakeReleases, key: str, tmp_path: Path) -> None:
    releases.publish("9.0.0", {APPIMAGE: NEW_APP, "Premo-Setup.exe": b"another file"}, key)

    outcome, progress = download(tmp_path / "updates")

    assert outcome == {"path": tmp_path / "updates" / APPIMAGE}
    assert outcome["path"].read_bytes() == NEW_APP
    assert progress[-1] == (len(NEW_APP), len(NEW_APP))
    assert [p.name for p in (tmp_path / "updates").iterdir()] == [APPIMAGE]  # nothing half-written left
    assert "/storage/v9.0.0/" + APPIMAGE in releases.requests  # it followed the redirect


@pytest.mark.parametrize(
    "problem, expected",
    [
        ("damaged", "doesn't match its checksum"),
        ("signed by someone else", "signature doesn't match"),
        ("signed for an older release", "signature doesn't match"),
        ("not in the release", "has no Premo-x86_64.AppImage"),
        ("unsigned", "Couldn't download it"),
    ],
)
def test_refuses_a_download_it_cant_trust(
    releases: FakeReleases, key: str, tmp_path: Path, problem: str, expected: str
) -> None:
    files = {APPIMAGE: NEW_APP}
    if problem == "signed by someone else":
        key, _ = new_key()
    if problem == "not in the release":
        files = {"Premo-Setup.exe": b"another file"}
    releases.publish("9.0.0", files, key, signed_tag="v8.0.0" if problem == "signed for an older release" else None)
    if problem == "damaged":
        releases.files[f"v9.0.0/{APPIMAGE}"] = NEW_APP + b"!"
    if problem == "unsigned":
        del releases.files[f"v9.0.0/{update_signing.SIGNATURE_NAME}"]

    outcome, _ = download(tmp_path / "updates")

    assert expected in outcome["reason"]
    assert not any((tmp_path / "updates").glob("*"))


def test_a_cancelled_download_leaves_nothing(releases: FakeReleases, key: str, tmp_path: Path) -> None:
    releases.publish("9.0.0", {APPIMAGE: NEW_APP}, key)
    releases.slow = True
    job = UpdateDownload("9.0.0", APPIMAGE, tmp_path / "updates", "Premo/test")
    heard, progress = [], []
    for signal in (job.ready, job.failed):
        signal.connect(heard.append)
    job.progress.connect(lambda received, total: progress.append((received, total)))
    job.start()
    wait_until(lambda: progress)  # the file has started to arrive
    job.cancel()
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        QApplication.processEvents()

    received, total = progress[0]
    assert received < total  # it was cancelled in the middle
    assert heard == []
    assert not any((tmp_path / "updates").glob("*"))


@pytest.mark.parametrize("below", [["cache"], []], ids=["windows", "linux"])
def test_deletes_the_update_downloaded_before_the_rename(tmp_path: Path, below: list[str]) -> None:
    # Video Space Saver kept its downloads in a cache folder named after it: on Windows
    # kitsorfan/Video Space Saver/cache/updates, on Linux kitsorfan/Video Space Saver/updates.
    org = tmp_path / "kitsorfan"
    old = Path(org, "Video Space Saver", *below, "updates")
    old.mkdir(parents=True)
    (old / "Premo-Setup.exe").write_bytes(b"the update that installed Premo")
    other = org / "Another app" / "updates"
    other.mkdir(parents=True)
    (other / "theirs.exe").write_bytes(b"")

    update_install.clean_old_downloads(Path(org, "Premo", *below), "Premo")

    assert sorted(p.name for p in org.iterdir()) == ["Another app"]
    assert (other / "theirs.exe").exists()


def test_keeps_the_old_folder_while_it_holds_more(tmp_path: Path) -> None:
    old = tmp_path / "kitsorfan" / "Video Space Saver"
    (old / "updates").mkdir(parents=True)
    (old / "updates" / "Premo-x86_64.AppImage").write_bytes(b"")
    (old / "something else").write_bytes(b"")

    update_install.clean_old_downloads(tmp_path / "kitsorfan" / "Premo", "Premo")
    update_install.clean_old_downloads(tmp_path / "cache", "Premo")  # not named after the app: left alone

    assert sorted(p.name for p in old.iterdir()) == ["something else"]


# ---------------------------------------------------------------- installing


def appimage_at(folder: Path) -> Path:
    path = folder / "My Premo.AppImage"  # the user may have renamed it
    path.write_bytes(b"the old version")
    path.chmod(0o755)
    return path


def test_swaps_in_the_new_appimage(tmp_path: Path) -> None:
    target = appimage_at(tmp_path)
    new = tmp_path / "cache" / APPIMAGE
    new.parent.mkdir()
    new.write_bytes(NEW_APP)

    install_now(Install("appimage", APPIMAGE, target), new)

    assert target.read_bytes() == NEW_APP
    if os.name == "posix":
        assert target.stat().st_mode & stat.S_IXUSR
    assert sorted(p.name for p in tmp_path.iterdir()) == ["My Premo.AppImage", "cache"]


def test_swaps_in_the_new_appimage_from_another_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = appimage_at(tmp_path)
    new = tmp_path / "cache" / APPIMAGE
    new.parent.mkdir()
    new.write_bytes(NEW_APP)
    real_replace = os.replace

    def replace(source, destination) -> None:
        if Path(source) == new:
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", replace)
    install_now(Install("appimage", APPIMAGE, target), new)

    assert target.read_bytes() == NEW_APP
    assert not (tmp_path / f".{target.name}.new").exists()


def test_installers_wait_for_the_app_to_close(tmp_path: Path) -> None:
    program = tmp_path / "Premo.exe"
    program.write_bytes(b"the old version")
    install_now(Install("setup", "Premo-Setup.exe", program), tmp_path / "setup.exe")
    assert program.read_bytes() == b"the old version"


def test_restart_commands(tmp_path: Path) -> None:
    local = tmp_path / "AppData" / "Local"
    mine = Install("setup", "Premo-Setup.exe", local / "Programs" / "Premo" / "Premo.exe")
    everyones = Install("setup", "Premo-Setup.exe", tmp_path / "Program Files" / "Premo.exe")
    setup = tmp_path / "Premo-Setup.exe"
    environ = {"LOCALAPPDATA": str(local)}

    command = restart_command(mine, setup, environ)
    assert command[0] == str(setup)
    assert {"/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/CURRENTUSER", "/RELAUNCH=1"} <= set(command)
    assert "/ALLUSERS" in restart_command(everyones, setup, environ)

    appimage = tmp_path / "Premo.AppImage"
    assert restart_command(Install("appimage", APPIMAGE, appimage), tmp_path / "new", {}) == [str(appimage)]

    deb, program = tmp_path / "Premo-amd64.deb", Path("/opt/premo/Premo")
    command = restart_command(Install("deb", deb.name, program), deb, {})
    assert command[:2] == ["sh", "-c"] and "pkexec apt-get install" in command[2]
    assert command[-2:] == [str(deb), str(program)]


def test_starts_the_restart_on_its_own(monkeypatch: pytest.MonkeyPatch) -> None:
    started = []
    if sys.platform == "win32":
        monkeypatch.setattr(os, "startfile", lambda *args: started.append(args))
        update_install.start_detached([r"C:\cache\Setup.exe", "/SILENT", "/DIR=C:\\Program Files\\Premo"], {})
        assert started == [(r"C:\cache\Setup.exe", "open", '/SILENT "/DIR=C:\\Program Files\\Premo"')]
    else:
        monkeypatch.setattr(update_install.subprocess, "Popen", lambda command, **options: started.append((command, options)))
        update_install.start_detached(["/apps/New.AppImage"], {"APPIMAGE": "/apps/Old.AppImage", "HOME": "/home/me"})
        [(command, options)] = started
        assert command == ["/apps/New.AppImage"]
        assert options["env"] == {"HOME": "/home/me"}  # the new AppImage sets its own APPIMAGE
        assert options["start_new_session"]


# ---------------------------------------------------------------- in the app


@pytest.fixture
def window(qapp, releases: FakeReleases, key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    settings_file = str(tmp_path / "settings.ini")  # never the real settings
    monkeypatch.setattr(app_module, "QSettings", lambda *_: QSettings(settings_file, QSettings.Format.IniFormat))
    monkeypatch.setattr(update_install, "download_folder", lambda: tmp_path / "updates")
    started: list[list[str]] = []
    monkeypatch.setattr(update_install, "start_detached", lambda command, environ: started.append(command))
    qapp.setQuitOnLastWindowClosed(False)

    releases.publish("9.0.0", {APPIMAGE: NEW_APP}, key)
    win = app_module.MainWindow(compress_mp4.resolve_ffmpeg_binary(), [])
    win.install = Install("appimage", APPIMAGE, appimage_at(tmp_path))
    win.updates.release = Release("9.0.0", "### Added\n\n- **Teleporting.**\n\n## Download\n\n| a | table |")
    win._show_update_notice()
    win.started = started
    win.show()
    yield win
    win.closing.set()
    win.scanner.shutdown(wait=True)
    win.pool.shutdown(wait=True)
    win.deleteLater()
    qapp.processEvents()
    qapp.setQuitOnLastWindowClosed(True)


def start_update(window) -> app_module.UpdateDialog:
    assert window.btn_update.text() == "Update available: version 9.0.0"
    window.btn_update.click()
    dialog = window.update_dialog
    assert dialog.isVisible()
    dialog.btn_update.click()
    return dialog


def test_updates_from_inside_the_app(window) -> None:
    appimage = window.install.target
    window.btn_update.click()
    dialog = window.update_dialog
    text = dialog.notes.toPlainText()
    assert "Teleporting" in text and "table" not in text  # the notes, without the download table
    assert "AppImage is replaced with version 9.0.0" in dialog.status.text()

    dialog.btn_update.click()
    wait_until(lambda: window.started)

    assert window.started == [[str(appimage)]]  # the new AppImage, once the window had closed
    assert appimage.read_bytes() == NEW_APP
    assert not window.isVisible()
    assert not shiboken6.isValid(dialog)  # closed, and gone


def test_offers_the_update_when_the_app_starts(window) -> None:
    window.updates.found_at_start.emit(window.updates.release)  # as the check at start-up does
    dialog = window.update_dialog
    assert dialog.isVisible()
    assert not dialog.btn_update.isHidden()
    assert dialog.btn_update.isDefault()
    assert "AppImage is replaced with version 9.0.0" in dialog.status.text()

    dialog.btn_update.click()
    wait_until(lambda: window.started)
    assert window.install.target.read_bytes() == NEW_APP


def test_can_let_the_queue_finish_first(window, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = []

    def question(parent, title, text, *args):
        asked.append(text)
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(app_module.QMessageBox, "question", question)
    window.running = True  # as if compressing
    start_update(window)
    wait_until(lambda: asked)

    assert "restart with version 9.0.0" in asked[0]
    assert window.isVisible() and window.started == []
    assert window.btn_update.text() == "Restart to update to version 9.0.0"

    window.running = False  # the queue is done
    window.btn_update.click()
    assert window.started == [[str(window.install.target)]]
    assert not window.isVisible()


def test_a_failed_update_can_be_tried_again(window, releases: FakeReleases) -> None:
    releases.files[f"v9.0.0/{APPIMAGE}"] = b"damaged"
    dialog = start_update(window)
    wait_until(lambda: dialog.btn_update.text() == "Try again")

    assert "doesn't match its checksum" in dialog.status.text()
    assert dialog.status.property("error")
    assert window.isVisible() and window.started == []
    assert window.install.target.read_bytes() == b"the old version"

    releases.files[f"v9.0.0/{APPIMAGE}"] = NEW_APP
    dialog.btn_update.click()
    wait_until(lambda: window.started)
    assert window.install.target.read_bytes() == NEW_APP


def test_the_about_window_offers_the_update(window) -> None:
    window.updates.release = Release("9.0.0")
    about = app_module.AboutDialog(window.updates, window, in_app_updates=True)
    about.update_status.linkActivated.emit(window.updates.release.url)
    assert about.update_requested
    assert about.result() == app_module.QDialog.DialogCode.Accepted
