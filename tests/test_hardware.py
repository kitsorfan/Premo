"""Intel and AMD graphics cards, and running an encode at low priority, paused and resumed.

The ffmpeg commands are checked everywhere; the cards themselves only where there's one that encodes.

Run with:  python -m pytest
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import compress_mp4  # noqa: E402
import encode_job  # noqa: E402
from compress_mp4 import HardwareEncoder, build_ffmpeg_cmd  # noqa: E402
from encode_job import EncodeJob, probe  # noqa: E402

FFMPEG = compress_mp4.resolve_ffmpeg_binary()


def command(encoder: str, hardware: HardwareEncoder | None = None, **options) -> list[str]:
    return build_ffmpeg_cmd(
        ffmpeg_bin=FFMPEG,
        input_path=Path("in.mov"),
        output_path=Path("out.mp4"),
        overwrite=True,
        video_encoder=encoder,
        cpu_preset="medium",
        crf=25,
        nvenc_preset="p5",
        nvenc_cq=30,
        audio_bitrate="160k",
        keep_surround=False,
        container="mp4",
        hardware=hardware,
        **options,
    )


def after(cmd: list[str], option: str) -> str:
    return cmd[cmd.index(option) + 1]


# ---------------------------------------------------------------- the commands


def test_intel_quick_sync_encodes_at_its_own_quality_and_speed_in_10_bit() -> None:
    cmd = command("hevc_qsv", HardwareEncoder("qsv"), hw_quality=19, hw_preset="veryslow")

    assert after(cmd, "-c:v") == "hevc_qsv"
    assert after(cmd, "-global_quality") == "19"
    assert after(cmd, "-preset") == "veryslow"
    assert after(cmd, "-pix_fmt") == "p010le"
    assert after(cmd, "-profile:v") == "main10"
    assert after(cmd, "-tag:v") == "hvc1"  # Apple devices play it
    assert "-hwaccel" not in cmd and "-cq:v" not in cmd


def test_an_older_card_makes_8_bit_and_the_default_quality_is_balanced() -> None:
    cmd = command("hevc_qsv", HardwareEncoder("qsv", ten_bit=False))

    assert after(cmd, "-pix_fmt") == "nv12"
    assert after(cmd, "-profile:v") == "main"
    assert after(cmd, "-global_quality") == str(compress_mp4.DEFAULT_HW_QUALITY["icq"])


def test_amd_encodes_at_a_constant_qp() -> None:
    cmd = command("hevc_amf", HardwareEncoder("amf"), hw_quality=27, hw_preset="quality")

    assert after(cmd, "-usage") == "transcoding"
    assert after(cmd, "-quality") == "quality"
    assert after(cmd, "-rc") == "cqp"
    assert after(cmd, "-qp_i") == after(cmd, "-qp_p") == "27"
    assert after(cmd, "-pix_fmt") == "p010le"


@pytest.mark.parametrize(
    ("hardware", "rate"),
    [
        (HardwareEncoder("vaapi", device="/dev/dri/renderD128"), ["-rc_mode", "ICQ", "-global_quality", "21"]),
        (HardwareEncoder("vaapi", device="/dev/dri/renderD128", icq=False), ["-rc_mode", "CQP", "-qp", "29"]),
    ],
)
def test_va_api_uploads_the_frames_to_the_card_it_found(hardware: HardwareEncoder, rate: list[str]) -> None:
    cmd = command("hevc_vaapi", hardware)

    assert cmd.index("-vaapi_device") < cmd.index("-i")
    assert after(cmd, "-vaapi_device") == "/dev/dri/renderD128"
    assert after(cmd, "-vf").endswith(",format=p010,hwupload")  # after deinterlacing, which runs on the CPU
    assert " ".join(rate) in " ".join(cmd)
    assert "-pix_fmt" not in cmd  # the frames are on the card in p010 already


def test_intel_va_api_cards_that_only_have_a_low_power_mode_get_it() -> None:
    cmd = command("hevc_vaapi", HardwareEncoder("vaapi", device="/dev/dri/renderD128", low_power=True))

    assert after(cmd, "-low_power") == "1"


def test_a_cards_encoder_needs_to_be_told_how_the_card_encodes() -> None:
    with pytest.raises(AssertionError):
        command("hevc_qsv")


def test_a_sample_is_cut_frame_for_frame() -> None:
    cmd = command("libx265", start=12.5, seconds=6)

    assert cmd.index("-ss") < cmd.index("-i") < cmd.index("-t")
    assert after(cmd, "-ss") == "12.500"
    assert after(cmd, "-t") == "6.000"
    assert after(cmd, "-fps_mode") == "passthrough"


def test_the_whole_video_has_no_cut() -> None:
    cmd = command("libx265")

    assert "-ss" not in cmd and "-t" not in cmd


# ---------------------------------------------------------------- choosing the card


@pytest.fixture
def cards(monkeypatch: pytest.MonkeyPatch):
    """Pretend these cards are here: "nvenc", and any of the HARDWARE_ENCODERS' APIs."""
    found: set[str] = set()
    monkeypatch.setattr(compress_mp4, "nvenc_works", lambda ffmpeg, codec="hevc": "nvenc" in found)
    monkeypatch.setattr(compress_mp4, "encoder_available", lambda ffmpeg, name: True)
    monkeypatch.setattr(
        compress_mp4, "find_hardware_encoder", lambda ffmpeg, api: HardwareEncoder(api) if api in found else None
    )
    return found


