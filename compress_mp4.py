#!/usr/bin/env python3
"""Compress video file(s) to smaller MP4s while keeping visually near-identical quality.

Supports common input containers (.mp4, .avi, .mkv, .mov, ...); output is HEVC (H.265), or AV1 with
--codec av1, in an MKV or MP4 container. Encodes on the CPU, or on an NVIDIA, Intel or AMD graphics card.

Requirements:
- ffmpeg (or python package imageio-ffmpeg)

Examples:
    python compress_mp4.py input.avi -o output.mp4
    python compress_mp4.py input_folder -o output_folder
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# Keep the test encodes from flashing a console window when the windowed app runs them.
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

# Input containers we accept. Camcorders record .mts and .m2ts (AVCHD), .mod and .tod (JVC, Panasonic),
# .dv (MiniDV tapes) and .vob (DVD camcorders); older phones record .3gp.
SUPPORTED_EXTENSIONS = {
    ".mp4", ".m4v", ".mov", ".avi", ".mkv", ".webm", ".wmv", ".flv", ".mpg", ".mpeg", ".ts",
    ".mts", ".m2ts", ".mod", ".tod", ".dv", ".vob", ".3gp",
}

# Camcorders, DV tapes and DVDs record interlaced video. Interlaced H.265 plays badly on most phones
# and TVs, and comes out bigger, so frames marked interlaced are deinterlaced, at the same frame rate.
# Every other frame passes straight through.
DEINTERLACE_FILTER = "bwdif=mode=send_frame:deint=interlaced"
# 4:2:0 colour, which every player handles: x265 would keep 4:2:2, or turn NTSC DV's 4:1:1 into 4:2:2,
# and many phones and TVs can't play that. (The GPU encoders get 4:2:0 from their -pix_fmt.)
X265_PIXEL_FORMATS = "format=yuv420p|yuvj420p|yuv420p10le"

# Source containers whose audio/subtitle streams can generally be copied straight
# into an MP4 container. For everything else we re-encode audio and drop subtitles.
MP4_COMPATIBLE_EXTENSIONS = {".mp4", ".m4v", ".mov"}

NVENC_ENCODERS = {"hevc": "hevc_nvenc", "av1": "av1_nvenc"}

# Default NVENC quality targets with the "uhq" tune. On a 1080p phone video both scored about
# VMAF 93.5 against the original, which is generally hard to tell apart in normal viewing.
DEFAULT_NVENC_CQ = {"hevc": 30, "av1": 37}
# The faster "hq" tune needs a value about this much lower to reach the same quality.
HQ_TUNE_CQ_OFFSET = -4

# Intel and AMD graphics cards: Intel's Quick Sync and AMD's AMF on Windows, and VA-API, which drives
# both, on Linux. They make H.265; AV1 stays with NVIDIA's encoder.
HARDWARE_ENCODERS = {"qsv": "hevc_qsv", "amf": "hevc_amf", "vaapi": "hevc_vaapi"}
HARDWARE_APIS = ("qsv", "amf") if sys.platform == "win32" else ("vaapi",)  # the ones each system has
GPU_ENCODERS = frozenset(NVENC_ENCODERS.values()) | frozenset(HARDWARE_ENCODERS.values())

# Their quality values for the same quality as libx265 at CRF 25 (the app's "Balanced"), measured with
# VMAF on a 1080p phone video. Intel cards have ICQ, "intelligent constant quality", through Quick Sync
# or VA-API. AMD cards only have a constant QP: the one that gave an Intel card the same quality, with
# files about a quarter bigger than ICQ's.
DEFAULT_HW_QUALITY = {"icq": 21, "qp": 29}
# Their speed settings: slower ones make files a few percent smaller at the same quality.
DEFAULT_HW_PRESET = {"qsv": "slower", "amf": "quality", "vaapi": ""}

# A tiny frame to try an encoder on: ffmpeg being built with one says nothing about the card.
_TEST_INPUT = ["-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.2", "-frames:v", "1"]


@dataclass(frozen=True)
class HardwareEncoder:
    """An Intel or AMD graphics card's H.265 encoder that works on this PC: see find_hardware_encoder."""

    api: str  # "qsv", "amf" or "vaapi": see HARDWARE_ENCODERS
    ten_bit: bool = True  # Main 10, as NVENC makes; older cards only make 8-bit H.265
    device: str | None = None  # VA-API's render node, such as /dev/dri/renderD128
    low_power: bool = False  # VA-API on Intel cards that only encode in their low-power mode
    icq: bool = True  # Intel's ICQ, which VA-API only has on Intel cards; a constant QP otherwise

    @property
    def encoder(self) -> str:
        return HARDWARE_ENCODERS[self.api]

    @property
    def quality_kind(self) -> str:
        """What its quality value is: "icq" (Intel's), or "qp" (AMD's): see DEFAULT_HW_QUALITY."""
        return "icq" if self.api == "qsv" or (self.api == "vaapi" and self.icq) else "qp"

    def input_args(self) -> list[str]:
        """What goes before the input: the card VA-API encodes on."""
        return ["-vaapi_device", self.device] if self.api == "vaapi" and self.device else []

    def upload_filter(self) -> str:
        """What ends the video filters: VA-API encodes frames that are on the card already."""
        return f"format={'p010' if self.ten_bit else 'nv12'},hwupload" if self.api == "vaapi" else ""

    def encoder_args(self, quality: int, preset: str = "") -> list[str]:
        """The encoder's settings after -c:v: quality is of its quality_kind."""
        profile = ["-profile:v", "main10" if self.ten_bit else "main"]
        pixels = ["-pix_fmt", "p010le" if self.ten_bit else "nv12"]
        if self.api == "qsv":
            return ["-preset", preset or DEFAULT_HW_PRESET["qsv"], "-global_quality", str(quality), *pixels, *profile]
        if self.api == "amf":
            qp = str(quality)
            speed = preset or DEFAULT_HW_PRESET["amf"]
            return ["-usage", "transcoding", "-quality", speed, "-rc", "cqp", "-qp_i", qp, "-qp_p", qp, *pixels, *profile]
        if self.icq:
            rate = ["-rc_mode", "ICQ", "-global_quality", str(quality)]
        else:
            rate = ["-rc_mode", "CQP", "-qp", str(quality)]
        return [*rate, *profile, *(["-low_power", "1"] if self.low_power else [])]


