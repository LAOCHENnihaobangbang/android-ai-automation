"""Jianying asset resolver — maps packaging assets to draft material references."""

import json
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class AssetEntry:
    asset_id: str
    asset_type: str          # video | audio | text_card
    source_path: str = ""
    draft_relative_path: str = ""
    duration_seconds: float = 0.0
    exists: bool = False
    extra: dict = field(default_factory=dict)


@dataclass
class AssetManifest:
    version: str
    video: AssetEntry | None = None
    audio_tts: AssetEntry | None = None
    audio_beep: AssetEntry | None = None
    text_cards: list[AssetEntry] = field(default_factory=list)
    all_assets: list[AssetEntry] = field(default_factory=list)

    def to_dict(self) -> dict:
        result = {"version": self.version, "assets": []}
        for a in self.all_assets:
            result["assets"].append({
                "asset_id": a.asset_id,
                "type": a.asset_type,
                "source_path": a.source_path,
                "draft_relative_path": a.draft_relative_path,
                "duration": a.duration_seconds,
                "exists": a.exists,
            })
        return result


def resolve_assets(task_dir: Path, packaging_plan: dict, version: str) -> AssetManifest:
    """Resolve all assets needed for a Jianying draft from task_dir + packaging plan."""
    manifest = AssetManifest(version=version)

    # Video source
    vid_path = task_dir / "video.mp4"
    manifest.video = AssetEntry(
        asset_id="material_video_source",
        asset_type="video",
        source_path=str(vid_path),
        draft_relative_path="video.mp4",
        duration_seconds=_probe_duration(vid_path),
        exists=vid_path.exists(),
    )
    manifest.all_assets.append(manifest.video)

    # Audio (TTS placeholder or beep)
    tts_path = task_dir / f"tts_placeholder_{version}.mp3"
    if not tts_path.exists():
        tts_path = task_dir / f"tts_{version}.mp3"
    vo = packaging_plan.get("voiceover_plan", {})
    tts_dur = vo.get("estimated_duration", 30) / (1.2 if version == "30s" else 1.0)
    manifest.audio_beep = AssetEntry(
        asset_id="material_audio_beep",
        asset_type="audio",
        source_path=str(tts_path) if tts_path.exists() else "",
        draft_relative_path=f"tts_{version}.mp3",
        duration_seconds=tts_dur,
        exists=tts_path.exists(),
    )
    manifest.all_assets.append(manifest.audio_beep)

    # Text cards for warning blocks (stored as text material IDs, no file needed)
    blocks = packaging_plan.get("subtitle_blocks", [])
    for b in blocks:
        if b.get("medical_warning_flag"):
            manifest.text_cards.append(AssetEntry(
                asset_id=f"material_text_{b['block_id']}",
                asset_type="text_card",
                source_path="",
                draft_relative_path="",
                duration_seconds=b.get("duration_estimate", 2),
                exists=True,
                extra={"block_id": b["block_id"], "text": b["text"][:40]},
            ))
            manifest.all_assets.append(manifest.text_cards[-1])

    return manifest


def _probe_duration(path: Path) -> float:
    try:
        import subprocess
        ffprobe = Path(__file__).resolve().parent.parent.parent.parent.parent / "ffprobe.exe"
        if not ffprobe.exists():
            return 0.0
        r = subprocess.run([str(ffprobe), "-v", "quiet", "-show_entries", "format=duration",
                           "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=15)
        return float(r.stdout.strip())
    except Exception:
        return 0.0
