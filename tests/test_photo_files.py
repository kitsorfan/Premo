"""Compressing photos: what's kept, what's left alone, and that lossless means the same pixels.

Run with:  python -m pytest
"""

from __future__ import annotations

import io
import sys
import zlib
from pathlib import Path

import pytest
from PIL import Image, ImageCms, ImageDraw, ImageFilter, PngImagePlugin

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import photo_files  # noqa: E402
from photo_files import PhotoJob, PhotoSettings, jpeg_extra_bytes, jpeg_target_quality, unsuitable  # noqa: E402

JPEGTRAN = photo_files.find_jpegtran() if photo_files.jpegtran_works(photo_files.find_jpegtran()) else None
needs_jpegtran = pytest.mark.skipif(JPEGTRAN is None, reason="no jpegtran: run  python build.py --fetch-jpegtran")

XMP = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF/></x:xmpmeta>'
IPTC = b"Photoshop 3.0\x008BIM\x04\x04\x00\x00\x00\x00\x00\x0b\x1c\x02\x78\x00\x05Beach"  # a caption


def scene(width: int = 480, height: int = 320) -> Image.Image:
    """Something like a photo: shapes, gradients and grain, which compress like the real thing."""
    image = Image.merge(
        "RGB",
        [
            Image.linear_gradient("L").resize((width, height)),
            Image.radial_gradient("L").resize((width, height)),
            Image.effect_noise((width, height), 40),
        ],
    )
    draw = ImageDraw.Draw(image)
    for i in range(12):
        draw.ellipse((i * 37 % width, i * 23 % height, i * 37 % width + 60, i * 23 % height + 40), fill=(200, 40 + i * 15, 90))
    return image.filter(ImageFilter.GaussianBlur(0.6))


def phone_jpeg(path: Path, quality: int = 95, orientation: int = 6, image: Image.Image | None = None) -> Path:
    """A JPEG as a phone saves it, with the metadata a photo library cares about."""
    exif = Image.Exif()
    exif[0x0112] = orientation
    exif[0x010F] = "TestCam"
    exif[0x0132] = "2019:07:14 10:00:00"
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    out = io.BytesIO()
    (image or scene()).save(out, "JPEG", quality=quality, exif=exif.tobytes(), icc_profile=icc, comment=b"holiday")
    data = out.getvalue()
    # Add XMP and an IPTC caption, as photo apps write them, after the EXIF.
    xmp = b"http://ns.adobe.com/xap/1.0/\x00" + XMP
    extra = b"\xff\xe1" + (len(xmp) + 2).to_bytes(2, "big") + xmp + b"\xff\xed" + (len(IPTC) + 2).to_bytes(2, "big") + IPTC
    segments, _ = photo_files._jpeg_segments(data)
    exif_end = 2 + sum(len(segment) for _, segment in segments[: next(i for i, (m, _) in enumerate(segments) if m == 0xE1) + 1])
    path.write_bytes(data[:exif_end] + extra + data[exif_end:])
    return path


def metadata_segments(data: bytes) -> list[bytes]:
    segments, _ = photo_files._jpeg_segments(data)
    return [segment for marker, segment in segments if 0xE0 <= marker <= 0xEF and marker != 0xEE or marker == 0xFE]


def compress(source: Path, settings: PhotoSettings, jpegtran: str | None = None) -> Path:
    partial = source.with_name(f"{source.stem}.compressing.{photo_files.output_extension(photo_files.media_of(source), settings.format)}")
    job = PhotoJob(source, partial, settings, jpegtran)
    assert job.run(lambda progress: None) == 0, job.error_text
    return partial


BALANCED = PhotoSettings("jpeg", 85, 70)


# ---------------------------------------------------------------- what a JPEG holds


def test_a_plain_jpeg_has_nothing_after_its_image(tmp_path: Path) -> None:
    assert jpeg_extra_bytes(phone_jpeg(tmp_path / "a.jpg").read_bytes()) == 0
    progressive = io.BytesIO()
    scene().save(progressive, "JPEG", progressive=True, optimize=True)
    assert jpeg_extra_bytes(progressive.getvalue()) == 0


