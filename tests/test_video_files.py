"""Finding videos in folder trees, and swapping compressed videos in for their originals safely.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import video_files  # noqa: E402
from encode_job import MediaInfo  # noqa: E402
from video_files import Verdict, find_videos, partial_path, replace_original, replacement_path  # noqa: E402

EXTENSIONS = {".mp4", ".mov", ".avi"}
ORIGINAL = MediaInfo(duration=60.0, codec="h264", width=1920, height=1080)
GOOD_COPY = MediaInfo(duration=60.02, codec="hevc", width=1920, height=1080)
TEN_YEARS_AGO = time.time() - 10 * 365 * 86400


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(video_files, "RETRY_DELAY", 0)


def make(path: Path, size: int, fill: bytes = b"o") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(fill * size)
    return path


def old_original(folder: Path, name: str = "clip.mp4", size: int = 1000) -> Path:
    original = make(folder / name, size)
    os.utime(original, (TEN_YEARS_AGO, TEN_YEARS_AGO))
    if sys.platform == "win32":
        video_files._set_creation_time(original, int(TEN_YEARS_AGO * 1e9))
    return original


def copy_for(folder: Path, size: int = 400) -> Path:
    return make(folder / "clip.compressing.mp4", size, b"c")


# ---------------------------------------------------------------- finding videos


def test_find_videos_walks_subfolders_and_leaves_out_what_is_not_a_video(tmp_path: Path) -> None:
    make(tmp_path / "b.mp4", 10)
    make(tmp_path / "a.MOV", 20)
    make(tmp_path / "notes.txt", 5)
    make(tmp_path / "2019" / "summer" / "c.avi", 30)
    make(tmp_path / "2019" / "d.mp4", 40)
    make(tmp_path / "._b.mp4", 1)  # macOS side file on a USB drive
    make(tmp_path / "e.compressing.mp4", 1)  # unfinished, from a run that was cut short
    make(tmp_path / ".thumbnails" / "f.mp4", 1)
    make(tmp_path / "$RECYCLE.BIN" / "g.mp4", 1)
    make(tmp_path / "@eaDir" / "h.mp4", 1)

    found = [(path.relative_to(tmp_path).as_posix(), size) for path, size in find_videos(tmp_path, EXTENSIONS)]

    assert found == [("a.MOV", 20), ("b.mp4", 10), ("2019/d.mp4", 40), ("2019/summer/c.avi", 30)]


def test_find_videos_stops_when_asked(tmp_path: Path) -> None:
    make(tmp_path / "a.mp4", 1)
    assert list(find_videos(tmp_path, EXTENSIONS, stop=lambda: True)) == []


# ---------------------------------------------------------------- names


@pytest.mark.parametrize(
    ("name", "container", "expected"),
    [
        ("GOPR0001.MP4", "mp4", "GOPR0001.MP4"),
        ("IMG_0001.MOV", "mp4", "IMG_0001.MOV"),
        ("clip.m4v", "mp4", "clip.m4v"),
        ("clip.avi", "mp4", "clip.mp4"),
        ("00001.MTS", "mp4", "00001.mp4"),
        ("clip.mp4", "mkv", "clip.mkv"),
        ("clip.mkv", "mkv", "clip.mkv"),
    ],
)
def test_replacements_keep_the_name_where_they_can(name: str, container: str, expected: str) -> None:
    assert replacement_path(Path("videos") / name, container) == Path("videos") / expected


def test_unfinished_files_are_never_taken_for_videos() -> None:
    partial = partial_path(Path("videos") / "IMG_0001.MOV", "mp4")
    assert partial == Path("videos") / "IMG_0001.compressing.mp4"
    assert not video_files.is_video_name(partial.name, EXTENSIONS)


# ---------------------------------------------------------------- replacing


def test_replaces_in_place_keeping_the_name_and_dates(tmp_path: Path) -> None:
    original = old_original(tmp_path)
    before = original.stat()

    outcome = replace_original(original, copy_for(tmp_path), original, ORIGINAL, GOOD_COPY, trash=None)

    assert outcome.verdict is Verdict.SAVED and outcome.path == original
    assert original.read_bytes() == b"c" * 400
    after = original.stat()
    assert after.st_mtime_ns == before.st_mtime_ns
    if sys.platform == "win32":
        assert abs(after.st_birthtime - TEN_YEARS_AGO) < 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["clip.mp4"]


def test_moves_the_original_to_the_trash_and_takes_the_new_name(tmp_path: Path) -> None:
    original = old_original(tmp_path, "clip.avi")
    trashed: list[bytes] = []

    def trash(path: Path) -> bool:
        trashed.append(path.read_bytes())
        path.unlink()
        return True

    final = tmp_path / "clip.mp4"
    outcome = replace_original(original, copy_for(tmp_path), final, ORIGINAL, GOOD_COPY, trash)

    assert outcome.verdict is Verdict.SAVED and outcome.path == final
    assert trashed == [b"o" * 1000]
    assert final.read_bytes() == b"c" * 400
    assert sorted(p.name for p in tmp_path.iterdir()) == ["clip.mp4"]
    assert video_files.TRASH_NAME in outcome.details


def test_deletes_an_original_with_another_name_only_after_the_copy_is_in_place(tmp_path: Path) -> None:
    original = old_original(tmp_path, "clip.avi")
    final = tmp_path / "clip.mp4"

    outcome = replace_original(original, copy_for(tmp_path), final, ORIGINAL, GOOD_COPY, trash=None)

    assert outcome.verdict is Verdict.SAVED
    assert sorted(p.name for p in tmp_path.iterdir()) == ["clip.mp4"]


@pytest.mark.parametrize(
    ("copy_info", "words"),
    [
        (MediaInfo(duration=41.0, codec="hevc", width=1920, height=1080), "41.0 seconds"),
        (MediaInfo(duration=None, codec="hevc", width=1920, height=1080), "how long"),
        (MediaInfo(duration=60.0, codec=None, width=None, height=None), "any video"),
        (MediaInfo(duration=60.0, codec="hevc", width=1280, height=720), "1280 × 720"),
    ],
)
def test_keeps_the_original_when_the_copy_does_not_check_out(tmp_path: Path, copy_info: MediaInfo, words: str) -> None:
    original = old_original(tmp_path)
    copy = copy_for(tmp_path)

    outcome = replace_original(original, copy, original, ORIGINAL, copy_info, trash=None)

    assert outcome.verdict is Verdict.FAILED
    assert words in outcome.details
    assert original.read_bytes() == b"o" * 1000
    assert not copy.exists()


def test_keeps_an_original_whose_length_is_unknown(tmp_path: Path) -> None:
    original = old_original(tmp_path)
    unknown = MediaInfo(duration=None, codec="h264", width=1920, height=1080)

    outcome = replace_original(original, copy_for(tmp_path), original, unknown, GOOD_COPY, trash=None)

    assert outcome.verdict is Verdict.FAILED
    assert original.read_bytes() == b"o" * 1000


def test_a_rotated_copy_checks_out() -> None:
    portrait = MediaInfo(duration=60.0, codec="h264", width=1080, height=1920)
    assert video_files.check_copy(portrait, GOOD_COPY) == ""


@pytest.mark.parametrize(("copy_size", "reason"), [(980, "Would save only 2%"), (1200, "Wasn't any smaller")])
def test_keeps_the_original_when_compressing_saves_too_little(tmp_path: Path, copy_size: int, reason: str) -> None:
    original = old_original(tmp_path)
    copy = copy_for(tmp_path, copy_size)

    outcome = replace_original(original, copy, original, ORIGINAL, GOOD_COPY, trash=None)

    assert (outcome.verdict, outcome.reason) == (Verdict.KEPT, reason)
    assert original.read_bytes() == b"o" * 1000
    assert not copy.exists()


def test_never_overwrites_a_different_file_with_the_new_name(tmp_path: Path) -> None:
    original = old_original(tmp_path, "clip.avi")
    other = make(tmp_path / "clip.mp4", 50, b"x")
    copy = copy_for(tmp_path)

    outcome = replace_original(original, copy, other, ORIGINAL, GOOD_COPY, trash=None)

    assert outcome.verdict is Verdict.FAILED
    assert original.read_bytes() == b"o" * 1000
    assert other.read_bytes() == b"x" * 50
    assert not copy.exists()


def test_keeps_both_when_the_original_cannot_go_to_the_trash(tmp_path: Path) -> None:
    original = old_original(tmp_path)
    copy = copy_for(tmp_path)

    outcome = replace_original(original, copy, original, ORIGINAL, GOOD_COPY, trash=lambda path: False)

    assert outcome.verdict is Verdict.FAILED
    assert original.read_bytes() == b"o" * 1000
    assert not copy.exists()


def test_puts_the_copy_in_place_when_the_trash_deleted_the_original_instead(tmp_path: Path) -> None:
    """Windows deletes files too big for the Recycle Bin, and says it failed."""
    original = old_original(tmp_path)

    def trash(path: Path) -> bool:
        path.unlink()
        return False

    outcome = replace_original(original, copy_for(tmp_path), original, ORIGINAL, GOOD_COPY, trash)

    assert outcome.verdict is Verdict.SAVED
    assert original.read_bytes() == b"c" * 400
    assert "deleted" in outcome.details


def test_never_deletes_the_copy_once_the_original_is_in_the_trash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    original = old_original(tmp_path)
    copy = copy_for(tmp_path)
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir()

    def trash(path: Path) -> bool:
        path.rename(bin_folder / path.name)
        return True

    def locked(src, dst) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr(video_files.os, "replace", locked)
    outcome = replace_original(original, copy, original, ORIGINAL, GOOD_COPY, trash)

    assert outcome.verdict is Verdict.FAILED
    assert copy.read_bytes() == b"c" * 400
    assert str(copy) in outcome.details
    assert (bin_folder / "clip.mp4").read_bytes() == b"o" * 1000


def test_keeps_the_copy_when_the_original_vanished_during_the_encode(tmp_path: Path) -> None:
    original = old_original(tmp_path)
    copy = copy_for(tmp_path)
    original.unlink()

    outcome = replace_original(original, copy, original, ORIGINAL, GOOD_COPY, trash=None)

    assert outcome.verdict is Verdict.FAILED
    assert copy.read_bytes() == b"c" * 400
    assert str(copy) in outcome.details


def test_keeps_the_original_when_it_is_in_use(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    original = old_original(tmp_path)
    copy = copy_for(tmp_path)

    def locked(src, dst) -> None:
        raise PermissionError("in use")

    monkeypatch.setattr(video_files.os, "replace", locked)
    outcome = replace_original(original, copy, original, ORIGINAL, GOOD_COPY, trash=None)

    assert outcome.verdict is Verdict.FAILED
    assert original.read_bytes() == b"o" * 1000
    assert not copy.exists()


def test_undoes_the_rename_when_the_original_cannot_be_deleted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    original = old_original(tmp_path, "clip.avi")
    final = tmp_path / "clip.mp4"
    real_unlink = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self == original:
            raise PermissionError("read-only")
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)
    outcome = replace_original(original, copy_for(tmp_path), final, ORIGINAL, GOOD_COPY, trash=None)

    assert outcome.verdict is Verdict.FAILED
    assert sorted(p.name for p in tmp_path.iterdir()) == ["clip.avi"]
    assert original.read_bytes() == b"o" * 1000


# ---------------------------------------------------------------- copies


def test_save_copy_gives_the_finished_file_its_name(tmp_path: Path) -> None:
    copy = copy_for(tmp_path)
    output = tmp_path / "clip_smaller.mp4"

    outcome = video_files.save_copy(copy, output)

    assert (outcome.verdict, outcome.path) == (Verdict.SAVED, output)
    assert output.read_bytes() == b"c" * 400
    assert not copy.exists()
