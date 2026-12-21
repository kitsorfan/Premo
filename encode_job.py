"""Run ffmpeg for the GUI: read media info, check the GPU encoder, encode with live progress.

Nothing here depends on Qt, so it can be reused or tested on its own.
"""

from __future__ import annotations

import re
import subprocess
import sys
import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from translations import tr

# Keep every ffmpeg call from flashing a console window when running as the windowed exe.
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")
_VIDEO_RE = re.compile(r"Stream #[^\n]*?: Video: (\w+)[^\n]*?[ ,](\d{2,5})x(\d{2,5})[ ,\[]")
_ROTATION_RE = re.compile(r"rotation of (-?\d+(?:\.\d+)?) degrees")


@dataclass(frozen=True)
class MediaInfo:
    duration: float | None  # seconds
    codec: str | None
    width: int | None  # as displayed, i.e. after any phone rotation
    height: int | None


@dataclass(frozen=True)
class Progress:
    fraction: float | None  # 0..1, or None while the duration is unknown
    speed: float | None  # encoding speed as a multiple of real time
    fps: float | None


def probe(ffmpeg: str, path: Path) -> MediaInfo:
    """Read duration, codec and resolution from ffmpeg's banner (imageio-ffmpeg ships no ffprobe)."""
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=NO_WINDOW,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return MediaInfo(None, None, None, None)

    text = proc.stderr
    duration = None
    if match := _DURATION_RE.search(text):
        hours, minutes, seconds = match.groups()
        duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)

    codec = width = height = None
    if match := _VIDEO_RE.search(text):
        codec, width, height = match.group(1), int(match.group(2)), int(match.group(3))
        rotation = _ROTATION_RE.search(text)
        if rotation and abs(round(float(rotation.group(1)))) % 180 == 90:
            width, height = height, width
    return MediaInfo(duration, codec, width, height)


@dataclass(frozen=True)
class NvencSupport:
    """What the NVIDIA encoder can actually do on this PC: all False without a suitable GPU."""

    hevc: bool = False
    av1: bool = False  # RTX 40 series and newer
    uhq: bool = False  # the "ultra high quality" tune: same quality in about 25% less space


def detect_nvenc(ffmpeg: str) -> NvencSupport:
    """Test-encode one tiny 10-bit frame per feature; ffmpeg being built with NVENC proves nothing."""

    def works(*encoder_args: str) -> bool:
        cmd = [
            ffmpeg, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.2",
            "-frames:v", "1", *encoder_args, "-pix_fmt", "p010le", "-f", "null", "-",
        ]
        try:
            return subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, timeout=30).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    if not works("-c:v", "hevc_nvenc", "-profile:v", "main10"):
        return NvencSupport()
    return NvencSupport(
        hevc=True,
        av1=works("-c:v", "av1_nvenc"),
        uhq=works("-c:v", "hevc_nvenc", "-profile:v", "main10", "-tune", "uhq"),
    )


class EncodeJob:
    """One ffmpeg run built with compress_mp4.build_ffmpeg_cmd(..., progress=True)."""

    def __init__(self, cmd: list[str], duration: float | None = None) -> None:
        self.cmd = cmd
        self.duration = duration
        self.returncode: int | None = None
        self.cancelled = False
        self._stderr_tail: deque[str] = deque(maxlen=25)
        self._proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()

    @property
    def error_text(self) -> str:
        return "\n".join(self._stderr_tail).strip()

    def run(self, on_progress: Callable[[Progress], None]) -> int:
        """Encode, calling on_progress about twice a second. Blocks until ffmpeg exits."""
        with self._lock:
            if self.cancelled:
                self.returncode = -1
                return self.returncode
            try:
                self._proc = subprocess.Popen(
                    self.cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=NO_WINDOW,
                )
            except OSError as exc:
                self._stderr_tail.append(tr("Could not start ffmpeg: {error}", error=exc))
                self.returncode = -1
                return self.returncode
        proc = self._proc

        # Drain stderr on its own thread so a chatty ffmpeg can never block on a full pipe.
        stderr_reader = threading.Thread(target=self._read_stderr, args=(proc,), daemon=True)
        stderr_reader.start()

        fields: dict[str, str] = {}
        assert proc.stdout is not None
        for line in proc.stdout:
            key, _, value = line.strip().partition("=")
            fields[key] = value
            if key == "progress":  # ffmpeg ends every progress block with this key
                on_progress(self._progress_from(fields))

        self.returncode = proc.wait()
        stderr_reader.join(timeout=5)
        return self.returncode

    def cancel(self) -> None:
        with self._lock:
            self.cancelled = True
            if self._proc is not None and self._proc.poll() is None:
                self._proc.kill()

    def _read_stderr(self, proc: subprocess.Popen[str]) -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            if line.strip():
                self._stderr_tail.append(line.rstrip())

    def _progress_from(self, fields: dict[str, str]) -> Progress:
        fraction = None
        if fields.get("progress") == "end":
            fraction = 1.0
        elif self.duration:
            seconds = _out_seconds(fields)
            if seconds is not None:
                fraction = min(max(seconds / self.duration, 0.0), 1.0)
        return Progress(fraction, _to_float(fields.get("speed", "").rstrip("x")), _to_float(fields.get("fps")))


def _out_seconds(fields: dict[str, str]) -> float | None:
    micros = _to_float(fields.get("out_time_us"))
    if micros is not None:
        return micros / 1_000_000
    hms = fields.get("out_time", "")
    parts = hms.split(":")
    if len(parts) == 3:
        try:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        except ValueError:
            return None
    return None


def _to_float(value: str | None) -> float | None:
    try:
        return float(value) if value else None
    except ValueError:
        return None
