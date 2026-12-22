"""Run ffmpeg for the GUI: read media info, find the graphics cards' encoders, encode with live
progress, at low priority if asked, and pause and resume an encode.

Nothing here depends on Qt, so it can be reused or tested on its own.
"""

from __future__ import annotations

import ctypes
import os
import re
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import compress_mp4
from compress_mp4 import HardwareEncoder
from translations import tr

# Keep every ffmpeg call from flashing a console window when running as the windowed exe.
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

# Low priority: the programs in use get the processor first, and with nothing else to do, compressing
# still takes all of it. Windows' "below normal" class, as HandBrake uses, or a nice value of 10.
_BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
_NORMAL_PRIORITY_CLASS = 0x00000020
_PROCESS_SET_INFORMATION = 0x0200
_PROCESS_SUSPEND_RESUME = 0x0800
LOW_NICE = 10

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
    if not compress_mp4.nvenc_works(ffmpeg):
        return NvencSupport()
    return NvencSupport(
        hevc=True,
        av1=compress_mp4.nvenc_works(ffmpeg, "av1"),
        uhq=compress_mp4.encoder_runs(ffmpeg, ["-c:v", "hevc_nvenc", "-profile:v", "main10", "-pix_fmt", "p010le", "-tune", "uhq"]),
    )


@dataclass(frozen=True)
class GpuEncoders:
    """The graphics cards' encoders that work on this PC: NVIDIA's, and Intel's or AMD's for H.265."""

    nvenc: NvencSupport = NvencSupport()
    hardware: tuple[HardwareEncoder, ...] = ()  # in the order of compress_mp4.HARDWARE_APIS

    def find(self, api: str) -> HardwareEncoder | None:
        """How the card encodes through api ("qsv", "amf" or "vaapi"), if one does."""
        return next((hardware for hardware in self.hardware if hardware.api == api), None)

    @property
    def any(self) -> bool:
        return self.nvenc.hevc or bool(self.hardware)


def detect_gpus(ffmpeg: str) -> GpuEncoders:
    """Try each encoder this system can have on a tiny frame: NVIDIA's, then Intel's and AMD's."""
    found = (compress_mp4.find_hardware_encoder(ffmpeg, api) for api in compress_mp4.HARDWARE_APIS)
    return GpuEncoders(detect_nvenc(ffmpeg), tuple(hardware for hardware in found if hardware is not None))


# ---------------------------------------------------------------- priority, and pausing


def priority_flags(low: bool) -> int:
    """creationflags for a program started at low priority, or at normal priority, on Windows.

    Normal is said outright: a program started by one at low priority would take that on.
    """
    if sys.platform != "win32":
        return 0
    return _BELOW_NORMAL_PRIORITY_CLASS if low else _NORMAL_PRIORITY_CLASS


def lower_this_thread() -> None:
    """On Linux, put the thread that calls this at low priority, and so the programs and threads it starts.

    A nice value belongs to each thread on Linux, and only root can raise one again: call this on a
    thread that ends with its file.
    """
    if sys.platform.startswith("linux"):
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), LOW_NICE)
        except OSError:
            pass


_win32_api = None


def _win32():
    """kernel32's and ntdll's few functions used here, with their real types: handles are 64-bit."""
    global _win32_api
    if _win32_api is None:
        from ctypes import wintypes

        kernel32, ntdll = ctypes.WinDLL("kernel32"), ctypes.WinDLL("ntdll")
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel32.SetPriorityClass.restype = wintypes.BOOL
        kernel32.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        for name in ("NtSuspendProcess", "NtResumeProcess"):
            getattr(ntdll, name).restype = ctypes.c_long  # NTSTATUS: 0 for success
            getattr(ntdll, name).argtypes = (wintypes.HANDLE,)
        _win32_api = kernel32, ntdll
    return _win32_api


