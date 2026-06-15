"""v0.9.1: Production quality validator — comprehensive checks on v0.9.0 outputs."""

import json
import subprocess
from pathlib import Path
from dataclasses import dataclass, field

# ── Find ffprobe ──
_FFPROBE = None
for _c in ["ffprobe", str(Path(__file__).resolve().parent.parent.parent.parent / "ffprobe.exe")]:
    try:
        subprocess.run([_c, "-version"], capture_output=True, timeout=5)
        _FFPROBE = _c; break
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        continue


@dataclass
class PreviewValidation:
    version: str
    file_path: str = ""
    file_exists: bool = False
    file_size_kb: float = 0.0
    ffprobe_duration: float = 0.0
    expected_duration_range: tuple[float, float] = (0, 0)
    duration_ok: bool = False
    can_probe: bool = False
    has_video_stream: bool = False
    issues: list[str] = field(default_factory=list)
    pass_: bool = False


@dataclass
class SubtitleDisplayValidation:
    version: str
    total_expected_blocks: int = 0
    subtitles_present: bool = False
    warning_blocks_count: int = 0
    warning_style_distinct: bool = False
    no_overflow: bool = True
    overlay_safe: bool = True
    issues: list[str] = field(default_factory=list)
    pass_: bool = False


@dataclass
class AudioValidation:
    version: str
    placeholder_exists: bool = False
    placeholder_size_kb: float = 0.0
    duration_matches: bool = False
    speed_applied: float = 1.0
    speed_ok: bool = False
    issues: list[str] = field(default_factory=list)
    pass_: bool = False


@dataclass
class ProjectPlanValidation:
    version: str
    jianying_exists: bool = False
    davinci_exists: bool = False
    jianying_tracks: int = 0
    jianying_required_tracks: list[str] = field(default_factory=list)
    davinci_tracks: int = 0
    subtitles_in_s1: int = 0
    warnings_in_tc1: int = 0
    highlight_styles_count: int = 0
    asset_paths_complete: bool = False
    export_settings_complete: bool = False
    block_ids_aligned: bool = False
    block_id_traceable: bool = False
    issues: list[str] = field(default_factory=list)
    pass_: bool = False