def encoder_runs(ffmpeg_bin: str, encoder_args: list[str], before_input: list[str] | None = None, video_filter: str = "") -> bool:
    """Whether ffmpeg encodes a tiny frame with these settings (-c:v and the rest)."""
    cmd = [ffmpeg_bin, "-hide_banner", "-loglevel", "error", *(before_input or []), *_TEST_INPUT]
    if video_filter:
        cmd.extend(["-vf", video_filter])
    cmd.extend([*encoder_args, "-f", "null", "-"])
    try:
        return subprocess.run(cmd, capture_output=True, creationflags=_NO_WINDOW, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def nvenc_works(ffmpeg_bin: str, codec: str = "hevc") -> bool:
    """Whether there's an NVIDIA graphics card that encodes this codec in 10-bit."""
    if codec == "av1":
        return encoder_runs(ffmpeg_bin, ["-c:v", "av1_nvenc", "-pix_fmt", "p010le"])
    return encoder_runs(ffmpeg_bin, ["-c:v", "hevc_nvenc", "-profile:v", "main10", "-pix_fmt", "p010le"])


def find_hardware_encoder(ffmpeg_bin: str, api: str) -> HardwareEncoder | None:
    """The way this PC's Intel or AMD graphics card encodes H.265 through api, if it does: tried on a
    tiny frame with the settings the real encodes use, 10-bit first."""
    if api not in HARDWARE_ENCODERS:
        return None
    devices: list[str | None] = [None]
    if api == "vaapi":
        devices = [str(node) for node in sorted(Path("/dev/dri").glob("renderD*"))]
    for device in devices:
        for low_power in (False, True) if api == "vaapi" else (False,):
            for icq in (True, False) if api == "vaapi" else (True,):  # Intel's ICQ first
                for ten_bit in (True, False):
                    hardware = HardwareEncoder(api, ten_bit, device, low_power, icq)
                    args = ["-c:v", hardware.encoder, *hardware.encoder_args(DEFAULT_HW_QUALITY[hardware.quality_kind])]
                    if encoder_runs(ffmpeg_bin, args, hardware.input_args(), hardware.upload_filter()):
                        return hardware
    return None


def run_command(cmd: list[str]) -> None:
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"Command failed with exit code {exc.returncode}: {' '.join(cmd)}", file=sys.stderr)
        raise SystemExit(exc.returncode) from exc


def run_command_capture(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=False, capture_output=True, text=True)


