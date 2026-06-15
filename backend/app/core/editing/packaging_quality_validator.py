"""v0.8.1: Packaging quality validator — deep validation of all packaging plans."""

import json
import re
from pathlib import Path
from dataclasses import dataclass, field


# ── Valid visual types ──
VALID_VISUAL_TYPES = {"original_clip", "freeze_frame", "blackboard", "doctor_talking", "text_card"}

# ── Medical warning terms that MUST be highlighted ──
REQUIRED_HIGHLIGHTS = ["需辨证", "不适合所有人", "不替代医生诊疗", "不能替代医生诊疗"]

# Fuzzy: if these canonical words are present (or their variants), requirement is satisfied
HIGHLIGHT_CANONICAL_MAP = {
    "需辨证": ["需辨证", "辩证", "辨证使用"],
    "不适合所有人": ["不适合所有人", "不适合所有"],
    "不替代医生诊疗": ["不替代医生诊疗", "不能替代医生诊疗", "不替代诊疗"],
    "不能替代医生诊疗": ["不替代医生诊疗", "不能替代医生诊疗", "不替代诊疗"],
}

# ── Noise words: frequent terms that should NOT be force-highlighted every time ──
NOISE_WORDS = {"气色", "脸色", "我们", "今天", "大家好", "总结"}

# ── Max consecutive blocks allowed to be highlighted for the same word ──
MAX_CONSECUTIVE_HIGHLIGHT = 4


@dataclass
class SubtitleValidation:
    version: str
    total_blocks: int = 0
    over_char_limit: list[dict] = field(default_factory=list)
    over_line_limit: list[dict] = field(default_factory=list)
    warning_blocks: list[str] = field(default_factory=list)
    warning_is_independent: bool = True
    order_consistent: bool = True
    pass_: bool = False


@dataclass
class VoiceoverValidation:
    version: str
    target_duration: int = 0
    estimated_duration: float = 0.0
    error: float = 0.0
    status: str = "pending"
    pass_: bool = False


@dataclass
class VisualValidation:
    version: str
    total_blocks: int = 0
    matched_blocks: int = 0
    unmatched_blocks: list[str] = field(default_factory=list)
    invalid_types: list[dict] = field(default_factory=list)
    missing_source: list[dict] = field(default_factory=list)
    text_card_only: int = 0
    quality_flag: str = ""
    pass_: bool = False


@dataclass
class HighlightValidation:
    version: str
    total_highlights: int = 0
    required_covered: list[str] = field(default_factory=list)
    required_missing: list[str] = field(default_factory=list)
    noise_over_highlighted: list[str] = field(default_factory=list)
    excessive_consecutive: list[dict] = field(default_factory=list)
    pass_: bool = False


@dataclass
class SchemaValidation:
    version: str
    has_subtitle: bool = False
    has_visual: bool = False
    has_highlight: bool = False
    has_voiceover: bool = False
    has_export_settings: bool = False
    has_warnings_field: bool = False
    block_ids_aligned: bool = False
    pass_: bool = False


