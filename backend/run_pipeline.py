"""v1.0.0: Full pipeline runner — one command to run all stages."""

import sys
from pathlib import Path
from run_stage import run_stage
from validate_task import validate_task

ALL_STAGES = ["v0.5", "v0.6", "v0.7", "v0.8", "v0.9"]
EXTRACTIVE_STAGES = ["v0.5", "v0.6"]
REWRITE_STAGES = ["v0.5", "v0.6", "v0.7", "v0.8", "v0.9"]


def run_pipeline(task_dir: Path, mode: str) -> None:
    """Run the full pipeline in the specified mode."""
    stages = {
        "full": ALL_STAGES,
        "extractive": EXTRACTIVE_STAGES,
        "rewrite": REWRITE_STAGES,
    }.get(mode, ALL_STAGES)

    print(f"{'='*60}")
    print(f"AI Video Pipeline v1.0.0")
    print(f"Task: {task_dir}")
    print(f"Mode: {mode}")
    print(f"Stages: {' → '.join(stages)}")
    print(f"{'='*60}")
    print()

    # Validate first
    print("[VALIDATE] Checking task structure...")
    v_result = validate_task(task_dir)
    if not v_result["valid"]:
        print("  FAILED — task directory is incomplete. Fix errors and retry.")
        for e in v_result["errors"]:
            print(f"    [{e['code']}] {e['description']}")
        sys.exit(1)
    print(f"  OK — {len(v_result['present'])} files present")
    print()

    # Run each stage
    for stage in stages:
        print(f"[{stage}] Running...")
        try:
            run_stage(task_dir, stage)
        except Exception as exc:
            print(f"  FAILED: {exc}")
            sys.exit(1)
        print()

    print(f"{'='*60}")
    print("PIPELINE COMPLETE")
    print(f"{'='*60}")
    print()
    print("Outputs:")
    for f in sorted(task_dir.glob("*")):
        if f.is_file():
            print(f"  {f.name}")
    print()

    # Final validation
    print("[FINAL VALIDATION]")
    final = validate_task(task_dir)
    if final["valid"]:
        print("  ALL CHECKS PASSED")
    else:
        print("  WARNINGS:")
        for w in final["warnings"]:
            print(f"    - {w}")


def main():
    if "--task" not in sys.argv:
        print("Usage: python run_pipeline.py --task <task_dir> [--mode full|extractive|rewrite]")
        print()
        print("Modes:")
        print("  full       — Run all stages v0.5 through v0.9")
        print("  extractive — Run extraction stages v0.5-v0.6 only (no LLM rewrite)")
        print("  rewrite    — Run full pipeline including semantic rewrite")
        sys.exit(1)

    task_arg = sys.argv[sys.argv.index("--task") + 1]
    mode = "full"
    if "--mode" in sys.argv:
        mode = sys.argv[sys.argv.index("--mode") + 1]

    task_dir = Path(task_arg)
    if not task_dir.is_absolute():
        task_dir = Path("data/content_tasks") / task_dir

    run_pipeline(task_dir, mode)


if __name__ == "__main__":
    main()
