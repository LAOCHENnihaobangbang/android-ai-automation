"""Corrected SRT generation — Step 2.

Reads the raw SRT from vision_facts.json, validates and corrects timestamps
against the real video duration from ffprobe.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.editing.models import CorrectedSRT, SRTItem, VideoDuration

logger = logging.getLogger(__name__)


def build_corrected_srt(
    srt_items: list[dict],
    video_duration: VideoDuration | None,
) -> CorrectedSRT:
    """Build corrected SRT from raw MiMo SRT output + real video duration.

    Args:
        srt_items: Raw SRT items from vision_facts.json (speech_srt array)
        video_duration: ffprobe result

    Returns:
        CorrectedSRT with validated timestamps and warnings.
    """
    duration = video_duration.duration_seconds if video_duration else 0.0
    result = CorrectedSRT(
        video_duration=duration,
        duration_source=video_duration.source if video_duration else "unknown",
    )
    warnings: list[str] = []

    for i, raw in enumerate(srt_items):
        start_s = _tc_to_seconds(raw.get("start", "00:00"))
        end_s = _tc_to_seconds(raw.get("end", "00:00"))
        text = raw.get("text", "").strip()

        # Validate
        if end_s > duration and duration > 0:
            old_end = end_s
            end_s = min(end_s, duration)
            warnings.append(
                f"SRT #{i+1} end {old_end:.3f}s > video duration {duration:.3f}s, clamped"
            )

        if start_s >= end_s:
            warnings.append(f"SRT #{i+1} start >= end, skipping")
            continue

        result.items.append(SRTItem(
            srt_id=f"SRT_{i+1:03d}",
            index=i + 1,
            start=round(start_s, 3),
            end=round(end_s, 3),
            start_timecode=_seconds_to_tc(start_s),
            end_timecode=_seconds_to_tc(end_s),
            text=text,
            source="subtitle" if text else "asr",
        ))

    result.warnings = warnings
    return result


def to_dict(obj: CorrectedSRT) -> dict:
    """Serialize to JSON-compatible dict."""
    return {
        "video_duration": obj.video_duration,
        "duration_source": obj.duration_source,
        "items": [
            {
                "srt_id": i.srt_id, "index": i.index,
                "start": i.start, "end": i.end,
                "start_timecode": i.start_timecode,
                "end_timecode": i.end_timecode,
                "text": i.text, "confidence": i.confidence,
                "source": i.source,
                "needs_manual_review": i.needs_manual_review,
            }
            for i in obj.items
        ],
        "warnings": obj.warnings,
    }


# ── Helpers ──

def _tc_to_seconds(tc: str) -> float:
    """Convert timecode (HH:MM:SS.mmm or MM:SS) to float seconds."""
    try:
        parts = tc.replace(",", ".").split(":")
        if len(parts) == 3:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        elif len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return float(tc)
    except (ValueError, IndexError):
        return 0.0


def _seconds_to_tc(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"
