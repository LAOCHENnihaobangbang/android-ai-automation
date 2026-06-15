"""Decision schema — v0.6.0 smart editing layer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class DecisionCut:
    cut_id: str
    source_start: float
    source_end: float
    source_start_timecode: str = ""
    source_end_timecode: str = ""
    source_seg: list[str] = field(default_factory=list)
    source_sentence_ids: list[str] = field(default_factory=list)
    action: Literal["keep", "delete", "compress", "reorder", "merge"] = "keep"
    role: Literal["hook", "setup", "theory", "example", "warning", "summary", "cta"] = "hook"
    decision_reason: str = ""
    semantic_dependency: list[str] = field(default_factory=list)
    must_keep_together: list[str] = field(default_factory=list)
    target_version: str = ""
    requires_manual_review: bool = False
    speed: float = 1.0
    subtitle_mode: str = "keep_burned_in"
    audio_mode: str = "keep_original"
    source_candidate_id: str = ""


@dataclass
class DecisionReport:
    target_version: str
    target_duration: float
    original_duration: float
    cuts: list[DecisionCut] = field(default_factory=list)
    total_after_cuts: float = 0.0
    rules: list[str] = field(default_factory=list)
    medical_warnings_retained: bool = True
    content_segments: list[str] = field(default_factory=list)
    duration_score: float = 0.0
    structure_score: float = 0.0
    compliance_score: float = 0.0
    semantic_score: float = 0.0
    overall_score: float = 0.0
