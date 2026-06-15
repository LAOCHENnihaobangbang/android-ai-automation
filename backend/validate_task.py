"""v1.0.0: Validate a task directory for structural completeness."""

import json
import sys
from pathlib import Path
from app.core.editing.error_codes import ErrorCode, ERROR_DESCRIPTIONS


REQUIRED_FILES = [
    "video.mp4",
    "vision_facts.json",
    "understanding_report.md",
]

OPTIONAL_FILES = [
    "corrected_srt.json",
    "sentence_timeline.json",
    "full_coverage_events.json",
    "segment_map.json",
    "cut_candidates.json",
    "video_duration.json",
    "duration_report.json",
]

OUTPUT_FILES = [
    "decision_report_60s.json", "decision_report_90s.json", "decision_report_180s.json",
    "smart_cut_plan_60s.json", "smart_cut_plan_90s.json", "smart_cut_plan_180s.json",
    "rewrite_script_30s.md", "rewrite_script_60s.md", "rewrite_script_90s.md",
    "final_packaging_plan_30s.json", "final_packaging_plan_60s.json", "final_packaging_plan_90s.json",
    "preview_30s.mp4", "preview_60s.mp4", "preview_90s.mp4",
    "jianying_project_plan_30s.json", "jianying_project_plan_60s.json", "jianying_project_plan_90s.json",
    "davinci_project_plan_30s.json", "davinci_project_plan_60s.json", "davinci_project_plan_90s.json",
]


def validate_task(task_dir: Path) -> dict:
    """Validate a task directory. Returns dict with status, errors, warnings."""
    result = {
        "task_dir": str(task_dir),
        "valid": True,
        "errors": [],
        "warnings": [],
        "missing_required": [],
        "missing_optional": [],
        "missing_outputs": [],
        "present": [],
    }

    if not task_dir.exists():
        result["valid"] = False
        result["errors"].append({
            "code": ErrorCode.INPUT_MISSING_VIDEO.value,
            "description": f"Task directory not found: {task_dir}",
        })
        return result

    # Required files
    for f in REQUIRED_FILES:
        path = task_dir / f
        if path.exists():
            result["present"].append(f)
        else:
            result["missing_required"].append(f)
            code_map = {
                "video.mp4": ErrorCode.INPUT_MISSING_VIDEO,
                "vision_facts.json": ErrorCode.INPUT_MISSING_VISION_FACTS,
                "understanding_report.md": ErrorCode.INPUT_MISSING_REPORT,
            }
            result["errors"].append({
                "code": code_map.get(f, "MISSING_FILE").value,
                "description": f"Required file missing: {f}",
            })

    # Optional files
    for f in OPTIONAL_FILES:
        path = task_dir / f
        if path.exists():
            result["present"].append(f)
        else:
            result["missing_optional"].append(f)
            result["warnings"].append(f"Optional file missing: {f}")

    # Output files
    for f in OUTPUT_FILES:
        path = task_dir / f
        if path.exists():
            result["present"].append(f)
        else:
            result["missing_outputs"].append(f)

    # Content validation: check medical warnings
    report_path = task_dir / "understanding_report.md"
    if report_path.exists():
        content = report_path.read_text(encoding="utf-8")
        if "四物汤" in content and "不能" not in content and "辨证" not in content:
            result["warnings"].append("understanding_report.md mentions medical terms without clear warning")

    result["valid"] = len(result["errors"]) == 0
    return result


def main():
    if len(sys.argv) < 2:
        print("Usage: python validate_task.py --task <task_dir>")
        print("       python validate_task.py --task task_24")
        sys.exit(1)

    task_arg = sys.argv[sys.argv.index("--task") + 1] if "--task" in sys.argv else sys.argv[1]
    task_dir = Path(task_arg)
    if not task_dir.is_absolute():
        # Resolve relative to backend/ if not already under data/
        base = Path.cwd()
        if not str(task_dir).startswith("data") and not task_dir.exists():
            task_dir = base / "data" / "content_tasks" / task_dir
        elif not task_dir.exists():
            task_dir = base / task_dir

    result = validate_task(task_dir)

    print(f"Task: {result['task_dir']}")
    print(f"Valid: {'YES' if result['valid'] else 'NO'}")
    print(f"Present: {len(result['present'])} files")
    print(f"Missing required: {len(result['missing_required'])}")
    print(f"Missing optional: {len(result['missing_optional'])}")
    print(f"Missing outputs: {len(result['missing_outputs'])}")
    print()

    if result["errors"]:
        print("ERRORS:")
        for e in result["errors"]:
            print(f"  [{e['code']}] {e['description']}")
    if result["warnings"]:
        print("WARNINGS:")
        for w in result["warnings"]:
            print(f"  - {w}")

    sys.exit(0 if result["valid"] else 1)


if __name__ == "__main__":
    main()
