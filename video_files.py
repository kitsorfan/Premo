"""Find the videos and photos in a folder tree, and put compressed files in place safely.

A compressed file is written to a ".compressing" file next to where it belongs, and only takes its
real name once it is complete, so a crash or power cut never leaves a half-written file behind
under a real name.

When replacing originals, the compressed file is checked first, and there is always at least one
complete copy of every file: the compressed file is only thrown away while the original is still
there, and the original is only removed once the compressed file can take its place.

Nothing here depends on Qt, so it can be reused or tested on its own.
"""

from __future__ import annotations

import os
import stat
import sys
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Iterator

from encode_job import MediaInfo
from translations import N_, number, percent, tr

PARTIAL_TAG = ".compressing"  # clip.compressing.mp4 is clip.mp4 while it is being written

# Folders that never hold videos or photos to compress: the Recycle Bin, Windows' restore points, and
# the thumbnails a Synology NAS keeps next to every video and photo. Hidden folders are left out as well.
SKIPPED_FOLDERS = {"$recycle.bin", "system volume information", "@eadir"}

# Original extensions that stay as they are when the original is replaced in this format.
# An MOV or M4V file is an MP4 file in all but name.
SAME_FORMAT = {
    "mp4": {".mp4", ".m4v", ".mov"},
    "mkv": {".mkv"},
    "jpg": {".jpg", ".jpeg", ".jpe"},
    "png": {".png"},
    "avif": {".avif"},
}

# Replacing an original costs a little quality, so it must save at least this much space.
MIN_SAVING = 0.05
# A lossless copy costs nothing, but rewriting a file for less than this isn't worth it: a cloud
# drive would upload it all again.
LOSSLESS_MIN_SAVING = 0.02

# Codecs a video can already be in for compressing it again to be pointless: the app's own output.
COMPACT_CODECS = {"hevc": "H.265", "av1": "AV1"}

TRASH_NAME = N_("Recycle Bin") if sys.platform == "win32" else N_("Trash")

# A file that was just closed, or a video shown in a preview pane, can be locked for a moment on Windows.
RETRIES = 3
RETRY_DELAY = 1.0  # seconds

_HIDDEN_OR_SYSTEM = 0x2 | 0x4  # FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM


# ---------------------------------------------------------------- finding videos and photos


def is_video_name(name: str, extensions: set[str]) -> bool:
    """Whether a file name is one to compress, a video or a photo: not a macOS "._" side file or an unfinished copy."""
    stem, ext = os.path.splitext(name)
    return ext.lower() in extensions and not name.startswith("._") and not stem.lower().endswith(PARTIAL_TAG)


def _skip_folder(entry: os.DirEntry) -> bool:
    name = entry.name
    if name.startswith((".", "$")) or name.lower() in SKIPPED_FOLDERS:
        return True
    if entry.is_symlink() or getattr(entry, "is_junction", lambda: False)():
        return True  # it is somewhere else, which may be inside the same tree
    attributes = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
    return bool(attributes & _HIDDEN_OR_SYSTEM)


def find_videos(
    folder: Path, extensions: set[str], stop: Callable[[], bool] = lambda: False
) -> Iterator[tuple[Path, int]]:
    """Yield (path, size in bytes) for each file with one of the extensions in folder and its
    subfolders, one folder at a time.

    Leaves out hidden and system folders, links, and the files is_video_name rejects. Folders that
    can't be read are passed over. Checks stop() before each folder, and ends early when it is true.
    """
    pending = [str(folder)]
    while pending and not stop():
        current = pending.pop()
        try:
            with os.scandir(current) as listing:
                entries = sorted(listing, key=lambda e: e.name.casefold())
        except OSError:
            continue
        subfolders = []
        for entry in entries:
            try:
                if entry.is_dir(follow_symlinks=False):
                    if not _skip_folder(entry):
                        subfolders.append(entry.path)
                elif entry.is_file(follow_symlinks=False) and is_video_name(entry.name, extensions):
                    yield Path(entry.path), entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
        pending.extend(reversed(subfolders))  # depth first, in name order


# ---------------------------------------------------------------- names


def partial_path(target: Path, container: str) -> Path:
    """Where the compressed video for target is written until it is complete."""
    return target.with_name(f"{target.stem}{PARTIAL_TAG}.{container}")


def replacement_path(original: Path, container: str) -> Path:
    """The name a compressed video takes when it replaces original: the same name where possible
    (GOPR0001.MP4 stays GOPR0001.MP4), else the same with the container's extension (clip.avi
    becomes clip.mp4)."""
    if original.suffix.lower() in SAME_FORMAT[container]:
        return original
    return original.with_suffix(f".{container}")


