#!/usr/bin/env python3
"""Convert a solid-color-background video to an alpha-transparent video."""

from __future__ import annotations

import argparse
import json
import statistics
import shutil
import subprocess
from pathlib import Path


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def run_bytes(cmd: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def require_tool(name: str) -> None:
    if shutil.which(name) is None:
        raise SystemExit(f"Required tool not found: {name}")


def ffprobe(path: Path) -> dict:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ]
    )
    return json.loads(result.stdout)


def parse_box(value: str) -> tuple[int, int, int, int]:
    parts = value.split(":")
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("box must be x:y:w:h")
    try:
        x, y, w, h = (int(part) for part in parts)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("box values must be integers") from exc
    if w <= 0 or h <= 0:
        raise argparse.ArgumentTypeError("box width and height must be positive")
    return x, y, w, h


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"0x{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def is_green_key(key_color: str) -> bool:
    value = key_color.removeprefix("0x").removeprefix("#")
    if len(value) != 6:
        return "green" in key_color.lower()
    red = int(value[0:2], 16)
    green = int(value[2:4], 16)
    blue = int(value[4:6], 16)
    return green > red * 1.25 and green > blue * 1.25 and green > 80


def detect_background_color(input_path: Path, sample_time: float) -> str:
    width = 160
    height = 90
    frame = run_bytes(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(sample_time),
            "-i",
            str(input_path),
            "-frames:v",
            "1",
            "-vf",
            f"scale={width}:{height}:flags=bilinear,format=rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    ).stdout
    if len(frame) != width * height * 3:
        raise SystemExit("Could not read a sample frame for automatic color detection")

    border = max(4, min(width, height) // 12)
    pixels: list[tuple[int, int, int]] = []
    for y in range(height):
        for x in range(width):
            in_center = border <= x < width - border and border <= y < height - border
            if in_center:
                continue
            offset = (y * width + x) * 3
            pixels.append((frame[offset], frame[offset + 1], frame[offset + 2]))

    red = round(statistics.median(pixel[0] for pixel in pixels))
    green = round(statistics.median(pixel[1] for pixel in pixels))
    blue = round(statistics.median(pixel[2] for pixel in pixels))
    return rgb_to_hex((red, green, blue))


def build_filter(args: argparse.Namespace) -> str:
    filters = [
        "format=rgba",
        f"colorkey={args.key_color}:{args.similarity}:{args.blend}",
    ]
    if args.use_despill:
        filters.append("despill=type=green:mix=0.5:green=-1")
    for x, y, w, h in args.transparent_box:
        filters.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color=black@0:t=fill:replace=1")
    return ",".join(filters)


def output_args(fmt: str) -> list[str]:
    if fmt == "mov":
        return ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
    if fmt == "webm":
        return ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "18"]
    raise ValueError(f"unsupported format: {fmt}")


def default_output(input_path: Path, fmt: str) -> Path:
    suffix = ".mov" if fmt == "mov" else ".webm"
    return input_path.with_name(f"{input_path.stem}_transparent{suffix}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Source MP4 or video file with a solid-color background")
    parser.add_argument("--output", type=Path, help="Output transparent video path")
    parser.add_argument("--format", choices=["mov", "webm"], default="mov", help="Transparent video format")
    parser.add_argument("--key-color", help="Color to key, e.g. 0x009944. Defaults to automatic edge sampling")
    parser.add_argument("--similarity", type=float, default=0.16, help="Color-key similarity threshold")
    parser.add_argument("--blend", type=float, default=0.03, help="Edge blend/softness")
    parser.add_argument("--transparent-box", action="append", type=parse_box, default=[], help="Also make x:y:w:h transparent, useful for fixed logos or marks")
    parser.add_argument("--sample-time", type=float, default=1.0, help="Timestamp for QA sample frames")
    parser.add_argument("--samples-dir", type=Path, help="Directory for extracted sample and alpha PNGs")
    parser.add_argument("--keep-audio", action="store_true", help="Copy source audio. By default output is silent")
    parser.add_argument("--despill", dest="despill", action="store_true", help="Force green despill")
    parser.add_argument("--no-despill", dest="despill", action="store_false", help="Disable green despill")
    parser.set_defaults(despill=None)
    args = parser.parse_args()

    require_tool("ffmpeg")
    require_tool("ffprobe")

    input_path = args.input.expanduser().resolve()
    if not input_path.exists():
        raise SystemExit(f"Input file does not exist: {input_path}")

    output_path = (args.output or default_output(input_path, args.format)).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    samples_dir = (args.samples_dir or output_path.with_suffix("")).expanduser().resolve()
    samples_dir.mkdir(parents=True, exist_ok=True)

    source_info = ffprobe(input_path)
    if args.key_color is None:
        args.key_color = detect_background_color(input_path, args.sample_time)
    args.use_despill = is_green_key(args.key_color) if args.despill is None else args.despill
    filtergraph = build_filter(args)

    sample_png = samples_dir / f"{input_path.stem}_source_sample.png"
    alpha_png = samples_dir / f"{input_path.stem}_alpha_sample.png"

    run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            str(args.sample_time),
            "-i",
            str(input_path),
            "-frames:v",
            "1",
            str(sample_png),
        ]
    )

    cmd = ["ffmpeg", "-y", "-i", str(input_path), "-vf", filtergraph]
    cmd.extend(output_args(args.format))
    cmd.extend(["-c:a", "copy"] if args.keep_audio else ["-an"])
    cmd.append(str(output_path))
    run(cmd)

    run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            str(args.sample_time),
            "-i",
            str(output_path),
            "-vf",
            "alphaextract",
            "-frames:v",
            "1",
            str(alpha_png),
        ]
    )

    output_info = ffprobe(output_path)
    print(json.dumps(
        {
            "input": str(input_path),
            "output": str(output_path),
            "source_sample": str(sample_png),
            "alpha_sample": str(alpha_png),
            "key_color": args.key_color,
            "despill": args.use_despill,
            "audio": "copied" if args.keep_audio else "removed",
            "filter": filtergraph,
            "source": source_info,
            "result": output_info,
        },
        indent=2,
    ))


if __name__ == "__main__":
    main()
