---
name: transparent-video-keyer
description: Convert MP4 videos with green-screen or uniform solid-color backgrounds into alpha-transparent video assets. Use when the user provides a video and asks to remove a green background, chroma-key a single-color background, make the background transparent, produce ProRes 4444/WebM with alpha, verify alpha channels, or prepare mascot/overlay/live-stream video assets with transparency.
---

# Transparent Video Keyer

## Workflow

Use `scripts/key_video.py` for repeatable conversion. Prefer ProRes 4444 `.mov` as the default output because it preserves high-quality alpha and works well in video editors, OBS overlays, and asset pipelines. The script automatically samples the frame edges to detect the solid background color when `--key-color` is omitted, and it removes audio by default.

1. Inspect the source with `ffprobe` and confirm duration, dimensions, audio, and source pixel format.
2. Run `key_video.py` with no `--key-color` for automatic background-color detection. Use manual `--key-color` only when auto-detection chooses the wrong color.
3. Run `key_video.py` to create a transparent video and alpha sample frames.
4. Check `ffprobe` output for an alpha-capable pixel format such as `yuva444p10le`, `yuva444p12le`, `yuva420p`, or `yuva420p10le`.
5. Inspect the alpha sample frame: background should be black, foreground should be white, and important internal details should not be punched out.
6. Use `--transparent-box x:y:w:h` for fixed logos or marks that are not part of the solid-color background.
7. If the key is too aggressive, lower similarity. If background remains around edges, increase similarity slightly or increase blend. If the foreground has green spill, keep automatic green despill or pass `--despill`.

## Quick Commands

Basic solid-color-background MP4 to silent ProRes 4444:

```bash
python3 scripts/key_video.py input.mp4 --output output_transparent.mov
```

The script will auto-detect the background color from frame edges.

Specify a background color and tuning:

```bash
python3 scripts/key_video.py input.mp4 \
  --key-color 0x009944 \
  --similarity 0.16 \
  --blend 0.03 \
  --output output_transparent.mov
```

Make a small rectangle transparent too, useful for non-background marks or logos:

```bash
python3 scripts/key_video.py input.mp4 \
  --transparent-box 1125:555:150:135 \
  --output output_transparent.mov
```

Keep source audio only when explicitly requested:

```bash
python3 scripts/key_video.py input.mp4 --keep-audio --output output_transparent.mov
```

Create WebM with alpha when the target requires browser-native playback:

```bash
python3 scripts/key_video.py input.mp4 --format webm --output output_transparent.webm
```

## Tuning Guide

- Start with no `--key-color`; let the script auto-detect the background color.
- Use `--key-color 0x009944` only to override automatic color detection.
- Use `--similarity 0.12-0.18` when foreground details are being removed.
- Use `--similarity 0.20-0.28` when patches of background remain.
- Use `--blend 0.03-0.08` for softer edges.
- Use `--transparent-box` for fixed-position marks such as the lower-right model logo in generated clips.
- Use `--keep-audio` only if the final transparent asset should retain sound.
- Use `--no-despill` only when despill dulls intended green details in the subject.
- Do not output H.264 MP4 for transparency; normal MP4 does not preserve alpha in the common workflow.

## Deliverables

Place user-facing outputs where the current task expects them. Include:

- The transparent video, preferably named `<source-stem>_transparent.mov`.
- At least one alpha sample PNG for QA when useful.
- A brief note with codec, duration, resolution, and alpha pixel format from `ffprobe`.
