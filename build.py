#!/usr/bin/env python3
"""Build Premo with FFmpeg and jpegtran inside: an installer and a portable zip on
Windows, an AppImage and a .deb package on Linux.

One-time setup, from this folder:

    python -m venv .venv
    Windows:  .venv\\Scripts\\python -m pip install -r requirements-gui.txt
    Linux:    .venv/bin/python -m pip install -r requirements-gui.txt

Then, for every build, run this script with that Python:

    Windows:  .venv\\Scripts\\python build.py
    Linux:    .venv/bin/python build.py

On 64-bit Windows it makes, in dist\\:
    Premo\\Premo.exe                the app, as a folder (starts in about a second)
    Premo-Windows-portable.zip     that folder, zipped, to run without installing
    Premo-Setup.exe                the installer, if Inno Setup 6 is installed

On Linux it makes, in dist/:
    Premo/Premo                    the app, as a folder
    Premo-x86_64.AppImage          if appimagetool is on PATH or named by $APPIMAGETOOL
    Premo-amd64.deb                if dpkg-deb is installed (Debian, Ubuntu, Mint, ...)

    build.py --onefile

makes one portable executable instead, and no packages. It needs no folder, but on Windows every
start takes 10 seconds or more: Windows has to unpack and virus-scan about 170 MB of files each time.

The version comes from APP_VERSION in video_compressor_app.py.

jpegtran, for lossless JPEGs, comes from libjpeg-turbo's official release, downloaded and checked
against the SHA-256 hashes below. On Windows, unpacking it needs 7-Zip (winget install 7zip.7zip).

    build.py --fetch-jpegtran

only fetches it, into build/jpegtran, where the app finds it when it runs from this folder.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import io
import os
import platform
import posixpath
import shutil
import struct
import subprocess
import sys
import sysconfig
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
APP_NAME = "Premo"
EXE_NAME = "Premo"
PACKAGE_NAME = "premo"  # on Linux: the .deb package, its command and the .desktop file
# The app was called Video Space Saver up to 1.8.0: the .deb takes that package's place.
OLD_EXE_NAME, OLD_PACKAGE_NAME = "VideoSpaceSaver", "video-space-saver"
HOMEPAGE = "https://github.com/kitsorfan/Premo"
AUTHOR = "Kitsos Orfanopoulos"
MAINTAINER = f"{AUTHOR} <16962623+kitsorfan@users.noreply.github.com>"
SUMMARY = "Make videos and photos smaller while keeping them looking the same"
IS_WINDOWS = sys.platform == "win32"

# Machine type -> (AppImage architecture, Debian architecture)
LINUX_ARCHES = {
    "x86_64": ("x86_64", "amd64"),
    "amd64": ("x86_64", "amd64"),
    "aarch64": ("aarch64", "arm64"),
    "arm64": ("aarch64", "arm64"),
}
# The system libraries Qt needs to open windows on Linux (X11, and XWayland on Wayland desktops).
# Desktop installs nearly always have them; the .deb makes sure.
DEB_DEPENDS = [
    "libgl1",
    "libegl1",
    "libfontconfig1",
    "libdbus-1-3",
    "libxkbcommon-x11-0",
    "libxcb-cursor0",
    "libxcb-icccm4",
    "libxcb-image0",
    "libxcb-keysyms1",
    "libxcb-randr0",
    "libxcb-render-util0",
    "libxcb-shape0",
    "libxcb-xkb1",
]
VIDEO_MIME_TYPES = [
    "video/mp4",
    "video/x-m4v",
    "video/quicktime",
    "video/x-msvideo",
    "video/x-matroska",
    "video/webm",
    "video/x-ms-wmv",
    "video/x-flv",
    "video/mpeg",
    "video/mp2t",
    "image/jpeg",
    "image/png",
]
# Python packages whose license files go out with the app. imageio-ffmpeg supplies the FFmpeg binary.
LICENSED_PACKAGES = ("PySide6-Essentials", "shiboken6", "pyinstaller", "imageio-ffmpeg", "cryptography", "cffi", "pillow")

# libjpeg-turbo's official build, for its jpegtran: (download, SHA-256) by system and machine.
LIBJPEG_TURBO_VERSION = "3.2.2"
LIBJPEG_TURBO_URL = "https://github.com/libjpeg-turbo/libjpeg-turbo/releases/download/{version}/{name}"
LIBJPEG_TURBO_DOWNLOADS = {
    ("win32", "amd64"): ("libjpeg-turbo-3.2.2-vc-x64.exe", "840e57bcadd672694fdd7e5c1dee92b46a388a5c07d86cdd7189353ed1f4d702"),
    ("linux", "amd64"): ("libjpeg-turbo-official_3.2.2_amd64.deb", "40922c3c597c204626dda0dc853c30950e8df28611389a5211e475482d82ff5b"),
    ("linux", "arm64"): ("libjpeg-turbo-official_3.2.2_arm64.deb", "64679978a31bdcac82adbcec601b82fbd4ca1c02608b95b030489e90b8420b3e"),
}
JPEGTRAN_DIR = BUILD / "jpegtran"  # photo_files.find_jpegtran looks here when the app runs from source


# ---------------------------------------------------------------- tools and assets


def find_ffmpeg() -> Path:
    try:
        import imageio_ffmpeg

        return Path(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        found = shutil.which("ffmpeg")
        if found:
            return Path(found)
    sys.exit("FFmpeg not found. Run: pip install imageio-ffmpeg")


def find_7zip() -> Path | None:
    found = shutil.which("7z")
    if found:
        return Path(found)
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if base and (Path(base) / "7-Zip" / "7z.exe").is_file():
            return Path(base) / "7-Zip" / "7z.exe"
    return None


def fetch_jpegtran() -> list[Path]:
    """Put jpegtran, the library it needs and libjpeg-turbo's license in JPEGTRAN_DIR.

    Returns jpegtran and its library, to bundle side by side: jpeg62.dll on Windows, libjpeg.so.62 on
    Linux (photo_files points jpegtran at it there). Nothing downloaded is run here.
    """
    system = "win32" if IS_WINDOWS else "linux"
    machine = "amd64" if IS_WINDOWS else LINUX_ARCHES[platform.machine().lower()][1]
    if (system, machine) not in LIBJPEG_TURBO_DOWNLOADS:
        sys.exit(f"There's no official libjpeg-turbo build to take jpegtran from for {system} on {machine}.")
    name, sha256 = LIBJPEG_TURBO_DOWNLOADS[(system, machine)]
    wanted = ["jpegtran.exe", "jpeg62.dll"] if IS_WINDOWS else ["jpegtran", "libjpeg.so.62"]
    if all((JPEGTRAN_DIR / file).is_file() for file in wanted) and (JPEGTRAN_DIR / "VERSION").is_file():
        if (JPEGTRAN_DIR / "VERSION").read_text(encoding="utf-8").strip() == sha256:
            return [JPEGTRAN_DIR / file for file in wanted]

    download = BUILD / name
    if not download.is_file() or hashlib.sha256(download.read_bytes()).hexdigest() != sha256:
        url = LIBJPEG_TURBO_URL.format(version=LIBJPEG_TURBO_VERSION, name=name)
        print(f"Downloading {url}")
        BUILD.mkdir(exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != sha256:
            sys.exit(f"{name} doesn't match its SHA-256 hash in build.py, so it wasn't used.")
        download.write_bytes(data)

    if JPEGTRAN_DIR.exists():
        shutil.rmtree(JPEGTRAN_DIR)
    JPEGTRAN_DIR.mkdir(parents=True)
    if IS_WINDOWS:
        seven_zip = find_7zip()
        if seven_zip is None:
            sys.exit("Unpacking libjpeg-turbo's installer needs 7-Zip. Install it (winget install 7zip.7zip) and run this again.")
        unpacked = BUILD / "libjpeg-turbo"
        if unpacked.exists():
            shutil.rmtree(unpacked)
        members = ["bin/jpegtran.exe", "bin/jpeg62.dll", "doc/LICENSE.md", "doc/README.ijg"]
        subprocess.run([str(seven_zip), "x", "-y", f"-o{unpacked}", str(download), *members], check=True, stdout=subprocess.DEVNULL)
        files = {"jpegtran.exe": "bin/jpegtran.exe", "jpeg62.dll": "bin/jpeg62.dll", "LICENSE.md": "doc/LICENSE.md", "README.ijg": "doc/README.ijg"}
        for target, member in files.items():
            shutil.copy2(unpacked / member, JPEGTRAN_DIR / target)
    else:
        files = {
            "jpegtran": "opt/libjpeg-turbo/bin/jpegtran",
            "libjpeg.so.62": f"opt/libjpeg-turbo/{'lib64' if machine == 'amd64' else 'lib'}/libjpeg.so.62",
            "LICENSE.md": f"usr/share/doc/libjpeg-turbo-official-{LIBJPEG_TURBO_VERSION}/LICENSE.md",
            "README.ijg": f"usr/share/doc/libjpeg-turbo-official-{LIBJPEG_TURBO_VERSION}/README.ijg",
        }
        with tarfile.open(fileobj=io.BytesIO(deb_member(download.read_bytes(), "data.tar"))) as archive:
            by_name = {posixpath.normpath(info.name): info for info in archive.getmembers()}
            for target, member in files.items():
                info = by_name[member]
                while info.issym():  # libjpeg.so.62 links to the versioned file
                    member = posixpath.normpath(posixpath.join(posixpath.dirname(member), info.linkname))
                    info = by_name[member]
                source = archive.extractfile(info)
                assert source is not None, member
                (JPEGTRAN_DIR / target).write_bytes(source.read())
        for target in ("jpegtran", "libjpeg.so.62"):
            (JPEGTRAN_DIR / target).chmod(0o755)
    (JPEGTRAN_DIR / "VERSION").write_text(sha256 + "\n", encoding="utf-8")
    return [JPEGTRAN_DIR / file for file in wanted]


def deb_member(deb: bytes, prefix: str) -> bytes:
    """The member of a .deb (an ar archive) whose name starts with prefix, such as data.tar.xz."""
    if not deb.startswith(b"!<arch>\n"):
        sys.exit("That isn't a .deb package.")
    pos = 8
    while pos + 60 <= len(deb):
        header = deb[pos : pos + 60]
        name, size = header[:16].decode().strip().rstrip("/"), int(header[48:58])
        if name.startswith(prefix):
            return deb[pos + 60 : pos + 60 + size]
        pos += 60 + size + size % 2
    sys.exit(f"The .deb package has no {prefix}.")


def find_inno_setup() -> Path | None:
    found = shutil.which("iscc")
    if found:
        return Path(found)
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            for candidate in (Path(base) / "Inno Setup 6" / "ISCC.exe", Path(base) / "Programs" / "Inno Setup 6" / "ISCC.exe"):
                if candidate.is_file():
                    return candidate
    return None


def icon_pngs(sizes: tuple[int, ...]) -> dict[int, bytes]:
    """The app's own drawn icon as PNG data, one image per size."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QGuiApplication

    from video_compressor_app import render_icon

    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841  (needed for painting)
    images = {}
    for size in sizes:
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        render_icon(size).save(buffer, "PNG")
        buffer.close()
        images[size] = bytes(data)
    return images


