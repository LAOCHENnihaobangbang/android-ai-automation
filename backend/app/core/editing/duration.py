"""FFprobe-based video duration extraction — Step 1."""

from __future__ import annotations

import subprocess
import json
import logging
from pathlib import Path

from app.core.editing.models import VideoDuration

logger = logging.getLogger(__name__)


def get_duration(video_path: str | Path) -> VideoDuration | None:
    """Get precise video duration via ffprobe.

    Returns None if ffprobe is not available or the file is inaccessible.
    """
    video_path = Path(video_path)
    if not video_path.exists():
        logger.warning("Video not found: %s", video_path)
        return None

    # Find ffprobe
    ffprobe = _find_ffprobe()
    if not ffprobe:
        logger.warning("ffprobe not found")
        return None

    try:
        cmd = [
            ffprobe, "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams",
            str(video_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        data = json.loads(result.stdout)

        fmt = data.get("format", {})
        duration_seconds = float(fmt.get("duration", 0))
        duration_timecode = _seconds_to_timecode(duration_seconds)

        # Get stream info
        width, height, fps = 0, 0, 0.0
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                width = int(stream.get("width", 0))
                height = int(stream.get("height", 0))
                fps_str = stream.get("r_frame_rate", "0/1")
                if "/" in fps_str:
                    try:
                        n, d = fps_str.split("/")
                        fps = float(n) / float(d) if float(d) > 0 else 0
                    except (ValueError, ZeroDivisionError):
                        fps = 0.0
                break

        return VideoDuration(
            duration_seconds=duration_seconds,
            duration_timecode=duration_timecode,
            source="ffprobe",
            width=width, height=height, fps=fps,
        )
    except Exception as e:
        logger.warning("ffprobe failed: %s", e)
        return None


def _find_ffprobe() -> str | None:
    """Locate ffprobe executable."""
    candidates = [
        "ffprobe",  # PATH
        str(Path(__file__).resolve().parent.parent.parent.parent.parent / "backend" / "ffprobe.exe"),
        str(Path(__file__).resolve().parent.parent.parent.parent.parent / "backend" / "ffmpeg.exe"),
        "C:/Program Files (x86)/pcsuite/adb/ffprobe.exe",
    ]
    for c in candidates:
        try:
            subprocess.run([c, "-version"], capture_output=True, timeout=5)
            return c
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    # Try "where" on Windows
    try:
        result = subprocess.run(["where", "ffprobe"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().split("\n")[0].strip()
    except Exception:
        pass
    return None


def _seconds_to_timecode(seconds: float) -> str:
    """Convert float seconds to HH:MM:SS.mmm format."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"
