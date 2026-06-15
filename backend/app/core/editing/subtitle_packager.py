"""v0.8.0: Subtitle packager — breaks semantic rewrite scripts into screen-ready blocks."""

import re
from pathlib import Path
from .packaging_schema import SubtitleBlock

MAX_CHARS_PER_LINE = 24     # hard limit for subtitle readability
MAX_LINES_PER_BLOCK = 2
SPEED_CHARS_PER_SEC = 4.5   # average reading speed for Chinese subtitles


def build_subtitle_blocks(script_text: str, version: str) -> list[SubtitleBlock]:
    """Break a rewrite script into subtitle blocks.

    Rules:
    - Split on Chinese punctuation: 。！？, plus natural breaks
    - Each block max 24 chars, 2 lines
    - Medical warning sentences get flagged
    - Estimate start/duration based on character count
    """
    # Split into sentences
    raw_sentences = re.split(r"(?<=[。！？])", script_text)
    sentences = [s.strip() for s in raw_sentences if s.strip()]

    blocks: list[SubtitleBlock] = []
    clock = 0.0
    block_index = 1

    for sent in sentences:
        # Split long sentences into multiple blocks
        sub_blocks = _split_long_sentence(sent)
        for sb in sub_blocks:
            duration = max(len(sb) / SPEED_CHARS_PER_SEC, 1.2)
            line_count = 1 if len(sb) <= MAX_CHARS_PER_LINE else 2

            blocks.append(SubtitleBlock(
                block_id=f"SUB_{block_index:03d}",
                text=sb,
                start_estimate=round(clock, 2),
                duration_estimate=round(duration, 2),
                line_count=line_count,
                char_count=len(sb),
                emphasis_words=_detect_emphasis(sb),
                medical_warning_flag=_is_warning(sb),
            ))
            clock += duration
            block_index += 1

    return blocks


def _split_long_sentence(sentence: str) -> list[str]:
    """Split a long sentence into subtitle-friendly blocks (≤24 chars each)."""
    if len(sentence) <= MAX_CHARS_PER_LINE:
        return [sentence]

    # Split on commas or natural break points
    parts = re.split(r"(?<=[，、：])", sentence)
    result: list[str] = []
    buf = ""

    for p in parts:
        if len(buf + p) <= MAX_CHARS_PER_LINE:
            buf += p
        else:
            if buf:
                result.append(buf)
            buf = p

    if buf:
        # Last chunk: if still > 24, force split
        if len(buf) > MAX_CHARS_PER_LINE:
            result.append(buf[:MAX_CHARS_PER_LINE])
            result.append(buf[MAX_CHARS_PER_LINE:])
        else:
            result.append(buf)

    return [r for r in result if r.strip()]


def _detect_emphasis(text: str) -> list[str]:
    """Auto-detect key words for visual emphasis."""
    keywords = [
        "调心", "心主血脉", "心主藏神", "血虚", "血瘀",
        "四物汤", "需辨证", "不适合所有人", "不替代医生诊疗",
        "养血调血", "补血活血", "五脏六腑", "亚健康",
    ]
    found = []
    for kw in keywords:
        if kw in text:
            found.append(kw)
    return found


def _is_warning(text: str) -> bool:
    """Check if this subtitle block contains a medical warning."""
    warning_markers = [
        "需辨证", "不适合所有人", "不替代", "不能治",
        "注意", "并非", "不能", "不要",
    ]
    return any(m in text for m in warning_markers)


def save_subtitle_blocks(blocks: list[SubtitleBlock], output_dir: Path, version: str) -> Path:
    import json
    data = []
    for b in blocks:
        data.append({
            "block_id": b.block_id,
            "text": b.text,
            "start_estimate": b.start_estimate,
            "duration_estimate": b.duration_estimate,
            "line_count": b.line_count,
            "char_count": b.char_count,
            "emphasis_words": b.emphasis_words,
            "medical_warning_flag": b.medical_warning_flag,
        })
    path = output_dir / f"subtitle_blocks_{version}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
