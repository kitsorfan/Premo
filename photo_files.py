"""Compress photos: JPEGs as JPEG or AVIF at a chosen quality, or without changing a pixel, and PNGs
always without changing a pixel.

- JPEG: decoded and encoded again by Pillow. The new file carries the original's metadata segments
  byte for byte (EXIF with the date, place and camera, XMP, IPTC, the color profile, comments).
- AVIF: encoded by Pillow, with the EXIF, XMP and color profile.
- Lossless JPEG: jpegtran from libjpeg-turbo stores the same image data more compactly
  (optimized Huffman tables, progressive), and copies every metadata segment.
- PNG: the same pixels, deflated harder. Every chunk but the image data is copied as it is.

Every lossless result is decoded and compared with the original, pixel for pixel, before it counts.
Photos that carry more than the picture after its end, such as a motion photo's video or an HDR gain
map, are left alone: compressing would lose that part.

Nothing here depends on Qt, so it can be reused or tested on its own.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import threading
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image
from PIL.JpegImagePlugin import get_sampling

from encode_job import NO_WINDOW, MediaInfo, Progress, lower_this_thread, priority_flags
from translations import tr

JPEG_EXTENSIONS = {".jpg", ".jpeg", ".jpe"}
PNG_EXTENSIONS = {".png"}
PHOTO_EXTENSIONS = JPEG_EXTENSIONS | PNG_EXTENSIONS

# Photo formats, as JobSettings.photo_format: what a JPEG becomes. PNGs are always made smaller losslessly.
LOSSY_FORMATS = {"jpeg", "avif"}
LOSSLESS = "lossless"

JPEGTRAN_NAME = "jpegtran.exe" if sys.platform == "win32" else "jpegtran"

# Panoramas and scans can be far bigger than Pillow's default limit, which guards against images
# crafted to fill the memory. This app only opens files the user chose.
Image.MAX_IMAGE_PIXELS = 1_000_000_000

AVIF_SPEED = 6  # libavif's default: about 3 seconds for a 12-megapixel photo

# The IJG's example luminance table (JPEG standard, Annex K), which quality 50 uses unscaled.
_STANDARD_LUMINANCE = (
    16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55,
    14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62,
    18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
    49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99,
)  # fmt: skip

_SOI, _EOI, _SOS, _COM, _APP2, _APP14 = 0xD8, 0xD9, 0xDA, 0xFE, 0xE2, 0xEE
_STANDALONE = {0x01, *range(0xD0, 0xD8)}  # markers without a length: TEM and the restart markers
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class PhotoError(Exception):
    """Why a photo couldn't be compressed, in words for the queue's tooltip."""


@dataclass(frozen=True)
class PhotoSettings:
    format: str  # "jpeg", "avif" or "lossless": see LOSSY_FORMATS
    jpeg_quality: int
    avif_quality: int


@dataclass(frozen=True)
class Unsuitable:
    """Why a photo is left as it is. extras: it holds more than the picture, which no setting changes."""

    detail: str
    note: str
    extras: bool = False


# ---------------------------------------------------------------- kinds and names


def is_photo(path: Path) -> bool:
    return path.suffix.lower() in PHOTO_EXTENSIONS


def media_of(path: Path) -> str:
    """"jpeg" or "png" for a photo, "video" for anything else."""
    ext = path.suffix.lower()
    if ext in JPEG_EXTENSIONS:
        return "jpeg"
    if ext in PNG_EXTENSIONS:
        return "png"
    return "video"


def output_extension(media: str, photo_format: str) -> str:
    """The extension, without the dot, of the compressed version of a "jpeg" or "png" photo."""
    if media == "png":
        return "png"
    return "avif" if photo_format == "avif" else "jpg"


def is_lossless(media: str, photo_format: str) -> bool:
    return media == "png" or photo_format == LOSSLESS


# ---------------------------------------------------------------- reading photos


def probe_photo(path: Path) -> MediaInfo:
    """Format and size as displayed, i.e. turned as the camera says; all None if it can't be read."""
    try:
        with Image.open(path) as image:
            width, height = image.size
            if image.format == "JPEG" and image.getexif().get(0x0112) in (5, 6, 7, 8):
                width, height = height, width
            return MediaInfo(None, media_of(path), width, height)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return MediaInfo(None, None, None, None)


