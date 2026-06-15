"""Semantic rewrite schema — v0.7.0."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SubtitleBlock:
    start: float
    end: float
    text: str


@dataclass
class OriginalClaim:
    claim_id: str
    source_seg: str
    text: str
    category: str = ""  # medical / theory / fact / suggestion


@dataclass
class SemanticRewriteResult:
    target_duration: float
    source_video_summary: str
    original_claims_used: list[OriginalClaim] = field(default_factory=list)
    rewritten_script: str = ""
    subtitle_blocks: list[SubtitleBlock] = field(default_factory=list)
    medical_warnings_preserved: bool = True
    removed_content: list[str] = field(default_factory=list)
    risk_check: dict = field(default_factory=dict)
    requires_manual_review: bool = True
    mode: str = "semantic_rewrite"
    is_extractive: bool = False

    def to_dict(self) -> dict:
        return {
            "target_duration": self.target_duration,
            "source_video_summary": self.source_video_summary,
            "original_claims_used": [
                {"claim_id": c.claim_id, "source_seg": c.source_seg,
                 "text": c.text, "category": c.category}
                for c in self.original_claims_used
            ],
            "rewritten_script": self.rewritten_script,
            "subtitle_blocks": [
                {"start": s.start, "end": s.end, "text": s.text}
                for s in self.subtitle_blocks
            ],
            "medical_warnings_preserved": self.medical_warnings_preserved,
            "removed_content": self.removed_content,
            "risk_check": self.risk_check,
            "requires_manual_review": self.requires_manual_review,
            "mode": self.mode,
            "is_extractive": self.is_extractive,
        }
