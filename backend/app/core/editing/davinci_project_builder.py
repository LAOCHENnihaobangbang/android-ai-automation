"""v0.9.0: DaVinci Resolve project plan builder — FCPXML-compatible timeline."""

import json
from pathlib import Path
from .asset_manager import AssetManifest


def build_davinci_project(
    packaging_plan: dict,
    assets: AssetManifest,
    version: str,
    tts_speed: float = 1.0,
) -> dict:
    """Build a DaVinci-compatible project plan (JSON + FCPXML draft)."""

    blocks = packaging_plan.get("subtitle_blocks", [])
    visual = packaging_plan.get("visual_plan", [])
    voiceover = packaging_plan.get("voiceover_plan", {})
    highlights = packaging_plan.get("highlight_plan", [])

    vis_by_id = {v["block_id"]: v for v in visual}
    target_dur = packaging_plan.get("target_duration", 0)

    # ── FCPXML structure ──
    fcpxml = _build_fcpxml(blocks, vis_by_id, voiceover, assets, version, tts_speed)

    # ── JSON plan structure (DaVinci readable) ──
    project = {
        "project_name": f"douyin_clip_{version}",
        "version": version,
        "target_duration": target_dur,
        "timeline_fps": 30,
        "resolution": "1080x1920",
        "fcpxml_summary": fcpxml,
        "tracks": [],
        "color_grading": {
            "text_cards": {"contrast": 1.2, "saturation": 0.8},
            "warning_cards": {"contrast": 1.4, "saturation": 0.6, "tint": "red"},
        },
        "audio_mix": {
            "tts_track": {"volume_db": 0, "eq_preset": "vocal_enhance"},
            "warning_beeps": {"volume_db": -3},
        },
        "highlight_effects": [],
        "asset_paths": assets.to_dict(),
    }

    # ── Tracks ──
    # V1: Video
    v1 = {"track_id": "V1", "track_type": "video", "clips": []}
    clock = 0.0
    for b in blocks:
        vm = vis_by_id.get(b["block_id"], {})
        dur = b.get("duration_estimate", 2.0)
        vtype = vm.get("visual_type", "text_card")
        v1["clips"].append({
            "clip_id": f"V_{b['block_id']}",
            "start": round(clock, 3),
            "duration": round(dur, 3),
            "visual_type": vtype,
            "crop": vm.get("crop_mode", "center"),
            "zoom": vm.get("zoom_suggestion", ""),
            "is_text_card": vtype == "text_card",
            "block_ref": b["block_id"],
        })
        clock += dur
    project["tracks"].append(v1)

    # A1: Audio
    est_dur = voiceover.get("estimated_duration", 0) / tts_speed
    a1 = {"track_id": "A1", "track_type": "audio", "clips": [{
        "clip_id": "A_TTS",
        "source": assets.tts_placeholder,
        "start": 0.0,
        "duration": round(est_dur, 2),
        "speed": tts_speed,
    }]}
    project["tracks"].append(a1)

    # S1: Subtitles
    s1 = {"track_id": "S1", "track_type": "subtitle", "clips": []}
    for b in blocks:
        is_warn = b.get("medical_warning_flag", False)
        s1["clips"].append({
            "clip_id": f"S_{b['block_id']}",
            "text": b["text"],
            "start": round(b.get("start_estimate", 0), 3),
            "duration": round(b.get("duration_estimate", 2), 3),
            "style": "warning" if is_warn else "default",
            "fusion_title_style": "Text+RedOutline" if is_warn else "Text+White",
        })
    project["tracks"].append(s1)

    # Highlight effects
    for h in highlights:
        project["highlight_effects"].append({
            "word": h["word"],
            "davinci_ofx": "Glow" if h.get("style") == "pop_in" else "TextColor",
            "color": h.get("color", "#FFD700"),
            "block_ids": h.get("block_ids", []),
        })

    return project


def _build_fcpxml(blocks, vis_by_id, voiceover, assets, version, tts_speed) -> dict:
    """Build an FCPXML-compatible structure summary."""
    return {
        "format": "fcpxml",
        "version": "1.9",
        "timeline": {
            "name": f"douyin_{version}",
            "duration_secs": sum(b.get("duration_estimate", 2) for b in blocks),
            "resources": [
                {"id": "r1", "name": "video_source", "src": assets.video_source},
                {"id": "r2", "name": "tts_audio", "src": assets.tts_placeholder},
            ],
        },
        "note": "Full FCPXML generation requires clip-level asset IDs and transition data. This is a structure summary.",
    }


def save_davinci_project(project: dict, output_dir: Path, version: str) -> Path:
    path = output_dir / f"davinci_project_plan_{version}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
