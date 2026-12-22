"""Try the settings on part of a video, or on a whole photo, before compressing anything for real:
for the preview, which compares the result with the original, and for the estimate of how much space
a batch saves and how long it takes.

A video's sample is a few seconds from 40% of the way in, past any titles at its start, compressed
frame for frame (see compress_mp4.build_ffmpeg_cmd), so its frames can be matched with the original's.
The estimate tries a few of the files: the queue is cut into groups of similar size, and each group's
middle file stands for the group.

Nothing here depends on Qt, so it can be reused or tested on its own.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence, TypeVar

from PIL import Image, ImageOps

from compress_mp4 import DEINTERLACE_FILTER
from encode_job import NO_WINDOW

T = TypeVar("T")

PREVIEW_SECONDS = 10.0  # how much of a video the preview compresses
ESTIMATE_SECONDS = 6.0  # how much of each video the estimate compresses
ESTIMATE_VIDEOS = 8  # how many videos the estimate tries, at most
ESTIMATE_PHOTOS = 16  # and photos
SAMPLE_AT = 0.4  # where a sample starts, as a share of the video's length
PREVIEW_FRAMES = (0.15, 0.5, 0.85)  # the frames the preview compares, as shares of its sample

# Shown at their shape as displayed: DV and DVD video is stored squeezed, with pixels that aren't square.
_SQUARE_PIXELS = "scale=trunc(iw*sar/2)*2:ih,setsar=1"


def sample_window(duration: float | None, seconds: float) -> tuple[float, float | None]:
    """Where a video's sample starts, and how long it is: (0, None) for all of a short video."""
    if not duration or duration <= seconds * 1.5:
        return 0.0, None
    return min(duration * SAMPLE_AT, duration - seconds), seconds


def groups(items: Sequence[T], count: int, size: Callable[[T], float]) -> list[tuple[T, list[T]]]:
    """items cut into at most count groups of similar size, each with the item in its middle to stand for it."""
    ordered = sorted(items, key=size)
    count = min(count, len(ordered))
    chunks = [ordered[i * len(ordered) // count : (i + 1) * len(ordered) // count] for i in range(count)]
    return [(chunk[len(chunk) // 2], chunk) for chunk in chunks if chunk]


# ---------------------------------------------------------------- the estimate


@dataclass(frozen=True)
class Tried:
    """What compressing one file came to: for a video, worked out for the whole of it from its sample."""

    size: int  # the original's
    after: int  # the compressed file's size; the original's, when it would be kept or left alone
    seconds: float  # how long compressing it takes
    length: float | None = None  # a video's, in seconds


@dataclass(frozen=True)
class Rates:
    """What a kind of file comes to, from the ones tried, to apply to any number of them."""

    ratio: float  # size after, for each byte before
    per_byte: float  # seconds of compressing for each byte
    per_second: float | None = None  # for each second of video, for videos whose length is known


@dataclass
class Estimate:
    """How much space compressing a set of files saves, and how long it takes, from a few of them tried."""

    rates: dict[str, Rates] = field(default_factory=dict)  # by kind: "video" or "photo"
    tried: dict[str, int] = field(default_factory=dict)  # how many of each kind were tried

    def apply(self, files: Iterable[tuple[str, int, float | None, bool]]) -> tuple[int, int, float]:
        """(bytes before, bytes after, seconds) for (kind, size, length, left alone) files.

        A file left alone, such as a video in H.265 already, stays as it is and takes no time.
        """
        before = after = 0
        seconds = 0.0
        for kind, size, length, left_alone in files:
            before += size
            rates = self.rates.get(kind)
            if left_alone or rates is None:
                after += size
                continue
            after += round(size * rates.ratio)
            seconds += length * rates.per_second if length and rates.per_second else size * rates.per_byte
        return before, after, seconds


def rates_from(tried: list[tuple[Tried, list[tuple[int, float | None]]]]) -> Rates | None:
    """The rates of a kind of file, from each group's file tried and the (size, length) of the group's files.

    Each group counts for its size: a few big videos outweigh many small ones, as they do in the batch.
    """
    before = after = 0.0
    seconds = by_length = length_total = 0.0
    for one, group in tried:
        if one.size <= 0:
            continue
        group_size = sum(size for size, _ in group)
        before += group_size
        after += group_size * one.after / one.size
        seconds += group_size * one.seconds / one.size
        if one.length:
            lengths = sum(length for _, length in group if length)
            by_length += lengths * one.seconds / one.length
            length_total += lengths
    if before <= 0:
        return None
    return Rates(after / before, seconds / before, by_length / length_total if length_total else None)


# ---------------------------------------------------------------- the preview


def count_frames(ffmpeg: str, video: Path) -> int | None:
    """How many frames a video has, read from its packets without decoding them."""
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video), "-map", "0:v:0", "-c", "copy", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
        timeout=120,
    )
    found = re.findall(r"frame=\s*(\d+)", result.stderr)
    return int(found[-1]) if found else None


def _frames(ffmpeg: str, before_input: list[str], video: Path, after_input: list[str], filters: str, numbers: list[int], folder: Path, name: str) -> list[Path]:
    select = "+".join(f"eq(n\\,{n})" for n in numbers)
    pattern = folder / f"{name}_%d.png"
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *before_input, "-i", str(video), *after_input,
            "-map", "0:v:0", "-vf", f"{filters}select='{select}',{_SQUARE_PIXELS}", "-fps_mode", "passthrough",
            str(pattern),
        ],
        capture_output=True,
        creationflags=NO_WINDOW,
        timeout=300,
    )
    return [folder / f"{name}_{i}.png" for i in range(1, len(numbers) + 1)]


def matching_frames(
    ffmpeg: str, original: Path, start: float, seconds: float | None, sample: Path, folder: Path
) -> list[tuple[Path, Path]]:
    """A few frames of a compressed sample, each with the same frame of the original, as PNG files.

    The original is read as the sample was made from it, from start for seconds, deinterlaced the
    same way, so the nth frame of each is the same picture. Pairs that couldn't be made are left out.
    """
    total = count_frames(ffmpeg, sample)
    if not total:
        return []
    numbers = sorted({min(total - 1, int(total * share)) for share in PREVIEW_FRAMES})
    before = ["-ss", f"{start:.3f}"] if start else []
    after = ["-t", f"{seconds:.3f}"] if seconds else []
    originals = _frames(ffmpeg, before, original, after, f"{DEINTERLACE_FILTER},", numbers, folder, "original")
    compressed = _frames(ffmpeg, [], sample, [], "", numbers, folder, "compressed")
    return [(a, b) for a, b in zip(originals, compressed) if a.is_file() and b.is_file()]


def photo_pixels(path: Path) -> tuple[int, int, bytes]:
    """A photo as 8-bit RGB, turned the way the camera says, for showing: (width, height, pixels)."""
    with Image.open(path) as image:
        image.load()
        shown = ImageOps.exif_transpose(image).convert("RGB")
        return shown.width, shown.height, shown.tobytes()