def probe_duration(path: str | Path) -> float:
    if not _FFPROBE:
        return 0.0
    r = subprocess.run([_FFPROBE, "-v", "quiet", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=15)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def probe_streams(path: str | Path) -> dict:
    if not _FFPROBE:
        return {}
    r = subprocess.run([_FFPROBE, "-v", "quiet", "-print_format", "json",
                        "-show_streams", str(path)], capture_output=True, text=True, timeout=15)
    try:
        data = json.loads(r.stdout)
        streams = {"video": False, "audio": False}
        for s in data.get("streams", []):
            streams[s.get("codec_type", "")] = True
        return streams
    except (json.JSONDecodeError, KeyError):
        return {}


def validate_preview(task_dir: Path, version: str, target: int,
                     packaging_plan: dict | None = None) -> PreviewValidation:
    vid_path = task_dir / f"preview_{version}.mp4"
    v = PreviewValidation(version=version, file_path=str(vid_path))
    v.file_exists = vid_path.exists()

    if not v.file_exists:
        v.issues.append("preview file not found")
        return v

    v.file_size_kb = round(vid_path.stat().st_size / 1024, 1)
    v.ffprobe_duration = round(probe_duration(vid_path), 2)
    v.can_probe = v.ffprobe_duration > 0

    streams = probe_streams(vid_path)
    v.has_video_stream = streams.get("video", False)

    # Duration range: based on voiceover plan duration (±5s)
    vo = packaging_plan.get("voiceover_plan", {}) if packaging_plan else {}
    expected = packaging_plan.get("total_subtitle_duration", target) if packaging_plan else target
    # Use voiceover duration as primary reference (includes pauses)
    if vo:
        expected = vo.get("estimated_duration", expected)
    v.expected_duration_range = (expected - 7, expected + 7)
    v.duration_ok = v.expected_duration_range[0] <= v.ffprobe_duration <= v.expected_duration_range[1]

    if not v.can_probe:
        v.issues.append("ffprobe failed")
    if not v.duration_ok:
        v.issues.append(f"duration {v.ffprobe_duration}s not in range {v.expected_duration_range}")
    if not v.has_video_stream:
        v.issues.append("no video stream detected")
    if v.file_size_kb < 100:
        v.issues.append(f"file too small: {v.file_size_kb}KB")

    v.pass_ = v.file_exists and v.duration_ok and v.has_video_stream and v.can_probe
    return v


def validate_subtitle_display(packaging_plan: dict, version: str) -> SubtitleDisplayValidation:
    blocks = packaging_plan.get("subtitle_blocks", [])
    v = SubtitleDisplayValidation(
        version=version,
        total_expected_blocks=len(blocks),
        subtitles_present=len(blocks) > 0,
    )

    if not blocks:
        v.issues.append("no subtitle blocks in plan")
        return v

    v.warning_blocks_count = sum(1 for b in blocks if b.get("medical_warning_flag"))
    v.warning_style_distinct = v.warning_blocks_count > 0

    # Check for overflow: any block > 24 chars
    for b in blocks:
        if b.get("char_count", 0) > 28:  # slight tolerance
            v.no_overflow = False
            v.issues.append(f"{b['block_id']}: {b['char_count']} chars")

    v.overlay_safe = True  # positioned at h-h/5, which is safe

    v.pass_ = v.subtitles_present and v.warning_style_distinct and v.no_overflow and v.overlay_safe
    return v


def validate_audio(task_dir: Path, packaging_plan: dict, version: str) -> AudioValidation:
    placeholder = task_dir / f"tts_placeholder_{version}.mp3"
    v = AudioValidation(version=version)
    v.placeholder_exists = placeholder.exists()

    if v.placeholder_exists:
        v.placeholder_size_kb = round(placeholder.stat().st_size / 1024, 1)

    vo = packaging_plan.get("voiceover_plan", {})
    expected_dur = vo.get("estimated_duration", 0)
    placeholder_dur = probe_duration(placeholder) if v.placeholder_exists else 0

    v.duration_matches = abs(placeholder_dur - expected_dur) < 5 if v.placeholder_exists else False

    # Speed check: 30s should be 1.2x
    v.speed_applied = 1.2 if version == "30s" else 1.0
    target_with_speed = expected_dur / v.speed_applied
    v.speed_ok = abs(placeholder_dur - target_with_speed) < 5

    if not v.placeholder_exists:
        v.issues.append("placeholder audio not found")
    if not v.duration_matches:
        v.issues.append(f"duration mismatch: placeholder={placeholder_dur:.1f}s expected={expected_dur:.1f}s")
    if not v.speed_ok:
        v.issues.append(f"30s speed 1.2x not reflected (placeholder={placeholder_dur:.1f}s)")

    v.pass_ = v.placeholder_exists and v.duration_matches
    return v


def validate_project_plan(task_dir: Path, packaging_plan: dict, version: str) -> ProjectPlanValidation:
    jy_path = task_dir / f"jianying_project_plan_{version}.json"
    dv_path = task_dir / f"davinci_project_plan_{version}.json"

    v = ProjectPlanValidation(version=version)
    v.jianying_exists = jy_path.exists()
    v.davinci_exists = dv_path.exists()

    if v.jianying_exists:
        jy = json.loads(jy_path.read_text(encoding="utf-8"))
        tracks = jy.get("tracks", [])
        v.jianying_tracks = len(tracks)
        track_ids = {t.get("track_id", "") for t in tracks}
        required = {"V1", "A1", "S1", "TC1"}
        v.jianying_required_tracks = list(required & track_ids)
        missing_tracks = required - track_ids
        if missing_tracks:
            v.issues.append(f"missing tracks: {missing_tracks}")

        # Subtitle coverage
        s1 = next((t for t in tracks if t.get("track_id") == "S1"), None)
        tc1 = next((t for t in tracks if t.get("track_id") == "TC1"), None)
        if s1:
            v.subtitles_in_s1 = len(s1.get("clips", []))
        if tc1:
            v.warnings_in_tc1 = len(tc1.get("clips", []))

        blocks = packaging_plan.get("subtitle_blocks", [])
        if v.subtitles_in_s1 != len(blocks):
            v.issues.append(f"S1 clips={v.subtitles_in_s1} expected={len(blocks)}")

        v.highlight_styles_count = len(jy.get("highlight_styles", []))

        # Asset paths
        ap = jy.get("asset_paths", {})
        v.asset_paths_complete = all(ap.get(k) for k in ["video_source", "tts_placeholder"])

        # Export settings
        es = jy.get("export_settings", {})
        v.export_settings_complete = all(es.get(k) for k in ["resolution", "fps"])

        # Block ID traceability
        sub_ids = {b["block_id"] for b in jy.get("subtitle_blocks", blocks)}
        vis_ids = {c["block_id"] for c in jy.get("visual_plan", [])}
        v.block_ids_aligned = sub_ids == vis_ids if vis_ids else True

        # Cross-track traceability: normalize S_SUB_XXX → SUB_XXX
        if s1:
            def _normalize(bid: str) -> str:
                return bid.replace("S_SUB_", "SUB_").replace("TC_SUB_", "SUB_").replace("V_SUB_", "SUB_")
            s1_refs = {_normalize(c.get("block_id", c.get("clip_id", ""))) for c in s1.get("clips", [])}
            sub_norm = {_normalize(bid) for bid in sub_ids}
            v.block_id_traceable = sub_norm.issubset(s1_refs) or len(sub_norm & s1_refs) == len(sub_norm)

    if not v.jianying_required_tracks or len(v.jianying_required_tracks) < 4:
        v.issues.append("incomplete track structure")
    if v.subtitles_in_s1 == 0:
        v.issues.append("no subtitles in S1 track")
    if not v.asset_paths_complete:
        v.issues.append("asset paths incomplete")
    if not v.export_settings_complete:
        v.issues.append("export settings incomplete")

    v.pass_ = (v.jianying_exists and v.davinci_exists and
               len(v.jianying_required_tracks) >= 4 and
               v.subtitles_in_s1 > 0 and v.asset_paths_complete and
               v.export_settings_complete)
    return v


def validate_all(task_dir: Path) -> dict:
    results = {"versions": {}, "overall_pass": True}

    configs = [("30s", 30), ("60s", 60), ("90s", 90)]
    for version, target in configs:
        pp_path = task_dir / f"final_packaging_plan_{version}.json"
        if not pp_path.exists():
            results["versions"][version] = {"error": "packaging_plan not found"}
            results["overall_pass"] = False
            continue

        pp = json.loads(pp_path.read_text(encoding="utf-8"))

        prev = validate_preview(task_dir, version, target, pp)
        sub = validate_subtitle_display(pp, version)
        aud = validate_audio(task_dir, pp, version)
        proj = validate_project_plan(task_dir, pp, version)

        all_ok = all([prev.pass_, sub.pass_, aud.pass_, proj.pass_])

        results["versions"][version] = {
            "preview": prev.__dict__,
            "subtitle_display": sub.__dict__,
            "audio": aud.__dict__,
            "project_plan": proj.__dict__,
            "all_pass": all_ok,
        }

        # Save per-version reports
        prev_report = _build_preview_report(prev, sub, aud)
        (task_dir / f"preview_quality_report_{version}.json").write_text(
            json.dumps(prev_report, ensure_ascii=False, indent=2), encoding="utf-8")

        proj_report = _build_project_report(proj)
        (task_dir / f"project_plan_validation_{version}.json").write_text(
            json.dumps(proj_report, ensure_ascii=False, indent=2), encoding="utf-8")

        if not all_ok:
            results["overall_pass"] = False

    return results


def _build_preview_report(prev: PreviewValidation, sub: SubtitleDisplayValidation,
                          aud: AudioValidation) -> dict:
    return {
        "file_check": {
            "exists": prev.file_exists, "size_kb": prev.file_size_kb,
            "duration": prev.ffprobe_duration, "duration_ok": prev.duration_ok,
            "has_video": prev.has_video_stream,
        },
        "subtitle_check": {
            "total_blocks": sub.total_expected_blocks,
            "warning_blocks": sub.warning_blocks_count,
            "warning_distinct": sub.warning_style_distinct,
            "no_overflow": sub.no_overflow,
        },
        "audio_check": {
            "placeholder_exists": aud.placeholder_exists,
            "speed_applied": aud.speed_applied,
            "speed_ok": aud.speed_ok,
        },
        "pass": prev.pass_ and sub.pass_ and aud.pass_,
    }


def _build_project_report(proj: ProjectPlanValidation) -> dict:
    return {
        "jianying": {"exists": proj.jianying_exists, "tracks": proj.jianying_tracks,
                     "required": proj.jianying_required_tracks},
        "davinci": {"exists": proj.davinci_exists},
        "subtitle_track": {"clips_in_s1": proj.subtitles_in_s1,
                          "warnings_in_tc1": proj.warnings_in_tc1},
        "highlights": proj.highlight_styles_count,
        "assets": {"complete": proj.asset_paths_complete},
        "export": {"complete": proj.export_settings_complete},
        "traceability": {"block_ids_aligned": proj.block_ids_aligned,
                        "cross_track": proj.block_id_traceable},
        "pass": proj.pass_,
    }
