"""Cutpoint review + FFmpeg execution — Steps 8-10."""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path

from app.core.editing.models import (
    CutPlan, EditTimeline, TimelineEntry,
    CutpointReview, ReviewItem, ReviewCheck,
    FFmpegPlan, FFmpegCut,
)

logger = logging.getLogger(__name__)


# ── Step 8: Cutpoint Review ──

def build_review(cut_plan: CutPlan) -> CutpointReview:
    """Generate 0.1s review only for critical cut points.

    Reviews: hook, cta, transition, and segments requiring manual review.
    """
    review = CutpointReview()
    for cut in cut_plan.cuts:
        if cut.requires_manual_review or cut.role in ("hook", "cta", "transition"):
            review_range_start = max(0, cut.source_start - 1.0)
            review_range_end = min(
                cut_plan.source_duration, cut.source_end + 1.0,
            )
            review.items.append(ReviewItem(
                review_id=f"REV_{len(review.items)+1:03d}",
                cut_id=cut.cut_id,
                review_range_start=round(review_range_start, 1),
                review_range_end=round(review_range_end, 1),
                reason=f"{cut.role}片段: 需确认切点自然",
                suggested_source_start=cut.source_start,
                suggested_source_end=cut.source_end,
                requires_manual_review=cut.requires_manual_review,
            ))
    return review


# ── Step 9: FFmpeg Plan + Execution ──

def build_ffmpeg_plan(cut_plan: CutPlan, output_dir: str | Path) -> FFmpegPlan:
    """Generate FFmpeg execution plan from cut plan."""
    ffmpeg_cuts: list[FFmpegCut] = []
    concat_order: list[str] = []

    for cut in sorted(cut_plan.cuts, key=lambda c: c.new_order):
        duration = cut.source_end - cut.source_start
        if duration <= 0:
            continue
        ffmpeg_cuts.append(FFmpegCut(
            cut_id=cut.cut_id,
            ss=cut.source_start_timecode,
            to=cut.source_end_timecode,
            duration=round(duration, 3),
            speed=cut.speed,
        ))
        concat_order.append(cut.cut_id)

    return FFmpegPlan(
        source_video=cut_plan.source_video,
        output_video="final_cut.mp4",
        cuts=ffmpeg_cuts,
        concat_order=concat_order,
        needs_reencode=True,
        preserve_audio=True,
    )


