"""Feasible duration analyzer — v0.6.3.

Given target durations and compliance constraints, determines
whether each target version is achievable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path


@dataclass
class FeasibilityResult:
    requested_target: float
    minimum_compliant_duration: float
    actual_duration: float = 0.0
    duration_error: float = 0.0
    threshold: float = 3.0
    feasible: bool = True
    status: str = "passed"
    infeasible_reason: str = ""
    hard_required_segments: list[str] = field(default_factory=list)
    medical_dependency_segments: list[str] = field(default_factory=list)
    structure_required_segments: list[str] = field(default_factory=list)


class FeasibilityAnalyzer:
    """Determine if target durations are feasible under compliance rules."""

    # Hard minimum segments: can never be removed
    HARD_REQUIRED_ROLES = {"hook", "ending", "summary", "warning"}
    # Medical content threshold: if present, CAND_009 adds ~25s overhead
    MEDICAL_WARNING_DURATION = 25.0

    def __init__(self, candidates: list[dict], video_duration: float):
        self.candidates = candidates
        self.video_duration = video_duration
        self.threshold = 3.0

    def analyze(self, report, medical_active: bool) -> FeasibilityResult:
        """Compute feasibility for one decision report."""
        active = [d for d in report.cuts if d.action != "delete"]
        actual = report.total_after_cuts
        target = report.target_duration
        err = abs(actual - target)

        # Compute hard minimum
        hard_min = 0.0
        hard_ids = []
        for c in self.candidates:
            role = c.get("role", "")
            if role in self.HARD_REQUIRED_ROLES:
                hard_min += c["source_end"] - c["source_start"]
                hard_ids.append(c["candidate_id"])

        # Medical dependency overhead
        medical_min = self.MEDICAL_WARNING_DURATION if medical_active else 0
        med_ids = ["CAND_009"] if medical_active else []

        # Structure required: at minimum one solution/problem segment
        struct_min = 0.0
        struct_ids = []
        solutions = [c for c in self.candidates if c["role"] == "solution"]
        if solutions:
            best = min(solutions, key=lambda c: c["source_end"] - c["source_start"])
            struct_min = best["source_end"] - best["source_start"]
            struct_ids.append(best["candidate_id"])

        compliant_min = hard_min + medical_min + struct_min
        feasible = compliant_min <= target + 3

        # Determine status
        if feasible and err <= self.threshold:
            status = "passed"
        elif feasible and err <= self.threshold * 2:
            status = "passed_relaxed"
        elif feasible:
            status = "failed"
        else:
            status = "target_infeasible_under_compliance"

        return FeasibilityResult(
            requested_target=target,
            minimum_compliant_duration=compliant_min,
            actual_duration=actual,
            duration_error=err,
            threshold=self.threshold,
            feasible=feasible,
            status=status,
            infeasible_reason=(
                f"Compliant minimum {compliant_min:.0f}s exceeds target {target:.0f}s"
                if not feasible else ""
            ),
            hard_required_segments=hard_ids,
            medical_dependency_segments=med_ids,
            structure_required_segments=struct_ids,
        )

    def generate_report(self, reports: list, medical_active: bool = True) -> list[dict]:
        """Generate full feasibility report for all targets."""
        results = []
        for r in reports:
            if r.target_version == "full_compact":
                continue
            fa = self.analyze(r, medical_active)
            results.append(fa.__dict__)
        return results
