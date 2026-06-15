"""v0.8.0: Highlight engine — identifies key terms for visual emphasis."""

import json
from pathlib import Path
from .packaging_schema import HighlightEntry, SubtitleBlock

# Core medical/TCM terms that MUST be highlighted
HARD_HIGHLIGHTS = [
    "调心", "心主血脉", "心主藏神", "血虚", "血瘀",
    "四物汤", "需辨证", "不适合所有人", "不替代医生诊疗",
    "养血调血", "补血活血",
]

# Secondary terms: highlight if present
SOFT_HIGHLIGHTS = [
    "五脏六腑", "亚健康", "脸色", "气色", "情志",
    "气血", "脉", "神", "辨证",
]

HIGHLIGHT_STYLES = {
    "medical_warning": {"style": "pop_in", "color": "#FF4444"},
    "core_concept": {"style": "bold_color", "color": "#FFD700"},
    "keyword": {"style": "underline", "color": "#FFFFFF"},
}

# Fuzzy match variants: canonical → accepted variants
FUZZY_VARIANTS = {
    "不替代医生诊疗": ["不能替代医生诊疗", "不替代诊疗", "不能替代诊治"],
    "需辨证": ["必须辨证", "辨证使用", "需辨证使用", "辨证论治"],
    "不适合所有人": ["不适合所有", "并非适合所有人"],
}


def build_highlight_plan(blocks: list[SubtitleBlock], version: str) -> list[HighlightEntry]:
    """Scan subtitle blocks and generate a highlight plan for key terms.

    Priority: medical warnings > core concepts > keywords
    """
    entries: list[HighlightEntry] = []

    for kw in HARD_HIGHLIGHTS:
        block_ids = []
        for b in blocks:
            # Substring match + fuzzy: also match common variants
            text = b.text
            if kw in text:
                block_ids.append(b.block_id)
            elif _fuzzy_match(kw, text):
                block_ids.append(b.block_id)

        if block_ids:
            is_warning = kw in ("需辨证", "不适合所有人", "不替代医生诊疗")
            style_info = HIGHLIGHT_STYLES["medical_warning"] if is_warning else HIGHLIGHT_STYLES["core_concept"]
            reason = "医疗安全必须高亮" if is_warning else "核心概念重点突出"

            entries.append(HighlightEntry(
                word=kw,
                block_ids=block_ids,
                style=style_info["style"],
                color=style_info["color"],
                reason=reason,
            ))

    # Soft highlights — only if not already covered
    covered = {e.word for e in entries}
    for kw in SOFT_HIGHLIGHTS:
        if kw in covered:
            continue
        block_ids = [b.block_id for b in blocks if kw in b.text]
        if block_ids:
            entries.append(HighlightEntry(
                word=kw,
                block_ids=block_ids,
                style="underline",
                color="#FFFFFF",
                reason="辅助理解关键词",
            ))

    return entries


def save_highlight_plan(plan: list[HighlightEntry], output_dir: Path, version: str) -> Path:
    data = []
    for h in plan:
        data.append({
            "word": h.word,
            "block_ids": h.block_ids,
            "style": h.style,
            "color": h.color,
            "reason": h.reason,
        })
    path = output_dir / f"highlight_plan_{version}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _fuzzy_match(keyword: str, text: str) -> bool:
    """Check if a canonical keyword has a variant present in text."""
    variants = FUZZY_VARIANTS.get(keyword, [])
    return any(v in text for v in variants)
