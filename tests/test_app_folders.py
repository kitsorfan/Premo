"""The desktop app on a real folder tree: finds the videos, compresses them, and replaces the originals,
then runs again after a rescan or a change of settings.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import compress_mp4  # noqa: E402
import photo_files  # noqa: E402
import video_compressor_app as app_module  # noqa: E402
from encode_job import MediaInfo, probe  # noqa: E402
from video_compressor_app import JobSettings, QueueItem, Skip, Status  # noqa: E402

FFMPEG = compress_mp4.resolve_ffmpeg_binary()
OLD = time.time() - 5 * 365 * 86400


def make_video(path: Path, *codec_args: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            *codec_args, str(path),
        ],
        check=True,
    )
    os.utime(path, (OLD, OLD))
    return path


@pytest.fixture
def library(tmp_path: Path) -> Path:
    """Camera videos in subfolders: two worth compressing, one in H.265 already, and some clutter."""
    lib = tmp_path / "Videos"
    make_video(lib / "birthday.avi", "-c:v", "mpeg4", "-q:v", "2", "-c:a", "pcm_s16le")
    make_video(lib / "2019" / "beach.mp4", "-c:v", "libx264", "-crf", "8", "-c:a", "aac")
    make_video(lib / "2019" / "already.mp4", "-c:v", "libx265", "-crf", "35", "-c:a", "aac")
    make_video(lib / ".thumbnails" / "hidden.avi", "-c:v", "mpeg4", "-c:a", "pcm_s16le")
    (lib / "2019" / "notes.txt").write_text("not a video")
    return lib


@pytest.fixture
def window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    app = QApplication.instance() or QApplication([])
    settings_file = str(tmp_path / "settings.ini")  # never the real settings
    monkeypatch.setattr(app_module, "QSettings", lambda *_: QSettings(settings_file, QSettings.Format.IniFormat))
    monkeypatch.setattr(app_module.MainWindow, "_confirm_replacing", lambda self, count, trash: True)
    bin_folder = tmp_path / "Recycle Bin"
    bin_folder.mkdir()

    def move_to_trash(path: Path) -> bool:
        path.rename(bin_folder / path.name)
        return True

    monkeypatch.setattr(app_module, "move_to_trash", move_to_trash)

    win = app_module.MainWindow(FFMPEG, [])
    win.bin_folder = bin_folder
    win.encoder_combo.setCurrentIndex(win.encoder_combo.findData("off"))  # the CPU, so it runs anywhere
    win.speed_combo.setCurrentIndex(0)  # Fast
    win.chk_awake.setChecked(False)
    yield win
    win.closing.set()
    win.scanner.shutdown(wait=True)
    win.pool.shutdown(wait=True)
    win.deleteLater()
    app.processEvents()


def wait_until(condition, timeout: float = 180) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        QApplication.processEvents()
        time.sleep(0.02)


def add_and_run(win, folder: Path) -> None:
    win.add_paths([folder])
    wait_until(lambda: not win.scans_pending)
    win._start_batch()
    wait_until(lambda: not win.running)


def test_finds_every_video_in_the_folder_tree(window, library: Path) -> None:
    window.add_paths([library])
    wait_until(lambda: not window.scans_pending)

    labels = [item.label.replace(os.sep, "/") for item in window.model.items]
    assert labels == ["birthday.avi", "2019/already.mp4", "2019/beach.mp4"]
    assert window.status_title.text().startswith("3 videos ready")


def test_replaces_the_originals(window, library: Path) -> None:
    window.out_replace.setChecked(True)
    window.chk_trash.setChecked(True)
    beach = library / "2019" / "beach.mp4"
    beach_size = beach.stat().st_size

    add_and_run(window, library)

    statuses = {item.label.replace(os.sep, "/"): item.status for item in window.model.items}
    assert statuses == {
        "birthday.avi": app_module.Status.DONE,
        "2019/already.mp4": app_module.Status.SKIPPED,
        "2019/beach.mp4": app_module.Status.DONE,
    }
    assert window.status_title.text().startswith("Done: 2 videos replaced by smaller versions")

    # Same name where the format allows it, and a new extension where it doesn't.
    assert sorted(p.name for p in library.iterdir()) == [".thumbnails", "2019", "birthday.mp4"]
    assert sorted(p.name for p in (library / "2019").iterdir()) == ["already.mp4", "beach.mp4", "notes.txt"]
    for video in (library / "birthday.mp4", beach):
        assert probe(FFMPEG, video).codec == "hevc"
        assert abs(video.stat().st_mtime - OLD) < 1
    assert beach.stat().st_size < beach_size * 0.95
    assert sorted(p.name for p in window.bin_folder.iterdir()) == ["beach.mp4", "birthday.avi"]


def test_makes_copies_and_leaves_the_originals(window, library: Path) -> None:
    window.out_same.setChecked(True)
    before = {p: p.stat().st_size for p in library.rglob("*") if p.is_file()}

    add_and_run(window, library)

    assert {p: p.stat().st_size for p in before} == before
    made = sorted(p.relative_to(library).as_posix() for p in library.rglob("*") if p.is_file() and p not in before)
    assert made == ["2019/beach_smaller.mp4", "birthday_smaller.mp4"]
    assert window.status_title.text().startswith("Done: 2 videos compressed")
    assert "1 skipped, as already in H.265 or AV1" in window.status_detail.text()


def statuses_of(win) -> dict[str, Status]:
    return {item.label.replace(os.sep, "/"): item.status for item in win.model.items}


def run(win) -> None:
    win._start_batch()
    wait_until(lambda: not win.running)


# ---------------------------------------------------------------- running again

BEFORE = JobSettings(
    encoder="libx265",
    crf=25,
    cpu_preset="slow",
    nvenc_cq=30,
    nvenc_preset="p5",
    nvenc_tune="uhq",
    nvenc_multipass=False,
    container="mp4",
    output_dir=None,
    overwrite=False,
    keep_surround=False,
    skip_codecs=frozenset(app_module.COMPACT_CODECS),
)


def finished(status: Status, skip: Skip | None = None, codec: str = "h264", replaced: bool = False) -> QueueItem:
    item = QueueItem(path=Path("clip.mp4"), base_dir=Path("."), size=1000, info=MediaInfo(2.0, codec, 320, 240))
    item.status, item.skip, item.replaced, item.ran_with = status, skip, replaced, BEFORE
    return item


@pytest.mark.parametrize(
    "item, change, expected",
    [
        # A compressed copy is made again where it would go elsewhere, or overwritten to look different.
        (finished(Status.DONE), {}, False),
        (finished(Status.DONE), {"crf": 23}, False),
        (finished(Status.DONE), {"crf": 23, "overwrite": True}, True),
        (finished(Status.DONE), {"overwrite": True}, False),
        (finished(Status.DONE), {"container": "mkv"}, True),
        (finished(Status.DONE), {"output_dir": Path("elsewhere")}, True),
        (finished(Status.DONE), {"replace": True}, True),
        (finished(Status.DONE), {"skip_codecs": frozenset()}, False),
        # Once a video replaced its original, the original is gone.
        (finished(Status.DONE, replaced=True), {"crf": 23, "overwrite": True}, False),
        # Skipped as already H.265: only once it isn't skipped any more.
        (finished(Status.SKIPPED, Skip.COMPACT, codec="hevc"), {"crf": 23}, False),
        (finished(Status.SKIPPED, Skip.COMPACT, codec="hevc"), {"skip_codecs": frozenset()}, True),
        # Skipped as its output was there already: once that may be replaced, or it goes elsewhere.
        (finished(Status.SKIPPED, Skip.EXISTS), {"overwrite": True}, True),
        (finished(Status.SKIPPED, Skip.EXISTS), {"container": "mkv"}, True),
        (finished(Status.SKIPPED, Skip.EXISTS), {"crf": 23}, False),
        # Kept or failed: whenever the compressed video would turn out differently.
        (finished(Status.KEPT), {"crf": 23}, True),
        (finished(Status.KEPT), {"trash": False}, False),
        (finished(Status.FAILED), {"encoder": "hevc_nvenc"}, True),
        (finished(Status.FAILED), {"skip_codecs": frozenset()}, False),
    ],
)
def test_a_finished_video_is_redone_only_where_new_settings_would_change_it(
    item: QueueItem, change: dict, expected: bool
) -> None:
    assert item.worth_redoing(replace(BEFORE, **change)) is expected


def test_a_video_that_never_finished_is_not_redone() -> None:
    item = finished(Status.WAITING)
    assert not item.worth_redoing(replace(BEFORE, crf=23))


def test_changing_a_setting_lets_start_compress_finished_videos_again(window, library: Path) -> None:
    window.out_same.setChecked(True)
    add_and_run(window, library)
    assert not window.btn_start.isEnabled()

    window.chk_skip_compact.setChecked(False)  # 2019/already.mp4 was skipped as H.265
    assert window.btn_start.isEnabled()
    assert window.status_title.text().startswith("1 finished video to compress again")
    window.chk_skip_compact.setChecked(True)
    assert not window.btn_start.isEnabled()
    window.chk_skip_compact.setChecked(False)

    run(window)

    assert set(statuses_of(window).values()) == {Status.DONE}
    assert window.status_title.text().startswith("Done: 1 video compressed")  # the copies weren't made again
    assert (library / "2019" / "already_smaller.mp4").is_file()


def test_copies_are_only_made_again_when_they_may_be_replaced(window, library: Path) -> None:
    window.out_same.setChecked(True)
    add_and_run(window, library)

    window.quality_slider.setValue(window.quality_slider.value() + 1)
    assert not window.btn_start.isEnabled()
    assert "Tick “Replace outputs that already exist” to compress 2 videos again" in window.status_detail.text()

    window.chk_overwrite.setChecked(True)
    assert window.btn_start.isEnabled()
    assert window.status_title.text().startswith("2 finished videos to compress again")


def test_after_making_copies_the_originals_can_be_replaced(window, library: Path) -> None:
    window.out_same.setChecked(True)
    add_and_run(window, library)

    window.out_replace.setChecked(True)
    assert window.status_title.text().startswith("2 finished videos to compress again")
    run(window)

    assert window.status_title.text().startswith("Done: 2 videos replaced by smaller versions")
    assert sorted(p.name for p in window.bin_folder.iterdir()) == ["beach.mp4", "birthday.avi"]
    window.out_same.setChecked(True)
    assert not window.btn_start.isEnabled()  # their originals are gone


def test_rescan_finds_new_videos_and_lets_go_of_missing_ones(window, library: Path) -> None:
    window.out_same.setChecked(True)
    add_and_run(window, library)
    make_video(library / "2020" / "party.avi", "-c:v", "mpeg4", "-q:v", "2", "-c:a", "pcm_s16le")
    (library / "birthday.avi").unlink()

    window._rescan()
    wait_until(lambda: not window.scans_pending)

    # Rows keep their places, the new video comes last, and the copies just made aren't queued.
    assert statuses_of(window) == {
        "2019/already.mp4": Status.WAITING,
        "2019/beach.mp4": Status.WAITING,
        "2020/party.avi": Status.WAITING,
    }
    assert list(statuses_of(window)) == ["2019/already.mp4", "2019/beach.mp4", "2020/party.avi"]
    assert window.status_detail.text().startswith("Found 1 new video. 1 video is no longer there, so it left the queue.")

    run(window)

    assert statuses_of(window) == {
        "2019/already.mp4": Status.SKIPPED,
        "2019/beach.mp4": Status.SKIPPED,
        "2020/party.avi": Status.DONE,
    }
    assert window.status_title.text().startswith("Done: 1 video compressed")


def test_rescan_leaves_videos_that_replaced_their_originals_done(window, library: Path) -> None:
    window.out_replace.setChecked(True)
    add_and_run(window, library)

    window._rescan()
    wait_until(lambda: not window.scans_pending)

    assert statuses_of(window) == {
        "birthday.avi": Status.DONE,  # now birthday.mp4, which isn't queued as a new video
        "2019/already.mp4": Status.WAITING,
        "2019/beach.mp4": Status.DONE,
    }
    assert window.status_title.text().startswith("1 video ready")
    assert window.status_detail.text().startswith("No new videos or photos.")


# ---------------------------------------------------------------- photos


def finished_photo(status: Status, skip: Skip | None = None, name: str = "IMG_0001.jpg") -> QueueItem:
    item = QueueItem(path=Path(name), base_dir=Path("."), size=1000, info=MediaInfo(None, "jpeg", 480, 320))
    item.status, item.skip, item.ran_with = status, skip, BEFORE
    return item


@pytest.mark.parametrize(
    "item, change, expected",
    [
        # The videos' settings leave photos alone, and the other way round.
        (finished_photo(Status.DONE), {"crf": 23, "overwrite": True}, False),
        (finished_photo(Status.DONE), {"jpeg_quality": 90, "overwrite": True}, True),
        (finished(Status.DONE), {"jpeg_quality": 90, "overwrite": True}, False),
        (finished_photo(Status.DONE), {"avif_quality": 80, "overwrite": True}, False),  # JPEGs stay JPEGs
        # AVIF copies are other files: made, overwrite or not.
        (finished_photo(Status.DONE), {"photo_format": "avif"}, True),
        # PNGs are always lossless: only where they go matters.
        (finished_photo(Status.DONE, name="shot.png"), {"photo_format": "avif", "overwrite": True}, False),
        (finished_photo(Status.DONE, name="shot.png"), {"replace": True}, True),
        # A motion photo stays as it is, whatever the settings.
        (finished_photo(Status.SKIPPED, Skip.EXTRAS), {"photo_format": "lossless"}, False),
        (finished_photo(Status.SKIPPED, Skip.UNSUITABLE), {"photo_format": "jpeg"}, False),
        (finished_photo(Status.SKIPPED, Skip.UNSUITABLE), {"photo_format": "lossless"}, True),
        # Never a kind of file the settings leave out.
        (finished_photo(Status.KEPT), {"jpeg_quality": 90, "kinds": frozenset({"video"})}, False),
        (finished_photo(Status.KEPT), {"jpeg_quality": 90}, True),
    ],
)
def test_a_finished_photo_is_redone_only_where_new_settings_would_change_it(
    item: QueueItem, change: dict, expected: bool
) -> None:
    assert item.worth_redoing(replace(BEFORE, **change)) is expected


def make_photo(path: Path, trailer: bytes = b"") -> Path:
    """A phone photo: a quality-95 JPEG with the date and camera in its EXIF."""
    from test_photo_files import phone_jpeg

    path.parent.mkdir(parents=True, exist_ok=True)
    phone_jpeg(path, orientation=1)
    if trailer:
        path.write_bytes(path.read_bytes() + trailer)
    os.utime(path, (OLD, OLD))
    return path


@pytest.fixture
def mixed_library(library: Path) -> Path:
    """The videos of library, and photos: one to compress, a motion photo, and a screenshot."""
    from test_photo_files import scene

    make_photo(library / "2019" / "IMG_0001.jpg")
    make_photo(library / "2019" / "MVIMG_0002.jpg", trailer=b"\x00\x00\x00\x18ftypmp42" + bytes(range(256)) * 40)
    scene().save(library / "Screenshot.png", compress_level=1)
    return library


def choose(win, kinds: str, photo_format: str = "jpeg") -> None:
    win.kinds_combo.setCurrentIndex(win.kinds_combo.findData(kinds))
    win.photo_format_combo.setCurrentIndex(win.photo_format_combo.findData(photo_format))


def test_compress_shows_and_runs_only_the_kinds_chosen(window, mixed_library: Path) -> None:
    choose(window, "both")
    window.add_paths([mixed_library])
    wait_until(lambda: not window.scans_pending)
    assert sorted(statuses_of(window)) == [
        "2019/IMG_0001.jpg", "2019/MVIMG_0002.jpg", "2019/already.mp4", "2019/beach.mp4", "Screenshot.png", "birthday.avi",
    ]  # fmt: skip
    assert window.queue_count.text() == "3 videos and 3 photos"

    choose(window, "videos")
    assert sorted(statuses_of(window)) == ["2019/already.mp4", "2019/beach.mp4", "birthday.avi"]
    assert window.status_title.text().startswith("3 videos ready")

    choose(window, "photos")
    assert sorted(statuses_of(window)) == ["2019/IMG_0001.jpg", "2019/MVIMG_0002.jpg", "Screenshot.png"]
    window.out_same.setChecked(True)
    run(window)
    assert statuses_of(window) == {
        "Screenshot.png": Status.DONE,
        "2019/IMG_0001.jpg": Status.DONE,
        "2019/MVIMG_0002.jpg": Status.SKIPPED,
    }
    assert window.status_title.text().startswith("Done: 2 photos compressed")
    assert "1 skipped, as they hold more than a photo" in window.status_detail.text()

    choose(window, "both")  # the videos waited
    assert window.status_title.text().startswith("3 videos ready")


def test_replaces_photos_in_place_keeping_their_names_dates_and_metadata(window, mixed_library: Path) -> None:
    choose(window, "photos")
    window.out_replace.setChecked(True)
    photo = mixed_library / "2019" / "IMG_0001.jpg"
    motion = mixed_library / "2019" / "MVIMG_0002.jpg"
    shot = mixed_library / "Screenshot.png"
    sizes = {path: path.stat().st_size for path in (photo, motion, shot)}
    shot_pixels = photo_files.probe_photo(shot), Image.open(shot).tobytes()

    add_and_run(window, mixed_library)

    assert window.status_title.text().startswith("Done: 2 photos replaced by smaller versions")
    assert photo.stat().st_size < sizes[photo] * 0.8
    assert abs(photo.stat().st_mtime - OLD) < 1
    with Image.open(photo) as image:
        assert image.getexif()[0x0132] == "2019:07:14 10:00:00"
    assert motion.stat().st_size == sizes[motion]  # left as it is
    assert shot.stat().st_size < sizes[shot]
    assert (photo_files.probe_photo(shot), Image.open(shot).tobytes()) == shot_pixels
    assert sorted(p.name for p in window.bin_folder.iterdir()) == ["IMG_0001.jpg", "Screenshot.png"]
    assert (mixed_library / "birthday.avi").exists()  # videos weren't touched


def test_photos_can_become_avif_copies(window, mixed_library: Path) -> None:
    choose(window, "photos", "avif")
    window.out_same.setChecked(True)

    add_and_run(window, mixed_library)

    made = sorted(p.relative_to(mixed_library).as_posix() for p in mixed_library.rglob("*_smaller.*"))
    assert made == ["2019/IMG_0001_smaller.avif", "Screenshot_smaller.png"]
    with Image.open(mixed_library / "2019" / "IMG_0001_smaller.avif") as image:
        assert image.format == "AVIF"


@pytest.mark.skipif(not photo_files.jpegtran_works(photo_files.find_jpegtran()), reason="no jpegtran")
def test_lossless_jpegs_replace_their_originals_with_the_same_pixels(window, mixed_library: Path) -> None:
    choose(window, "photos", "lossless")
    window.out_replace.setChecked(True)
    photo = mixed_library / "2019" / "IMG_0001.jpg"
    pixels = Image.open(photo).tobytes()

    add_and_run(window, mixed_library)

    assert statuses_of(window)["2019/IMG_0001.jpg"] is Status.DONE
    assert Image.open(photo).tobytes() == pixels


def test_the_photo_and_video_sliders_are_separate(window, mixed_library: Path) -> None:
    choose(window, "both")
    window.out_same.setChecked(True)
    window.chk_overwrite.setChecked(True)
    add_and_run(window, mixed_library)
    assert not window.btn_start.isEnabled()

    window.quality_slider.setValue(window.quality_slider.value() + 1)
    assert window.status_title.text().startswith("2 finished videos to compress again")
    window.photo_quality_slider.setValue(window.photo_quality_slider.value() + 1)
    assert window.status_title.text().startswith("2 finished videos and 1 finished photo to compress again")


def test_copies_from_before_photos_keep_compressing_only_videos(window, tmp_path: Path) -> None:
    window.close()  # saves its settings, as a copy from before photos came along would have
    settings = app_module.QSettings()
    settings.remove("kinds")
    settings.sync()

    older = app_module.MainWindow(FFMPEG, [])
    try:
        assert older.kinds_combo.currentData() == "videos"
        assert not older.photo_section.isEnabled()
    finally:
        older.closing.set()
        older.scanner.shutdown(wait=True)
        older.pool.shutdown(wait=True)
        older.deleteLater()
