"""v1.0.0: Standard error codes for the AI video pipeline."""

from enum import Enum


class ErrorCode(str, Enum):
    # ── Input errors ──
    INPUT_MISSING_VIDEO = "INPUT_MISSING_VIDEO"
    INPUT_MISSING_REPORT = "INPUT_MISSING_REPORT"
    INPUT_MISSING_VISION_FACTS = "INPUT_MISSING_VISION_FACTS"
    INPUT_MISSING_SRT = "INPUT_MISSING_SRT"
    INPUT_MISSING_PACKAGING_PLAN = "INPUT_MISSING_PACKAGING_PLAN"

    # ── Duration / timing errors ──
    SRT_DURATION_OVERFLOW = "SRT_DURATION_OVERFLOW"
    SEG_GAP_DETECTED = "SEG_GAP_DETECTED"
    DURATION_MISMATCH = "DURATION_MISMATCH"
    PREVIEW_DURATION_MISMATCH = "PREVIEW_DURATION_MISMATCH"
    FFMPEG_EXECUTION_FAILED = "FFMPEG_EXECUTION_FAILED"

    # ── Compliance errors ──
    MEDICAL_WARNING_MISSING = "MEDICAL_WARNING_MISSING"
    TARGET_INFEASIBLE_UNDER_COMPLIANCE = "TARGET_INFEASIBLE_UNDER_COMPLIANCE"
    MEDICAL_ADVICE_WITHOUT_DISCLAIMER = "MEDICAL_ADVICE_WITHOUT_DISCLAIMER"

    # ── Project / schema errors ──
    PROJECT_SCHEMA_INVALID = "PROJECT_SCHEMA_INVALID"
    BLOCK_ID_TRACE_BROKEN = "BLOCK_ID_TRACE_BROKEN"
    TRACK_STRUCTURE_INCOMPLETE = "TRACK_STRUCTURE_INCOMPLETE"

    # ── Pipeline errors ──
    PIPELINE_STAGE_FAILED = "PIPELINE_STAGE_FAILED"
    PIPELINE_TIMEOUT = "PIPELINE_TIMEOUT"

    # ── Quality errors ──
    QUALITY_SCORE_BELOW_THRESHOLD = "QUALITY_SCORE_BELOW_THRESHOLD"
    FACTUAL_CONSISTENCY_FAILED = "FACTUAL_CONSISTENCY_FAILED"
    SUBTITLE_OVERFLOW = "SUBTITLE_OVERFLOW"


ERROR_DESCRIPTIONS = {
    ErrorCode.INPUT_MISSING_VIDEO: "Source video file (video.mp4) not found in task directory.",
    ErrorCode.INPUT_MISSING_REPORT: "Understanding report (understanding_report.md) not found.",
    ErrorCode.INPUT_MISSING_VISION_FACTS: "Vision facts JSON (vision_facts.json) not found.",
    ErrorCode.INPUT_MISSING_SRT: "Corrected SRT (corrected_srt.json) not found.",
    ErrorCode.INPUT_MISSING_PACKAGING_PLAN: "Final packaging plan not found for requested version.",
    ErrorCode.SRT_DURATION_OVERFLOW: "SRT item duration exceeds video boundaries.",
    ErrorCode.SEG_GAP_DETECTED: "Coverage gap detected between SEG segments.",
    ErrorCode.DURATION_MISMATCH: "Video duration mismatch between ffprobe and packaging plan.",
    ErrorCode.PREVIEW_DURATION_MISMATCH: "Preview video duration differs from voiceover plan by >7s.",
    ErrorCode.FFMPEG_EXECUTION_FAILED: "FFmpeg command returned non-zero exit code.",
    ErrorCode.MEDICAL_WARNING_MISSING: "Medical advice selected but required warning (CAND_009) is missing.",
    ErrorCode.TARGET_INFEASIBLE_UNDER_COMPLIANCE: "Target duration cannot be achieved while maintaining medical compliance.",
    ErrorCode.MEDICAL_ADVICE_WITHOUT_DISCLAIMER: "Semantic rewrite contains medical advice without required disclaimer.",
    ErrorCode.PROJECT_SCHEMA_INVALID: "Project plan schema missing required fields.",
    ErrorCode.BLOCK_ID_TRACE_BROKEN: "Block ID not traceable across subtitle/visual/audio tracks.",
    ErrorCode.TRACK_STRUCTURE_INCOMPLETE: "Project plan missing one or more required tracks (V1/A1/S1/TC1).",
    ErrorCode.PIPELINE_STAGE_FAILED: "A pipeline stage returned failure status.",
    ErrorCode.PIPELINE_TIMEOUT: "Pipeline stage exceeded timeout.",
    ErrorCode.QUALITY_SCORE_BELOW_THRESHOLD: "Quality score below minimum threshold.",
    ErrorCode.FACTUAL_CONSISTENCY_FAILED: "Semantic rewrite contains claims not present in original video.",
    ErrorCode.SUBTITLE_OVERFLOW: "Subtitle block exceeds 24-char limit.",
}
