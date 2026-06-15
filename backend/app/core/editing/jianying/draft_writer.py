"""Jianying native draft writer — generates a Jianying-compatible draft directory.

Strategy: Generate draft_content.json + draft_meta_info.json directly,
matching the known Jianying desktop format structure.

Format reference (CapCut/Jianying desktop v3+):
- draft_content.json: { "tracks": [...], "materials": {...} }
- draft_meta_info.json: { "draft_name", "draft_id", "platform" }
- Time: microseconds (us)
- Tracks: { "id": "V1", "type": "video", "segments": [...] }
- Segments: { "id": "...", "material_id": "...", "target_timerange": {...}, "source_timerange": {...} }
"""

import json
import uuid
import shutil
from pathlib import Path
from .timebase import seconds_to_jianying_time
from .text_style_mapper import get_style_for_block
from .draft_schema import JiDraftProject, JiTrack, JiSegment, JiMaterial


def build_draft(
    task_dir: Path,
    version: str,
    packaging_plan: dict,
    assets: dict,
    output_dir: Path,
    tts_speed: float = 1.0,
) -> Path:
    """Build a complete Jianying draft directory.

    Returns the path to the created draft directory.
    """
    draft_dir = output_dir / f"jianying_draft_{version}"
    draft_dir.mkdir(parents=True, exist_ok=True)

    blocks = packaging_plan.get("subtitle_blocks", [])
    visual = packaging_plan.get("visual_plan", [])
    voiceover = packaging_plan.get("voiceover_plan", {})
    vis_by_id = {v["block_id"]: v for v in visual}

    # ── Build materials ──
    materials = _build_materials(task_dir, version)

    # ── Build tracks ──
    tracks = []

    # V1: Video track
    v1 = _build_video_track(blocks, vis_by_id, tts_speed)
    tracks.append(v1)

    # A1: Audio track (TTS/beep placeholder)
    a1 = _build_audio_track(voiceover, tts_speed)
    tracks.append(a1)

    # S1: Subtitle track
    s1 = _build_subtitle_track(blocks, tts_speed)
    tracks.append(s1)

    # TC1: Text card track (warnings only)
    tc1 = _build_textcard_track(blocks, tts_speed)
    if tc1["segments"]:
        tracks.append(tc1)

    # ── Calculate total duration ──
    total_duration_us = 0
    for track in tracks:
        for seg in track["segments"]:
            end = seg.get("target_timerange", {}).get("duration", 0)
            if isinstance(end, dict):
                end = end.get("duration", 0)
            total_duration_us = max(total_duration_us, end)

    # ── Build draft_content.json ──
    content = {
        "tracks": tracks,
        "materials": materials,
        "canvas": {
            "width": 1080,
            "height": 1920,
            "ratio": "9:16",
        },
        "fps": 30,
        "duration": total_duration_us,
        "platform": {"os": "win", "version": "3.0.0"},
    }

    # ── Build draft_meta_info.json ──
    draft_id = str(uuid.uuid4())
    meta = {
        "draft_id": draft_id,
        "draft_name": f"douyin_clip_{version}",
        "draft_folder": f"jianying_draft_{version}",
        "tm_draft_create": 0,
        "tm_draft_modified": 0,
        "platform": "desktop",
        "draft_version": 3,
        "export_setting": {
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "codec": "h264",
            "bitrate": "high",
        },
    }

    # ── Write files ──
    (draft_dir / "draft_content.json").write_text(
        json.dumps(content, ensure_ascii=False), encoding="utf-8")
    (draft_dir / "draft_meta_info.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Copy assets
    _copy_assets(task_dir, draft_dir, version)

    return draft_dir


def _build_materials(task_dir: Path, version: str) -> dict:
    """Build the materials section of draft_content.json."""
    vid_path = task_dir / "video.mp4"
    audio_path = task_dir / f"tts_placeholder_{version}.mp3"

    materials = {"videos": [], "audios": [], "texts": []}

    # Video material
    if vid_path.exists():
        vid_id = str(uuid.uuid4())
        materials["videos"].append({
            "id": vid_id,
            "path": "video.mp4",
            "duration": seconds_to_jianying_time(_probe_duration(vid_path)),
            "width": 1080, "height": 1920,
            "fps": 30,
            "type": "video",
        })

    # Audio material
    if audio_path.exists():
        audio_id = str(uuid.uuid4())
        materials["audios"].append({
            "id": audio_id,
            "path": f"tts_{version}.mp3",
            "duration": seconds_to_jianying_time(_probe_duration(audio_path)),
            "type": "audio",
        })

    # Text materials for subtitle styles
    materials["texts"].append({
        "id": "material_text_default",
        "type": "text",
        "style": "default",
        "font_size": 9.0,
        "font_color": "#FFFFFF",
    })
    materials["texts"].append({
        "id": "material_text_warning",
        "type": "text",
        "style": "warning",
        "font_size": 11.0,
        "font_color": "#FF4444",
        "background_color": "#88000044",
        "bold": True,
    })

    return materials


def _build_video_track(blocks, vis_by_id, tts_speed) -> dict:
    """Build V1 video track segments."""
    segments = []
    clock_us = 0
    vid_mat_id = _find_material_id("video")

    for b in blocks:
        vm = vis_by_id.get(b["block_id"], {})
        dur_s = b.get("duration_estimate", 2.0) / tts_speed
        dur_us = seconds_to_jianying_time(dur_s)
        vtype = vm.get("visual_type", "doctor_talking")

        segment = {
            "id": _gen_seg_id("V", b["block_id"]),
            "material_id": vid_mat_id,
            "target_timerange": {"start": clock_us, "duration": dur_us},
            "source_timerange": {"start": 0, "duration": dur_us},
            "speed": 1.0,
            "clip_type": vtype,
            "block_id": b["block_id"],
        }
        segments.append(segment)
        clock_us += dur_us

    return {"id": "V1", "type": "video", "segments": segments, "is_muted": False}


def _build_audio_track(voiceover, tts_speed) -> dict:
    """Build A1 audio track."""
    audio_mat_id = _find_material_id("audio")
    est_dur_s = voiceover.get("estimated_duration", 30) / tts_speed
    return {
        "id": "A1",
        "type": "audio",
        "segments": [{
            "id": _gen_seg_id("A", "TTS"),
            "material_id": audio_mat_id,
            "target_timerange": {"start": 0, "duration": seconds_to_jianying_time(est_dur_s)},
            "source_timerange": {"start": 0, "duration": seconds_to_jianying_time(est_dur_s)},
            "speed": tts_speed,
            "volume": 1.0,
            "block_id": "AUDIO_TTS",
        }],
        "is_muted": False,
    }


def _build_subtitle_track(blocks, tts_speed) -> dict:
    """Build S1 subtitle track with text segments."""
    segments = []
    clock_us = 0

    for b in blocks:
        dur_s = b.get("duration_estimate", 2.0) / tts_speed
        dur_us = seconds_to_jianying_time(dur_s)
        is_warn = b.get("medical_warning_flag", False)
        is_hl = bool(b.get("emphasis_words"))
        style = get_style_for_block(is_warn, is_hl)

        segment = {
            "id": _gen_seg_id("S", b["block_id"]),
            "material_id": "material_text_warning" if is_warn else "material_text_default",
            "target_timerange": {"start": clock_us, "duration": dur_us},
            "content": {"text": b.get("text", ""), "style": style},
            "type": "text",
            "block_id": b["block_id"],
            "is_warning": is_warn,
            "emphasis_words": b.get("emphasis_words", []),
        }
        segments.append(segment)
        clock_us += dur_us

    return {"id": "S1", "type": "text", "segments": segments, "is_muted": False}


def _build_textcard_track(blocks, tts_speed) -> dict:
    """Build TC1 text card track for warnings."""
    segments = []
    clock_us = 0

    for b in blocks:
        dur_s = b.get("duration_estimate", 2.0) / tts_speed
        dur_us = seconds_to_jianying_time(dur_s)

        if b.get("medical_warning_flag"):
            segments.append({
                "id": _gen_seg_id("TC", b["block_id"]),
                "material_id": "material_text_warning",
                "target_timerange": {"start": clock_us, "duration": dur_us},
                "content": {
                    "text": b.get("text", ""),
                    "style": {
                        "font_size": 10.0,
                        "font_color": "#FF4444",
                        "background_color": "#CC0000CC",
                        "background_alpha": 0.8,
                        "bold": True,
                        "position": "center",
                    },
                },
                "type": "sticker",
                "block_id": b["block_id"],
                "is_warning_card": True,
            })
        clock_us += dur_us

    return {"id": "TC1", "type": "sticker", "segments": segments, "is_muted": False}


def _copy_assets(task_dir: Path, draft_dir: Path, version: str) -> None:
    """Copy video and audio assets into the draft directory."""
    vid_src = task_dir / "video.mp4"
    if vid_src.exists():
        shutil.copy2(vid_src, draft_dir / "video.mp4")

    audio_src = task_dir / f"tts_placeholder_{version}.mp3"
    if audio_src.exists():
        shutil.copy2(audio_src, draft_dir / f"tts_{version}.mp3")


def _gen_seg_id(prefix: str, block_id: str) -> str:
    return f"{prefix}_{block_id}_{uuid.uuid4().hex[:8]}"


def _find_material_id(asset_type: str) -> str:
    """Generate a material ID for a track type. The actual IDs are resolved at build time."""
    return f"material_{asset_type}_{uuid.uuid4().hex[:12]}"


def _probe_duration(path: Path) -> float:
    try:
        import subprocess
        ffprobe = Path(__file__).resolve().parent.parent.parent.parent.parent / "ffprobe.exe"
        if ffprobe.exists():
            r = subprocess.run([str(ffprobe), "-v", "quiet", "-show_entries",
                               "format=duration", "-of", "csv=p=0", str(path)],
                              capture_output=True, text=True, timeout=15)
            return float(r.stdout.strip())
    except Exception:
        pass
    return 30.0
