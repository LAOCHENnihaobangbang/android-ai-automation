"""Rewrite validation — v0.7.0."""

from app.core.editing.semantic_rewrite_schema import SemanticRewriteResult

MEDICAL_SAFETY = ["需辨证", "不适合所有人", "不替代", "不能滥用", "建议就医", "四物汤"]
MEDICAL_RED_FLAGS = ["根治", "包治", "特效", "神效", "立竿见影", "保证", "绝对"]


def validate_rewrite(result: SemanticRewriteResult) -> dict:
    """Validate a rewritten script against medical compliance rules."""
    checks = {
        "has_medical_warning": False,
        "no_exaggerated_claims": True,
        "no_new_medical_promises": True,
        "warnings_intact": True,
        "requires_manual_review": True,
        "issues": [],
    }

    script = result.rewritten_script.lower()
    subtitle_texts = "".join(s.text for s in result.subtitle_blocks).lower()

    # Check 1: Medical warning present
    has_warning = any(
        kw in script or kw in subtitle_texts
        for kw in ["不能滥用", "需辨证", "不适合所有人", "不替代", "建议就医"]
    )
    checks["has_medical_warning"] = has_warning
    if not has_warning:
        checks["issues"].append("缺少医疗安全限制说明")
        result.medical_warnings_preserved = False

    # Check 2: No exaggerated claims
    for flag in MEDICAL_RED_FLAGS:
        if flag in script or flag in subtitle_texts:
            checks["no_exaggerated_claims"] = False
            checks["issues"].append(f"存在夸大表述: '{flag}'")

    # Check 3: No new medical promises (check against original claims)
    # This is hard to validate without original reference — flag for manual review
    if "治疗" in script and "不能替代医生" not in script:
        checks["issues"].append("提及'治疗'但未标注'不能替代医生诊疗'")

    # Check 4: Warnings from original are kept
    for kw in ["四物汤", "方剂", "用药"]:
        if kw in script and any(
            restrict not in script
            for restrict in ["辨证", "不能", "不适合", "注意"]
        ):
            checks["warnings_intact"] = False
            checks["issues"].append(f"提到'{kw}'但缺少限制说明")
            break

    checks["requires_manual_review"] = len(checks["issues"]) > 0 or not has_warning

    result.risk_check = checks
    result.medical_warnings_preserved = has_warning
    result.requires_manual_review = checks["requires_manual_review"]

    return checks
