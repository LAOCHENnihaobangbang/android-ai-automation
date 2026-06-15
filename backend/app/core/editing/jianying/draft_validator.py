"""Jianying draft validator — checks generated draft for correctness."""

import json
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class DraftValidation:
    draft_dir: str = ""
    version: str = ""
    checks: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pass_: bool = False


def validate_draft(draft_dir: Path, packaging_plan: dict, version: str) -> DraftValidation:
    """Run comprehensive validation on a generated Jianying draft."""
    v = DraftValidation(draft_dir=str(draft_dir), version=version)

    # 1. Draft directory exists
    v.checks.append(_check("draft_dir_exists", draft_dir.exists(),
                          f"Directory not found: {draft_dir}"))

    # 2. Content JSON exists and parses
    content_path = draft_dir / "draft_content.json"
    content_ok = content_path.exists()
    v.checks.append(_check("content_json_exists", content_ok,
                          "draft_content.json missing"))
    content = {}
    if content_ok:
        try:
            content = json.loads(content_path.read_text(encoding="utf-8"))
            v.checks.append(_check("content_json_valid", True, ""))
        except Exception as e:
            v.checks.append(_check("content_json_valid", False, str(e)))
            return v

    # 3. Meta JSON exists
    meta_path = draft_dir / "draft_meta_info.json"
    v.checks.append(_check("meta_json_exists", meta_path.exists(),
                          "draft_meta_info.json missing"))

    # 4. Video asset
    vid = draft_dir / "video.mp4"
    v.checks.append(_check("video_asset_exists", vid.exists(),
                          "video.mp4 not found in draft"))

    # 5. Audio asset
    audio = draft_dir / f"tts_{version}.mp3"
    audio_ok = audio.exists()
    v.checks.append(_check("audio_asset_exists", audio_ok,
                          f"tts_{version}.mp3 not found"))

    # 6. Tracks exist
    tracks = content.get("tracks", [])
    track_ids = {t.get("id", ""): t for t in tracks}
    required = ["V1", "A1", "S1"]
    for r in required:
        v.checks.append(_check(f"track_{r}_exists", r in track_ids,
                              f"Track {r} missing"))

    # 7. Subtitle count matches
    blocks = packaging_plan.get("subtitle_blocks", [])
    s1 = track_ids.get("S1", {})
    s1_segments = s1.get("segments", [])
    sub_match = len(s1_segments) == len(blocks)
    v.checks.append(_check("subtitle_count_match", sub_match,
                          f"S1: {len(s1_segments)} segments, expected {len(blocks)}"))

    # 8. Warning count
    warning_blocks = [b for b in blocks if b.get("medical_warning_flag")]
    tc1 = track_ids.get("TC1", {})
    tc1_segments = tc1.get("segments", [])
    warn_ok = len(tc1_segments) >= len(warning_blocks)
    v.checks.append(_check("warning_cards_exist", warn_ok,
                          f"TC1: {len(tc1_segments)} cards, expected {len(warning_blocks)}+"))

    # 9. Block ID traceability
    s1_ids = {s.get("block_id", "") for s in s1_segments}
    block_ids = {b["block_id"] for b in blocks}
    missing_ids = block_ids - s1_ids - {""}
    trace_ok = len(missing_ids) == 0
    v.checks.append(_check("block_id_traceable", trace_ok,
                          f"Missing block_ids: {missing_ids}" if not trace_ok else ""))

    # 10. All segment durations > 0
    bad_segs = []
    for t in tracks:
        for s in t.get("segments", []):
            dur = s.get("target_timerange", {}).get("duration", 0)
            if dur <= 0:
                bad_segs.append(s.get("id", "?"))
    v.checks.append(_check("all_durations_positive", not bad_segs,
                          f"Zero duration segments: {bad_segs}" if bad_segs else ""))

    # 11. No segments exceed project duration
    proj_dur = content.get("duration", 0)
    for t in tracks:
        for s in t.get("segments", []):
            start = s.get("target_timerange", {}).get("start", 0)
            dur = s.get("target_timerange", {}).get("duration", 0)
            if start + dur > proj_dur + 100_000:  # 0.1s tolerance
                v.warnings.append(f"Segment {s.get('id','?')} exceeds project duration")

    # Aggregate
    v.errors = [c["detail"] for c in v.checks if not c["ok"]]
    v.pass_ = len(v.errors) == 0
    return v


def _check(name: str, ok: bool, detail: str) -> dict:
    return {"check": name, "ok": ok, "detail": detail}


def save_validation(v: DraftValidation, output_dir: Path, version: str) -> Path:
    result = {
        "version": version,
        "draft_dir": v.draft_dir,
        "pass": v.pass_,
        "errors": v.errors,
        "warnings": v.warnings,
        "checks": v.checks,
    }
    path = output_dir / f"jianying_draft_validation_{version}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
