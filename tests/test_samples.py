"""Trying the settings before compressing for real: where a video's sample is cut, how a few files tried
stand for a batch, and the preview's frames, which must be the same picture before and after.

Run with:  python -m pytest
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import compress_mp4  # noqa: E402
import samples  # noqa: E402
from photo_files import PhotoJob, PhotoSettings  # noqa: E402
from samples import Estimate, Rates, Tried  # noqa: E402

FFMPEG = compress_mp4.resolve_ffmpeg_binary()


# ---------------------------------------------------------------- where the sample is


def test_a_short_video_is_its_own_sample() -> None:
    assert samples.sample_window(8.0, 6.0) == (0.0, None)
    assert samples.sample_window(None, 6.0) == (0.0, None)


def test_a_long_video_is_sampled_past_its_start() -> None:
    assert samples.sample_window(100.0, 6.0) == (40.0, 6.0)


def test_the_sample_never_runs_past_the_end() -> None:
    start, seconds = samples.sample_window(10.0, 6.0)
    assert start + seconds <= 10.0


# ---------------------------------------------------------------- the estimate


def test_files_are_grouped_by_size_with_the_middle_one_standing_for_each_group() -> None:
    grouped = samples.groups([5, 1, 9, 3, 7, 2], 3, lambda size: size)

    assert grouped == [(2, [1, 2]), (5, [3, 5]), (9, [7, 9])]


def test_fewer_files_than_groups_are_each_their_own() -> None:
    assert samples.groups([4, 2], 8, lambda size: size) == [(2, [2]), (4, [4])]
    assert samples.groups([], 8, lambda size: size) == []


def test_each_group_counts_for_its_size() -> None:
    # Small files that halve, and big ones that only lose a tenth: the big ones decide.
    rates = samples.rates_from(
        [
            (Tried(size=100, after=50, seconds=1.0, length=10.0), [(100, 10.0), (100, 10.0)]),
            (Tried(size=1000, after=900, seconds=4.0, length=40.0), [(1000, 40.0), (1000, 40.0)]),
        ]
    )

    assert rates is not None
    assert rates.ratio == pytest.approx((100 + 1800) / 2200)
    assert rates.per_second == pytest.approx(0.1)  # 1 s for 10 s of video, 4 s for 40 s


def test_nothing_tried_is_no_rate() -> None:
    assert samples.rates_from([]) is None


def test_an_estimate_applies_to_any_number_of_files() -> None:
    estimate = Estimate(rates={"video": Rates(ratio=0.4, per_byte=0.0, per_second=0.5), "photo": Rates(0.7, 0.001)})

    before, after, seconds = estimate.apply(
        [
            ("video", 1000, 60.0, False),
            ("video", 500, 30.0, True),  # in H.265 already: left as it is, and takes no time
            ("photo", 200, None, False),
        ]
    )

    assert (before, after) == (1700, 400 + 500 + 140)
    assert seconds == pytest.approx(30.0 + 0.2)


def test_a_kind_that_was_not_tried_counts_as_unchanged() -> None:
    assert Estimate(rates={"photo": Rates(0.5, 0.0)}).apply([("video", 1000, 10.0, False)]) == (1000, 1000, 0.0)


# ---------------------------------------------------------------- the preview's frames


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """30 seconds of a picture that changes with every frame, with its time written on it."""
    path = tmp_path_factory.mktemp("preview") / "clip.mp4"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=30",
            "-c:v", "libx264", "-crf", "10", str(path),
        ],
        check=True,
    )
    return path


def difference(a: Path, b: Path) -> float:
    with Image.open(a) as first, Image.open(b) as second:
        return sum(ImageStat.Stat(ImageChops.difference(first.convert("RGB"), second.convert("RGB"))).mean) / 3


def test_the_preview_pairs_the_same_frames_of_the_original_and_its_sample(video: Path, tmp_path: Path) -> None:
    start, seconds = samples.sample_window(30.0, samples.PREVIEW_SECONDS)
    sample = tmp_path / "part.mp4"
    cmd = compress_mp4.build_ffmpeg_cmd(
        ffmpeg_bin=FFMPEG, input_path=video, output_path=sample, overwrite=True, video_encoder="libx265",
        cpu_preset="ultrafast", crf=28, nvenc_preset="p5", nvenc_cq=30, audio_bitrate="160k",
        keep_surround=False, container="mp4", start=start, seconds=seconds,
    )
    subprocess.run(cmd, check=True, capture_output=True)

    pairs = samples.matching_frames(FFMPEG, video, start, seconds, sample, tmp_path)

    assert len(pairs) == len(samples.PREVIEW_FRAMES)
    for original, compressed in pairs:
        with Image.open(original) as image:
            assert image.size == (640, 360)
        assert difference(original, compressed) < 4  # the same picture, give or take the compression
    # ... and not just any picture: the frames differ from one another, so a pair one frame out wouldn't match.
    assert difference(pairs[0][0], pairs[1][0]) > 4 * difference(*pairs[0])


def test_a_photo_is_shown_the_way_the_camera_held_it(tmp_path: Path) -> None:
    upright = tmp_path / "upright.jpg"
    Image.new("RGB", (400, 300), "orange").save(upright, quality=95)
    turned = tmp_path / "turned.jpg"
    with Image.open(upright) as image:
        exif = image.getexif()
        exif[0x0112] = 6  # Orientation: turn a quarter clockwise to show
        image.save(turned, quality=95, exif=exif)

    width, height, pixels = samples.photo_pixels(turned)
    assert (width, height) == (300, 400)
    assert len(pixels) == width * height * 3

    # An AVIF made from it shows the same way.
    avif = tmp_path / "turned.avif"
    job = PhotoJob(turned, avif, PhotoSettings("avif", 85, 70), None)
    job.run(lambda _: None)
    assert job.returncode == 0, job.error_text
    assert samples.photo_pixels(avif)[:2] == (300, 400)