def _jpeg_segments(data: bytes) -> tuple[list[tuple[int, bytes]], int]:
    """The segments before the image data, as (marker, whole segment), and where the first scan starts."""
    if data[:2] != b"\xff\xd8":
        raise PhotoError(tr("This isn't a JPEG file, whatever its name says."))
    segments, pos, size = [], 2, len(data)
    while pos < size:
        if data[pos] != 0xFF:
            raise PhotoError(tr("The JPEG file is damaged."))
        start = pos
        while pos < size and data[pos] == 0xFF:  # fill bytes
            pos += 1
        if pos >= size:
            break
        marker = data[pos]
        pos += 1
        if marker == _SOS:
            return segments, start
        if marker in _STANDALONE:
            continue
        end = pos + int.from_bytes(data[pos : pos + 2], "big")
        segments.append((marker, data[start:end]))
        pos = end
    raise PhotoError(tr("The JPEG file ends before its image."))


def jpeg_extra_bytes(data: bytes) -> int:
    """How many bytes follow the end of the image, padding aside: a motion photo's video, an HDR gain map, ..."""
    _, pos = _jpeg_segments(data)
    size = len(data)
    while pos < size:
        pos = data.find(b"\xff", pos)
        if pos < 0 or pos + 1 >= size:
            return 0  # cut short: there's nothing after it
        marker = data[pos + 1]
        if marker == 0x00 or marker in _STANDALONE or marker == 0xFF:
            pos += 1 if marker == 0xFF else 2  # a stuffed 0xFF, a restart marker or a fill byte
            continue
        if marker == _EOI:
            rest = data[pos + 2 :]
            return len(rest) if rest.strip(b"\x00\xff") else 0
        if marker == _SOS or marker in (0xC4, 0xDB, 0xDD, 0xCC) or 0xE0 <= marker <= 0xEF or marker == _COM:
            # A segment between scans, as in progressive JPEGs: skip its length, then its scan's data.
            pos += 2 + int.from_bytes(data[pos + 2 : pos + 4], "big")
            continue
        pos += 2
    return 0


def unsuitable(path: Path, photo_format: str) -> Unsuitable | None:
    """Why the photo should be left as it is with this format, or None to compress it."""
    media = media_of(path)
    if media != "jpeg":
        return None
    try:
        data = path.read_bytes()
        extra = jpeg_extra_bytes(data)
    except PhotoError:
        return None  # compressing it fails, and says why
    if extra:
        return Unsuitable(
            tr("Holds more than a photo"),
            tr(
                "After the picture, this file carries something more, such as a motion photo's video, an HDR "
                "version or a depth map, which compressing would lose. It was left as it is."
            ),
            extras=True,
        )
    if photo_format == "avif":
        try:
            with Image.open(io.BytesIO(data)) as image:
                mode = image.mode
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            return None
        if mode not in ("RGB", "L"):
            return Unsuitable(
                tr("CMYK photo: choose JPEG"),
                tr(
                    "This photo is in CMYK colors, made for printing, which AVIF can't keep. "
                    "Choose JPEG as the photo format to compress it."
                ),
            )
    return None


# ---------------------------------------------------------------- JPEG quality


def _scale(quality: int) -> float:
    """The IJG quality setting as a percentage of the example tables (libjpeg's jpeg_quality_scaling)."""
    quality = min(max(quality, 1), 100)
    return 5000 / quality if quality < 50 else 200 - 2 * quality


def _quality_for_scale(scale: float) -> int:
    quality = 5000 / scale if scale > 100 else (200 - scale) / 2
    return min(max(round(quality), 1), 100)


