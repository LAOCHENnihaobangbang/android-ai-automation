"""Editing pipeline orchestrator — ties Steps 1-10 together."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.editing.duration import get_duration
from app.core.editing.srt_correction import build_corrected_srt, to_dict as srt_to_dict
from app.core.editing.sentence_split import build_sentence_timeline, timeline_to_dict
from app.core.editing.event_coverage import build_coverage
from app.core.editing.cut_planner import (
    build_segment_map, build_candidates, build_cut_plan,
)
from app.core.editing.ffmpeg_cutter import (
    build_review, build_ffmpeg_plan, execute_ffmpeg, build_edit_timeline,
)
from app.core.editing.models import (
    CorrectedSRT, SentenceTimeline, VideoDuration,
    CutPlan, EditTimeline, CutCandidates,
    FullCoverageEvents, CutpointReview, FFmpegPlan,
)

logger = logging.getLogger(__name__)


class EditingPipeline:
    """Full editing pipeline: understanding -> decision -> execution."""

    def __init__(self, video_path: str | Path, task_dir: str | Path,
                 dry_run: bool = False):
        self.video_path = Path(video_path)
        self.task_dir = Path(task_dir)
        self.dry_run = dry_run
        self.video_duration: VideoDuration | None = None
        self.corrected_srt: CorrectedSRT | None = None
        self.sentence_timeline: SentenceTimeline | None = None
        self.coverage: FullCoverageEvents | None = None
        self.segment_map: list | None = None
        self.candidates: CutCandidates | None = None
        self.cut_plan: CutPlan | None = None
        self.edit_timeline: EditTimeline | None = None
        self.review: CutpointReview | None = None
        self.ffmpeg_plan: FFmpegPlan | None = None

    async def run(self) -> dict:
        """Run full pipeline. Returns dict with artifact file paths."""
        artifacts = {}
        seg_points = self._load_vision_facts_seg()

        # Step 1: ffprobe
        self.video_duration = get_duration(self.video_path)
        if self.video_duration:
            artifacts["video_duration"] = self._save_json("video_duration.json", {
                "duration_seconds": self.video_duration.duration_seconds,
                "duration_timecode": self.video_duration.duration_timecode,
                "width": self.video_duration.width,
                "height": self.video_duration.height, "fps": self.video_duration.fps,
            })

        # Step 2: corrected_srt
        raw_srt = self._load_vision_facts_srt()
        if raw_srt and self.video_duration:
            self.corrected_srt = build_corrected_srt(raw_srt, self.video_duration)
            artifacts["corrected_srt"] = self._save_json("corrected_srt.json",
                                                         srt_to_dict(self.corrected_srt))

        # Step 3: sentence_timeline
        if self.corrected_srt:
            self.sentence_timeline = build_sentence_timeline(self.corrected_srt)
            artifacts["sentence_timeline"] = self._save_json("sentence_timeline.json",
                                                             timeline_to_dict(self.sentence_timeline))

        # Step 4: full_coverage_events
        if self.video_duration and self.sentence_timeline and self.corrected_srt:
            self.coverage = build_coverage(
                self.video_duration, seg_points,
                self.corrected_srt, self.sentence_timeline,
            )
            artifacts["full_coverage_events"] = self._save_json(
                "full_coverage_events.json", _obj_to_dict(self.coverage),
            )

        # Step 5: segment_map
        if seg_points and self.corrected_srt and self.coverage and self.sentence_timeline:
            self.segment_map = build_segment_map(
                seg_points, self.corrected_srt, self.coverage, self.sentence_timeline,
            )
            artifacts["segment_map"] = self._save_json(
                "segment_map.json", [m.__dict__ for m in self.segment_map],
            )

        # Step 6: cut_candidates
        if seg_points and self.segment_map and self.sentence_timeline:
            self.candidates = build_candidates(
                seg_points, self.segment_map, self.sentence_timeline,
            )
            artifacts["cut_candidates"] = self._save_json(
                "cut_candidates.json", _obj_to_dict(self.candidates),
            )

        # Step 7: cut_plan
        if self.candidates and self.video_duration:
            self.cut_plan = build_cut_plan(
                self.candidates, str(self.video_path),
                self.video_duration.duration_seconds,
            )
            artifacts["cut_plan"] = self._save_json("cut_plan.json",
                                                    _obj_to_dict(self.cut_plan))

        # Step 8: edit_timeline
        if self.cut_plan:
            self.edit_timeline = build_edit_timeline(self.cut_plan)
            artifacts["edit_timeline"] = self._save_json("edit_timeline.json",
                                                         _obj_to_dict(self.edit_timeline))

        # Step 9: cutpoint_review
        if self.cut_plan:
            self.review = build_review(self.cut_plan)
            artifacts["cutpoint_review"] = self._save_json("cutpoint_review.json",
                                                           _obj_to_dict(self.review))

        # Step 10: ffmpeg_plan
        if self.cut_plan:
            self.ffmpeg_plan = build_ffmpeg_plan(self.cut_plan, self.task_dir)
            artifacts["ffmpeg_plan"] = self._save_json("ffmpeg_plan.json",
                                                       _obj_to_dict(self.ffmpeg_plan))

        # Step 11: execute FFmpeg
        if self.ffmpeg_plan:
            result = execute_ffmpeg(self.ffmpeg_plan, self.video_path, self.task_dir,
                                    dry_run=self.dry_run)
            artifacts["execution"] = result
            if result.get("final_cut"):
                artifacts["final_cut"] = result["final_cut"]

        return artifacts

    def _load_vision_facts_srt(self) -> list[dict]:
        p = self.task_dir / "vision_facts.json"
        if not p.exists():
            return []
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("speech_srt", [])
        except Exception:
            return []

    def _load_vision_facts_seg(self) -> list[dict]:
        p = self.task_dir / "vision_facts.json"
        if not p.exists():
            return []
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("seg_info_points", [])
        except Exception:
            return []

    def _save_json(self, name: str, data: dict) -> str:
        p = self.task_dir / name
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Saved %s", p.name)
        return str(p)


def _obj_to_dict(obj) -> dict:
    return json.loads(json.dumps(obj, default=lambda o: o.__dict__, ensure_ascii=False))
