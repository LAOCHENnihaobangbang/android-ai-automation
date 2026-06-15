"""Smart editing pipeline — v0.6.0.

Decision engine → smart cut plan → smart edit timeline → FFmpeg.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.editing.decision_engine import DecisionEngine
from app.core.editing.ffmpeg_cutter import (
    build_ffmpeg_plan, execute_ffmpeg, build_edit_timeline,
)
from app.core.editing.cut_planner import _sec_to_tc

logger = logging.getLogger(__name__)


class SmartEditingPipeline:
    """Smart content-aware editing pipeline."""

    def __init__(self, video_path: str | Path, task_dir: str | Path,
                 dry_run: bool = False):
        self.video_path = Path(video_path)
        self.task_dir = Path(task_dir)
        self.dry_run = dry_run
        self.engine = DecisionEngine(task_dir)

    def run(self) -> dict:
        """Generate decisions for all versions and execute."""
        self.engine.load()
        reports = self.engine.generate_all()
        results = {}

        for report in reports:
            version = report.target_version
            # Build smart cut plan
            smart_plan = self._build_smart_cut_plan(report)
            results["smart_cut_plan"] = smart_plan

            # Build smart edit timeline
            smart_timeline = self._build_smart_timeline(report)
            results["smart_edit_timeline"] = smart_timeline

            # Save
            plan_path = self.task_dir / f"smart_cut_plan_{version}.json"
            plan_path.write_text(json.dumps(smart_plan, ensure_ascii=False, indent=2), encoding="utf-8")
            tl_path = self.task_dir / f"smart_edit_timeline_{version}.json"
            tl_path.write_text(json.dumps(smart_timeline, ensure_ascii=False, indent=2), encoding="utf-8")

            # FFmpeg only for full_compact (longest version)
            if version == "full_compact":
                results.update(self._execute(smart_plan))

        return results

    def _build_smart_cut_plan(self, report) -> list[dict]:
        active = [d for d in report.cuts if d.action != "delete"]
        cuts = []
        for i, d in enumerate(active, 1):
            duration = d.source_end - d.source_start
            cuts.append({
                "cut_id": f"CUT_{i:03d}",
                "source_start": d.source_start,
                "source_end": d.source_end,
                "source_start_timecode": d.source_start_timecode,
                "source_end_timecode": d.source_end_timecode,
                "source_seg_ids": d.source_seg,
                "source_sentence_ids": d.source_sentence_ids,
                "action": d.action,
                "role": d.role,
                "new_order": i,
                "subtitle_mode": d.subtitle_mode,
                "audio_mode": d.audio_mode,
                "speed": d.speed,
                "transition": "hard_cut",
                "requires_manual_review": d.requires_manual_review,
                "target_version": report.target_version,
                "decision_reason": d.decision_reason,
                "semantic_dependency": d.semantic_dependency,
                "must_keep_together": d.must_keep_together,
            })
        return cuts

    def _build_smart_timeline(self, report) -> dict:
        active = [d for d in report.cuts if d.action != "delete"]
        entries = []
        pos = 0.0
        for d in active:
            dur = (d.source_end - d.source_start) / d.speed
            entries.append({
                "new_index": len(entries) + 1,
                "cut_id": d.cut_id,
                "source_start": d.source_start,
                "source_end": d.source_end,
                "source_timecode": f"{d.source_start_timecode}-{d.source_end_timecode}",
                "target_start": round(pos, 3),
                "target_end": round(pos + dur, 3),
                "duration_after_speed": round(dur, 3),
                "role": d.role,
                "speed": d.speed,
            })
            pos += dur
        return {
            "source_duration": report.original_duration,
            "target_version": report.target_version,
            "estimated_output_duration": round(pos, 3),
            "segments": entries,
        }

    def _execute(self, smart_plan: list[dict]) -> dict:
        """Execute FFmpeg with smart cut plan."""
        from app.core.editing.services import CutPlan

        ffmpeg_cuts = []
        concat_order = []
        plan_duration = 0.0
        for cut in smart_plan:
            dur = cut["source_end"] - cut["source_start"]
            plan_duration += dur
            ffmpeg_cuts.append({
                "cut_id": cut["cut_id"],
                "ss": cut["source_start_timecode"],
                "to": cut["source_end_timecode"],
                "duration": dur,
                "speed": cut["speed"],
            })
            concat_order.append(cut["cut_id"])

        plan = type("Plan", (), {
            "source_video": self.video_path.name,
            "output_video": "smart_final_cut.mp4",
            "cuts": [type("Cut", (), c)() for c in ffmpeg_cuts],
            "concat_order": concat_order,
            "needs_reencode": True,
            "preserve_audio": True,
        })()

        plan_path = self.task_dir / "ffmpeg_plan_smart.json"
        plan_path.write_text(json.dumps(ffmpeg_cuts, ensure_ascii=False, indent=2), encoding="utf-8")

        result = execute_ffmpeg(plan, self.video_path, self.task_dir, dry_run=self.dry_run)
        return {"execution": result}
