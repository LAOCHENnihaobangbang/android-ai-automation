"""Jianying native draft internal data structures."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class JiMaterial:
    """A material (asset) in the draft."""
    material_id: str
    material_type: str         # video | audio | text | sticker | effect
    source_path: str = ""       # original file path
    draft_rel_path: str = ""    # relative path inside draft
    duration_us: int = 0
    width: int = 1080
    height: int = 1920
    fps: int = 30


@dataclass
class JiSegment:
    """A segment on a track — references a material with timing."""
    segment_id: str
    material_id: str
    track_type: str             # video | audio | text | sticker
    start_us: int = 0
    duration_us: int = 0
    end_us: int = 0
    source_start_us: int = 0    # in-point in source material
    source_end_us: int = 0
    speed: float = 1.0
    block_id: str = ""          # our tracing ID (SUB_001 etc.)
    text: str = ""              # for text segments
    style: str = "default"       # default | warning | highlight
    is_warning: bool = False
    extra: dict = field(default_factory=dict)


@dataclass
class JiTrack:
    """A timeline track containing segments."""
    track_id: str               # V1, A1, S1, TC1
    track_type: str             # video | audio | text | sticker
    segments: list[JiSegment] = field(default_factory=list)
    is_muted: bool = False


@dataclass
class JiDraftProject:
    """Complete Jianying draft project."""
    project_name: str
    draft_dir: Path | None = None
    canvas_width: int = 1080
    canvas_height: int = 1920
    fps: int = 30
    duration_us: int = 0
    tracks: list[JiTrack] = field(default_factory=list)
    materials: list[JiMaterial] = field(default_factory=list)
    export_preset: str = "1080p"
    language: str = "zh-CN"


# ── Well-known material IDs for common assets ──
MATERIAL_VIDEO_SOURCE = "material_video_source"
MATERIAL_AUDIO_TTS = "material_audio_tts"
MATERIAL_AUDIO_BEEP = "material_audio_beep"
MATERIAL_TEXT_DEFAULT = "material_text_default"
MATERIAL_TEXT_WARNING = "material_text_warning"
