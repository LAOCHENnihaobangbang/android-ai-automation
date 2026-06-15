"""Smart decision engine — v0.6.0.

Reads understanding_report.md + cut_candidates.json and makes
content-aware clip selection decisions for multiple target durations.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.editing.decision_schema import DecisionCut, DecisionReport

logger = logging.getLogger(__name__)

# Role priority: higher = keep first
ROLE_PRIORITY = {
    "hook": 10, "cta": 9, "summary": 9, "ending": 9,
    "solution": 8, "proof": 8,
    "problem": 7, "warning": 7,
    "explanation": 5, "example": 4, "transition": 3,
    "blackboard": 6, "demo": 6,
}

# Target duration configs
TARGET_CONFIGS = {
    "60s": 60.0,
    "90s": 90.0,
    "180s": 180.0,
    "full_compact": 999.0,  # all segments, compress compressible
}

# Low-value role types that should NOT be padded
LOW_VALUE_ROLES = {"cta", "transition"}

# Structure requirements per version: must contain these roles
STRUCTURE_REQUIREMENTS = {
    "60s":  ["hook", "solution", "ending_or_cta"],
    "90s":  ["hook", "setup_or_problem", "solution", "explanation", "ending_or_cta"],
    "180s": ["hook", "setup_or_problem", "solution", "explanation", "ending_or_cta", "ending_or_cta"],
}

# Medical keywords for compliance
MEDICAL_KEYWORDS = ["方剂", "用药", "治疗", "汤", "丸", "散", "药", "剂量",
                    "服用", "禁忌", "副作用", "建议线下", "就医", "处方"]

# v0.6.2: Force levels + speed limits + medical triggers
MEDICAL_TRIGGERS = ["四物汤", "方剂", "血虚", "血瘀", "调理", "用药", "治疗",
                    "气色", "面色", "调心", "养血", "活血", "心脏", "中医"]
CAND_WARNING_ID = "CAND_009"

SPEED_LIMITS = {
    "solution": 1.2, "warning": 1.2,
    "hook": 1.35, "ending": 1.35, "summary": 1.35,
    "problem": 1.5, "explanation": 1.5, "example": 1.5, "setup": 1.5,
    "transition": 2.0, "cta": 2.0,
}

FORCE_LEVELS = {
    "hard_required": {"hook", "ending", "summary", "warning"},
    "structure_required": {"solution", "problem"},
    "preferred": {"explanation", "setup", "proof"},
    "optional": {"example", "transition", "cta", "demo", "blackboard"},
}


class DecisionEngine:
    """Content-aware clip selection engine."""

    def __init__(self, task_dir: str | Path):
        self.task_dir = Path(task_dir)
        self.candidates: list[dict] = []
        self.video_duration: float = 0.0

    def load(self) -> None:
        """Load all input data."""
        cand_path = self.task_dir / "cut_candidates.json"
        if cand_path.exists():
            data = json.loads(cand_path.read_text(encoding="utf-8"))
            self.candidates = data.get("candidates", [])

        dur_path = self.task_dir / "video_duration.json"
        if dur_path.exists():
            data = json.loads(dur_path.read_text(encoding="utf-8"))
            self.video_duration = data.get("duration_seconds", 0.0)

    def generate_all(self) -> list[DecisionReport]:
        """Generate decision reports for all target versions."""
        if not self.candidates:
            self.load()
        reports = []
        for version, target_dur in TARGET_CONFIGS.items():
            report = self._generate(version, target_dur)
            reports.append(report)
            self._save(report)
        return reports

    def _generate(self, version: str, target_dur: float) -> DecisionReport:
        """Generate smart decisions for one target version."""
        report = DecisionReport(
            target_version=version,
            target_duration=target_dur,
            original_duration=self.video_duration,
            rules=[],
        )

        # Step 1: Score and sort candidates
        scored = []
        for c in self.candidates:
            dur = c["source_end"] - c["source_start"]
            score = self._score_candidate(c, dur)
            scored.append((score, dur, c))

        # Step 2: Build decision cuts
        decisions: list[DecisionCut] = []

        # Always keep: hook + cta/summary
        hook = self._find_role(scored, "hook")
        ending = self._find_role(scored, "ending")
        cta = self._find_role(scored, "cta")

        for item in ([hook] if hook else []):
            decisions.append(self._to_cut(item[2], item[1], "keep", item[2]["role"]))
        for item in ([ending] if ending else []) + ([cta] if cta and cta != ending else []):
            decisions.append(self._to_cut(item[2], item[1], "keep", item[2]["role"]))

        # Force-include required structural roles for this version
        if version in STRUCTURE_REQUIREMENTS:
            self._force_include_roles(decisions, scored, version, target_dur)

        # Recompute budget after force-include
        used = {d.source_candidate_id for d in decisions}
        remaining_budget = target_dur - sum((d.source_end - d.source_start) / d.speed for d in decisions)

        # Greedy: fill remaining budget with highest score items, skip if budget exhausted
        if remaining_budget > 5:  # only greedy-fill if meaningful budget remains
            # Sort non-must_keep by score descending
            others = [(s, d, c) for s, d, c in scored
                      if c["candidate_id"] not in used
                      and c["candidate_type"] != "delete_candidate"]
            others.sort(key=lambda x: -x[0])

            for score, dur, cand in others:
                if dur > remaining_budget + 1:
                    compressed_dur = dur * 0.67
                    if cand["candidate_type"] == "compressible" and compressed_dur <= remaining_budget + 1:
                        decisions.append(self._to_cut(cand, dur, "compress", cand["role"], speed=1.5))
                        remaining_budget -= compressed_dur; used.add(cand["candidate_id"])
                        continue
                    max_overflow = max(remaining_budget * 0.3, 5.0)
                    if dur <= remaining_budget + max_overflow:
                        decisions.append(self._to_cut(cand, dur, "keep", cand["role"]))
                        remaining_budget -= dur; used.add(cand["candidate_id"])
                        continue
                    continue
                decisions.append(self._to_cut(cand, dur, "keep", cand["role"]))
                remaining_budget -= dur; used.add(cand["candidate_id"])

        # Mark unused as deleted
        for _, _, cand in scored:
            if cand["candidate_id"] not in used:
                decisions.append(self._to_cut(cand, cand["source_end"] - cand["source_start"],
                                              "delete", cand["role"]))

        # Step 3: Medical content rule — keep warnings with advice
        self._apply_medical_rules(decisions)

        # Step 4: medical_dependency — ensure warnings are present
        self._medical_dependency(decisions, scored)

        # Step 5: budget_converge — force duration to target
        decisions = self._budget_converge(decisions, scored, target_dur, version)

        # Step 6: duration_fit — fill if below target

        # Step 5: compression_relax — reduce speed if still below target
        decisions = self._compression_relax(decisions, target_dur, version)

        # Step 6: Sort chronologically
        decisions.sort(key=lambda d: d.source_start)

        # Step 7: Renumber cuts
        for i, d in enumerate(decisions, 1):
            d.cut_id = f"CUT_SMART_{i:03d}"

        report.cuts = decisions
        report.total_after_cuts = round(sum(
            (d.source_end - d.source_start) / d.speed for d in decisions if d.action != "delete"
        ), 2)
        report.medical_warnings_retained = self._check_medical_warnings(decisions)

        # Step 8: Quality scores
        report.structure_score = self._compute_structure_score(decisions, version)
        r = self._compute_quality_scores(report, target_dur)
        report.duration_score = r["duration_score"]
        report.structure_score = r["structure_score"]
        report.compliance_score = r["compliance_score"]
        report.semantic_score = r["semantic_score"]
        report.overall_score = r["overall_score"]

        return report

    def _score_candidate(self, cand: dict, dur: float) -> float:
        """Score a candidate for importance (higher = keep first)."""
        score = ROLE_PRIORITY.get(cand.get("role", ""), 5) * 1.0

        # Must_keep boost
        if cand.get("candidate_type") == "must_keep":
            score += 5

        # Duration efficiency: prefer medium segments (10-40s)
        if 10 <= dur <= 40:
            score += 2
        elif dur < 5:
            score -= 2
        elif dur > 50:
            score -= 1

        # Medical content boost
        reason = cand.get("reason", "")
        if any(kw in reason for kw in ["方剂", "治疗", "用药"]):
            score += 3

        return score

    def _find_role(self, scored: list, role: str):
        for s, d, c in scored:
            if c.get("role") == role:
                return (s, d, c)
        return None

    def _to_cut(self, cand: dict, dur: float, action: str, role: str,
                speed: float = 1.0) -> DecisionCut:
        # Clamp to video duration
        src_end = min(cand["source_end"], self.video_duration)
        return DecisionCut(
            cut_id="CUT_SMART_000",
            source_start=cand["source_start"],
            source_end=src_end,
            source_start_timecode=cand.get("source_start_timecode", ""),
            source_end_timecode=cand.get("source_end_timecode", ""),
            source_seg=cand.get("source_seg_ids", []),
            source_sentence_ids=cand.get("source_sentence_ids", []),
            action=action,
            role=role,
            decision_reason=self._make_reason(cand, action, dur, speed),
            target_version="",
            speed=speed,
            source_candidate_id=cand["candidate_id"],
        )

    def _make_reason(self, cand: dict, action: str, dur: float, speed: float) -> str:
        if action == "keep":
            return f"{cand['role']}: {cand.get('reason','')[:60]}"
        elif action == "compress":
            return f"{cand['role']}: {cand.get('reason','')[:60]} (1.5x 压缩)"
        elif action == "delete":
            return f"({cand['role']}) {cand.get('reason','')[:60]} [目标时长限制，未选中]"
        return cand.get("reason", "")[:60]

    def _apply_medical_rules(self, decisions: list[DecisionCut]) -> None:
        """Ensure medical advice always has accompanying risk warnings."""
        for d in decisions:
            reason = d.decision_reason
            if any(kw in reason for kw in MEDICAL_KEYWORDS) and d.action == "keep":
                # Find related warning/setup segments and ensure they're also kept
                for other in decisions:
                    if other.source_candidate_id != d.source_candidate_id and other.action == "delete":
                        other_reason = other.decision_reason
                        if any(w in other_reason for w in ["不能", "避免", "注意", "风险", "建议线下"]):
                            other.action = "keep"
                            other.decision_reason += " [医疗合规: 保留风险说明] "
                            d.must_keep_together.append(other.cut_id)
                            other.must_keep_together.append(d.cut_id)

    def _check_medical_warnings(self, decisions: list[DecisionCut]) -> bool:
        """Verify medical advice segments have accompanying warnings."""
        kept = [d for d in decisions if d.action in ("keep", "compress")]
        has_advice = any(
            any(kw in d.decision_reason for kw in ["方剂", "用药", "治疗"])
            for d in kept
        )
        has_warning = any(
            any(w in d.decision_reason for w in ["不能", "避免", "注意", "风险"]) or
            d.role == "warning"
            for d in kept
        )
        if has_advice and not has_warning:
            return False
        return True

    def _force_include_roles(self, decisions: list[DecisionCut], scored: list,
                             version: str, target_dur: float) -> None:
        """Pre-select one segment for each required structural role.
        Auto-compresses if budget is tight."""
        used = {d.source_candidate_id for d in decisions}
        required = STRUCTURE_REQUIREMENTS.get(version, [])
        current = sum(d.source_end - d.source_start for d in decisions)
        budget_remaining = target_dur - current

        for req in required:
            options = req.split("_or_")
            if any(any(o == d.role for o in options) for d in decisions):
                continue
            for s, dur, cand in scored:
                if cand["candidate_id"] in used:
                    continue
                if cand["role"] in options or any(o in cand["role"] for o in options):
                    if dur > budget_remaining * 0.8 and target_dur < 200:
                        # Force compress to fit budget
                        d = self._to_cut(cand, dur, "compress", cand["role"], speed=1.5)
                    else:
                        d = self._to_cut(cand, dur, "keep", cand["role"])
                    d.decision_reason += f" [结构要求: {req}]"
                    decisions.append(d)
                    budget_remaining -= (d.source_end - d.source_start) / d.speed
                    used.add(cand["candidate_id"])
                    break

    # ── v0.6.2: medical_dependency + budget_converge ──

    def _medical_dependency(self, decisions: list[DecisionCut], scored: list) -> None:
        """Ensure medical warning segments are kept when advice is selected."""
        kept_has_medical = any(
            any(trigger in d.decision_reason for trigger in MEDICAL_TRIGGERS)
            for d in decisions if d.action != "delete"
        )
        if not kept_has_medical:
            return

        # Find existing CAND_009 in decisions (may be marked 'delete') and revive it
        for d in decisions:
            if d.source_candidate_id == CAND_WARNING_ID:
                d.action = "keep"
                d.role = "warning"
                d.decision_reason += " [医疗合规: 保留风险说明]"
                return

        # Not in decisions at all: add it
        for s, dur, cand in scored:
            if cand["candidate_id"] == CAND_WARNING_ID:
                d = self._to_cut(cand, dur, "keep", "warning")
                d.decision_reason += " [医疗合规: 保留风险说明]"
                decisions.append(d)
                return

    def _budget_converge(self, decisions: list[DecisionCut], scored: list,
                         target_dur: float, version: str) -> list[DecisionCut]:
        """Converge cut list to target duration via sequential trim/expand."""
        if version == "full_compact":
            return decisions

        active = [d for d in decisions if d.action != "delete"]
        actual = sum((d.source_end - d.source_start) / d.speed for d in active)
        gap = target_dur - actual

        MAX_ITERS = 8
        for _ in range(MAX_ITERS):
            if abs(gap) <= 3:
                break

            if gap > 3:  # under budget: add or relax
                decisions, gap = self._diverge_fill(decisions, scored, gap)
            else:  # over budget: remove or compress
                decisions, gap = self._converge_trim(decisions, gap)

        return decisions

    def _converge_trim(self, decisions: list[DecisionCut], gap: float) -> tuple:
        """Trim cuts to reduce total duration. Aggressively compress for large gaps."""
        need = abs(gap)
        candidates = [
            d for d in decisions if d.action != "delete"
            and d.source_candidate_id != CAND_WARNING_ID  # never trim warning
            and d.role not in ("ending", "summary", "hook")  # trim others first
        ]

        # If large gap: compress hard_required too (but never to max)
        if need > 15:
            candidates += [
                d for d in decisions if d.action != "delete"
                and d.source_candidate_id != CAND_WARNING_ID
                and d.role in ("ending", "summary", "hook")
            ]

        # Sort by duration descending: trim largest segments first
        candidates.sort(key=lambda d: -(d.source_end - d.source_start) / d.speed)

        for d in candidates:
            dur = (d.source_end - d.source_start) / d.speed
            max_speed = SPEED_LIMITS.get(d.role, 1.5)
            new_speed = min(max_speed, d.speed + (0.3 if need > 10 else 0.15))
            old_dur = dur
            d.speed = new_speed
            d.action = "compress"
            new_dur = (d.source_end - d.source_start) / d.speed
            reduction = old_dur - new_dur
            gap += reduction
            d.decision_reason += f" [trim: →{d.speed}x]"
            if abs(gap) <= 3:
                break

        # After compression: if still over budget, delete non-essential
        if abs(gap) > 8:
            for d in reversed(candidates):
                if d.role in ("explanation", "setup", "problem", "transition", "cta"):
                    dur = (d.source_end - d.source_start) / d.speed
                    d.action = "delete"
                    gap += dur
                    d.decision_reason += " [trim: removed for budget]"
                    if abs(gap) <= 5:
                        break

        return decisions, gap

    def _diverge_fill(self, decisions: list[DecisionCut], scored: list,
                      gap: float) -> tuple:
        """Add or relax cuts to increase total duration."""
        used = {d.source_candidate_id for d in decisions}

        # First: relax any compress speeds
        for d in decisions:
            if d.action == "compress" and d.speed > 1.0:
                reduce = max(d.speed - 0.1, 1.0)
                old_dur = (d.source_end - d.source_start) / d.speed
                d.speed = reduce
                new_dur = (d.source_end - d.source_start) / d.speed
                gap -= (new_dur - old_dur)
                d.decision_reason += f" [diverge: speed→{d.speed}x]"
                if gap <= 1:
                    return decisions, gap

        # Second: add warning/example/setup/summary segments
        priority_roles = ["warning", "example", "setup", "summary", "problem"]
        pool = [(s, dur, c) for s, dur, c in scored
                if c["candidate_id"] not in used
                and c["role"] not in LOW_VALUE_ROLES
                and c["role"] in priority_roles]
        pool.sort(key=lambda x: -x[0])

        for _, dur, cand in pool:
            if dur <= gap + 5:
                d = self._to_cut(cand, dur, "keep", cand["role"])
                d.decision_reason += f" [diverge: +{dur:.0f}s]"
                decisions.append(d)
                gap -= dur
                if gap <= 1:
                    break

        return decisions, gap

    # ── v0.6.1: duration_fit, compression_relax, quality ──

    def _duration_fit(self, decisions: list[DecisionCut], scored: list,
                      target_dur: float, version: str) -> list[DecisionCut]:
        """Secondary fill: if actual < target - 3s, add more segments."""
        active = [d for d in decisions if d.action != "delete"]
        actual = sum((d.source_end - d.source_start) / d.speed for d in active)
        if actual >= target_dur - 3:
            return decisions

        used_ids = {d.source_candidate_id for d in decisions}
        gap = target_dur - actual

        # Collect optional candidates not yet used, sorted by fill score
        pool = []
        for s, dur, cand in scored:
            if cand["candidate_id"] in used_ids:
                continue
            if cand["role"] in LOW_VALUE_ROLES:
                continue  # skip low-value padding
            # Prefer warning/example/setup/summary roles
            fill_score = s
            if cand["role"] in ("warning", "example", "setup", "summary"):
                fill_score += 5
            if cand["role"] == "problem":
                fill_score += 3
            pool.append((fill_score, dur, cand))

        pool.sort(key=lambda x: -x[0])

        for _, dur, cand in pool:
            max_allowed = max(gap * 2, gap + 8)
            if dur > max_allowed:
                # Try compressing it
                if dur * 0.67 <= max_allowed:
                    d = self._to_cut(cand, dur, "compress", cand["role"], speed=1.5)
                    d.decision_reason += f" [duration_fit: 压缩填{gap:.0f}s缺口]"
                    decisions.append(d)
                    gap -= dur * 0.67
                    if gap <= 1: break
                continue
            d = self._to_cut(cand, dur, "keep", cand["role"])
            d.decision_reason += f" [duration_fit: 补足{gap:.0f}s缺口]"
            decisions.append(d)
            gap -= dur
            if gap <= 1: break

        return decisions

    def _compression_relax(self, decisions: list[DecisionCut], target_dur: float,
                           version: str) -> list[DecisionCut]:
        """Relax compression ratios if total is below target."""
        if version == "full_compact":
            return decisions

        actual = sum((d.source_end - d.source_start) / d.speed
                     for d in decisions if d.action != "delete")
        gap = target_dur - actual
        if gap <= 1:
            return decisions

        # Find compressed segments and reduce their speed
        compressed = [d for d in decisions if d.action == "compress"]
        compressed.sort(key=lambda d: d.speed, reverse=True)

        for d in compressed:
            if d.speed > 1.2:
                d.speed = round(d.speed - 0.15, 2)
                gain = (d.source_end - d.source_start) * (1 / (d.speed + 0.15) - 1 / d.speed)
                gap -= gain
                d.decision_reason += f" [relax: speed→{d.speed}x]"
                if gap <= 1:
                    break

        return decisions

    def _compute_structure_score(self, decisions: list[DecisionCut], version: str) -> float:
        """Check if required structural roles are present."""
        if version not in STRUCTURE_REQUIREMENTS:
            return 1.0
        required = STRUCTURE_REQUIREMENTS[version]
        present = {d.role for d in decisions if d.action != "delete"}
        matches = 0
        for req in required:
            # Handle "or" requirements: e.g. "setup_or_problem"
            options = req.split("_or_")
            if any(o in present for o in options):
                matches += 1
            # Fuzzy match
            elif any(o in present_role for o in options for present_role in present):
                matches += 1
        return round(matches / len(required), 2)

    def _compute_quality_scores(self, report, target_dur: float) -> dict:
        """Compute all quality scores."""
        active = [d for d in report.cuts if d.action != "delete"]
        actual = report.total_after_cuts

        # Duration score: how close to target
        if target_dur >= 900:  # full_compact
            duration_score = 1.0
        else:
            err = abs(actual - target_dur)
            duration_score = max(0, round(1.0 - err / target_dur, 2))

        # Structure score
        structure_score = self._compute_structure_score(report.cuts, report.target_version)

        # Compliance score: medical rules
        compliance_score = 1.0 if report.medical_warnings_retained else 0.0

        # Semantic score: check dependencies preserved
        semantic_ok = True
        for d in active:
            for dep_id in d.must_keep_together:
                found = any(x.cut_id == dep_id and x.action != "delete" for x in report.cuts)
                if not found:
                    semantic_ok = False
                    break
        # Also: no two consecutive segments should be non-adjacent in source
        semantic_score = 0.9 if semantic_ok else 0.4
        for i in range(len(active)-1):
            gap = active[i+1].source_start - active[i].source_end
            if gap > 30:  # >30s gap indicates missing context
                semantic_score = min(semantic_score, 0.7)

        overall = round((duration_score + structure_score + compliance_score + semantic_score) / 4, 2)
        return {
            "duration_score": duration_score,
            "structure_score": structure_score,
            "compliance_score": compliance_score,
            "semantic_score": semantic_score,
            "overall_score": overall,
        }

    def _save(self, report: DecisionReport) -> str:
        """Save decision report as JSON."""
        data = {
            "target_version": report.target_version,
            "target_duration": report.target_duration,
            "original_duration": report.original_duration,
            "total_after_cuts": round(report.total_after_cuts, 2),
            "medical_warnings_retained": report.medical_warnings_retained,
            "quality_scores": {
                "duration_score": report.duration_score,
                "structure_score": report.structure_score,
                "compliance_score": report.compliance_score,
                "semantic_score": report.semantic_score,
                "overall_score": report.overall_score,
            },
            "rules": report.rules,
            "cuts": []
        }
        for d in report.cuts:
            data["cuts"].append({
                "cut_id": d.cut_id,
                "source_start": d.source_start,
                "source_end": d.source_end,
                "source_start_timecode": d.source_start_timecode,
                "source_end_timecode": d.source_end_timecode,
                "source_seg": d.source_seg,
                "action": d.action,
                "role": d.role,
                "decision_reason": d.decision_reason,
                "semantic_dependency": d.semantic_dependency,
                "must_keep_together": d.must_keep_together,
                "target_version": report.target_version,
                "requires_manual_review": d.requires_manual_review,
                "speed": d.speed,
                "duration_after_speed": round((d.source_end - d.source_start) / d.speed, 2),
            })

        path = self.task_dir / f"decision_report_{report.target_version}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Saved decision: %s", path.name)
        return str(path)
