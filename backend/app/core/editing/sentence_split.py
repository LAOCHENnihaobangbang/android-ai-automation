"""Sentence timeline generation — Step 3.

Splits corrected SRT items into sentence-level entries
with millisecond precision and natural pause detection.
"""

from __future__ import annotations

import re
import logging

from app.core.editing.models import Sentence, SentenceTimeline, CorrectedSRT

logger = logging.getLogger(__name__)

# Sentence-ending punctuation
SENTENCE_END = re.compile(r"[。！？.!?]+$")
QUESTION_END = re.compile(r"[吗呢吧么]+\s*$")  # Chinese question particles
NATURAL_PAUSE_MIN_MS = 150


def build_sentence_timeline(corrected_srt: CorrectedSRT) -> SentenceTimeline:
    """Split corrected SRT items into sentence-level timeline.

    Groups consecutive SRT items into sentences based on:
    - Each SRT item boundary (MiMo already groups well)
    - Sentence-ending punctuation merging
    - Natural pause gaps between items
    """
    result = SentenceTimeline()
    items = corrected_srt.items
    if not items:
        return result

    # Strategy: each SRT item is its own sentence by default
    for i, srt in enumerate(items):
        text = srt.text.strip()
        ends_sentence = bool(SENTENCE_END.search(text))
        gap_after = 0.0
        if i + 1 < len(items):
            gap_after = items[i + 1].start - srt.end

        # Merge only if: no sentence end AND very short gap AND text flows
        should_merge = (i + 1 < len(items)
                        and not ends_sentence
                        and gap_after < 0.3
                        and len(text) < 15)  # short items probably incomplete

        if not should_merge:
            result.sentences.append(Sentence(
                sentence_id=f"SENT_{len(result.sentences) + 1:03d}",
                source_srt_ids=[srt.srt_id],
                start=round(srt.start, 3), end=round(srt.end, 3),
                start_timecode=srt.start_timecode, end_timecode=srt.end_timecode,
                text=text,
                is_complete_sentence=ends_sentence or bool(QUESTION_END.search(text)),
                ends_with_natural_pause=gap_after >= (NATURAL_PAUSE_MIN_MS / 1000),
                pause_after_ms=int(gap_after * 1000),
                safe_cut_after=gap_after >= 0.2,
                confidence=srt.confidence,
            ))

    return result


def timeline_to_dict(timeline: SentenceTimeline) -> dict:
    return {
        "sentences": [
            {
                "sentence_id": s.sentence_id,
                "source_srt_ids": s.source_srt_ids,
                "start": s.start, "end": s.end,
                "start_timecode": s.start_timecode,
                "end_timecode": s.end_timecode,
                "text": s.text,
                "is_complete_sentence": s.is_complete_sentence,
                "ends_with_natural_pause": s.ends_with_natural_pause,
                "pause_after_ms": s.pause_after_ms,
                "safe_cut_after": s.safe_cut_after,
                "confidence": s.confidence,
            }
            for s in timeline.sentences
        ],
    }


def _sec_to_tc(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"
