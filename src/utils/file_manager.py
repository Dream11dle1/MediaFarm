"""File management utilities: temp dirs, cleanup, path helpers."""

from __future__ import annotations

import os
import shutil
import uuid
from pathlib import Path

from loguru import logger

OUTPUT_DIR = Path("./output")
TEMP_DIR = Path("./output/.tmp")


def ensure_dirs() -> None:
    """Create required directories."""
    for d in [OUTPUT_DIR, TEMP_DIR, Path("./data"), Path("./logs")]:
        d.mkdir(parents=True, exist_ok=True)


def temp_path(extension: str = ".mp4") -> str:
    """Return a unique temp file path."""
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    return str(TEMP_DIR / f"{uuid.uuid4().hex[:10]}{extension}")


def video_output_path(video_id: str) -> str:
    """Return the final output path for a video."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return str(OUTPUT_DIR / f"{video_id}.mp4")


def cleanup_temp() -> None:
    """Remove all temp files."""
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        logger.info("Temp directory cleaned")


def cleanup_file(path: str) -> None:
    """Remove a single file if it exists."""
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError as e:
        logger.warning(f"Failed to remove {path}: {e}")


def file_size_mb(path: str) -> float:
    """Return file size in megabytes."""
    return os.path.getsize(path) / (1024 * 1024) if os.path.exists(path) else 0.0
