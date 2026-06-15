"""v0.8.0: Voiceover plan — generates TTS narration plan from rewrite script."""

import json
import re
from pathlib import Path
from .packaging_schema import VoiceoverPlan, SubtitleBlock

# TTS timing parameters (Chinese TTS average)
CHARS_PER_SEC_NORMAL = 4.0      # normal speaking speed
CHARS_PER_SEC_SLOW = 3.0        # emphasis / warning
CHARS_PER_SEC_FAST = 5.5        # transitions

PAUSE_MARKERS = ["。", "！", "？"]     # natural pause points
LONG_PAUSE_MS = 600                    # between major sentences
SHORT_PAUSE_MS = 300                   # between comma-separated phrases


def build_voiceover_plan(
    blocks: list[SubtitleBlock], script_text: str, version: str,
    target_duration: int = 60,
) -> VoiceoverPlan:
    """Build a TTS narration plan with timing, speed, and pause points."""

    plan = VoiceoverPlan(
        version=version,
        script_text=script_text,
        requires_human_review=True,  # TTS always needs human review
    )

    # Calculate duration: slow down for warning, normal for rest
    total_duration = 0.0
    pause_points = []
    warning_sentence = ""
    clock = 0.0

    # Pause scaling: tighter for short versions
    if target_duration <= 40:
        long_pause = 300
        short_pause = 150
    elif target_duration <= 70:
        long_pause = 450
        short_pause = 200
    else:
        long_pause = LONG_PAUSE_MS
        short_pause = SHORT_PAUSE_MS

    for block in blocks:
        speed = CHARS_PER_SEC_SLOW if block.medical_warning_flag else CHARS_PER_SEC_NORMAL
        dur = len(block.text) / speed
        total_duration += dur

        # Add pause after sentence-ending punctuation
        if any(block.text.strip().endswith(m) for m in PAUSE_MARKERS):
            pause_ms = long_pause if not block.medical_warning_flag else long_pause + 100
        elif block.text.strip().endswith(("，", "、", "：", ";")):
            pause_ms = short_pause
        else:
            pause_ms = short_pause

        pause_points.append({
            "after_block": block.block_id,
            "text": block.text[:20],
            "duration_secs": round(dur, 2),
            "pause_ms": pause_ms,
            "speed": "slow" if block.medical_warning_flag else "normal",
            "cumulative_secs": round(clock + dur + pause_ms / 1000, 2),
        })

        clock += dur + pause_ms / 1000

        # Track the warning sentence
        if block.medical_warning_flag:
            warning_sentence = block.text if not warning_sentence else warning_sentence + block.text

    plan.estimated_duration = round(clock, 2)
    plan.speed = round(1.0, 2)
    plan.pause_points = pause_points
    plan.warning_sentence = warning_sentence

    # Determine speed recommendation
    avg_chars_per_sec = len(script_text) / max(total_duration, 0.1)
    if avg_chars_per_sec > CHARS_PER_SEC_NORMAL * 1.1:
        plan.speed = round(CHARS_PER_SEC_NORMAL / avg_chars_per_sec, 2)

    return plan


def save_voiceover_plan(plan: VoiceoverPlan, output_dir: Path, version: str) -> Path:
    data = {
        "version": plan.version,
        "script_text": plan.script_text,
        "estimated_duration": plan.estimated_duration,
        "speed": plan.speed,
        "pause_points": plan.pause_points,
        "warning_sentence": plan.warning_sentence,
        "requires_human_review": plan.requires_human_review,
    }
    path = output_dir / f"voiceover_plan_{version}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
