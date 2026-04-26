#!/usr/bin/env python3
"""Compress MP4 file(s) to smaller MP4s while keeping visually near-identical quality.

Requirements:
- ffmpeg (or python package imageio-ffmpeg)

Examples:
    python compress_mp4.py input.mp4 -o output.mp4
    python compress_mp4.py input_folder -o output_folder
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def run_command(cmd: list[str]) -> None:
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"Command failed with exit code {exc.returncode}: {' '.join(cmd)}", file=sys.stderr)
        raise SystemExit(exc.returncode) from exc


def run_command_capture(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=False, capture_output=True, text=True)


def resolve_ffmpeg_binary() -> str:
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


def choose_video_encoder(ffmpeg_bin: str, gpu_mode: str) -> str:
    if gpu_mode == "off":
        return "libx265"

    if gpu_mode == "nvenc":
        if not encoder_available(ffmpeg_bin, "hevc_nvenc"):
            print(
                "Error: requested --gpu nvenc but ffmpeg does not provide 'hevc_nvenc'.",
                file=sys.stderr,
            )
            raise SystemExit(2)
        return "hevc_nvenc"

    # auto
    if encoder_available(ffmpeg_bin, "hevc_nvenc"):
        return "hevc_nvenc"
    return "libx265"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a smaller MP4 with near-lossless visual quality using HEVC (H.265). "
            "True zero-loss size reduction is not possible in all cases."
        )
    )
    parser.add_argument("input", type=Path, help="Input .mp4 file or folder containing .mp4 files")
    parser.add_argument("-o", "--output", type=Path, help="Output .mp4 file path, or output folder in batch mode")
    parser.add_argument(
        "--crf",
        type=int,
        default=20,
        help=(
            "Quality target for libx265. Lower = larger/better quality, higher = smaller/lower quality. "
            "Recommended 18-22 (default: 20)."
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
        help="When input is a folder, include .mp4 files from subfolders too.",
    )
    parser.add_argument(
        "--gpu",
        choices=["off", "auto", "nvenc"],
        default="off",
        help=(
            "GPU mode. 'nvenc' uses NVIDIA hardware encoding. "
            "'auto' uses NVENC if available, else CPU x265. Default: off."
        ),
    )
    parser.add_argument(
        "--nvenc-cq",
        type=int,
        default=23,
        help="NVENC quality value (lower=better/larger, higher=smaller/lower). Default: 23.",
    )
    parser.add_argument(
        "--nvenc-preset",
        choices=["p1", "p2", "p3", "p4", "p5", "p6", "p7"],
        default="p5",
        help="NVENC speed/compression preset (p1 fastest, p7 best compression). Default: p5.",
    )
    return parser.parse_args()


def build_default_output(input_path: Path) -> Path:
    return input_path.with_name(f"{input_path.stem}_smaller.mp4")


def validate_ranges(args: argparse.Namespace) -> None:
    if not (0 <= args.crf <= 51):
        print("Error: --crf must be between 0 and 51.", file=sys.stderr)
        raise SystemExit(2)

    if not (0 <= args.nvenc_cq <= 51):
        print("Error: --nvenc-cq must be between 0 and 51.", file=sys.stderr)
        raise SystemExit(2)


def collect_input_files(input_path: Path, recursive: bool) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() != ".mp4":
            print("Error: input file must be an .mp4 file.", file=sys.stderr)
            raise SystemExit(2)
        return [input_path]

    if input_path.is_dir():
        if recursive:
            files = sorted(p for p in input_path.rglob("*.mp4") if p.is_file())
        else:
            files = sorted(p for p in input_path.glob("*.mp4") if p.is_file())
        if not files:
            print(f"Error: no .mp4 files found in folder: {input_path}", file=sys.stderr)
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

        if args.recursive:
            result: list[Path] = []
            for src in inputs:
                rel = src.relative_to(args.input)
                out = output_dir / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                result.append(out)
            return result

        return [output_dir / src.name for src in inputs]

    # single input file
    src = inputs[0]
    out = args.output if args.output else build_default_output(src)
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
) -> list[str]:
    cmd: list[str] = [
        ffmpeg_bin,
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-i",
        str(input_path),
        "-map",
        "0",
        "-c:v",
        video_encoder,
        "-tag:v",
        "hvc1",
        "-c:a",
        "copy",
        "-c:s",
        "copy",
    ]

    if video_encoder == "libx265":
        cmd.extend(["-preset", cpu_preset, "-crf", str(crf)])
    else:
        cmd.extend(
            [
                "-preset",
                nvenc_preset,
                "-rc:v",
                "vbr",
                "-cq:v",
                str(nvenc_cq),
                "-b:v",
                "0",
            ]
        )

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
    ffmpeg_bin = resolve_ffmpeg_binary()

    args = parse_args()
    validate_ranges(args)
    input_files = collect_input_files(args.input, args.recursive)
    output_files = resolve_output_paths(args, input_files)
    video_encoder = choose_video_encoder(ffmpeg_bin, args.gpu)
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
        )
        run_command(ffmpeg_cmd)
        print_size_report(input_path, output_path)
        success_count += 1

    print(f"\nFinished. Successful: {success_count}/{total}")


if __name__ == "__main__":
    main()
