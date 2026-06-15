"""v0.8.0: Visual matcher — pairs subtitle blocks with original video segments."""

import json
from pathlib import Path
from .packaging_schema import VisualMatch, SubtitleBlock

# Maps source role to default visual treatment
VISUAL_TYPE_MAP = {
    "hook": "original_clip",
    "setup": "doctor_talking",
    "problem": "doctor_talking",
    "solution": "doctor_talking",
    "explanation": "doctor_talking",
    "example": "blackboard",
    "warning": "text_card",
    "summary": "original_clip",
    "cta": "text_card",
    "ending": "original_clip",
    "transition": "text_card",
    "demo": "freeze_frame",
}


def build_visual_plan(
    blocks: list[SubtitleBlock],
    source_mapping: list[dict],
    segment_map: list[dict] | None,
    version: str,
) -> list[VisualMatch]:
    """Match each subtitle block to a visual source.

    Priority:
    1. Exact source_mapping → SEG time range → visual type by role
    2. No mapping → text_card fallback
    3. Medical warning → text_card or freeze_frame with highlight
    """
    plan: list[VisualMatch] = []
    seg_index = _build_seg_index(segment_map or [])

    for block in blocks:
        # Find matching source from mapping
        source_info = _find_best_source(block.text, source_mapping)

        if source_info and source_info.get("source_seg"):
            seg = seg_index.get(source_info["source_seg"], {})
            visual_type = VISUAL_TYPE_MAP.get(seg.get("role", ""), "doctor_talking")
            time_range = seg.get("time_range", "")
            plan.append(VisualMatch(
                block_id=block.block_id,
                source_seg=source_info["source_seg"],
                source_time_range=time_range,
                visual_type=visual_type,
                crop_mode="center",
                zoom_suggestion="slow_zoom_in" if visual_type == "doctor_talking" else "",
                requires_manual_review=visual_type in ("freeze_frame", "blackboard"),
            ))
        elif block.medical_warning_flag:
            # Warnings get prominent text_card treatment
            plan.append(VisualMatch(
                block_id=block.block_id,
                visual_type="text_card",
                crop_mode="center",
                zoom_suggestion="warning_overlay",
                requires_manual_review=False,
            ))
        else:
            # Fallback: plain text_card
            visual_type = "text_card" if _looks_like_narration(block.text) else "doctor_talking"
            plan.append(VisualMatch(
                block_id=block.block_id,
                visual_type=visual_type,
                crop_mode="center",
                zoom_suggestion="" if visual_type == "doctor_talking" else "fade_in",
                requires_manual_review=visual_type == "text_card",
            ))

    return plan


def _build_seg_index(segment_map: list[dict]) -> dict[str, dict]:
    """Build a lookup index from SEG ID to segment info."""
    index: dict[str, dict] = {}
    for item in segment_map:
        seg_id = item.get("seg_id") or item.get("id") or ""
        if seg_id:
            index[seg_id] = {
                "role": item.get("role", item.get("seg_function", "")),
                "time_range": item.get("time_range", item.get("source", "")),
                "visual": item.get("visual", ""),
            }
    return index


def _find_best_source(text: str, mapping: list[dict]) -> dict | None:
    """Find the best source mapping entry for a given subtitle text."""
    for m in mapping:
        sentence = m.get("sentence", "")
        # Fuzzy match: the subtitle text should contain or be contained by the mapped sentence
        if sentence in text or text[:15] in sentence:
            source_ref = m.get("source", "")
            # Extract SEG_XXX if present
            seg_id = ""
            import re
            seg_match = re.search(r"SEG_\d+", source_ref)
            if seg_match:
                seg_id = seg_match.group(0)
            return {"source_seg": seg_id, "source_text": source_ref}
    return None


def _looks_like_narration(text: str) -> bool:
    """Heuristic: is this likely pure narration without visible speaker?"""
    narration_markers = ["总结", "需注意", "温馨提醒", "请记住", "记住", "建议"]
    return any(m in text for m in narration_markers)


def save_visual_plan(plan: list[VisualMatch], output_dir: Path, version: str) -> Path:
    data = []
    for v in plan:
        data.append({
            "block_id": v.block_id,
            "source_seg": v.source_seg,
            "source_time_range": v.source_time_range,
            "visual_type": v.visual_type,
            "crop_mode": v.crop_mode,
            "zoom_suggestion": v.zoom_suggestion,
            "requires_manual_review": v.requires_manual_review,
        })
    path = output_dir / f"visual_plan_{version}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
