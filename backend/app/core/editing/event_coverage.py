"""Full coverage EVT generation — Step 4.

Generates continuous event coverage from 0 to video_duration.
Uses SEG info points as semantic anchors and fills gaps between them.
"""

from __future__ import annotations

import logging

from app.core.editing.models import (
    CoverageEvent, FullCoverageEvents,
    CorrectedSRT, SentenceTimeline, VideoDuration,
)

logger = logging.getLogger(__name__)

SCENE_TYPES = {
    "talking_head": "人物出镜讲解",
    "blackboard": "板书/示意图展示",
    "slide": "PPT/文字卡片",
    "demo": "操作演示",
    "transition": "过渡/转场",
    "other": "其他",
}


def build_coverage(
    video_duration: VideoDuration,
    seg_info_points: list[dict],
    corrected_srt: CorrectedSRT,
    sentence_timeline: SentenceTimeline,
) -> FullCoverageEvents:
    """Generate continuous event coverage using SEG as semantic anchors.

    Fills gaps between SEG entries to ensure 0 -> duration continuous coverage.
    """
    duration = video_duration.duration_seconds
    events: list[CoverageEvent] = []
    gaps: list[dict] = []

    # Convert SEG to events
    for i, seg in enumerate(seg_info_points):
        start = _tc_to_seconds(seg.get("start", "00:00"), seg.get("end", ""))
        end = _tc_to_seconds(seg.get("end", ""))
        seg_id = seg.get("id", f"SEG_{i+1:03d}")

        # Find related sentences
        rel_sents = _find_related_sentences(start, end, sentence_timeline)
        events.append(CoverageEvent(
            event_id=f"EVT_FULL_{i+1:03d}",
            start=round(start, 3),
            end=round(min(end, duration), 3),
            start_timecode=_sec_to_tc(start),
            end_timecode=_sec_to_tc(min(end, duration)),
            visual_summary=seg.get("visual", "")[:80],
            scene_type=_classify_scene(seg),
            visual_change_level=_change_level(seg),
            related_sentence_ids=[s.sentence_id for s in rel_sents],
            related_seg_ids=[seg_id],
        ))

    if not events:
        # Fallback: single event covering full video
        events.append(CoverageEvent(
            event_id="EVT_FULL_001",
            start=0, end=round(duration, 3),
            start_timecode=_sec_to_tc(0),
            end_timecode=_sec_to_tc(duration),
            visual_summary="完整视频内容",
            scene_type="talking_head",
        ))
        return FullCoverageEvents(video_duration=duration, events=events, coverage_ok=False)

    # Fill gaps between events
    filled = _fill_gaps(events, duration)
    gaps = _detect_gaps(filled, duration)

    return FullCoverageEvents(
        video_duration=duration,
        coverage_ok=len(gaps) == 0,
        events=filled,
        coverage_gaps=gaps,
    )


def _fill_gaps(events: list[CoverageEvent], duration: float) -> list[CoverageEvent]:
    """Fill gaps between events with transition events."""
    result: list[CoverageEvent] = []
    prev_end = 0.0

    for evt in events:
        if evt.start > prev_end + 0.5:  # gap > 0.5s
            gap_evt = CoverageEvent(
                event_id=f"EVT_GAP_{len(result)+1:03d}",
                start=round(prev_end, 3),
                end=round(evt.start, 3),
                start_timecode=_sec_to_tc(prev_end),
                end_timecode=_sec_to_tc(evt.start),
                visual_summary="过渡/衔接",
                scene_type="transition",
                visual_change_level="low",
            )
            result.append(gap_evt)
        result.append(evt)
        prev_end = evt.end

    # Fill final gap to duration
    if prev_end < duration - 0.5:
        result.append(CoverageEvent(
            event_id=f"EVT_GAP_{len(result)+1:03d}",
            start=round(prev_end, 3),
            end=round(duration, 3),
            start_timecode=_sec_to_tc(prev_end),
            end_timecode=_sec_to_tc(duration),
            visual_summary="视频收尾",
            scene_type="transition",
            visual_change_level="low",
        ))

    return result


def _detect_gaps(events: list[CoverageEvent], duration: float) -> list[dict]:
    """Check for coverage gaps. Should be empty after _fill_gaps."""
    gaps = []
    prev_end = 0.0
    for evt in events:
        if abs(evt.start - prev_end) > 0.1:
            gaps.append({
                "from": prev_end, "to": evt.start,
                "reason": "uncovered segment",
            })
        prev_end = evt.end
    if abs(prev_end - duration) > 0.1:
        gaps.append({"from": prev_end, "to": duration, "reason": "end gap"})
    return gaps


def _find_related_sentences(
    start: float, end: float, st: SentenceTimeline,
) -> list:
    return [s for s in st.sentences if s.start < end and s.end > start]


def _classify_scene(seg: dict) -> str:
    vis = (seg.get("visual", "") + seg.get("seg_function", "")).lower()
    if "板书" in vis or "黑板" in vis:
        return "blackboard"
    if "ppt" in vis or "卡片" in vis or "文字" in vis:
        return "slide"
    if "操作" in vis or "演示" in vis or "展示" in vis:
        return "demo"
    if "出镜" in vis or "讲解" in vis:
        return "talking_head"
    return "talking_head"


def _change_level(seg: dict) -> str:
    imp = seg.get("importance", "中")
    return {"高": "high", "中": "medium", "低": "low"}.get(imp, "medium")


def _tc_to_seconds(start_tc: str, end_tc: str = "") -> float:
    try:
        parts = start_tc.replace(",", ".").split(":")
        if len(parts) == 3:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        elif len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return float(start_tc)
    except ValueError:
        return 0.0


def _sec_to_tc(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"
