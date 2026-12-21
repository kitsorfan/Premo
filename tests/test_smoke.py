"""End-to-end checks: the command-line tool shrinks a real clip, and the desktop app starts.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import compress_mp4  # noqa: E402
from encode_job import probe  # noqa: E402

FFMPEG = compress_mp4.resolve_ffmpeg_binary()


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A 2-second 320x240 AVI with sound, encoded loosely so there is plenty to save."""
    path = tmp_path_factory.mktemp("input") / "sample clip.avi"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-c:v", "mpeg4", "-q:v", "2", "-c:a", "pcm_s16le",
            str(path),
        ],
        check=True,
    )
    return path


@pytest.mark.parametrize("container", ["mp4", "mkv"])
def test_cli_makes_a_smaller_hevc_copy(clip: Path, tmp_path: Path, container: str) -> None:
    output = tmp_path / f"out.{container}"
    subprocess.run(
        [sys.executable, str(ROOT / "compress_mp4.py"), str(clip), "-o", str(output), "--container", container],
        check=True,
    )

    info = probe(FFMPEG, output)
    assert info.codec == "hevc"
    assert (info.width, info.height) == (320, 240)
    assert info.duration == pytest.approx(2.0, abs=0.2)
    assert output.stat().st_size < clip.stat().st_size


def test_cli_takes_greek_and_french_names_with_its_output_in_a_file(clip: Path, tmp_path: Path) -> None:
    folder = tmp_path / "Διακοπές été"
    folder.mkdir()
    named = folder / "Αθήνα, à Noël.avi"
    named.write_bytes(clip.read_bytes())
    output = folder / "Αθήνα, à Noël.mp4"
    # Western Windows' own code page, which has the French letters but not the Greek ones.
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    result = subprocess.run(
        [sys.executable, str(ROOT / "compress_mp4.py"), str(named), "-o", str(output)],
        capture_output=True,
        env=env,
    )

    assert result.returncode == 0, result.stderr.decode("cp1252", "replace")
    assert probe(FFMPEG, output).codec == "hevc"
    log = result.stdout.decode("cp1252")
    assert "\\u0391\\u03b8\\u03ae\\u03bd\\u03b1, à Noël.mp4" in log
    assert "Successful: 1/1" in log


@pytest.mark.parametrize("container", ["mp4", "mkv"])
def test_cli_keeps_the_recording_date_and_place(tmp_path: Path, container: str) -> None:
    phone_video = tmp_path / "phone.mkv"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=1",
            "-c:v", "libx264",
            "-metadata", "creation_time=2019-07-01T10:00:00Z",
            "-metadata", "com.apple.quicktime.location.ISO6709=+37.9838+023.7275+050.000/",
            str(phone_video),
        ],
        check=True,
    )
    output = tmp_path / f"out.{container}"
    subprocess.run(
        [sys.executable, str(ROOT / "compress_mp4.py"), str(phone_video), "-o", str(output), "--container", container],
        check=True,
    )

    banner = subprocess.run([FFMPEG, "-hide_banner", "-i", str(output)], capture_output=True, encoding="utf-8").stderr.lower()
    assert "2019-07-01t10:00:00" in banner
    assert "+37.9838+023.7275+050.000/" in banner


CAMCORDER_CLIPS = {
    # name: how to make an interlaced clip like the camera's
    "tape.dv": ["-target", "ntsc-dv"],  # MiniDV: 4:1:1 colour
    "VTS_01_1.VOB": ["-target", "pal-dvd", "-flags", "+ilme+ildct"],
    "MOV001.MOD": ["-c:v", "mpeg2video", "-flags", "+ilme+ildct", "-c:a", "mp2", "-f", "vob"],
    "MOV002.TOD": ["-c:v", "mpeg2video", "-flags", "+ilme+ildct", "-c:a", "ac3", "-f", "mpegts"],
}


@pytest.mark.parametrize("name", CAMCORDER_CLIPS)
def test_cli_makes_progressive_4_2_0_video_from_camcorder_formats(tmp_path: Path, name: str) -> None:
    size = "720x480" if name.endswith(".dv") else "720x576"
    clip = tmp_path / name
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=50:duration=1",
            "-f", "lavfi", "-i", "sine=duration=1:sample_rate=48000",
            "-vf", "interlace=scan=bff", *CAMCORDER_CLIPS[name], str(clip),
        ],
        check=True,
    )
    output = tmp_path / "out.mp4"
    subprocess.run(
        [sys.executable, str(ROOT / "compress_mp4.py"), str(clip), "-o", str(output), "--container", "mp4"],
        check=True,
    )

    video = re.search(r"Video: .*", subprocess.run([FFMPEG, "-hide_banner", "-i", str(output)], capture_output=True, encoding="utf-8").stderr)
    assert video is not None
    assert "hevc (Main)" in video[0]  # not Rext, which many players can't decode
    assert "yuv420p" in video[0] and "progressive" in video[0]


def test_desktop_app_starts() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "video_compressor_app.py"), "--self-test"],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "window OK" in result.stdout
