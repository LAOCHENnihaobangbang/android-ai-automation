"""v0.8.0: Export plan generator — assembles final packaging plans from all layers."""

import json
from pathlib import Path

from .packaging_schema import PackagingPlan, EXPORT_PRESETS
from .subtitle_packager import build_subtitle_blocks
from .visual_matcher import build_visual_plan
from .highlight_engine import build_highlight_plan
from .voiceover_plan import build_voiceover_plan


def generate_final_packaging_plan(
    task_dir: Path, version: str, target_duration: int,
) -> dict:
    """Generate the complete packaging plan for one version.

    Inputs read from task_dir:
    - rewrite_script_{version}.md
    - source_mapping_{version}.json
    - segment_map.json

    Outputs written to task_dir:
    - subtitle_blocks_{version}.json
    - visual_plan_{version}.json
    - highlight_plan_{version}.json
    - voiceover_plan_{version}.json
    - final_packaging_plan_{version}.json
    """
    # ── Step 1: Read inputs ──
    script_path = task_dir / f"rewrite_script_{version}.md"
    mapping_path = task_dir / f"source_mapping_{version}.json"
    seg_path = task_dir / "segment_map.json"

    if not script_path.exists():
        return {"error": f"Script not found: {script_path}"}

    script_text = script_path.read_text(encoding="utf-8").strip()
    source_mapping = []
    if mapping_path.exists():
        source_mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    segment_map = []
    if seg_path.exists():
        seg_data = json.loads(seg_path.read_text(encoding="utf-8"))
        segment_map = seg_data if isinstance(seg_data, list) else seg_data.get("mappings", [])

    # ── Step 2: Build subtitle blocks ──
    blocks = build_subtitle_blocks(script_text, version)

    # ── Step 3: Build visual plan ──
    visual = build_visual_plan(blocks, source_mapping, segment_map, version)

    # ── Step 4: Build highlight plan ──
    highlights = build_highlight_plan(blocks, version)

    # ── Step 5: Build voiceover plan ──
    voiceover = build_voiceover_plan(blocks, script_text, version, target_duration)

    # ── Step 6: Assemble packaging plan ──
    total_sub_dur = sum(b.duration_estimate for b in blocks)
    all_have_visual = all(v.block_id in {v2.block_id for v2 in visual} for v in []) or len(visual) == len(blocks)
    warnings_visible = any(b.medical_warning_flag for b in blocks)

    plan = {
        "version": version,
        "target_duration": target_duration,
        "script_type": "semantic_rewrite",
        "total_subtitle_duration": round(total_sub_dur, 2),
        "medical_warnings_visible": warnings_visible,
        "all_blocks_have_visual": len(visual) == len(blocks),
        "subtitle_blocks": [
            {
                "block_id": b.block_id, "text": b.text,
                "start_estimate": b.start_estimate, "duration_estimate": b.duration_estimate,
                "line_count": b.line_count, "char_count": b.char_count,
                "emphasis_words": b.emphasis_words, "medical_warning_flag": b.medical_warning_flag,
            }
            for b in blocks
        ],
        "visual_plan": [
            {
                "block_id": v.block_id, "source_seg": v.source_seg,
                "source_time_range": v.source_time_range, "visual_type": v.visual_type,
                "crop_mode": v.crop_mode, "zoom_suggestion": v.zoom_suggestion,
                "requires_manual_review": v.requires_manual_review,
            }
            for v in visual
        ],
        "highlight_plan": [
            {"word": h.word, "block_ids": h.block_ids, "style": h.style,
             "color": h.color, "reason": h.reason}
            for h in highlights
        ],
        "voiceover_plan": {
            "estimated_duration": voiceover.estimated_duration,
            "speed": voiceover.speed,
            "pause_points": voiceover.pause_points,
            "warning_sentence": voiceover.warning_sentence,
            "requires_human_review": voiceover.requires_human_review,
        },
        "export_settings": EXPORT_PRESETS["jianying"],
    }

    # ── Step 7: Save intermediate files ──
    from .subtitle_packager import save_subtitle_blocks
    from .visual_matcher import save_visual_plan
    from .highlight_engine import save_highlight_plan
    from .voiceover_plan import save_voiceover_plan

    save_subtitle_blocks(blocks, task_dir, version)
    save_visual_plan(visual, task_dir, version)
    save_highlight_plan(highlights, task_dir, version)
    save_voiceover_plan(voiceover, task_dir, version)

    # Save final plan
    final_path = task_dir / f"final_packaging_plan_{version}.json"
    final_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    return plan


def generate_all_packaging_plans(task_dir: Path) -> dict[str, dict]:
    """Generate packaging plans for 30s, 60s, and 90s versions."""
    results = {}
    configs = [("30s", 30), ("60s", 60), ("90s", 90)]

    for version, target in configs:
        print(f"Generating packaging plan for {version}...")
        plan = generate_final_packaging_plan(task_dir, version, target)
        results[version] = plan
        print(f"  {version}: {len(plan.get('subtitle_blocks', []))} blocks, "
              f"{len(plan.get('highlight_plan', []))} highlights, "
              f"voiceover={plan.get('voiceover_plan', {}).get('estimated_duration', 0):.1f}s")

    return results
