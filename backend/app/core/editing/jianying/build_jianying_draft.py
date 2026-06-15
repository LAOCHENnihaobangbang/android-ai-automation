"""Jianying native draft builder — CLI entry point.

Usage:
  python build_jianying_draft.py --task task_24 --version 30s
  python build_jianying_draft.py --task task_24 --all
"""

import json
import sys
from pathlib import Path

# Import from jianying package
from .draft_writer import build_draft
from .draft_validator import validate_draft, save_validation
from .draft_scanner import scan_draft
from .asset_resolver import resolve_assets


def build_for_version(task_dir: Path, version: str) -> dict:
    """Build a Jianying draft for one version. Returns summary dict."""
    pp_path = task_dir / f"final_packaging_plan_{version}.json"
    if not pp_path.exists():
        return {"version": version, "error": "packaging_plan not found"}

    pp = json.loads(pp_path.read_text(encoding="utf-8"))
    tts_speed = 1.2 if version == "30s" else 1.0

    # Resolve assets
    assets = resolve_assets(task_dir, pp, version)
    asset_manifest = assets.to_dict()
    (task_dir / f"asset_manifest_{version}.json").write_text(
        json.dumps(asset_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Build draft
    draft_dir = build_draft(task_dir, version, pp, asset_manifest, task_dir, tts_speed)

    # Validate
    validation = validate_draft(draft_dir, pp, version)
    save_validation(validation, task_dir, version)

    return {
        "version": version,
        "draft_dir": str(draft_dir),
        "pass": validation.pass_,
        "errors": validation.errors,
        "warnings": validation.warnings,
        "tts_speed": tts_speed,
    }


def build_all(task_dir: Path) -> list[dict]:
    """Build drafts for 30s, 60s, and 90s."""
    results = []
    for v in ["30s", "60s", "90s"]:
        print(f"Building {v}...")
        r = build_for_version(task_dir, v)
        status = "PASS" if r.get("pass") else "FAIL"
        print(f"  {v}: {status}")
        if r.get("errors"):
            for e in r["errors"]:
                print(f"    ❌ {e}")
        results.append(r)
    return results


def main():
    if "--task" not in sys.argv:
        print("Usage:")
        print("  python build_jianying_draft.py --task <task_dir> --version 30s")
        print("  python build_jianying_draft.py --task <task_dir> --all")
        sys.exit(1)

    task_arg = sys.argv[sys.argv.index("--task") + 1]
    task_dir = Path(task_arg)
    if not task_dir.is_absolute():
        task_dir = Path("data/content_tasks") / task_dir

    if "--all" in sys.argv:
        results = build_all(task_dir)
        all_pass = all(r.get("pass", False) for r in results)
        print()
        print(f"OVERALL: {'PASS' if all_pass else 'ISSUES FOUND'}")
    else:
        version = sys.argv[sys.argv.index("--version") + 1] if "--version" in sys.argv else "30s"
        result = build_for_version(task_dir, version)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