def execute_ffmpeg(
    ffmpeg_plan: FFmpegPlan,
    source_path: str | Path,
    output_dir: str | Path,
    dry_run: bool = False,
) -> dict:
    """Execute FFmpeg cuts and concatenation.

    Returns dict with status and paths to generated files.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    source_path = Path(source_path)
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        logger.error("FFmpeg not found")
        return {"status": "error", "error": "ffmpeg not found"}

    clips_dir = output_dir / "clips"
    clips_dir.mkdir(exist_ok=True)
    clip_paths: list[str] = []
    concat_list = output_dir / "concat_list.txt"
    concat_lines: list[str] = []

    for cut in ffmpeg_plan.cuts:
        clip_path = clips_dir / f"{cut.cut_id}.mp4"
        clip_paths.append(str(clip_path))
        concat_lines.append(f"file 'clips/{clip_path.name}'")

        if dry_run:
            logger.info("[DRY RUN] ffmpeg -i %s -ss %s -to %s -c copy %s",
                        source_path, cut.ss, cut.to, clip_path)
            continue

        cmd = [
            ffmpeg, "-y", "-i", str(source_path),
            "-ss", cut.ss, "-to", cut.to,
            "-c", "copy",
            str(clip_path),
        ]
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            logger.info("Cut %s: %s -> %s", cut.cut_id, cut.ss, str(clip_path))
        except Exception as e:
            logger.error("FFmpeg cut %s failed: %s", cut.cut_id, e)
            return {"status": "error", "error": f"cut {cut.cut_id} failed: {e}"}

    # Write concat list
    concat_list.write_text("\n".join(concat_lines), encoding="utf-8")

    if not dry_run:
        # Concat with re-encoding (force new timestamps, avoid duration drift)
        final_path = output_dir / ffmpeg_plan.output_video
        concat_cmd = [
            ffmpeg, "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            "-async", "1",
            str(final_path),
        ]
        try:
            result = subprocess.run(concat_cmd, capture_output=True, text=True,
                                    timeout=600, cwd=str(output_dir))
            if result.returncode != 0:
                logger.error("Concat stderr: %s", result.stderr[-500:])
                return {"status": "error", "error": "concat returned non-zero"}
            logger.info("Final cut: %s", final_path)

            # Duration validation + report
            report = _validate_and_report(
                output_dir, clip_paths, final_path, ffmpeg_plan,
            )
            return {
                "status": "success",
                "clips": clip_paths,
                "concat_list": str(concat_list),
                "final_cut": str(final_path),
                "duration_report": report,
            }
        except Exception as e:
            logger.error("Concat failed: %s", e)
            return {"status": "error", "error": f"concat failed: {e}"}

    return {"status": "dry_run", "clips": clip_paths}


def build_edit_timeline(cut_plan: CutPlan) -> EditTimeline:
    """Build edit timeline showing original->new mapping."""
    tl = EditTimeline(source_duration=cut_plan.source_duration)
    target_pos = 0.0
    for cut in sorted(cut_plan.cuts, key=lambda c: c.new_order):
        duration = (cut.source_end - cut.source_start) / cut.speed
        tl.timeline.append(TimelineEntry(
            new_index=cut.new_order,
            cut_id=cut.cut_id,
            source_start=cut.source_start,
            source_end=cut.source_end,
            source_timecode=f"{cut.source_start_timecode}-{cut.source_end_timecode}",
            target_start=round(target_pos, 3),
            target_end=round(target_pos + duration, 3),
            target_timecode=_sec_to_tc(target_pos) + "-" + _sec_to_tc(target_pos + duration),
            duration_after_speed=round(duration, 3),
            role=cut.role,
        ))
        target_pos += duration
    tl.estimated_output_duration = round(target_pos, 3)
    return tl


def _find_ffmpeg() -> str | None:
    """Locate ffmpeg executable."""
    candidates = [
        "ffmpeg",
        str(Path(__file__).resolve().parent.parent.parent.parent.parent / "backend" / "ffmpeg.exe"),
        "C:/Program Files (x86)/pcsuite/adb/ffmpeg.exe",
    ]
    for c in candidates:
        try:
            subprocess.run([c, "-version"], capture_output=True, timeout=5)
            return c
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    try:
        r = subprocess.run(["where", "ffmpeg"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip().split("\n")[0].strip()
    except Exception:
        pass
    return None


def _sec_to_tc(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def _probe_duration(path: str | Path) -> float:
    """Get video duration in seconds via ffprobe."""
    import json
    # Find ffprobe
    candidates = ["ffprobe",
                  str(Path(__file__).resolve().parent.parent.parent.parent.parent / "backend" / "ffprobe.exe")]
    ffprobe = None
    for c in candidates:
        try:
            subprocess.run([c, "-version"], capture_output=True, timeout=5)
            ffprobe = c; break
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    if not ffprobe:
        return 0.0
    r = subprocess.run(
        [ffprobe, "-v", "quiet", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30,
    )
    data = json.loads(r.stdout)
    return float(data["format"]["duration"])


def _validate_and_report(
    output_dir: Path, clip_paths: list[str],
    final_cut_path: Path, ffmpeg_plan: FFmpegPlan,
) -> dict:
    """Validate video durations and generate duration_report.json."""
    import json

    report = {
        "generated_at": "",
        "clips": [],
        "clip_sum": 0.0,
        "final_cut_duration": 0.0,
        "cut_plan_sum": 0.0,
        "clip_duration_vs_cut_plan": [],
        "final_cut_vs_clip_sum_error": 0.0,
        "all_clip_durations_ok": True,
        "final_cut_duration_ok": True,
    }

    # Probe each clip
    for cut in ffmpeg_plan.cuts:
        clip_path = output_dir / "clips" / f"{cut.cut_id}.mp4"
        clip_dur = _probe_duration(clip_path) if clip_path.exists() else 0.0
        plan_dur = cut.duration
        error = abs(clip_dur - plan_dur)
        report["clips"].append({
            "cut_id": cut.cut_id,
            "clip_duration": round(clip_dur, 2),
            "plan_duration": round(plan_dur, 2),
            "error": round(error, 2),
            "ok": error < 0.2,
        })
        if error >= 0.2:
            report["all_clip_durations_ok"] = False

    report["clip_sum"] = round(sum(c["clip_duration"] for c in report["clips"]), 2)
    report["cut_plan_sum"] = round(sum(c["plan_duration"] for c in report["clips"]), 2)

    # Probe final cut
    if final_cut_path.exists():
        report["final_cut_duration"] = round(_probe_duration(final_cut_path), 2)
        error = abs(report["final_cut_duration"] - report["clip_sum"])
        report["final_cut_vs_clip_sum_error"] = round(error, 2)
        report["final_cut_duration_ok"] = error < 0.5

    # Save report
    report_path = output_dir / "duration_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    return report
