"""Segment map + Cut Candidates + Cut Plan — Steps 5-7.

Aligns old SEG data with new SRT/EVT, generates cut candidates,
and produces the final cut plan (with optional LLM call for selection).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.editing.models import (
    SegmentMap, CutCandidate, Cut, CutPlan, CutCandidates,
    CorrectedSRT, SentenceTimeline, FullCoverageEvents, VideoDuration,
)

logger = logging.getLogger(__name__)


# ── Step 5: Segment Map ──

def build_segment_map(
    seg_info_points: list[dict],
    corrected_srt: CorrectedSRT,
    coverage: FullCoverageEvents,
    sentence_timeline: SentenceTimeline,
) -> list[SegmentMap]:
    """Align old SEG entries with corrected SRT and EVT."""
    maps: list[SegmentMap] = []

    for seg in seg_info_points:
        seg_id = seg.get("id", "")
        old_tc = f"{seg.get('start','')}-{seg.get('end','')}"
        start = _tc_to_seconds(seg.get("start", "00:00"))
        end = _tc_to_seconds(seg.get("end", "00:00"))

        # Find related sentences
        rel_sents = [
            s.sentence_id for s in sentence_timeline.sentences
            if s.start < end and s.end > start
        ]
        # Find related events
        rel_evts = [
            e.event_id for e in coverage.events
            if e.start < end and e.end > start
        ]

        maps.append(SegmentMap(
            seg_id=seg_id,
            old_time_range=old_tc,
            corrected_start=round(start, 3),
            corrected_end=round(end, 3),
            related_sentence_ids=rel_sents,
            related_event_ids=rel_evts,
            mapping_confidence=0.9 if rel_sents else 0.5,
        ))

    return maps


# ── Step 6: Cut Candidates ──

def build_candidates(
    seg_info_points: list[dict],
    segment_maps: list[SegmentMap],
    sentence_timeline: SentenceTimeline,
) -> CutCandidates:
    """Generate cut candidates from SEG value judgments.

    Uses the importance and seg_function fields from SEG to classify candidates.
    """
    candidates: list[CutCandidate] = []
    for i, seg in enumerate(seg_info_points):
        seg_id = seg.get("id", f"SEG_{i+1:03d}")
        start = _tc_to_seconds(seg.get("start", "00:00"))
        end = _tc_to_seconds(seg.get("end", "00:00"))
        func = seg.get("seg_function", "")
        imp = seg.get("importance", "中")
        role = _seg_function_to_role(func)

        # Find matching SEG map for sentence IDs
        sm = next((m for m in segment_maps if m.seg_id == seg_id), None)

        candidate_type = "must_keep" if imp == "高" else "optional"
        if "可删除" in str(seg.get("后端处理建议", "")):
            candidate_type = "delete_candidate"
        elif "可压缩" in str(seg.get("后端处理建议", "")):
            candidate_type = "compressible"

        # Check safe cut points from sentences
        safe_start = True
        safe_end = True
        if sm:
            sents = [s for s in sentence_timeline.sentences if s.sentence_id in sm.related_sentence_ids]
            if sents:
                safe_start = sents[0].safe_cut_after if sents else True
                safe_end = sents[-1].safe_cut_after if sents else True

        candidates.append(CutCandidate(
            candidate_id=f"CAND_{i+1:03d}",
            source_start=round(start, 3),
            source_end=round(end, 3),
            source_start_timecode=_sec_to_tc(start),
            source_end_timecode=_sec_to_tc(end),
            source_seg_ids=[seg_id],
            source_sentence_ids=sm.related_sentence_ids if sm else [],
            role=role,
            candidate_type=candidate_type,
            reason=seg.get("speech_summary", func)[:100],
            audio_safe_start=safe_start,
            audio_safe_end=safe_end,
            requires_0_1s_review=role in ("hook", "cta", "transition") or not safe_start,
        ))

    return CutCandidates(candidates=candidates)


# ── Step 7: Cut Plan ──

def build_cut_plan(
    candidates: CutCandidates,
    source_video: str,
    source_duration: float,
) -> CutPlan:
    """Build first-pass cut plan: keep all candidates in chronological order.

    Tags: must_keep stays, optional kept, compressible kept with 1.5x speed,
    delete_candidate skipped.
    """
    plan = CutPlan(
        source_video=Path(source_video).name,
        source_duration=source_duration,
    )

    # Filter and sort chronologically by source_start
    keep = [c for c in candidates.candidates if c.candidate_type != "delete_candidate"]
    keep.sort(key=lambda c: c.source_start)

    for new_order, c in enumerate(keep, 1):
        is_compress = c.candidate_type == "compressible"
        # Clamp end to source duration
        src_end = min(c.source_end, source_duration)
        plan.cuts.append(Cut(
            cut_id=f"CUT_{new_order:03d}",
            source_start=c.source_start,
            source_end=src_end,
            source_start_timecode=c.source_start_timecode,
            source_end_timecode=c.source_end_timecode,
            source_seg_ids=c.source_seg_ids,
            source_sentence_ids=c.source_sentence_ids,
            action="keep",
            role=c.role,
            new_order=new_order,
            speed=1.5 if is_compress else 1.0,
        ))

    return plan


def _seg_function_to_role(func: str) -> str:
    mapping = {
        "开头钩子": "hook", "核心观点": "hook",
        "提出": "problem", "问题": "problem", "痛点": "problem",
        "方案": "solution", "方法": "solution",
        "证明": "proof", "案例": "proof", "引用": "proof", "数据": "proof",
        "操作": "demo", "演示": "demo",
        "板书": "blackboard", "示意": "blackboard",
        "过渡": "transition", "衔接": "transition",
        "总结": "summary", "结论": "summary",
        "转化": "cta", "号召": "cta", "引导": "cta",
        "结尾": "ending",
    }
    for keyword, role in mapping.items():
        if keyword in func:
            return role
    return "explanation"


def _tc_to_seconds(tc: str) -> float:
    try:
        parts = tc.replace(",", ".").split(":")
        if len(parts) == 3:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        elif len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return float(tc)
    except ValueError:
        return 0.0


def _sec_to_tc(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"
