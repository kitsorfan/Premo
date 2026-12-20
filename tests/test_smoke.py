"""End-to-end checks: the command-line tool shrinks a real clip, and the desktop app starts.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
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

    banner = subprocess.run([FFMPEG, "-hide_banner", "-i", str(output)], capture_output=True, text=True).stderr.lower()
    assert "2019-07-01t10:00:00" in banner
    assert "+37.9838+023.7275+050.000/" in banner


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