def resolve_ffmpeg_binary() -> str:
    # The packaged app (see build.py) carries its own ffmpeg next to the bundled code.
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        bundled = Path(bundle_dir) / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
        if bundled.is_file():
            return str(bundled)

    ffmpeg_in_path = shutil.which("ffmpeg")
    if ffmpeg_in_path:
        return ffmpeg_in_path

    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        print(
            "Error: 'ffmpeg' was not found in PATH.\n"
            "Install FFmpeg system-wide, or run: pip install imageio-ffmpeg",
            file=sys.stderr,
        )
        raise SystemExit(2)


def encoder_available(ffmpeg_bin: str, encoder_name: str) -> bool:
    probe = run_command_capture([ffmpeg_bin, "-hide_banner", "-encoders"])
    if probe.returncode != 0:
        return False
    return encoder_name in probe.stdout


def choose_video_encoder(ffmpeg_bin: str, gpu_mode: str, codec: str = "hevc") -> tuple[str, HardwareEncoder | None]:
    """The encoder to use, and with an Intel or AMD card's, how that card encodes."""
    nvenc = NVENC_ENCODERS[codec]
    if codec == "av1" and gpu_mode not in ("auto", "nvenc"):
        # This ffmpeg's only CPU AV1 encoder (libaom) is far too slow to be practical.
        print("Error: --codec av1 needs an NVIDIA GPU that encodes AV1 (RTX 40 series or newer); "
              "use --gpu auto or --gpu nvenc.", file=sys.stderr)
        raise SystemExit(2)

    if gpu_mode == "off":
        return "libx265", None

    if gpu_mode == "nvenc" or codec == "av1":
        if not encoder_available(ffmpeg_bin, nvenc):
            print(f"Error: ffmpeg does not provide '{nvenc}'.", file=sys.stderr)
            raise SystemExit(2)
        return nvenc, None

    if gpu_mode in HARDWARE_ENCODERS:
        hardware = find_hardware_encoder(ffmpeg_bin, gpu_mode)
        if hardware is None:
            print(f"Error: no graphics card here encodes H.265 with '{HARDWARE_ENCODERS[gpu_mode]}'.", file=sys.stderr)
            raise SystemExit(2)
        return hardware.encoder, hardware

    # auto: the first graphics card that really encodes, NVIDIA's first
    if nvenc_works(ffmpeg_bin):
        return nvenc, None
    for api in HARDWARE_APIS:
        hardware = find_hardware_encoder(ffmpeg_bin, api)
        if hardware is not None:
            return hardware.encoder, hardware
    return "libx265", None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a smaller MP4 with near-lossless visual quality using HEVC (H.265). "
            "True zero-loss size reduction is not possible in all cases."
        )
    )
    parser.add_argument("input", type=Path, help="Input video file or folder containing video files")
    parser.add_argument("-o", "--output", type=Path, help="Output .mp4 file path, or output folder in batch mode")
    parser.add_argument(
        "--crf",
        type=int,
        default=25,
        help=(
            "Quality target for libx265. Lower = larger/better quality, higher = smaller/lower quality. "
            "Recommended 22-28 (default: 25)."
        ),
    )
    parser.add_argument(
        "--preset",
        default="slow",
        choices=[
            "ultrafast",
            "superfast",
            "veryfast",
            "faster",
            "fast",
            "medium",
            "slow",
            "slower",
            "veryslow",
            "placebo",
        ],
        help="Encoding speed/compression tradeoff (default: slow).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite output file if it already exists.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="When input is a folder, include video files from subfolders too.",
    )
    parser.add_argument(
        "--audio-bitrate",
        default="192k",
        help="AAC bitrate used when re-encoding audio from non-MP4 sources (default: 192k).",
    )
    parser.add_argument(
        "--keep-surround",
        action="store_true",
        help=(
            "When re-encoding audio from non-MP4 sources, keep the original channel layout "
            "(e.g. 5.1). By default surround is downmixed to stereo AAC, which plays on far more "
            "players/devices (5.1 AAC in MP4 is often silent)."
        ),
    )
    parser.add_argument(
        "--gpu",
        choices=["off", "auto", "nvenc", *HARDWARE_ENCODERS],
        default="off",
        help=(
            "GPU mode. 'nvenc' uses an NVIDIA card; 'qsv' (Intel) and 'amf' (AMD) are for Windows, "
            "'vaapi' (Intel or AMD) for Linux. 'auto' uses the first graphics card that works, NVIDIA's "
            "first, else CPU x265. Default: off."
        ),
    )
    parser.add_argument(
        "--hw-quality",
        type=int,
        default=None,
        help=(
            "Quality for Intel and AMD cards (qsv, amf, vaapi): lower=better/larger. Default: "
            f"{DEFAULT_HW_QUALITY['icq']} for Intel cards (ICQ), {DEFAULT_HW_QUALITY['qp']} for AMD cards (QP)."
        ),
    )
    parser.add_argument(
        "--codec",
        choices=["hevc", "av1"],
        default="hevc",
        help=(
            "Video codec. 'av1' makes files 15-20%% smaller than 'hevc' at the same quality, "
            "but needs an NVIDIA RTX 40 GPU to encode and a newer device to play. Default: hevc."
        ),
    )
    parser.add_argument(
        "--nvenc-cq",
        type=int,
        default=None,
        help=(
            "NVENC quality value (lower=better/larger, higher=smaller/lower). "
            f"Default: {DEFAULT_NVENC_CQ['hevc']} for hevc, {DEFAULT_NVENC_CQ['av1']} for av1, "
            f"{-HQ_TUNE_CQ_OFFSET} less with --nvenc-tune hq."
        ),
    )
    parser.add_argument(
        "--nvenc-preset",
        choices=["p1", "p2", "p3", "p4", "p5", "p6", "p7"],
        default="p5",
        help="NVENC speed/compression preset (p1 fastest, p7 best compression). Default: p5.",
    )
    parser.add_argument(
        "--nvenc-tune",
        choices=["hq", "uhq"],
        default="uhq",
        help=(
            "NVENC tuning. 'uhq' (default) makes files about 25%% smaller at the same quality, "
            "but encodes about 2.5x slower than 'hq'."
        ),
    )
    parser.add_argument(
        "--nvenc-multipass",
        action="store_true",
        help="Two-pass NVENC encoding. With --nvenc-preset p7, about 4%% smaller HEVC files, but slower.",
    )
    parser.add_argument(
        "--container",
        choices=["mkv", "mp4"],
        default="mkv",
        help=(
            "Output container. 'mkv' (default) keeps the original audio and subtitle tracks "
            "losslessly. 'mp4' is more universally playable but re-encodes non-MP4 audio to "
            "AAC and drops incompatible subtitles."
        ),
    )
    return parser.parse_args()


