"""Data models for the editing pipeline — v0.5.0."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ── Step 1: Duration ──

@dataclass
class VideoDuration:
    duration_seconds: float
    duration_timecode: str  # HH:MM:SS.mmm
    source: str = "ffprobe"
    width: int = 0
    height: int = 0
    fps: float = 0.0


# ── Step 2: Corrected SRT ──

@dataclass
class SRTItem:
    srt_id: str
    index: int
    start: float
    end: float
    start_timecode: str
    end_timecode: str
    text: str
    confidence: float = 1.0
    source: str = "subtitle"  # asr | subtitle | manual_corrected
    needs_manual_review: bool = False


@dataclass
class CorrectedSRT:
    video_duration: float
    duration_source: str = "ffprobe"
    items: list[SRTItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ── Step 3: Sentence Timeline ──

@dataclass
class Sentence:
    sentence_id: str
    source_srt_ids: list[str] = field(default_factory=list)
    start: float = 0.0
    end: float = 0.0
    start_timecode: str = ""
    end_timecode: str = ""
    text: str = ""
    is_complete_sentence: bool = True
    ends_with_natural_pause: bool = True
    pause_after_ms: int = 0
    safe_cut_after: bool = True
    confidence: float = 1.0


@dataclass
class SentenceTimeline:
    sentences: list[Sentence] = field(default_factory=list)


# ── Step 4: Full Coverage Events ──

@dataclass
class CoverageEvent:
    event_id: str
    start: float
    end: float
    start_timecode: str
    end_timecode: str
    visual_summary: str = ""
    scene_type: str = "talking_head"
    visual_change_level: str = "low"
    related_sentence_ids: list[str] = field(default_factory=list)
    related_seg_ids: list[str] = field(default_factory=list)
    coverage_gap_before: bool = False
    coverage_gap_after: bool = False


@dataclass
class FullCoverageEvents:
    video_duration: float
    coverage_ok: bool = True
    events: list[CoverageEvent] = field(default_factory=list)
    coverage_gaps: list[dict] = field(default_factory=list)


# ── Step 5: Segment Map ──

@dataclass
class SegmentMap:
    seg_id: str
    old_time_range: str = ""
    corrected_start: float = 0.0
    corrected_end: float = 0.0
    related_sentence_ids: list[str] = field(default_factory=list)
    related_event_ids: list[str] = field(default_factory=list)
    mapping_confidence: float = 1.0


# ── Step 6: Cut Candidates ──

@dataclass
class CutCandidate:
    candidate_id: str
    source_start: float
    source_end: float
    source_start_timecode: str
    source_end_timecode: str
    source_seg_ids: list[str] = field(default_factory=list)
    source_sentence_ids: list[str] = field(default_factory=list)
    role: str = ""
    candidate_type: str = "optional"
    reason: str = ""
    audio_safe_start: bool = True
    audio_safe_end: bool = True
    visual_safe_start: bool = True
    visual_safe_end: bool = True
    requires_0_1s_review: bool = True


@dataclass
class CutCandidates:
    candidates: list[CutCandidate] = field(default_factory=list)


# ── Step 7: Cut Plan ──

@dataclass
class Cut:
    cut_id: str
    source_start: float
    source_end: float
    source_start_timecode: str
    source_end_timecode: str
    source_seg_ids: list[str] = field(default_factory=list)
    source_sentence_ids: list[str] = field(default_factory=list)
    source_event_ids: list[str] = field(default_factory=list)
    action: str = "keep"
    role: str = ""
    new_order: int = 0
    subtitle_mode: str = "keep_burned_in"
    audio_mode: str = "keep_original"
    speed: float = 1.0
    transition: str = "hard_cut"
    requires_manual_review: bool = False
    review_reason: str | None = None


@dataclass
class CutPlan:
    version: str = "cut_plan_v1"
    source_video: str = "video.mp4"
    source_duration: float = 0.0
    target_style: str = "short_video_reconstruction"
    cuts: list[Cut] = field(default_factory=list)


# ── Step 8: Edit Timeline ──

@dataclass
class TimelineEntry:
    new_index: int
    cut_id: str
    source_start: float
    source_end: float
    source_timecode: str
    target_start: float
    target_end: float
    target_timecode: str
    duration_after_speed: float
    role: str = ""


@dataclass
class EditTimeline:
    source_duration: float = 0.0
    estimated_output_duration: float = 0.0
    timeline: list[TimelineEntry] = field(default_factory=list)


# ── Step 9: Cutpoint Review ──

@dataclass
class ReviewCheck:
    sentence_start_ok: bool = True
    sentence_end_ok: bool = True
    natural_breath_point: bool = True
    not_mid_gesture: bool = True
    not_mid_word: bool = True
    subtitle_not_cut: bool = True


@dataclass
class ReviewItem:
    review_id: str
    cut_id: str
    review_range_start: float
    review_range_end: float
    reason: str = ""
    checks: ReviewCheck = field(default_factory=ReviewCheck)
    suggested_source_start: float = 0.0
    suggested_source_end: float = 0.0
    requires_manual_review: bool = False


@dataclass
class CutpointReview:
    review_fps: int = 10
    review_unit_seconds: float = 0.1
    items: list[ReviewItem] = field(default_factory=list)


# ── Step 10: FFmpeg Plan ──

@dataclass
class FFmpegCut:
    cut_id: str
    ss: str
    to: str
    duration: float
    speed: float = 1.0


@dataclass
class FFmpegPlan:
    source_video: str = "video.mp4"
    output_video: str = "final_cut.mp4"
    cuts: list[FFmpegCut] = field(default_factory=list)
    concat_order: list[str] = field(default_factory=list)
    needs_reencode: bool = True
    preserve_audio: bool = True


# ── Audio Safety ──

@dataclass
class AudioSafety:
    start_at_sentence_boundary: bool = True
    end_at_sentence_boundary: bool = True
    start_at_natural_pause: bool = True
    end_at_natural_pause: bool = True
    not_cutting_word: bool = True
    not_cutting_subtitle: bool = True
    pause_before_ms: int = 0
    pause_after_ms: int = 0
    safe: bool = True
