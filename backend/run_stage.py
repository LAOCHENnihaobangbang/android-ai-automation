"""v1.0.0: Run a single pipeline stage."""

import sys
from pathlib import Path

STAGES = {
    "v0.5": "Editing pipeline (duration, SRT, sentences, cut plan, FFmpeg)",
    "v0.6": "Decision engine (smart cut plan, budget converge)",
    "v0.7": "Semantic rewrite (MiMo vision → DeepSeek report)",
    "v0.8": "Packaging plan (subtitle blocks, visual, highlights, voiceover)",
    "v0.9": "Project generation (preview render, Jianying/DaVinci plans)",
}


def run_stage(task_dir: Path, stage: str) -> None:
    """Run a specific pipeline stage on a task directory."""
    print(f"Running stage {stage} on {task_dir}...")

    if stage == "v0.5":
        import asyncio
        from app.core.editing.pipeline import EditingPipeline
        async def go():
            pipe = EditingPipeline(video_path=str(task_dir / "video.mp4"),
                                   task_dir=str(task_dir), dry_run=True)
            result = await pipe.run()
            print(f"  duration={result.get('duration_seconds', '?')}s")
            print(f"  srt_items={len(result.get('corrected_srt', {}).get('items', []))}")
            print(f"  sentences={len(result.get('sentence_timeline', {}).get('sentences', []))}")
        asyncio.run(go())

    elif stage == "v0.6":
        from app.core.editing.decision_engine import DecisionEngine
        engine = DecisionEngine(task_dir)
        engine.load()
        for r in engine.generate_all():
            if r.target_version == "full_compact":
                continue
            err = abs(r.total_after_cuts - r.target_duration)
            print(f"  {r.target_version}: {r.total_after_cuts:.0f}s err={err:.1f}s")

    elif stage == "v0.7":
        import asyncio
        from app.core.editing.semantic_rewrite_engine import SemanticRewriteEngine
        async def go():
            engine = SemanticRewriteEngine(task_dir)
            engine.load_context()
            for target in [30, 60, 90]:
                result = await engine.generate_rewrite(target)
                print(f"  {target}s: warnings_kept={result.medical_warnings_preserved} review={result.requires_manual_review}")
        asyncio.run(go())

    elif stage == "v0.8":
        from app.core.editing.export_plan_generator import generate_all_packaging_plans
        results = generate_all_packaging_plans(task_dir)
        for v, plan in results.items():
            print(f"  {v}: {len(plan.get('subtitle_blocks',[]))} blocks, "
                  f"warnings={plan['medical_warnings_visible']}")

    elif stage == "v0.9":
        import json
        from app.core.editing.asset_manager import AssetManifest
        from app.core.editing.jianying_project_builder import build_jianying_project, save_jianying_project
        from app.core.editing.ffmpeg_preview_renderer import render_preview
        for v in ["30s", "60s", "90s"]:
            plan_path = task_dir / f"final_packaging_plan_{v}.json"
            if plan_path.exists():
                plan = json.loads(plan_path.read_text(encoding="utf-8"))
                tts = 1.2 if v == "30s" else 1.0
                assets = AssetManifest.from_task_dir(task_dir, v)
                jy = build_jianying_project(plan, assets, v, tts)
                save_jianying_project(jy, task_dir, v)
                out = render_preview(plan, assets, v, tts, task_dir)
                print(f"  {v}: preview={'OK' if out.suffix == '.mp4' else 'FAILED'}")
    else:
        print(f"Unknown stage: {stage}")
        print(f"Available: {', '.join(STAGES.keys())}")


def main():
    if "--task" not in sys.argv or "--stage" not in sys.argv:
        print("Usage: python run_stage.py --task <task_dir> --stage <stage>")
        print("Stages: " + ", ".join(f"{k}={v}" for k, v in STAGES.items()))
        sys.exit(1)

    task_arg = sys.argv[sys.argv.index("--task") + 1]
    stage_arg = sys.argv[sys.argv.index("--stage") + 1]

    task_dir = Path(task_arg)
    if not task_dir.is_absolute():
        task_dir = Path("data/content_tasks") / task_dir

    run_stage(task_dir, stage_arg)


if __name__ == "__main__":
    main()