def test_automatic_takes_nvidia_first(cards: set[str]) -> None:
    cards.update({"nvenc", *compress_mp4.HARDWARE_APIS})

    assert compress_mp4.choose_video_encoder(FFMPEG, "auto") == ("hevc_nvenc", None)


def test_automatic_takes_intel_or_amd_without_nvidia(cards: set[str]) -> None:
    api = compress_mp4.HARDWARE_APIS[-1]
    cards.add(api)

    assert compress_mp4.choose_video_encoder(FFMPEG, "auto") == (compress_mp4.HARDWARE_ENCODERS[api], HardwareEncoder(api))


def test_automatic_takes_the_cpu_without_a_card_that_encodes(cards: set[str]) -> None:
    assert compress_mp4.choose_video_encoder(FFMPEG, "auto") == ("libx265", None)


def test_a_card_asked_for_that_is_not_here_is_an_error(cards: set[str]) -> None:
    with pytest.raises(SystemExit):
        compress_mp4.choose_video_encoder(FFMPEG, "qsv")


def test_av1_is_only_for_nvidia(cards: set[str]) -> None:
    cards.update({"nvenc", "qsv"})

    with pytest.raises(SystemExit):
        compress_mp4.choose_video_encoder(FFMPEG, "qsv", "av1")
    assert compress_mp4.choose_video_encoder(FFMPEG, "auto", "av1") == ("av1_nvenc", None)


# ---------------------------------------------------------------- the cards themselves


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("input") / "clip.mp4"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=3",
            "-c:v", "libx264", "-crf", "12", str(path),
        ],
        check=True,
    )
    return path


@pytest.mark.parametrize("api", compress_mp4.HARDWARE_APIS)
def test_a_card_found_here_makes_h265(clip: Path, tmp_path: Path, api: str) -> None:
    hardware = compress_mp4.find_hardware_encoder(FFMPEG, api)
    if hardware is None:
        pytest.skip(f"no graphics card here encodes H.265 through {api}")
    output = tmp_path / "out.mp4"
    cmd = command(hardware.encoder, hardware)
    cmd[cmd.index("-i") + 1] = str(clip)
    cmd[-1] = str(output)
    subprocess.run(cmd, check=True, capture_output=True)

    info = probe(FFMPEG, output)
    assert info.codec == "hevc"
    assert (info.width, info.height) == (640, 360)
    assert output.stat().st_size < clip.stat().st_size


