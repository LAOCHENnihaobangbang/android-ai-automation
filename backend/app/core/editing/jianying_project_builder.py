"""v0.9.0: Jianying project plan builder — converts packaging plan to editable track structure."""

import json
from pathlib import Path
from .project_schema import Project, Track, Clip, SubtitleClip, AudioClip, TextCard, HighlightStyle, ExportSettings
from .asset_manager import AssetManifest


def build_jianying_project(
    packaging_plan: dict,
    assets: AssetManifest,
    version: str,
    tts_speed: float = 1.0,
) -> dict:
    """Build a Jianying-compatible project plan from a packaging plan."""

    blocks = packaging_plan.get("subtitle_blocks", [])
    visual = packaging_plan.get("visual_plan", [])
    highlights = packaging_plan.get("highlight_plan", [])
    voiceover = packaging_plan.get("voiceover_plan", {})
    export = packaging_plan.get("export_settings", {})

    vis_by_id = {v["block_id"]: v for v in visual}
    target_dur = packaging_plan.get("target_duration", 0)

    # ── Project ──
    project = {
        "project_name": f"douyin_clip_{version}",
        "version": version,
        "target_duration": target_dur,
        "script_type": packaging_plan.get("script_type", "semantic_rewrite"),
        "tracks": [],
        "highlight_styles": [],
        "asset_paths": assets.to_dict(),
        "export_settings": {
            "resolution": export.get("resolution", "1080x1920"),
            "fps": export.get("fps", 30),
            "codec": "h264",
            "bitrate": "8M",
        },
    }

    # ── Track 1: Video ──
    video_track = {
        "track_id": "V1",
        "track_type": "video",
        "muted": False,
        "clips": [],
    }
    video_clock = 0.0
    for i, b in enumerate(blocks):
        vm = vis_by_id.get(b["block_id"], {})
        dur = b.get("duration_estimate", 2.0)
        vtype = vm.get("visual_type", "text_card")

        # Build source clip info
        src_range = vm.get("source_time_range", "")
        src_start = _parse_time_range_start(src_range) if src_range else 0.0
        src_end = src_start + dur if src_start >= 0 else dur

        video_track["clips"].append({
            "clip_id": f"V_{b['block_id']}",
            "source": assets.video_source if vtype != "text_card" else "",
            "start": round(video_clock, 3),
            "duration": round(dur, 3),
            "source_start": round(src_start, 3) if vtype != "text_card" else 0,
            "source_end": round(src_end, 3) if vtype != "text_card" else 0,
            "visual_type": vtype,
            "crop_mode": vm.get("crop_mode", "center"),
            "zoom_suggestion": vm.get("zoom_suggestion", ""),
            "is_text_card": vtype == "text_card",
            "block_id": b["block_id"],
            "text": b["text"][:30] if vtype == "text_card" else "",
        })
        video_clock += dur

    project["tracks"].append(video_track)

    # ── Track 2: Audio (TTS placeholder) ──
    audio_track = {
        "track_id": "A1",
        "track_type": "audio",
        "muted": False,
        "clips": [],
    }
    audio_track["clips"].append({
        "clip_id": "A_TTS",
        "source": assets.tts_placeholder,
        "start": 0.0,
        "duration": round(voiceover.get("estimated_duration", 0) / tts_speed, 2),
        "volume": 1.0,
        "speed": tts_speed,
        "is_tts": True,
    })

    # Warning-specific audio marker
    for pp in voiceover.get("pause_points", []):
        if any(w in pp.get("text", "") for w in ["不能", "不适合", "辨证", "注意"]):
            audio_track["clips"].append({
                "clip_id": f"A_WARN_{pp.get('after_block', '')}",
                "source": "",
                "start": round(pp.get("cumulative_secs", 0), 3),
                "duration": 0.5,
                "volume": 0.8,
                "is_warning_beep": True,
            })

    project["tracks"].append(audio_track)

    # ── Track 3: Subtitles ──
    sub_track = {
        "track_id": "S1",
        "track_type": "subtitle",
        "clips": [],
    }
    for b in blocks:
        style = "warning" if b.get("medical_warning_flag") else "default"
        sub_track["clips"].append({
            "clip_id": f"S_{b['block_id']}",
            "text": b["text"],
            "start": round(b.get("start_estimate", 0), 3),
            "duration": round(b.get("duration_estimate", 2), 3),
            "style": style,
            "font_size": 52 if style == "warning" else 48,
            "color": "#FF4444" if style == "warning" else "#FFFFFF",
            "bg_color": "#88000044" if style == "warning" else "",
            "position": "bottom",
            "emphasis_words": b.get("emphasis_words", []),
            "medical_warning_flag": b.get("medical_warning_flag", False),
        })

    project["tracks"].append(sub_track)

    # ── Track 4: Text cards (warnings / summaries) ──
    tc_track = {
        "track_id": "TC1",
        "track_type": "text_card",
        "clips": [],
    }
    for b in blocks:
        if b.get("medical_warning_flag"):
            tc_track["clips"].append({
                "card_id": f"TC_{b['block_id']}",
                "text": b["text"],
                "start": round(b.get("start_estimate", 0), 3),
                "duration": round(b.get("duration_estimate", 2), 3),
                "bg_color": "#CC0000AA",
                "text_color": "#FFFFFF",
                "font_size": 40,
                "is_warning": True,
                "emphasis_words": b.get("emphasis_words", []),
            })

    project["tracks"].append(tc_track)

    # ── Highlight styles ──
    for h in highlights:
        project["highlight_styles"].append({
            "name": h["word"],
            "anim_type": h.get("style", "bold_color"),
            "color": h.get("color", "#FFD700"),
            "duration_frames": 15,
            "applies_to": h.get("block_ids", []),
        })

    return project


def save_jianying_project(project: dict, output_dir: Path, version: str) -> Path:
    path = output_dir / f"jianying_project_plan_{version}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _parse_time_range_start(time_range: str) -> float:
    """Parse 'HH:MM:SS' or 'HH:MM:SS.sss' to seconds."""
    if not time_range:
        return 0.0
    parts = time_range.replace("-", ":").split(":")
    if len(parts) >= 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    return 0.0