def build_default_output(input_path: Path, container: str) -> Path:
    return input_path.with_name(f"{input_path.stem}_smaller.{container}")


def validate_ranges(args: argparse.Namespace) -> None:
    if not (0 <= args.crf <= 51):
        print("Error: --crf must be between 0 and 51.", file=sys.stderr)
        raise SystemExit(2)

    if args.nvenc_cq is None:
        args.nvenc_cq = DEFAULT_NVENC_CQ[args.codec] + (HQ_TUNE_CQ_OFFSET if args.nvenc_tune == "hq" else 0)
    highest = 63 if args.codec == "av1" else 51
    if not (0 <= args.nvenc_cq <= highest):
        print(f"Error: --nvenc-cq must be between 0 and {highest}.", file=sys.stderr)
        raise SystemExit(2)
    if args.hw_quality is not None and not (1 <= args.hw_quality <= 51):
        print("Error: --hw-quality must be between 1 and 51.", file=sys.stderr)
        raise SystemExit(2)


def collect_input_files(input_path: Path, recursive: bool) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            print(f"Error: unsupported input format '{input_path.suffix}'. Supported: {supported}", file=sys.stderr)
            raise SystemExit(2)
        return [input_path]

    if input_path.is_dir():
        globber = input_path.rglob if recursive else input_path.glob
        files = sorted(
            p for p in globber("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        )
        if not files:
            print(f"Error: no supported video files found in folder: {input_path}", file=sys.stderr)
            raise SystemExit(2)
        return files

    print(f"Error: input path not found: {input_path}", file=sys.stderr)
    raise SystemExit(2)


def resolve_output_paths(args: argparse.Namespace, inputs: list[Path]) -> list[Path]:
    input_is_dir = args.input.is_dir()

    if input_is_dir:
        output_dir: Path
        if args.output:
            output_dir = args.output
        else:
            output_dir = args.input.with_name(f"{args.input.name}_output")
        output_dir.mkdir(parents=True, exist_ok=True)

        suffix = f".{args.container}"
        if args.recursive:
            result: list[Path] = []
            for src in inputs:
                rel = src.relative_to(args.input)
                out = (output_dir / rel).with_suffix(suffix)
                out.parent.mkdir(parents=True, exist_ok=True)
                result.append(out)
            return result

        return [(output_dir / src.name).with_suffix(suffix) for src in inputs]

    # single input file
    src = inputs[0]
    out = args.output if args.output else build_default_output(src, args.container)
    return [out]


def build_ffmpeg_cmd(
    ffmpeg_bin: str,
    input_path: Path,
    output_path: Path,
    overwrite: bool,
    video_encoder: str,
    cpu_preset: str,
    crf: int,
    nvenc_preset: str,
    nvenc_cq: int,
    audio_bitrate: str,
    keep_surround: bool,
    container: str,
    progress: bool = False,
    nvenc_tune: str = "uhq",
    nvenc_multipass: bool = False,
    hardware: HardwareEncoder | None = None,
    hw_quality: int | None = None,
    hw_preset: str = "",
    start: float | None = None,
    seconds: float | None = None,
) -> list[str]:
    """Build the ffmpeg command line.

    video_encoder is libx265, hevc_nvenc or av1_nvenc, or an Intel or AMD card's, as hardware says.
    With progress=True, ffmpeg writes key=value progress blocks to stdout and only
    warnings and errors to stderr, for callers that show their own progress (the GUI).
    start and seconds encode only that part of the video, as a sample: frame for frame, without
    the duplicated or dropped frames a constant frame rate could take, so each frame can be
    compared with the original's.
    """
    nvenc = video_encoder in NVENC_ENCODERS.values()
    if video_encoder in HARDWARE_ENCODERS.values():
        assert hardware is not None and hardware.encoder == video_encoder, "say how the card encodes"
    else:
        hardware = None
    cmd: list[str] = [
        ffmpeg_bin,
        "-hide_banner",
    ]
    if progress:
        cmd.extend(["-loglevel", "warning", "-nostats", "-progress", "pipe:1"])
    cmd.append("-y" if overwrite else "-n")
    if nvenc:
        # Decode on the GPU as well: about 2.5x faster end to end than CPU decoding.
        # For formats the GPU cannot decode, ffmpeg falls back to the CPU by itself.
        cmd.extend(["-hwaccel", "cuda"])
    if hardware is not None:
        cmd.extend(hardware.input_args())
    if start:
        cmd.extend(["-ss", f"{start:.3f}"])
    cmd += [
        "-i",
        str(input_path),
    ]
    if seconds:
        cmd.extend(["-t", f"{seconds:.3f}", "-fps_mode", "passthrough"])
    cmd += [
        "-map",
        "0:v",
        "-map",
        "0:a?",
        # Keep the metadata, the recording date included: ffmpeg drops that unless told to keep it.
        # The source's file-type brands would only be stale in the new file.
        "-map_metadata",
        "0",
        "-metadata",
        "major_brand=",
        "-metadata",
        "minor_version=",
        "-metadata",
        "compatible_brands=",
    ]
    if container == "mp4":
        # Write every metadata tag, not only the ones iTunes knows: phones keep the place a video
        # was recorded, and the camera model, in tags like com.apple.quicktime.location.ISO6709.
        cmd.extend(["-movflags", "+use_metadata_tags"])
    video_filter = DEINTERLACE_FILTER
    if video_encoder == "libx265":
        video_filter += f",{X265_PIXEL_FORMATS}"
    elif hardware is not None and hardware.upload_filter():
        video_filter += f",{hardware.upload_filter()}"
    cmd.extend(["-vf", video_filter])

    if container == "mkv":
        # MKV holds virtually any codec, so keep the original audio and subtitle
        # tracks losslessly and only re-encode the video.
        cmd.extend(["-map", "0:s?"])
        cmd.extend(["-c:v", video_encoder])
        cmd.extend(["-c:a", "copy", "-c:s", "copy"])
    else:
        # MP4 is pickier. Audio/subtitles from MP4-like sources copy straight through;
        # other containers (AVI, MKV, ...) may carry codecs that don't fit an MP4, so
        # re-encode audio to AAC and drop subtitle streams to keep the mux reliable.
        mp4_compatible = input_path.suffix.lower() in MP4_COMPATIBLE_EXTENSIONS
        if mp4_compatible:
            cmd.extend(["-map", "0:s?"])
        cmd.extend(["-c:v", video_encoder])
        if video_encoder != "av1_nvenc":
            cmd.extend(["-tag:v", "hvc1"])  # lets Apple devices play the HEVC
        if mp4_compatible:
            cmd.extend(["-c:a", "copy", "-c:s", "copy"])
        else:
            cmd.extend(["-c:a", "aac", "-b:a", audio_bitrate])
            if not keep_surround:
                # Downmix surround to stereo. 5.1 AAC in an MP4 container plays as
                # silence on many players/devices; stereo AAC is universally supported.
                cmd.extend(["-ac", "2"])

    cmd.append("-dn")

    if video_encoder == "libx265":
        cmd.extend(["-preset", cpu_preset, "-crf", str(crf)])
    elif hardware is not None:
        quality = hw_quality if hw_quality is not None else DEFAULT_HW_QUALITY[hardware.quality_kind]
        cmd.extend(hardware.encoder_args(quality, hw_preset))
    else:
        cmd.extend(
            [
                "-preset",
                nvenc_preset,
                "-tune",
                nvenc_tune,
                "-rc:v",
                "vbr",
                "-cq:v",
                str(nvenc_cq),
                "-b:v",
                "0",
                # 10-bit: slightly smaller at the same quality, and no banding in skies and gradients.
                "-pix_fmt",
                "p010le",
            ]
        )
        if video_encoder == "hevc_nvenc":
            cmd.extend(["-profile:v", "main10"])
        if nvenc_multipass:
            cmd.extend(["-multipass", "fullres"])

    cmd.append(str(output_path))
    return cmd


def print_size_report(input_path: Path, output_path: Path) -> None:
    input_size = input_path.stat().st_size
    output_size = output_path.stat().st_size

    saved = input_size - output_size
    pct = (saved / input_size * 100) if input_size > 0 else 0.0

    print("\nDone.")
    print(f"Input : {input_path} ({input_size / (1024 * 1024):.2f} MB)")
    print(f"Output: {output_path} ({output_size / (1024 * 1024):.2f} MB)")

    if saved >= 0:
        print(f"Saved : {saved / (1024 * 1024):.2f} MB ({pct:.2f}% smaller)")
    else:
        print(f"Result: {-saved / (1024 * 1024):.2f} MB larger ({-pct:.2f}% bigger)")


def main() -> None:
    # Output sent to a file or a pipe on Windows uses the system code page, which has no Greek
    # in Western Europe and no French accents in Greece. A file name it can't hold is written
    # as \u escapes, so the run doesn't stop.
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")

    ffmpeg_bin = resolve_ffmpeg_binary()

    args = parse_args()
    validate_ranges(args)
    input_files = collect_input_files(args.input, args.recursive)
    output_files = resolve_output_paths(args, input_files)
    video_encoder, hardware = choose_video_encoder(ffmpeg_bin, args.gpu, args.codec)
    total = len(input_files)

    print("Starting compression...")
    print(f"Video encoder: {video_encoder}")
    print(f"Files to process: {total}")

    success_count = 0
    for idx, (input_path, output_path) in enumerate(zip(input_files, output_files), start=1):
        if output_path.resolve() == input_path.resolve():
            print(f"\n[{idx}/{total}] Skipping (same input/output path): {input_path}")
            continue

        if output_path.exists() and not args.overwrite:
            print(f"\n[{idx}/{total}] Skipping (output exists, use --overwrite): {output_path}")
            continue

        print(f"\n[{idx}/{total}] {input_path} -> {output_path}")
        ffmpeg_cmd = build_ffmpeg_cmd(
            ffmpeg_bin=ffmpeg_bin,
            input_path=input_path,
            output_path=output_path,
            overwrite=args.overwrite,
            video_encoder=video_encoder,
            cpu_preset=args.preset,
            crf=args.crf,
            nvenc_preset=args.nvenc_preset,
            nvenc_cq=args.nvenc_cq,
            audio_bitrate=args.audio_bitrate,
            keep_surround=args.keep_surround,
            container=args.container,
            nvenc_tune=args.nvenc_tune,
            nvenc_multipass=args.nvenc_multipass,
            hardware=hardware,
            hw_quality=args.hw_quality,
        )
        run_command(ffmpeg_cmd)
        print_size_report(input_path, output_path)
        success_count += 1

    print(f"\nFinished. Successful: {success_count}/{total}")


if __name__ == "__main__":
    main()