def jpeg_target_quality(tables: dict[int, list[int]] | None, quality: int) -> int | str:
    """The quality to encode a JPEG with, for the level's quality, given the photo's own tables.

    Encoding a JPEG again at a quality close to its own gives back about the same size, so
    "keep" re-uses its own tables then. And steps about twice the original's do badly: every
    odd step lands half-way between two new ones. A photo saved at quality 92 comes out bigger
    and worse at 85 than at 80. So the steps are made a little coarser then, which is both
    smaller and better.
    """
    if not tables or 0 not in tables:
        return quality
    own = 100 * sum(tables[0]) / sum(_STANDARD_LUMINANCE)
    ratio = _scale(quality) / own
    if ratio < 1.3:
        return "keep"
    if 1.7 <= ratio < 2.4:
        return _quality_for_scale(2.5 * own)
    return quality


# ---------------------------------------------------------------- compressing


def find_jpegtran() -> str | None:
    """jpegtran, for lossless JPEGs: $JPEGTRAN, the one packaged with the app, the one build.py
    fetched into a source checkout's build folder, or one on PATH."""
    override = os.environ.get("JPEGTRAN")
    if override:
        return override if Path(override).is_file() else None
    bundle_dir = getattr(sys, "_MEIPASS", None)
    folders = [Path(bundle_dir)] if bundle_dir else [Path(__file__).resolve().parent / "build" / "jpegtran"]
    for folder in folders:
        if (folder / JPEGTRAN_NAME).is_file():
            return str(folder / JPEGTRAN_NAME)
    return shutil.which("jpegtran")


def _jpegtran_env(jpegtran: str) -> dict[str, str]:
    """On Linux, the packaged jpegtran finds its libjpeg next to it."""
    env = dict(os.environ)
    if sys.platform != "win32":
        folder = str(Path(jpegtran).resolve().parent)
        env["LD_LIBRARY_PATH"] = os.pathsep.join(p for p in (folder, env.get("LD_LIBRARY_PATH", "")) if p)
    return env