def same_file_name(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


# ---------------------------------------------------------------- putting files in place


class Verdict(Enum):
    SAVED = "saved"  # the compressed video is in place
    KEPT = "kept"  # replacing: the original stays, as compressing it saved too little
    FAILED = "failed"


@dataclass(frozen=True)
class Outcome:
    verdict: Verdict
    path: Path | None = None  # SAVED: where the compressed video is
    reason: str = ""  # KEPT or FAILED: a few words for the queue
    details: str = ""  # anything else to know, for a tooltip


def trash_name() -> str:
    """The Recycle Bin or the Trash, in the language in use."""
    return tr(TRASH_NAME)


def check_copy(original: MediaInfo, copy: MediaInfo) -> str:
    """What is wrong with a compressed video, compared with its original, or "" if nothing is."""
    if copy.codec is None:
        return tr("Couldn't find any video in the compressed file.")
    if not original.duration:
        return tr("Couldn't read how long the original is, so there's no telling whether the compressed video is complete.")
    if not copy.duration:
        return tr("Couldn't read how long the compressed video is.")
    if abs(copy.duration - original.duration) > max(1.0, original.duration * 0.01):
        return tr(
            "The compressed video is {copy} seconds long, but the original is {original} seconds.",
            copy=number(copy.duration, 1),
            original=number(original.duration, 1),
        )
    if original.width and original.height and copy.width and copy.height:
        if {copy.width, copy.height} != {original.width, original.height}:
            return tr(
                "The compressed video is {copy}, but the original is {original}.",
                copy=f"{copy.width} × {copy.height}",
                original=f"{original.width} × {original.height}",
            )
    return ""


def _couldnt_save(noun: str) -> str:
    return tr("Couldn't save the compressed video") if noun == "video" else tr("Couldn't save the compressed photo")


def save_copy(partial: Path, output: Path, noun: str = "video") -> Outcome:
    """Give a finished compressed file its real name, next to an original that stays as it is."""
    try:
        _retry(lambda: os.replace(partial, output))
    except OSError as exc:
        remove_quietly(partial)
        return Outcome(Verdict.FAILED, reason=_couldnt_save(noun), details=str(exc))
    return Outcome(Verdict.SAVED, output)


def replace_original(
    original: Path,
    partial: Path,
    final: Path,
    original_info: MediaInfo | None,
    copy_info: MediaInfo | None,
    trash: Callable[[Path], bool] | None,
    *,
    problem: str | None = None,
    min_saving: float = MIN_SAVING,
    noun: str = "video",
) -> Outcome:
    """Put the finished compressed file partial in place of original, under the name final.

    The compressed file must check out and be at least min_saving smaller, or the original is
    kept. For a video, check_copy compares the two infos; for a photo, which was checked as it
    was made, problem says what is wrong with it ("" for nothing). The file gets the original's
    dates. trash moves a file to the Recycle Bin and says whether it did; with None, the original
    is deleted for good. noun names the file in messages: "video" or "photo".
    """
    try:
        before = original.stat()
        copy_size = partial.stat().st_size
    except OSError as exc:
        return _keep_original(original, partial, Verdict.FAILED, tr("Couldn't read the files"), str(exc), noun)

    if problem is None:
        problem = check_copy(original_info or MediaInfo(None, None, None, None), copy_info or MediaInfo(None, None, None, None))
    if problem:
        return _keep_original(
            original,
            partial,
            Verdict.FAILED,
            tr("Didn't check out; original kept"),
            tr("{problem} The original was kept.", problem=problem),
            noun,
        )

    saving = 1 - copy_size / before.st_size if before.st_size else 0.0
    if saving < min_saving:
        reason = tr("Would save only {saving}", saving=percent(saving)) if saving > 0 else tr("Wasn't any smaller")
        return _keep_original(
            original,
            partial,
            Verdict.KEPT,
            reason,
            tr("Compressing saved less than {saving}, so the original was kept as it was.", saving=percent(min_saving)),
            noun,
        )

    same_name = same_file_name(final, original)
    if not same_name and final.exists():
        return _keep_original(
            original,
            partial,
            Verdict.FAILED,
            tr("{name} already exists", name=final.name),
            tr("There's already a different file named {name} here, so the original was kept.", name=final.name),
            noun,
        )

    keep_dates(before, partial)

    if trash is not None:
        if _retry_trash(trash, original):
            note = tr("The original is in the {trash}.", trash=trash_name())
        elif original.exists():
            return _keep_original(
                original,
                partial,
                Verdict.FAILED,
                tr("Couldn't move the original to the {trash}", trash=trash_name()),
                tr("The original was kept."),
                noun,
            )
        else:  # Windows deletes files too big for the Recycle Bin instead
            note = tr("The original was deleted, as it couldn't go to the {trash}.", trash=trash_name())
        try:
            _retry(lambda: os.replace(partial, final))
        except OSError as exc:
            # The original is gone: whatever happens, this file must stay.
            if noun == "video":
                reason = tr("Couldn't rename the compressed video")
                where = tr("{note} The compressed video is still at {path}.", note=note, path=partial)
            else:
                reason = tr("Couldn't rename the compressed photo")
                where = tr("{note} The compressed photo is still at {path}.", note=note, path=partial)
            return Outcome(Verdict.FAILED, reason=reason, details=f"{where}\n\n{exc}")
        return Outcome(Verdict.SAVED, final, details=note)

    if same_name:
        try:
            _retry(lambda: os.replace(partial, final))  # one step: either file is always there
        except OSError as exc:
            return _keep_original(
                original,
                partial,
                Verdict.FAILED,
                tr("Couldn't replace the original"),
                f"{tr('Is it open in another program?')}\n\n{exc}",
                noun,
            )
        return Outcome(Verdict.SAVED, final, details=tr("The original was deleted."))

    try:
        _retry(lambda: os.replace(partial, final))
    except OSError as exc:
        return _keep_original(original, partial, Verdict.FAILED, _couldnt_save(noun), str(exc), noun)
    try:
        _retry(original.unlink)
    except OSError as exc:
        if original.exists():  # undo, so nothing changed
            remove_quietly(final)
        return Outcome(
            Verdict.FAILED,
            reason=tr("Couldn't delete the original"),
            details=f"{tr('Is it open in another program, or read-only? The original was kept.')}\n\n{exc}",
        )
    return Outcome(Verdict.SAVED, final, details=tr("The original, {name}, was deleted.", name=original.name))


def _keep_original(
    original: Path, partial: Path, verdict: Verdict, reason: str, details: str, noun: str = "video"
) -> Outcome:
    """Throw the compressed file away, as long as the original is still there."""
    if original.exists():
        remove_quietly(partial)
    else:
        left = (
            tr("The original isn't there anymore, so the compressed video was left at {path}.", path=partial)
            if noun == "video"
            else tr("The original isn't there anymore, so the compressed photo was left at {path}.", path=partial)
        )
        details += f"\n\n{left}"
    return Outcome(verdict, reason=reason, details=details)


def _retry(action: Callable[[], object]) -> None:
    for attempt in range(RETRIES):
        try:
            action()
            return
        except PermissionError:
            if attempt == RETRIES - 1:
                raise
            time.sleep(RETRY_DELAY)


def _retry_trash(trash: Callable[[Path], bool], path: Path) -> bool:
    for attempt in range(RETRIES):
        if trash(path):
            return True
        if not path.exists() or attempt == RETRIES - 1:
            return False
        time.sleep(RETRY_DELAY)
    return False


def remove_quietly(path: Path | None) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


# ---------------------------------------------------------------- dates


def keep_dates(original: os.stat_result, target: Path) -> None:
    """Give target the original's modified and accessed dates, its creation date on Windows,
    and its permissions elsewhere. Best effort: a file system that refuses keeps its own."""
    try:
        os.utime(target, ns=(original.st_atime_ns, original.st_mtime_ns))
    except OSError:
        pass
    if sys.platform == "win32":
        created = getattr(original, "st_birthtime_ns", None) or original.st_ctime_ns
        _set_creation_time(target, created)
    else:
        try:
            os.chmod(target, stat.S_IMODE(original.st_mode))
        except OSError:
            pass


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateFileW.restype = wintypes.HANDLE
    _kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    _kernel32.SetFileTime.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.FILETIME), wintypes.LPVOID, wintypes.LPVOID]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _INVALID_HANDLE = wintypes.HANDLE(-1).value

    def _set_creation_time(path: Path, ns: int) -> None:
        file_write_attributes, share_all, open_existing = 0x100, 0x7, 3
        handle = _kernel32.CreateFileW(str(path), file_write_attributes, share_all, None, open_existing, 0, None)
        if handle in (None, _INVALID_HANDLE):
            return
        try:
            ticks = ns // 100 + 116444736000000000  # 100 ns steps since 1601
            filetime = wintypes.FILETIME(ticks & 0xFFFFFFFF, ticks >> 32)
            _kernel32.SetFileTime(handle, ctypes.byref(filetime), None, None)
        finally:
            _kernel32.CloseHandle(handle)