# ---------------------------------------------------------------- low priority, and pausing


def slow_job(tmp_path: Path, low_priority: bool) -> EncodeJob:
    """A CPU encode that takes several seconds, with its progress."""
    cmd = command("libx265", progress=True)
    i = cmd.index("-i")
    cmd[i : i + 2] = ["-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=8"]
    cmd[cmd.index("-preset") + 1] = "slow"
    cmd[-1] = str(tmp_path / "slow.mp4")
    return EncodeJob(cmd, 8.0, low_priority)


def start(job: EncodeJob) -> tuple[threading.Thread, list]:
    reports: list = []
    thread = threading.Thread(target=job.run, args=(reports.append,), daemon=True)
    thread.start()
    deadline = time.monotonic() + 60
    while not reports:
        assert time.monotonic() < deadline, "no progress"
        time.sleep(0.05)
    return thread, reports


def priority_of(pid: int) -> int:
    """Windows' priority class, or Linux's nice value."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel32.GetPriorityClass.argtypes = (wintypes.HANDLE,)
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        try:
            return kernel32.GetPriorityClass(handle)
        finally:
            kernel32.CloseHandle(handle)
    import os

    return os.getpriority(os.PRIO_PROCESS, pid)


LOW = 0x4000 if sys.platform == "win32" else encode_job.LOW_NICE  # BELOW_NORMAL_PRIORITY_CLASS
NORMAL = 0x20 if sys.platform == "win32" else 0  # NORMAL_PRIORITY_CLASS


def test_a_job_at_low_priority_runs_ffmpeg_at_low_priority(tmp_path: Path) -> None:
    job = slow_job(tmp_path, low_priority=True)
    thread, _ = start(job)
    try:
        assert priority_of(job._proc.pid) == LOW
        if sys.platform == "win32":  # only Windows lets a program raise a priority again
            job.set_low_priority(False)
            assert priority_of(job._proc.pid) == NORMAL
    finally:
        job.cancel()
        thread.join(30)


def test_a_job_at_normal_priority_stays_there(tmp_path: Path) -> None:
    job = slow_job(tmp_path, low_priority=False)
    thread, _ = start(job)
    try:
        assert priority_of(job._proc.pid) == NORMAL
    finally:
        job.cancel()
        thread.join(30)


def test_pausing_holds_ffmpeg_where_it_is_and_resuming_finishes_the_file(tmp_path: Path) -> None:
    job = slow_job(tmp_path, low_priority=False)
    thread, reports = start(job)

    job.set_paused(True)
    time.sleep(0.5)  # a report already on its way
    held = len(reports)
    time.sleep(1.5)
    assert len(reports) == held
    assert job.returncode is None

    job.set_paused(False)
    thread.join(120)
    assert job.returncode == 0
    assert reports[-1].fraction == 1.0
    assert job.speed is not None and job.speed > 0  # the time paused isn't in it
    assert probe(FFMPEG, tmp_path / "slow.mp4").duration == pytest.approx(8.0, abs=0.2)


def test_a_paused_job_can_be_cancelled(tmp_path: Path) -> None:
    job = slow_job(tmp_path, low_priority=False)
    thread, _ = start(job)

    job.set_paused(True)
    job.cancel()
    thread.join(30)
    assert not thread.is_alive()
    assert job.cancelled and job.returncode != 0


def test_a_job_paused_before_it_starts_waits(tmp_path: Path) -> None:
    job = slow_job(tmp_path, low_priority=False)
    job.set_paused(True)
    reports: list = []
    thread = threading.Thread(target=job.run, args=(reports.append,), daemon=True)
    thread.start()
    time.sleep(2)
    assert job.returncode is None
    assert all((r.fraction or 0) < 0.2 for r in reports)

    job.cancel()
    thread.join(30)