def test_a_motion_photo_is_left_alone(tmp_path: Path) -> None:
    photo = phone_jpeg(tmp_path / "MVIMG_0001.jpg")
    photo.write_bytes(photo.read_bytes() + b"\x00\x00\x00\x18ftypmp42" + bytes(range(256)) * 40)

    assert jpeg_extra_bytes(photo.read_bytes()) > 10_000
    reason = unsuitable(photo, "jpeg")
    assert reason is not None and reason.extras
    assert unsuitable(photo, "lossless") is not None


def test_padding_after_the_image_is_not_something_more(tmp_path: Path) -> None:
    photo = phone_jpeg(tmp_path / "a.jpg")
    photo.write_bytes(photo.read_bytes() + b"\x00" * 300)
    assert jpeg_extra_bytes(photo.read_bytes()) == 0
    assert unsuitable(photo, "jpeg") is None


def test_cmyk_photos_cannot_become_avif(tmp_path: Path) -> None:
    photo = tmp_path / "print.jpg"
    scene().convert("CMYK").save(photo, quality=90)
    reason = unsuitable(photo, "avif")
    assert reason is not None and not reason.extras
    assert unsuitable(photo, "jpeg") is None


# ---------------------------------------------------------------- JPEG quality


@pytest.mark.parametrize(
    ("source_quality", "level", "expected"),
    [
        (95, 85, 85),  # steps three times the photo's own: fine as it is
        (92, 85, 80),  # about twice the photo's own: a little coarser, which is smaller and better
        (95, 90, 87),  # twice: coarser, as above
        (92, 90, "keep"),  # hardly coarser than the photo's own: keep its own
        (75, 85, "keep"),  # never finer than the photo's own, which would only make it bigger
    ],
)
def test_the_jpeg_quality_follows_the_photos_own(source_quality: int, level: int, expected) -> None:
    out = io.BytesIO()
    scene(64, 64).save(out, "JPEG", quality=source_quality)
    assert jpeg_target_quality(Image.open(out).quantization, level) == expected


# ---------------------------------------------------------------- compressing


def test_a_jpeg_keeps_every_bit_of_metadata(tmp_path: Path) -> None:
    original = phone_jpeg(tmp_path / "IMG_0001.jpg")

    copy = compress(original, BALANCED)

    assert copy.stat().st_size < original.stat().st_size * 0.7
    assert metadata_segments(copy.read_bytes()) == metadata_segments(original.read_bytes())
    with Image.open(copy) as image:
        assert image.size == (480, 320)
        assert image.getexif()[0x0112] == 6  # still turned as the camera said
        assert image.info["comment"] == b"holiday"


def test_an_avif_keeps_the_date_camera_and_turn(tmp_path: Path) -> None:
    original = phone_jpeg(tmp_path / "IMG_0001.jpg")

    copy = compress(original, PhotoSettings("avif", 85, 70))

    assert copy.suffix == ".avif"
    assert copy.stat().st_size < original.stat().st_size * 0.6
    with Image.open(copy) as image:
        exif = image.getexif()
        assert image.format == "AVIF"
        assert (exif[0x010F], exif[0x0132]) == ("TestCam", "2019:07:14 10:00:00")
        assert exif[0x0112] == 6  # stored as AVIF's own rotation, which viewers follow
        assert image.info.get("icc_profile")


def test_a_grayscale_photo_becomes_avif(tmp_path: Path) -> None:
    original = tmp_path / "bw.jpg"
    scene().convert("L").save(original, quality=95)
    with Image.open(compress(original, PhotoSettings("avif", 85, 70))) as image:
        assert image.size == (480, 320)


@needs_jpegtran
def test_a_lossless_jpeg_has_the_same_pixels_and_metadata(tmp_path: Path) -> None:
    original = phone_jpeg(tmp_path / "IMG_0001.jpg")

    copy = compress(original, PhotoSettings("lossless", 85, 70), JPEGTRAN)

    assert copy.stat().st_size < original.stat().st_size
    assert photo_files._pixels(copy) == photo_files._pixels(original)
    assert metadata_segments(copy.read_bytes()) == metadata_segments(original.read_bytes())


