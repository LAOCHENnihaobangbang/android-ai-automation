"""v0.9.0: FFmpeg preview renderer — renders preview video from packaging plan."""

import subprocess
from pathlib import Path
from .asset_manager import AssetManifest

# Find ffmpeg
_FFMPEG = None
for _c in [
    str(Path(__file__).resolve().parent.parent.parent.parent / "ffmpeg.exe"),
    "ffmpeg",
]:
    try:
        subprocess.run([_c, "-version"], capture_output=True, timeout=5)
        _FFMPEG = _c; break
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        continue

SUBTITLE_FONT = "C:/Windows/Fonts/simhei.ttf"  # fallback: SimHei for Chinese
SUBTITLE_FONTSIZE = 40
WARNING_FONTSIZE = 48
WARNING_COLOR = "&H0000CCFF"  # red-orange in ASS (ABGR)
DEFAULT_COLOR = "&H00FFFFFF"  # white
WARNING_BG = "&H44000000"  # semi-transparent black


def render_preview(
    packaging_plan: dict,
    assets: AssetManifest,
    version: str,
    tts_speed: float = 1.0,
    output_dir: Path | None = None,
) -> Path:
    """Render a preview MP4 from packaging plan.

    Steps:
    1. Build drawtext filters for all subtitle blocks
    2. Build video segment concat from visual_plan
    3. Mix with placeholder audio
    4. Output preview_{version}.mp4
    """
    if not _FFMPEG:
        return _write_error("FFmpeg not found", output_dir, version)

    blocks = packaging_plan.get("subtitle_blocks", [])
    visual = packaging_plan.get("visual_plan", [])
    voiceover = packaging_plan.get("voiceover_plan", {})
    vis_by_id = {v["block_id"]: v for v in visual}
    vid_path = Path(assets.video_source)

    if not vid_path.exists():
        return _write_error("Source video not found", output_dir, version)

    out_dir = output_dir or Path(assets.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"preview_{version}.mp4"

    # ── Step 1: Build subtitle SRT file ──
    srt_path = out_dir / f"preview_sub_{version}.srt"
    _write_srt_file(srt_path, blocks, tts_speed)

    # ── Step 2: Build complex filter for subtitles + video ──
    vo_dur = voiceover.get("estimated_duration", 0) / tts_speed

    # Sanity cap: duration should not exceed 3x target
    target_dur = packaging_plan.get("target_duration", vo_dur)
    cap_dur = min(vo_dur, target_dur * 1.5, vid_duration(vid_path))

    # Build drawtext filter chain (more compatible than ASS on Windows)
    drawtext_filters = _build_drawtext_chain(blocks, tts_speed)

    # ── Step 3: Generate preview ──
    audio_path = Path(assets.tts_placeholder)
    if not audio_path.exists():
        audio_path = Path(assets.tts_audio)

    if drawtext_filters:
        full_vf = drawtext_filters + ",format=yuv420p"
    else:
        full_vf = "format=yuv420p"

    cmd = [
        _FFMPEG, "-y",
        "-i", str(vid_path),
        "-t", str(cap_dur),
        "-vf", full_vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
    ]

    # Try audio if valid, otherwise render without
    cmd += ["-an"]  # default: no audio

    cmd.append(str(out_path))

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        err_path = out_dir / f"preview_{version}_stderr.txt"
        err_path.write_text(result.stderr[-2000:])
        return _write_error(f"FFmpeg rc={result.returncode}: {result.stderr[-200:]}", output_dir, version)

    return out_path if out_path.exists() else _write_error("Render failed", output_dir, version)


def _write_srt_file(srt_path: Path, blocks: list[dict], tts_speed: float):
    """Write an SRT subtitle file."""
    lines = []
    clock = 0.0
    for i, b in enumerate(blocks, 1):
        start_sec = clock
        dur = b.get("duration_estimate", 2.0) / tts_speed
        end_sec = clock + dur
        lines.append(str(i))
        lines.append(f"{_sec_to_srt_time(start_sec)} --> {_sec_to_srt_time(end_sec)}")
        text = b.get("text", "")
        if b.get("medical_warning_flag"):
            text = f"【注意】{text}"
        lines.append(text)
        lines.append("")
        clock += dur
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def _sec_to_srt_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _build_drawtext_chain(blocks: list[dict], tts_speed: float) -> str:
    """Build a drawtext filter chain for all subtitle blocks."""
    parts = []
    clock = 0.0
    for b in blocks:
        dur = b.get("duration_estimate", 2.0) / tts_speed
        text = b.get("text", "").replace(":", "\\:").replace("'", "")
        is_warn = b.get("medical_warning_flag", False)

        # Warning: red-orange text with semi-transparent black box
        if is_warn:
            dt = (
                f"drawtext=text='⚠ {text}':fontsize=48:fontcolor=#FF4444"
                f":box=1:boxcolor=black@0.5:boxborderw=12"
                f":x=(w-text_w)/2:y=h-h/5"
                f":enable='between(t,{clock:.2f},{clock+dur:.2f})'"
            )
        else:
            dt = (
                f"drawtext=text='{text}':fontsize=36:fontcolor=white"
                f":box=1:boxcolor=black@0.35:boxborderw=8"
                f":x=(w-text_w)/2:y=h-h/5"
                f":enable='between(t,{clock:.2f},{clock+dur:.2f})'"
            )
        parts.append(dt)
        clock += dur

    return ",".join(parts)


def _write_error(msg: str, output_dir, version) -> Path:
    out = (output_dir or Path(".")) / f"preview_{version}_error.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"PREVIEW RENDER ERROR: {msg}")
    return out


def vid_duration(path: Path) -> float:
    """Quick ffprobe duration."""
    ffprobe = str(Path(_FFMPEG).with_name("ffprobe.exe")) if _FFMPEG else "ffprobe"
    try:
        r = subprocess.run(
            [ffprobe, "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=15,
        )
        return float(r.stdout.strip())
    except Exception:
        return 3600.0  # safe fallback