def jpegtran_works(jpegtran: str | None) -> bool:
    """Whether jpegtran runs and makes a JPEG, tried on a tiny one."""
    if not jpegtran:
        return False
    sample = io.BytesIO()
    Image.new("RGB", (16, 16), "gray").save(sample, "JPEG")
    try:
        result = subprocess.run(
            [jpegtran, "-copy", "all", "-optimize", "-progressive"],
            input=sample.getvalue(),
            capture_output=True,
            env=_jpegtran_env(jpegtran),
            creationflags=NO_WINDOW,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and result.stdout[:2] == b"\xff\xd8"


def _pixels(data: bytes | Path) -> tuple[str, tuple[int, int], bytes]:
    with Image.open(io.BytesIO(data) if isinstance(data, bytes) else data) as image:
        image.load()
        return image.mode, image.size, image.tobytes()


def _same_pixels(original: bytes, copy: bytes) -> None:
    try:
        same = _pixels(original) == _pixels(copy)
    except (OSError, ValueError, SyntaxError) as exc:
        raise PhotoError(tr("The compressed photo couldn't be checked: {error}", error=exc)) from exc
    if not same:
        raise PhotoError(tr("The compressed photo doesn't have exactly the same pixels as the original, so it wasn't kept."))


def _with_original_metadata(original: bytes, encoded: bytes) -> bytes:
    """encoded, with original's metadata segments in place of its own: APPn and comments, in their order.

    The Adobe segment says how the colors are stored, so it stays the encoder's. A multi-picture
    index (MPF) only points at images that a re-encoded file no longer has.
    """
    def is_metadata(marker: int) -> bool:
        return (0xE0 <= marker <= 0xEF or marker == _COM) and marker != _APP14

    old_segments, _ = _jpeg_segments(original)
    new_segments, scan = _jpeg_segments(encoded)
    kept = [
        segment
        for marker, segment in old_segments
        if is_metadata(marker) and not (marker == _APP2 and segment.lstrip(b"\xff")[3:7] == b"MPF\x00")
    ]
    tables = [segment for marker, segment in new_segments if not is_metadata(marker)]
    return b"\xff\xd8" + b"".join(kept) + b"".join(tables) + encoded[scan:]


def _encode_jpeg(original: bytes, quality: int) -> bytes:
    with Image.open(io.BytesIO(original)) as image:
        target = jpeg_target_quality(getattr(image, "quantization", None), quality)
        out = io.BytesIO()
        image.save(out, "JPEG", quality=target, subsampling="keep", optimize=True, progressive=True)
        encoded = out.getvalue()
    result = _with_original_metadata(original, encoded)
    with Image.open(io.BytesIO(result)) as check:
        check.load()  # the whole image decodes
    return result


def _encode_avif(original: bytes, quality: int) -> bytes:
    with Image.open(io.BytesIO(original)) as image:
        if image.mode == "L":
            sampling = "4:0:0"
        else:
            sampling = {0: "4:4:4", 1: "4:2:2"}.get(get_sampling(image), "4:2:0")
        # The date, place and camera (EXIF), XMP and the color profile. An EXIF orientation
        # becomes AVIF's own rotation, which viewers follow.
        metadata = {key: image.info[key] for key in ("exif", "xmp", "icc_profile") if image.info.get(key)}
        out = io.BytesIO()
        image.save(
            out,
            "AVIF",
            quality=quality,
            speed=AVIF_SPEED,
            subsampling=sampling,
            max_threads=os.cpu_count() or 1,
            **metadata,
        )
        size = image.size
    result = out.getvalue()
    with Image.open(io.BytesIO(result)) as check:
        check.load()
        if check.size != size:
            raise PhotoError(
                tr(
                    "The AVIF is {avif}, but the photo is {photo}.",
                    avif=f"{check.size[0]} × {check.size[1]}",
                    photo=f"{size[0]} × {size[1]}",
                )
            )
    return result


def _run_jpegtran(jpegtran: str, original: bytes, started: Callable[[subprocess.Popen], None], low_priority: bool = False) -> bytes:
    try:
        proc = subprocess.Popen(
            [jpegtran, "-copy", "all", "-optimize", "-progressive"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=_jpegtran_env(jpegtran),
            creationflags=NO_WINDOW | priority_flags(low_priority),
        )
    except OSError as exc:
        raise PhotoError(tr("Could not start jpegtran: {error}", error=exc)) from exc
    started(proc)
    out, err = proc.communicate(original)
    if proc.returncode != 0:
        message = err.decode("utf-8", "replace").strip() or tr("jpegtran stopped with exit code {code}", code=proc.returncode)
        raise PhotoError(message)
    return out


def _png_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    if not data.startswith(_PNG_SIGNATURE):
        raise PhotoError(tr("This isn't a PNG file, whatever its name says."))
    chunks, pos = [], len(_PNG_SIGNATURE)
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos : pos + 4], "big")
        kind = data[pos + 4 : pos + 8]
        payload = data[pos + 8 : pos + 8 + length]
        if len(payload) != length or zlib.crc32(kind + payload) != int.from_bytes(data[pos + 8 + length : pos + 12 + length], "big"):
            raise PhotoError(tr("The PNG file is damaged."))
        chunks.append((kind, payload))
        pos += 12 + length
        if kind == b"IEND":
            return chunks
    raise PhotoError(tr("The PNG file is cut short."))


def _png_chunk(kind: bytes, payload: bytes) -> bytes:
    return len(payload).to_bytes(4, "big") + kind + payload + zlib.crc32(kind + payload).to_bytes(4, "big")


def _deflate(raw: bytes) -> bytes:
    packer = zlib.compressobj(9, zlib.DEFLATED, 15, 9)
    return packer.compress(raw) + packer.flush()