def set_priority(pid: int, low: bool) -> bool:
    """Put a running program, every thread of it, at low priority, or back at normal.

    Linux only lets root raise a priority again: a program that was lowered stays low there, and the
    next one starts at the priority asked for. Returns whether it worked.
    """
    if sys.platform == "win32":
        kernel32, _ = _win32()
        handle = kernel32.OpenProcess(_PROCESS_SET_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            return bool(kernel32.SetPriorityClass(handle, priority_flags(low)))
        finally:
            kernel32.CloseHandle(handle)
    try:
        threads = [int(tid) for tid in os.listdir(f"/proc/{pid}/task")]
    except OSError:
        threads = [pid]
    done = True
    for tid in threads:
        try:
            if os.getpriority(os.PRIO_PROCESS, tid) != (LOW_NICE if low else 0):
                os.setpriority(os.PRIO_PROCESS, tid, LOW_NICE if low else 0)
        except OSError:
            done = False
    return done


def pause_process(pid: int, paused: bool) -> bool:
    """Stop a running program where it is, or let it go on. Returns whether it worked."""
    if sys.platform == "win32":
        kernel32, ntdll = _win32()
        handle = kernel32.OpenProcess(_PROCESS_SUSPEND_RESUME, False, pid)
        if not handle:
            return False
        try:  # NtSuspendProcess holds every thread, as Task Manager's "Suspend" does
            return (ntdll.NtSuspendProcess if paused else ntdll.NtResumeProcess)(handle) == 0
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, signal.SIGSTOP if paused else signal.SIGCONT)
    except OSError:
        return False
    return True


class EncodeJob:
    """One ffmpeg run built with compress_mp4.build_ffmpeg_cmd(..., progress=True).

    low_priority, and pausing, can change while it runs: see set_low_priority and set_paused.
    """

    def __init__(self, cmd: list[str], duration: float | None = None, low_priority: bool = False) -> None:
        self.cmd = cmd
        self.duration = duration
        self.low_priority = low_priority
        self.paused = False
        self.returncode: int | None = None
        self.cancelled = False
        self._stderr_tail: deque[str] = deque(maxlen=25)
        self._proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()
        # (when, seconds of video done) at the first progress report and the last: see speed
        self._first: tuple[float, float] | None = None
        self._last: tuple[float, float] | None = None

    @property
    def error_text(self) -> str:
        return "\n".join(self._stderr_tail).strip()

    @property
    def speed(self) -> float | None:
        """Seconds of video encoded per second, from the first progress report on: ffmpeg starting,
        and seeking to a sample's start, left out."""
        if self._first is None or self._last is None:
            return None
        elapsed, done = self._last[0] - self._first[0], self._last[1] - self._first[1]
        return done / elapsed if elapsed > 0.2 and done > 0 else None

    def run(self, on_progress: Callable[[Progress], None]) -> int:
        """Encode, calling on_progress about twice a second. Blocks until ffmpeg exits."""
        with self._lock:
            if self.cancelled:
                self.returncode = -1
                return self.returncode
            if self.low_priority:
                lower_this_thread()
            try:
                self._proc = subprocess.Popen(
                    self.cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=NO_WINDOW | priority_flags(self.low_priority),
                )
            except OSError as exc:
                self._stderr_tail.append(tr("Could not start ffmpeg: {error}", error=exc))
                self.returncode = -1
                return self.returncode
            if self.paused:  # paused while it was being started
                pause_process(self._proc.pid, True)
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
                self._proc.kill()  # a paused one too

    def set_low_priority(self, low: bool) -> None:
        with self._lock:
            self.low_priority = low
            if self._proc is not None and self._proc.poll() is None:
                set_priority(self._proc.pid, low)

    def set_paused(self, paused: bool) -> None:
        """Hold ffmpeg where it is, or let it go on: nothing is lost in between."""
        with self._lock:
            if paused == self.paused:
                return
            self.paused = paused
            if self._proc is not None and self._proc.poll() is None:
                pause_process(self._proc.pid, paused)
            if not paused:
                self._first = None  # time spent paused isn't encoding time: see speed

    def _read_stderr(self, proc: subprocess.Popen[str]) -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            if line.strip():
                self._stderr_tail.append(line.rstrip())

    def _progress_from(self, fields: dict[str, str]) -> Progress:
        fraction = None
        seconds = _out_seconds(fields)
        if seconds is not None:
            report = (time.monotonic(), seconds)
            self._last = report
            if self._first is None:
                self._first = report
        if fields.get("progress") == "end":
            fraction = 1.0
        elif self.duration:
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
