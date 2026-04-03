"""FFmpeg command builders and execution helpers."""

from __future__ import annotations

import subprocess
from pathlib import Path

from loguru import logger

from src.utils.file_manager import temp_path

TARGET_WIDTH = 1080
TARGET_HEIGHT = 1920
TARGET_FPS = 30


def run_ffmpeg(args: list[str], timeout: int = 300) -> None:
    """Run an ffmpeg command, raising on failure."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning"] + args
    logger.debug(f"FFmpeg: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {result.stderr[:500]}")


def run_ffprobe(path: str, entries: str = "format=duration") -> str:
    """Run ffprobe and return output."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", entries,
        "-of", "csv=p=0",
        path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return result.stdout.strip()


def get_duration(path: str) -> float:
    """Get media file duration in seconds."""
    raw = run_ffprobe(path, "format=duration")
    try:
        return float(raw)
    except ValueError:
        return 0.0


def get_resolution(path: str) -> tuple[int, int]:
    """Get video resolution as (width, height)."""
    raw = run_ffprobe(path, "stream=width,height")
    try:
        parts = raw.split(",")
        return int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return 0, 0


def resize_to_vertical(input_path: str, output_path: str | None = None) -> str:
    """Resize/crop a video to 1080x1920 vertical format."""
    out = output_path or temp_path(".mp4")
    run_ffmpeg([
        "-i", input_path,
        "-vf", (
            f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={TARGET_WIDTH}:{TARGET_HEIGHT},"
            f"setsar=1"
        ),
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-r", str(TARGET_FPS),
        "-pix_fmt", "yuv420p",
        "-an",
        out,
    ])
    return out


def adjust_clip_duration(input_path: str, target_duration: float) -> str:
    """Speed up or slow down a clip to match target duration."""
    actual = get_duration(input_path)
    if actual <= 0 or abs(actual - target_duration) < 0.2:
        return input_path

    factor = actual / target_duration
    out = temp_path(".mp4")

    if factor > 0.5 and factor < 2.0:
        # Use setpts for reasonable speed changes
        run_ffmpeg([
            "-i", input_path,
            "-vf", f"setpts=PTS/{factor}",
            "-an",
            out,
        ])
    else:
        # Just trim/loop for extreme differences
        run_ffmpeg([
            "-i", input_path,
            "-t", str(target_duration),
            "-an",
            out,
        ])
    return out


def concat_videos(clip_paths: list[str], output_path: str | None = None) -> str:
    """Concatenate video clips using concat demuxer."""
    out = output_path or temp_path(".mp4")
    list_file = temp_path(".txt")
    Path(list_file).write_text(
        "\n".join(f"file '{p}'" for p in clip_paths)
    )
    run_ffmpeg([
        "-f", "concat", "-safe", "0",
        "-i", list_file,
        "-c", "copy",
        out,
    ])
    return out


def concat_videos_with_transitions(
    clip_paths: list[str],
    transitions: list[str],
    output_path: str | None = None,
) -> str:
    """Concatenate clips with xfade transitions."""
    if len(clip_paths) <= 1:
        return clip_paths[0] if clip_paths else ""

    # For simplicity with many clips, use sequential xfade
    # Build filter_complex with chained xfade
    durations = [get_duration(p) for p in clip_paths]
    out = output_path or temp_path(".mp4")

    inputs = []
    for p in clip_paths:
        inputs.extend(["-i", p])

    transition_duration = 0.3
    filter_parts = []
    current_offset = 0.0
    prev_label = "[0:v]"

    for i in range(1, len(clip_paths)):
        current_offset += durations[i - 1] - transition_duration
        trans = transitions[i - 1] if i - 1 < len(transitions) else "fade"
        xfade_trans = "fade" if trans in ("fade", "cut") else "fade"
        out_label = f"[v{i}]" if i < len(clip_paths) - 1 else "[vout]"
        filter_parts.append(
            f"{prev_label}[{i}:v]xfade=transition={xfade_trans}:duration={transition_duration}:offset={current_offset:.3f}{out_label}"
        )
        prev_label = out_label

    if not filter_parts:
        return concat_videos(clip_paths, output_path)

    run_ffmpeg(
        inputs + [
            "-filter_complex", ";".join(filter_parts),
            "-map", "[vout]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            out,
        ]
    )
    return out


def assemble_final(
    video_path: str,
    voice_path: str,
    music_path: str | None,
    subtitle_path: str | None,
    output_path: str,
    music_volume: float = 0.12,
    max_duration: float = 60.0,
) -> str:
    """Assemble final video with voice, music, and subtitles."""
    duration = get_duration(voice_path)
    if duration <= 0:
        duration = get_duration(video_path)

    inputs = ["-i", video_path, "-i", voice_path]
    filter_parts = []

    # Voice track
    filter_parts.append("[1:a]volume=1.0[voice]")

    if music_path and Path(music_path).exists():
        inputs.extend(["-i", music_path])
        music_idx = 2
        fade_out_start = max(0, duration - 2)
        filter_parts.append(
            f"[{music_idx}:a]volume={music_volume},"
            f"afade=t=in:st=0:d=1,"
            f"afade=t=out:st={fade_out_start:.1f}:d=2[music]"
        )
        filter_parts.append("[voice][music]amix=inputs=2:duration=first[audio]")
        audio_map = "[audio]"
    else:
        audio_map = "[voice]"

    # Subtitle filter
    video_filter = "[0:v]"
    if subtitle_path and Path(subtitle_path).exists():
        # Escape path for FFmpeg filter
        escaped = subtitle_path.replace("\\", "/").replace(":", "\\:")
        filter_parts.append(f"[0:v]ass={escaped}[video]")
        video_filter = "[video]"

    filter_complex = ";".join(filter_parts)

    args = inputs + [
        "-filter_complex", filter_complex,
        "-map", video_filter,
        "-map", audio_map,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
        "-c:a", "aac", "-b:a", "128k",
        "-r", str(TARGET_FPS),
        "-s", f"{TARGET_WIDTH}x{TARGET_HEIGHT}",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-t", str(min(duration, max_duration)),
        output_path,
    ]
    run_ffmpeg(args, timeout=600)
    return output_path