def write_ico(dest: Path) -> None:
    """Save the icon as a multi-size Windows .ico (PNG-compressed entries)."""
    images = icon_pngs((16, 20, 24, 32, 40, 48, 64, 128, 256))
    offset = 6 + 16 * len(images)
    directory, blobs = b"", b""
    for size, png in images.items():
        # width/height 0 means 256; 1 colour plane, 32 bits per pixel
        directory += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset + len(blobs))
        blobs += png
    dest.write_bytes(struct.pack("<HHH", 0, 1, len(images)) + directory + blobs)


def write_version_info(dest: Path, version: str) -> None:
    """The details Windows shows in the exe's Properties and in Task Manager."""
    numbers = tuple(int(part) for part in (version.split(".") + ["0"] * 4)[:4])
    dest.write_text(
        f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{AUTHOR}'),
      StringStruct('FileDescription', '{APP_NAME}'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', '{EXE_NAME}'),
      StringStruct('LegalCopyright', 'MIT License, {AUTHOR}'),
      StringStruct('OriginalFilename', '{EXE_NAME}.exe'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""",
        encoding="utf-8",
    )


def collect_licenses(dest: Path, ffmpeg: Path) -> None:
    """Gather every license the packaged app must carry into one folder."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copy2(ROOT / "LICENSE", dest / "LICENSE.txt")
    shutil.copy2(ROOT / "THIRD-PARTY-NOTICES.md", dest)
    shutil.copy2(JPEGTRAN_DIR / "LICENSE.md", dest / "libjpeg-turbo-LICENSE.md")
    shutil.copy2(JPEGTRAN_DIR / "README.ijg", dest / "libjpeg-turbo-README.ijg.txt")
    for text in sorted((ROOT / "packaging" / "licenses").glob("*.txt")):
        shutil.copy2(text, dest)

    for candidate in (Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt"):
        if candidate.is_file():
            shutil.copy2(candidate, dest / "Python-LICENSE.txt")
            break

    for package in LICENSED_PACKAGES:
        for file in importlib.metadata.distribution(package).files or []:
            in_metadata = any(part.endswith(".dist-info") for part in file.parts)
            looks_like_license = file.name.upper().startswith(("LICENSE", "COPYING")) or file.parent.name == "licenses"
            if in_metadata and looks_like_license and "Commercial" not in file.name:  # Qt is used under the LGPL
                shutil.copy2(Path(file.locate()), dest / f"{package}-{file.name}")

    def ffmpeg_says(*args: str) -> str:
        return subprocess.run([str(ffmpeg), "-hide_banner", *args], capture_output=True, text=True).stdout.strip()

    (dest / "FFmpeg-build.txt").write_text(
        f"The FFmpeg program bundled with {APP_NAME}, as it describes itself.\n"
        "See THIRD-PARTY-NOTICES.md for where to get its source code.\n\n"
        f"{ffmpeg_says('-version')}\n\n{ffmpeg_says('-L')}\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------- PyInstaller

SPEC_ANALYSIS = """# Generated by build.py; edit that instead.
a = Analysis(
    [{script!r}],
    pathex=[{root!r}],
    # Found at run time by compress_mp4.resolve_ffmpeg_binary and photo_files.find_jpegtran.
    binaries=[({ffmpeg!r}, "."), *[(path, ".") for path in {jpegtran!r}]],
    datas={datas!r},
    excludes=["imageio_ffmpeg", "tkinter"],  # imageio_ffmpeg would bundle a second ffmpeg
)
# A widgets-only app needs neither Qt's software OpenGL renderer (21 MB, Windows) nor Qt's
# translations, but for the French of Qt's own buttons and menus. Qt has no Greek: the app has its own.
a.binaries = [b for b in a.binaries if not b[0].lower().endswith("opengl32sw.dll")]
a.datas = [
    d for d in a.datas
    if "translations" not in d[0].replace("\\\\", "/").split("/") or d[0].endswith("qtbase_fr.qm")
]
pyz = PYZ(a.pure)
"""
SPEC_ONEDIR = """
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name={name!r}, console=False, {windows_options}upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name={name!r}, upx=False)
"""
SPEC_ONEFILE = """
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name={name!r}, console=False, {windows_options}upx=False)
"""


def run_pyinstaller(ffmpeg: Path, jpegtran: list[Path], licenses: Path, onefile: bool, version: str) -> None:
    windows_options = ""
    if IS_WINDOWS:
        icon = BUILD / "icon.ico"
        write_ico(icon)
        version_file = BUILD / "version_info.txt"
        write_version_info(version_file, version)
        windows_options = f"icon=[{str(icon)!r}], version={str(version_file)!r}, "

    spec = BUILD / f"{EXE_NAME}.spec"
    spec.write_text(
        (SPEC_ANALYSIS + (SPEC_ONEFILE if onefile else SPEC_ONEDIR)).format(
            script=str(ROOT / "video_compressor_app.py"),
            root=str(ROOT),
            ffmpeg=str(ffmpeg),
            jpegtran=[str(path) for path in jpegtran],
            # A one-file build carries its licenses inside; a folder build gets a visible licenses folder.
            datas=[(str(licenses), "licenses")] if onefile else [],
            name=EXE_NAME,
            windows_options=windows_options,
        ),
        encoding="utf-8",
    )
    import PyInstaller.__main__

    PyInstaller.__main__.run(
        [str(spec), "--noconfirm", "--clean", "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller")]
    )


# ---------------------------------------------------------------- Windows packages


def package_windows(app_dir: Path, version: str) -> list[Path]:
    built = [Path(shutil.make_archive(str(DIST / f"{EXE_NAME}-Windows-portable"), "zip", root_dir=DIST, base_dir=app_dir.name))]
    iscc = find_inno_setup()
    if iscc is None:
        print(
            "Inno Setup 6 is not installed, so no installer was made. To get one, install it\n"
            "(winget install JRSoftware.InnoSetup) and run this script again."
        )
        return built
    subprocess.run([str(iscc), "/Q", f"/DAppVersion={version}", str(ROOT / "installer.iss")], check=True)
    return built + [DIST / f"{EXE_NAME}-Setup.exe"]


# ---------------------------------------------------------------- Linux packages


def desktop_entry(command: str) -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "GenericName=Video and Photo Compressor\n"
        "GenericName[el]=Συμπίεση βίντεο και φωτογραφιών\n"
        "GenericName[fr]=Compresseur de vidéos et de photos\n"
        f"Comment={SUMMARY}\n"
        "Comment[el]=Κάντε τα βίντεο και τις φωτογραφίες μικρότερα, με την ίδια εμφάνιση\n"
        "Comment[fr]=Réduisez vos vidéos et photos, sans changer leur apparence\n"
        f"Exec={command} %F\n"
        f"Icon={PACKAGE_NAME}\n"
        "Terminal=false\n"
        "Categories=AudioVideo;Video;Graphics;\n"
        f"MimeType={';'.join(VIDEO_MIME_TYPES)};\n"
        "Keywords=compress;shrink;smaller;video;photo;hevc;h265;av1;avif;jpeg;ffmpeg;\n"
        "Keywords[el]=συμπίεση;μικρότερο;βίντεο;φωτογραφία;hevc;h265;av1;avif;jpeg;ffmpeg;\n"
        "Keywords[fr]=compresser;réduire;vidéo;photo;hevc;h265;av1;avif;jpeg;ffmpeg;\n"
    )


def install_icons(usr: Path, icons: dict[int, bytes]) -> None:
    for size, png in icons.items():
        folder = usr / "share" / "icons" / "hicolor" / f"{size}x{size}" / "apps"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{PACKAGE_NAME}.png").write_bytes(png)


def build_appimage(app_dir: Path, icons: dict[int, bytes], tool: str, arch: str) -> Path:
    appdir = BUILD / "AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)
    shutil.copytree(app_dir, appdir / "usr" / "lib" / PACKAGE_NAME, symlinks=True)
    apprun = appdir / "AppRun"
    apprun.write_text(
        "#!/bin/sh\n"
        'HERE="$(dirname "$(readlink -f "$0")")"\n'
        f'exec "$HERE/usr/lib/{PACKAGE_NAME}/{EXE_NAME}" "$@"\n',
        encoding="utf-8",
    )
    apprun.chmod(0o755)
    (appdir / f"{PACKAGE_NAME}.desktop").write_text(desktop_entry(EXE_NAME), encoding="utf-8")
    (appdir / f"{PACKAGE_NAME}.png").write_bytes(icons[256])
    install_icons(appdir / "usr", icons)

    out = DIST / f"{EXE_NAME}-{arch}.AppImage"
    out.unlink(missing_ok=True)
    subprocess.run([tool, str(appdir), str(out)], check=True, env={**os.environ, "ARCH": arch})
    return out


def build_deb(app_dir: Path, icons: dict[int, bytes], version: str, arch: str) -> Path:
    root = BUILD / "deb"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(app_dir, root / "opt" / PACKAGE_NAME, symlinks=True)
    (root / "usr" / "bin").mkdir(parents=True)
    (root / "usr" / "bin" / PACKAGE_NAME).symlink_to(f"/opt/{PACKAGE_NAME}/{EXE_NAME}")
    # Video Space Saver 1.8.0 and older start this once their update is installed.
    (root / "opt" / OLD_PACKAGE_NAME).mkdir()
    (root / "opt" / OLD_PACKAGE_NAME / OLD_EXE_NAME).symlink_to(f"/opt/{PACKAGE_NAME}/{EXE_NAME}")
    applications = root / "usr" / "share" / "applications"
    applications.mkdir(parents=True)
    (applications / f"{PACKAGE_NAME}.desktop").write_text(desktop_entry(PACKAGE_NAME), encoding="utf-8")
    install_icons(root / "usr", icons)
    doc = root / "usr" / "share" / "doc" / PACKAGE_NAME
    doc.mkdir(parents=True)
    shutil.copy2(ROOT / "LICENSE", doc / "copyright")

    installed_kb = sum(f.stat().st_size for f in root.rglob("*") if f.is_file() and not f.is_symlink()) // 1024
    (root / "DEBIAN").mkdir()
    (root / "DEBIAN" / "control").write_text(
        f"Package: {PACKAGE_NAME}\n"
        f"Version: {version}\n"
        "Section: video\n"
        "Priority: optional\n"
        f"Architecture: {arch}\n"
        f"Maintainer: {MAINTAINER}\n"
        f"Installed-Size: {installed_kb}\n"
        f"Depends: {', '.join(DEB_DEPENDS)}\n"
        f"Conflicts: {OLD_PACKAGE_NAME}\n"
        f"Replaces: {OLD_PACKAGE_NAME}\n"
        f"Homepage: {HOMEPAGE}\n"
        f"Description: {SUMMARY}\n"
        " Drag videos, photos or folders onto the window, pick a quality and press Start.\n"
        f" {APP_NAME} re-encodes videos to H.265 (HEVC) or AV1 with its own copy of\n"
        " FFmpeg, on an NVIDIA graphics card when there is one. Photos become smaller\n"
        " JPEGs or AVIFs, or smaller JPEGs and PNGs with exactly the same pixels.\n"
        " .\n"
        f" {APP_NAME} was called Video Space Saver up to version 1.8.0, and replaces it.\n",
        encoding="utf-8",
    )

    out = DIST / f"{EXE_NAME}-{arch}.deb"
    out.unlink(missing_ok=True)
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(root), str(out)], check=True)
    return out


def package_linux(app_dir: Path, version: str) -> list[Path]:
    appimage_arch, deb_arch = LINUX_ARCHES[platform.machine().lower()]
    for program in ("ffmpeg", "jpegtran"):
        (app_dir / "_internal" / program).chmod(0o755)
    icons = icon_pngs((48, 64, 128, 256))
    built = []

    tool = os.environ.get("APPIMAGETOOL") or shutil.which("appimagetool")
    if tool:
        built.append(build_appimage(app_dir, icons, tool, appimage_arch))
    else:
        print(
            "appimagetool was not found, so no AppImage was made. Download it from\n"
            "https://github.com/AppImage/appimagetool/releases, make it executable, and put it on\n"
            "PATH or point APPIMAGETOOL at it."
        )

    if shutil.which("dpkg-deb"):
        built.append(build_deb(app_dir, icons, version, deb_arch))
    else:
        print("dpkg-deb was not found, so no .deb package was made. It comes with Debian and Ubuntu.")
    return built


# ---------------------------------------------------------------- main


def main() -> None:
    parser = argparse.ArgumentParser(description=f"Build {APP_NAME} for this computer's system.")
    parser.add_argument(
        "--onefile", action="store_true", help="one portable executable instead of a folder and packages (slow to start on Windows)"
    )
    parser.add_argument(
        "--fetch-jpegtran", action="store_true", help="only fetch jpegtran into build/jpegtran, for running the app and its tests from source"
    )
    args = parser.parse_args()

    if IS_WINDOWS:
        if struct.calcsize("P") != 8:
            sys.exit("Build with 64-bit Python to get an x64 app.")
    elif sys.platform.startswith("linux"):
        if platform.machine().lower() not in LINUX_ARCHES:
            sys.exit(f"Linux on {platform.machine()} isn't supported; x86_64 and aarch64 are.")
    else:
        sys.exit("build.py makes the Windows and Linux apps; other systems aren't supported yet.")

    BUILD.mkdir(exist_ok=True)
    jpegtran = fetch_jpegtran()
    if args.fetch_jpegtran:
        print(f"jpegtran is at {jpegtran[0]}")
        return

    from video_compressor_app import APP_VERSION

    ffmpeg = BUILD / ("ffmpeg.exe" if IS_WINDOWS else "ffmpeg")  # the name compress_mp4.resolve_ffmpeg_binary looks for
    shutil.copy2(find_ffmpeg(), ffmpeg)
    licenses = BUILD / "licenses"
    collect_licenses(licenses, ffmpeg)
    run_pyinstaller(ffmpeg, jpegtran, licenses, args.onefile, APP_VERSION)

    if args.onefile:
        exe = DIST / (f"{EXE_NAME}.exe" if IS_WINDOWS else EXE_NAME)
        print(f"\nBuilt {exe} ({exe.stat().st_size / 1024 / 1024:.0f} MB)")
        return

    app_dir = DIST / EXE_NAME
    shutil.copytree(licenses, app_dir / "licenses", dirs_exist_ok=True)
    built = package_windows(app_dir, APP_VERSION) if IS_WINDOWS else package_linux(app_dir, APP_VERSION)
    print(f"\nBuilt {app_dir / (EXE_NAME + '.exe' if IS_WINDOWS else EXE_NAME)}")
    for path in built:
        print(f"Built {path} ({path.stat().st_size / 1024 / 1024:.0f} MB)")


if __name__ == "__main__":
    main()