def _encode_png(original: bytes) -> bytes:
    """The same PNG with its image data deflated harder, or filtered and deflated anew by Pillow if
    that's smaller. Every other chunk stays as it is."""
    chunks = _png_chunks(original)
    header = next(payload for kind, payload in chunks if kind == b"IHDR")
    try:
        raw = zlib.decompress(b"".join(payload for kind, payload in chunks if kind == b"IDAT"))
    except zlib.error as exc:
        raise PhotoError(tr("The PNG file is damaged: {error}", error=exc)) from exc
    best_header, best_data, refiltered = header, _deflate(raw), False

    animated = any(kind == b"acTL" for kind, _ in chunks)
    if not animated:  # Pillow only sees an animation's first frame
        try:
            with Image.open(io.BytesIO(original)) as image:
                out = io.BytesIO()
                image.save(out, "PNG", optimize=True)
            redone = _png_chunks(out.getvalue())
            new_header = next(payload for kind, payload in redone if kind == b"IHDR")
            new_data = b"".join(payload for kind, payload in redone if kind == b"IDAT")
            # Same size, bit depth and color type: only the interlacing may differ.
            if new_header[:12] == header[:12] and len(new_data) < len(best_data):
                best_header, best_data, refiltered = new_header, new_data, True
        except (OSError, ValueError, SyntaxError, PhotoError):
            pass

    parts, wrote_data = [_PNG_SIGNATURE], False
    for kind, payload in chunks:
        if kind == b"IHDR":
            parts.append(_png_chunk(kind, best_header))
        elif kind == b"IDAT":
            if not wrote_data:
                parts.extend(_png_chunk(b"IDAT", best_data[i : i + (1 << 30)]) for i in range(0, len(best_data), 1 << 30))
                wrote_data = True
        else:
            parts.append(_png_chunk(kind, payload))
    result = b"".join(parts)
    if refiltered:  # deflating the same data again can't change a pixel; filtering anew could
        _same_pixels(original, result)
    return result


class PhotoJob:
    """Compress one photo into partial. The same interface as encode_job.EncodeJob, for the GUI.

    A photo takes seconds at most, so pausing waits for it to finish: set_paused does nothing. At low
    priority, on Windows the app itself is lowered as well, as the photo is made inside it.
    """

    def __init__(
        self, source: Path, partial: Path, settings: PhotoSettings, jpegtran: str | None, low_priority: bool = False
    ) -> None:
        self.source = source
        self.partial = partial
        self.settings = settings
        self.jpegtran = jpegtran
        self.low_priority = low_priority
        self.duration: float | None = None
        self.returncode: int | None = None
        self.cancelled = False
        self.error_text = ""
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def set_low_priority(self, low: bool) -> None:
        self.low_priority = low  # for jpegtran, if it hasn't started yet

    def set_paused(self, paused: bool) -> None:
        pass

    def run(self, on_progress: Callable[[Progress], None]) -> int:
        if self.cancelled:
            self.returncode = -1
            return self.returncode
        if self.low_priority:
            lower_this_thread()  # Pillow's threads, and jpegtran, start from this one
        try:
            data = self._compress()
            if self.cancelled:
                self.returncode = -1
                return self.returncode
            self.partial.write_bytes(data)
            self.returncode = 0
            on_progress(Progress(1.0, None, None))
        except PhotoError as exc:
            self.error_text, self.returncode = str(exc), 1
        except Image.DecompressionBombError as exc:
            self.error_text, self.returncode = tr("The photo is too big to open: {error}", error=exc), 1
        except (OSError, ValueError, SyntaxError, MemoryError) as exc:
            self.error_text, self.returncode = tr("Couldn't compress the photo: {error}", error=exc), 1
        if self.cancelled:
            self.returncode = -1
        return self.returncode

    def cancel(self) -> None:
        with self._lock:
            self.cancelled = True
            if self._proc is not None and self._proc.poll() is None:
                self._proc.kill()

    def _started(self, proc: subprocess.Popen) -> None:
        with self._lock:
            self._proc = proc
            if self.cancelled:
                proc.kill()

    def _compress(self) -> bytes:
        original = self.source.read_bytes()
        media, settings = media_of(self.source), self.settings
        if media == "png":
            return _encode_png(original)
        if settings.format == "avif":
            return _encode_avif(original, settings.avif_quality)
        if settings.format == LOSSLESS:
            if not self.jpegtran:
                raise PhotoError(tr("Lossless JPEG needs jpegtran, which this copy of the app doesn't have."))
            result = _run_jpegtran(self.jpegtran, original, self._started, self.low_priority)
            if not self.cancelled:
                _same_pixels(original, result)
            return result
        return _encode_jpeg(original, settings.jpeg_quality)
