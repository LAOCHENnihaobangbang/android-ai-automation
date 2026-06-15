"""Download Douyin videos via Download API and extract keyframes with ffmpeg."""

from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import tempfile
from pathlib import Path

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

FFMPEG_PATH = str(Path(__file__).resolve().parent.parent.parent / "ffmpeg.exe")

def _find_ffmpeg() -> str | None:
    import shutil
    import platform
    candidates = [
        str(Path(__file__).resolve().parent.parent.parent / "ffmpeg.exe"),
        str(Path(__file__).resolve().parent.parent.parent / "ffmpeg"),
    ]
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        candidates.insert(0, system_ffmpeg)
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None

FFMPEG_PATH = _find_ffmpeg() or str(Path(__file__).resolve().parent.parent.parent / "ffmpeg")


async def download_video(douyin_url: str, output_dir: str) -> str | None:
    """
    Download video from Download API to a local file.

    Returns the file path on success, None on failure.
    """
    if not settings.douyin_download_api_base:
        return None

    output_path = os.path.join(output_dir, "video.mp4")
    api_url = f"{settings.douyin_download_api_base.rstrip('/')}/api/download"

    try:
        async with httpx.AsyncClient(timeout=settings.douyin_download_timeout) as client:
            resp = await client.get(api_url, params={"url": douyin_url})
            resp.raise_for_status()

        with open(output_path, "wb") as f:
            f.write(resp.content)

        file_size = os.path.getsize(output_path)
        if file_size < 1024:
            logger.warning("Downloaded video too small (%d bytes), discarding", file_size)
            os.remove(output_path)
            return None

        logger.info("Downloaded video: %s (%d bytes)", output_path, file_size)
        return output_path

    except httpx.HTTPStatusError as e:
        logger.warning("Download API returned %d for video download", e.response.status_code)
        return None
    except httpx.RequestError as e:
        logger.warning("Download API video download failed: %s", e)
        return None


async def extract_keyframes(
    video_path: str,
    output_dir: str,
    interval_sec: float = 1.0,
    max_frames: int = 30,
) -> list[str]:
    """
    Extract keyframes from video at regular intervals.

    Args:
        video_path: Path to the video file.
        output_dir: Directory to save frame images.
        interval_sec: Extract one frame every N seconds.
        max_frames: Maximum number of frames to extract.

    Returns:
        List of frame image file paths.
    """
    if not os.path.isfile(FFMPEG_PATH):
        logger.warning("ffmpeg not found at %s, skipping keyframe extraction", FFMPEG_PATH)
        return []

    # Get video duration
    try:
        duration = await _get_duration(video_path)
        if duration <= 0:
            return []
    except Exception:
        return []

    # Calculate how many frames and at what positions
    num_frames = min(max_frames, max(1, int(duration / interval_sec)))
    if num_frames < 1:
        num_frames = 1

    frame_paths: list[str] = []

    for i in range(num_frames):
        seek_time = min(i * interval_sec, duration - 1)
        frame_path = os.path.join(output_dir, f"frame_{i:03d}.jpg")

        cmd = [
            FFMPEG_PATH,
            "-ss", str(seek_time),
            "-i", video_path,
            "-vframes", "1",
            "-q:v", "8",
            "-y",
            frame_path,
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            await proc.wait()

            if os.path.isfile(frame_path) and os.path.getsize(frame_path) > 100:
                frame_paths.append(frame_path)
        except Exception:
            pass

    logger.info("Extracted %d keyframes from %s", len(frame_paths), video_path)
    return frame_paths


async def _get_duration(video_path: str) -> float:
    """Get video duration in seconds using ffprobe."""
    ffprobe = FFMPEG_PATH.replace("ffmpeg.exe", "ffprobe.exe").replace("ffmpeg", "ffprobe")
    cmd = [
        ffprobe,
        "-v", "quiet",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        video_path,
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    stdout, _ = await proc.communicate()
    return float(stdout.decode().strip())
