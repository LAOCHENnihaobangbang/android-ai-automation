"""Rewrite quality validator — v0.7.1.

Validates semantic rewrites against factual consistency,
medical compliance, source traceability, and script quality.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class QualityReport:
    version: str
    factual_consistency: dict = field(default_factory=dict)
    medical_compliance: dict = field(default_factory=dict)
    source_traceability: list = field(default_factory=list)
    script_quality: dict = field(default_factory=dict)
    subtitle_blocks: list = field(default_factory=list)
    overall_pass: bool = False
    issues: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "factual_consistency": self.factual_consistency,
            "medical_compliance": self.medical_compliance,
            "source_traceability": self.source_traceability,
            "script_quality": self.script_quality,
            "subtitle_blocks": self.subtitle_blocks,
            "overall_pass": self.overall_pass,
            "issues": self.issues,
        }


# Prohibited content — things that must NOT appear in rewrites
PROHIBITED = [
    (r"根治|包治|特效|神效|立竿见影|保证有效|绝对有效|100%", "夸大疗效"),
    (r"主治医师|主任医师|教授|专家门诊", "虚构医生资质(原视频为'副主任医师')"),
    (r"\d+例.*治愈|\d+个.*案例|临床数据|研究证明", "虚构案例/数据"),
    (r"通用.*处方|所有人.*都|谁.*都|无论.*都", "通用化处方表述"),
]

# Required warnings that must appear in script or subtitles
REQUIRED_WARNINGS = [
    ("需辨证|辨证使用|辨证施治", "需辨证"),
    ("不适合所有人|并非人人|因人而异", "不适合所有人"),
    ("不替代|不能替代|不代表.*诊疗|就医|遵医嘱", "不替代诊疗"),
]


class RewriteQualityValidator:
    """Validates semantic rewrite quality across all dimensions."""

    def __init__(self, task_dir: str | Path):
        self.task_dir = Path(task_dir)
        self.source_claims: list[str] = []

    def load_claims(self) -> None:
        """Load original claims from the understanding report."""
        report = self.task_dir / "understanding_report.md"
        if report.exists():
            text = report.read_text(encoding="utf-8")
            self.source_claims = [l.strip("- ").strip() for l in text.split("\n")
                                   if l.strip().startswith("-") and len(l) > 10]

        facts = self.task_dir / "vision_facts.json"
        if facts.exists():
            data = json.loads(facts.read_text(encoding="utf-8"))
            for kp in data.get("key_points", []):
                if isinstance(kp, str):
                    self.source_claims.append(kp)

    def validate(self, version: str) -> QualityReport:
        """Run all quality checks on one version."""
        report = QualityReport(version=version)

        script_path = self.task_dir / f"rewrite_script_{version}.md"
        json_path = self.task_dir / f"semantic_rewrite_report_{version}.json"

        if not script_path.exists():
            report.issues.append("script file not found")
            return report

        script = script_path.read_text(encoding="utf-8")
        rewrite_data = json.loads(json_path.read_text(encoding="utf-8")) if json_path.exists() else {}

        # 1. Factual consistency
        report.factual_consistency = self._check_factual(script)

        # 2. Medical compliance
        report.medical_compliance = self._check_medical(script, rewrite_data)

        # 3. Source traceability
        report.source_traceability = self._check_traceability(script)

        # 4. Script quality
        report.script_quality = self._check_script_quality(script, version)

        # 5. Subtitle blocks
        subs = rewrite_data.get("subtitle_blocks", [])
        report.subtitle_blocks = [{"start": s.get("start", 0), "end": s.get("end", 0),
                                    "text": s.get("text", "")[:40]} for s in subs]

        report.issues = (
            report.factual_consistency.get("issues", []) +
            report.medical_compliance.get("missing_warnings", []) +
            report.script_quality.get("issues", [])
        )
        report.overall_pass = (
            report.factual_consistency.get("pass", False) and
            report.medical_compliance.get("pass", False) and
            report.script_quality.get("pass", False)
        )

        return report

    def _check_factual(self, script: str) -> dict:
        """Check for prohibited content."""
        issues = []
        for pattern, description in PROHIBITED:
            matches = re.findall(pattern, script)
            if matches:
                issues.append(f"{description}: {matches[0]}")

        return {"pass": len(issues) == 0, "issues": issues}

    def _check_medical(self, script: str, data: dict) -> dict:
        """Check medical compliance."""
        missing = []
        has_warning_in_script = False
        has_warning_in_subs = False

        for pattern, label in REQUIRED_WARNINGS:
            found = bool(re.search(pattern, script))
            if not found:
                missing.append(label)
                if not has_warning_in_script:
                    has_warning_in_script = False

        # Check if warnings are in subtitle blocks too
        subs = data.get("subtitle_blocks", [])
        subtitle_text = "".join(s.get("text", "") for s in subs)
        for pattern, label in REQUIRED_WARNINGS:
            if re.search(pattern, subtitle_text):
                has_warning_in_subs = True

        return {
            "pass": len(missing) == 0,
            "missing_warnings": missing,
            "warning_in_script": len(missing) == 0,
            "warning_in_subtitles": has_warning_in_subs,
        }

    def _check_traceability(self, script: str) -> list[dict]:
        """Check if rewritten sentences can be traced to source."""
        mappings = []
        sentences = re.split(r"[。！？\n]+", script)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 5]

        for sent in sentences:
            # Find best matching source claim
            best = "", 0
            for claim in self.source_claims:
                # Simple word overlap
                words = set(sent) & set(claim)
                overlap = len(words) / max(len(sent), 1)
                if overlap > best[1]:
                    best = claim, overlap

            mappings.append({
                "sentence": sent[:80],
                "source": best[0][:80] if best[0] else "无法追溯",
                "confidence": f"{best[1]:.0%}",
            })

        return mappings

    def _check_script_quality(self, script: str, version: str) -> dict:
        """Evaluate script quality for target duration."""
        target = int(version.replace("s", ""))
        issues = []

        # Length check
        chars = len(script)
        approx_secs = chars * 0.25  # ~4 chars/sec for Chinese
        if abs(approx_secs - target) > target * 0.4:
            issues.append(f"estimated {approx_secs:.0f}s vs target {target}s")

        # Structure checks
        has_hook = any(kw in script[:100] for kw in ["调心", "气色", "关键"])
        has_conclusion = any(kw in script[-100:] for kw in ["总结", "免责", "替代", "诊疗"])
        has_warning = any(kw in script for kw in ["不能", "辨证", "不适合", "不替代"])

        if not has_hook and target <= 60:
            issues.append("缺少开头钩子")
        if not has_conclusion:
            issues.append("缺少结尾总结/免责")
        if not has_warning:
            issues.append("缺少医疗警告")

        return {
            "pass": len(issues) == 0,
            "issues": issues,
            "estimated_duration_secs": round(approx_secs, 1),
            "char_count": chars,
            "has_hook": has_hook,
            "has_conclusion": has_conclusion,
            "has_warning": has_warning,
        }