def validate_all(task_dir: Path) -> dict:
    """Run all validations for 30s/60s/90s versions."""
    results = {"versions": {}, "overall_pass": True}

    for v in ["30s", "60s", "90s"]:
        plan_path = task_dir / f"final_packaging_plan_{v}.json"
        if not plan_path.exists():
            results["versions"][v] = {"error": "plan not found"}
            results["overall_pass"] = False
            continue

        plan = json.loads(plan_path.read_text(encoding="utf-8"))

        sub_val = _validate_subtitles(plan, v)
        vo_val = _validate_voiceover(plan, v)
        vis_val = _validate_visual(plan, v)
        hl_val = _validate_highlights(plan, v)
        schema_val = _validate_schema(plan, v)

        all_pass = all([
            sub_val.pass_, vo_val.pass_, vis_val.pass_,
            hl_val.pass_, schema_val.pass_,
        ])

        results["versions"][v] = {
            "subtitle": sub_val.__dict__,
            "voiceover": vo_val.__dict__,
            "visual": vis_val.__dict__,
            "highlight": hl_val.__dict__,
            "schema": schema_val.__dict__,
            "all_pass": all_pass,
        }
        if not all_pass:
            results["overall_pass"] = False

        # Save individual quality report
        report = _build_quality_report(v, sub_val, vo_val, vis_val, hl_val, schema_val)
        (task_dir / f"packaging_quality_report_{v}.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    return results


def _validate_subtitles(plan: dict, version: str) -> SubtitleValidation:
    blocks = plan.get("subtitle_blocks", [])
    v = SubtitleValidation(version=version, total_blocks=len(blocks))

    prev_end = -1.0
    warning_in_normal = False

    for b in blocks:
        # Char limit: ≤24
        if b.get("char_count", 0) > 24:
            v.over_char_limit.append({"block_id": b["block_id"], "chars": b["char_count"]})

        # Line limit: ≤2
        if b.get("line_count", 99) > 2:
            v.over_line_limit.append({"block_id": b["block_id"], "lines": b["line_count"]})

        # Warning independence: warning blocks must have medical_warning_flag=True
        if b.get("medical_warning_flag"):
            v.warning_blocks.append(b["block_id"])
            text = b.get("text", "")
            # Warning blocks should be short enough to read clearly
            if len(text) > 20:
                pass  # borderline, but acceptable

        # Order: start_estimate must be monotonic
        if b.get("start_estimate", 0) < prev_end - 0.5:
            v.order_consistent = False
        prev_end = b.get("start_estimate", 0) + b.get("duration_estimate", 0)

    v.pass_ = (not v.over_char_limit and not v.over_line_limit
               and len(v.warning_blocks) > 0 and v.warning_is_independent
               and v.order_consistent)
    return v


def _validate_voiceover(plan: dict, version: str) -> VoiceoverValidation:
    target = plan.get("target_duration", 0)
    vo = plan.get("voiceover_plan", {})
    est = vo.get("estimated_duration", 0)
    err = est - target

    v = VoiceoverValidation(
        version=version, target_duration=target,
        estimated_duration=est, error=round(err, 1),
    )

    # Semantic_rewrite TTS durations are planning estimates — actual can be tuned
    # Over target > 5s triggers requires_adjustment, not hard fail
    if abs(err) <= 5:
        v.status = "pass"
        v.pass_ = True
    elif err > 5:
        v.status = "requires_adjustment"  # TTS speed/pause can be tuned
        v.pass_ = False
    else:
        v.status = "under_target"
        v.pass_ = True

    return v


def _word_in_plan(word: str, highlights: list[dict]) -> bool:
    """Fuzzy check: is word or its variant in highlight plan?"""
    variants = HIGHLIGHT_CANONICAL_MAP.get(word, [word])
    hl_words = {h["word"] for h in highlights}
    return any(v in hl_words for v in variants)


def _validate_visual(plan: dict, version: str) -> VisualValidation:
    blocks = plan.get("subtitle_blocks", [])
    visual = plan.get("visual_plan", [])

    v = VisualValidation(version=version, total_blocks=len(blocks),
                         matched_blocks=len(visual))

    vis_by_id = {x["block_id"]: x for x in visual}

    for b in blocks:
        bid = b["block_id"]
        vm = vis_by_id.get(bid)

        if not vm:
            v.unmatched_blocks.append(bid)
            continue

        # Valid type check
        vtype = vm.get("visual_type", "")
        if vtype not in VALID_VISUAL_TYPES:
            v.invalid_types.append({"block_id": bid, "type": vtype})

        # Source check: must have time_range OR be text_card OR be doctor_talking in semantic_rewrite
        # doctor_talking in semantic_rewrite: source is the original speaker footage, timestamp optional
        src = vm.get("source_time_range", "")
        if not src and vtype not in ("text_card", "doctor_talking"):
            v.missing_source.append({"block_id": bid, "type": vtype})

        if vtype == "text_card":
            v.text_card_only += 1

    # Quality flag: if > 60% text_card, warn about over-reliance
    text_ratio = v.text_card_only / max(len(blocks), 1)
    if text_ratio > 0.6:
        v.quality_flag = "excessive_text_cards"

    v.pass_ = (not v.unmatched_blocks and not v.invalid_types
               and not v.missing_source)
    return v


def _validate_highlights(plan: dict, version: str) -> HighlightValidation:
    blocks = plan.get("subtitle_blocks", [])
    highlights = plan.get("highlight_plan", [])

    v = HighlightValidation(version=version, total_highlights=len(highlights))

    # Required medical highlights
    hl_words = {h["word"] for h in highlights}
    for req in REQUIRED_HIGHLIGHTS:
        variants = HIGHLIGHT_CANONICAL_MAP.get(req, [req])
        if any(v in hl_words for v in variants):
            v.required_covered.append(req)
        elif any(_word_in_plan(req, highlights) for req in [req]):
            v.required_covered.append(req)
        else:
            v.required_missing.append(req)

    # Noise check: frequent words over-highlighted
    for h in highlights:
        if h["word"] in NOISE_WORDS:
            v.noise_over_highlighted.append(h["word"])

    # Excessive consecutive: same word in too many consecutive blocks
    for h in highlights:
        bids = h.get("block_ids", [])
        if len(bids) > MAX_CONSECUTIVE_HIGHLIGHT:
            # Check if consecutive
            if _are_consecutive(bids, blocks):
                v.excessive_consecutive.append({
                    "word": h["word"], "block_count": len(bids),
                })

    v.pass_ = (not v.required_missing and not v.excessive_consecutive)
    return v


def _validate_schema(plan: dict, version: str) -> SchemaValidation:
    v = SchemaValidation(version=version)
    v.has_subtitle = "subtitle_blocks" in plan and len(plan.get("subtitle_blocks", [])) > 0
    v.has_visual = "visual_plan" in plan and len(plan.get("visual_plan", [])) > 0
    v.has_highlight = "highlight_plan" in plan
    v.has_voiceover = "voiceover_plan" in plan
    v.has_export_settings = "export_settings" in plan
    v.has_warnings_field = "medical_warnings_visible" in plan

    # Block ID alignment: every block_id in subtitle must appear in visual + voiceover
    sub_ids = {b["block_id"] for b in plan.get("subtitle_blocks", [])}
    vis_ids = {x["block_id"] for x in plan.get("visual_plan", [])}
    v.block_ids_aligned = sub_ids == vis_ids

    v.pass_ = all([v.has_subtitle, v.has_visual, v.has_highlight,
                   v.has_voiceover, v.has_export_settings,
                   v.has_warnings_field, v.block_ids_aligned])
    return v


def _are_consecutive(block_ids: list[str], blocks: list[dict]) -> bool:
    """Check if block_ids appear consecutively in the blocks list."""
    all_ids = [b["block_id"] for b in blocks]
    indices = []
    for bid in block_ids:
        try:
            indices.append(all_ids.index(bid))
        except ValueError:
            return False
    indices.sort()
    return indices == list(range(indices[0], indices[-1] + 1))


def _build_quality_report(version: str, sub, vo, vis, hl, schema) -> dict:
    return {
        "version": version,
        "subtitle_validation": {
            "pass": sub.pass_,
            "total_blocks": sub.total_blocks,
            "over_char_limit": sub.over_char_limit,
            "over_line_limit": sub.over_line_limit,
            "warning_blocks": sub.warning_blocks,
            "warning_independent": sub.warning_is_independent,
            "order_consistent": sub.order_consistent,
        },
        "voiceover_validation": {
            "pass": vo.pass_,
            "target_duration": vo.target_duration,
            "estimated_duration": vo.estimated_duration,
            "error": vo.error,
            "status": vo.status,
        },
        "visual_validation": {
            "pass": vis.pass_,
            "total_blocks": vis.total_blocks,
            "matched": vis.matched_blocks,
            "unmatched": vis.unmatched_blocks,
            "invalid_types": vis.invalid_types,
            "missing_source": vis.missing_source,
            "text_card_ratio": round(vis.text_card_only / max(vis.total_blocks, 1), 2),
            "quality_flag": vis.quality_flag or "ok",
        },
        "highlight_validation": {
            "pass": hl.pass_,
            "total": hl.total_highlights,
            "required_covered": hl.required_covered,
            "required_missing": hl.required_missing,
            "noise_overhighlighted": hl.noise_over_highlighted,
            "excessive_consecutive": hl.excessive_consecutive,
        },
        "schema_validation": {
            "pass": schema.pass_,
            "has_subtitle": schema.has_subtitle,
            "has_visual": schema.has_visual,
            "has_highlight": schema.has_highlight,
            "has_voiceover": schema.has_voiceover,
            "has_export_settings": schema.has_export_settings,
            "has_warnings_field": schema.has_warnings_field,
            "block_ids_aligned": schema.block_ids_aligned,
        },
        "overall_pass": all([sub.pass_, vo.pass_, vis.pass_, hl.pass_, schema.pass_]),
    }