def test_lossless_jpeg_without_jpegtran_says_so(tmp_path: Path) -> None:
    original = phone_jpeg(tmp_path / "IMG_0001.jpg")
    job = PhotoJob(original, tmp_path / "out.jpg", PhotoSettings("lossless", 85, 70), None)
    assert job.run(lambda progress: None) == 1
    assert "jpegtran" in job.error_text


def png_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    return [(kind, payload) for kind, payload in photo_files._png_chunks(data) if kind not in (b"IDAT", b"IHDR")]


def test_a_png_keeps_its_pixels_and_every_chunk(tmp_path: Path) -> None:
    original = tmp_path / "Screenshot.png"
    info = PngImagePlugin.PngInfo()
    info.add_text("Software", "Snipping Tool")
    info.add_itxt("Title", "Ημερολόγιο")
    scene().save(original, pnginfo=info, compress_level=1, dpi=(144, 144))
    data = bytearray(original.read_bytes())
    gama = b"\x00\x00\x00\x04gAMA" + (45455).to_bytes(4, "big")
    gama += zlib.crc32(gama[4:]).to_bytes(4, "big")
    original.write_bytes(bytes(data[:33]) + gama + bytes(data[33:]))  # right after IHDR; Pillow can't write it

    copy = compress(original, BALANCED)

    assert copy.stat().st_size < original.stat().st_size * 0.9
    assert photo_files._pixels(copy) == photo_files._pixels(original)
    assert png_chunks(copy.read_bytes()) == png_chunks(original.read_bytes())


@pytest.mark.parametrize("mode", ["P", "RGBA", "LA", "1", "I;16"])
def test_pngs_of_every_kind_keep_their_pixels(tmp_path: Path, mode: str) -> None:
    original = tmp_path / f"{mode.replace(';', '')}.png"
    image = scene(120, 80)
    image = image.convert("RGBA") if mode in ("RGBA", "LA") else image
    image.convert(mode).save(original, compress_level=0)

    copy = compress(original, BALANCED)

    assert photo_files._pixels(copy) == photo_files._pixels(original)


def test_a_16_bit_color_png_keeps_its_16_bits(tmp_path: Path) -> None:
    """Pillow can only read such PNGs as 8 bits, so only their data is deflated anew."""
    width, height = 40, 30
    rows = b"".join(b"\x00" + bytes((x * 7 + y) % 256 for x in range(width * 6)) for y in range(height))
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return len(payload).to_bytes(4, "big") + kind + payload + zlib.crc32(kind + payload).to_bytes(4, "big")

    header = width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes([16, 2, 0, 0, 0])
    original = tmp_path / "deep.png"
    original.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 0)) + chunk(b"IEND", b"")
    )

    copy = compress(original, BALANCED)

    chunks = photo_files._png_chunks(copy.read_bytes())
    assert chunks[0] == (b"IHDR", header)
    assert zlib.decompress(b"".join(p for k, p in chunks if k == b"IDAT")) == rows
    assert copy.stat().st_size < original.stat().st_size


def test_a_damaged_photo_fails_and_says_why(tmp_path: Path) -> None:
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(phone_jpeg(tmp_path / "a.jpg").read_bytes()[:3000])
    job = PhotoJob(broken, tmp_path / "out.jpg", BALANCED, None)
    assert job.run(lambda progress: None) == 1
    assert job.error_text
    assert not (tmp_path / "out.jpg").exists()


def test_a_photo_is_probed_as_it_displays(tmp_path: Path) -> None:
    info = photo_files.probe_photo(phone_jpeg(tmp_path / "a.jpg", orientation=6))
    assert (info.codec, info.width, info.height) == ("jpeg", 320, 480)
    assert photo_files.probe_photo(tmp_path / "missing.jpg").codec is None
