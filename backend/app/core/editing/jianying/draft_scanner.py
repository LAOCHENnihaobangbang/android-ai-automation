"""Jianying draft scanner — reads a template draft to understand internal structure."""

import json
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class TemplateScanReport:
    draft_dir: str = ""
    json_files: list[str] = field(default_factory=list)
    main_content_file: str = ""
    meta_file: str = ""
    has_video_track: bool = False
    has_audio_track: bool = False
    has_text_track: bool = False
    has_warning_text: bool = False
    time_unit: str = "microseconds"
    detected_tracks: list[dict] = field(default_factory=list)
    canvas_width: int = 1080
    canvas_height: int = 1920
    fps: int = 30
    material_count: int = 0
    segment_count: int = 0
    errors: list[str] = field(default_factory=list)
    raw_structure_hint: dict = field(default_factory=dict)


def scan_draft(draft_dir: Path) -> TemplateScanReport:
    """Scan a Jianying draft directory and report its structure."""
    report = TemplateScanReport(draft_dir=str(draft_dir))

    if not draft_dir.exists():
        report.errors.append(f"Draft directory not found: {draft_dir}")
        return report

    # Find all JSON files
    report.json_files = [f.name for f in draft_dir.glob("*.json")]
    if not report.json_files:
        report.errors.append("No JSON files found in draft directory")
        return report

    # Try each JSON file to find the main content file
    # Jianying typically uses: draft_content.json (main) + draft_meta_info.json
    for jf in sorted(report.json_files):
        path = draft_dir / jf
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue

        # Heuristic: main content file has "tracks" or "materials"
        if _looks_like_content(data):
            report.main_content_file = jf
            report.raw_structure_hint = {
                "top_keys": list(data.keys())[:20],
                "has_tracks": "tracks" in data,
                "has_materials": "materials" in data,
            }

            # Parse tracks
            tracks = data.get("tracks", [])
            for t in tracks:
                report.detected_tracks.append({
                    "track_id": t.get("id", t.get("track_id", "?")),
                    "track_type": t.get("type", t.get("track_type", "?")),
                    "segment_count": len(t.get("segments", [])),
                })
                ttype = str(t.get("type", "")).lower()
                if "video" in ttype:
                    report.has_video_track = True
                elif "audio" in ttype:
                    report.has_audio_track = True
                elif "text" in ttype or "subtitle" in ttype:
                    report.has_text_track = True

            # Check for warning text
            for t in tracks:
                for seg in t.get("segments", []):
                    txt = str(seg.get("text", "")).lower()
                    if any(w in txt for w in ["警告", "warning", "注意", "caution"]):
                        report.has_warning_text = True
                        break

            report.segment_count = sum(len(t.get("segments", [])) for t in tracks)

            # Check materials
            mats = data.get("materials", {})
            report.material_count = len(mats.get("videos", [])) + len(mats.get("audios", [])) + len(mats.get("texts", []))

            # Detect time unit from first segment duration
            for t in tracks:
                for seg in t.get("segments", []):
                    dur = seg.get("duration", 0)
                    if dur > 0:
                        if dur > 100_000:
                            report.time_unit = "microseconds"
                        elif dur > 1000:
                            report.time_unit = "milliseconds"
                        break
                break

            # Canvas info
            canvas = data.get("canvas", data.get("ratio", {}))
            report.canvas_width = canvas.get("width", 1080) if isinstance(canvas, dict) else 1080
            report.canvas_height = canvas.get("height", 1920) if isinstance(canvas, dict) else 1920
            report.fps = data.get("fps", data.get("frame_rate", 30))

        elif _looks_like_meta(data):
            report.meta_file = jf

    return report


def _looks_like_content(data: dict) -> bool:
    """Heuristic: does this JSON look like the main content file?"""
    keys = set(str(k).lower() for k in data.keys())
    content_indicators = {"tracks", "materials", "segments", "resources", "clips"}
    return bool(keys & content_indicators)


def _looks_like_meta(data: dict) -> bool:
    """Heuristic: does this JSON look like draft metadata?"""
    keys = set(str(k).lower() for k in data.keys())
    meta_indicators = {"draft_name", "project_name", "created_at", "version", "platform"}
    return bool(keys & meta_indicators)
