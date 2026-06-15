"""v0.9.0: Clip project data models — Project, Track, Clip, etc."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Clip:
    """A single video/audio clip on a track."""
    clip_id: str
    source: str = ""               # file path or asset reference
    start: float = 0.0             # timeline start in seconds
    duration: float = 0.0
    end: float = 0.0               # timeline end
    source_start: float = 0.0      # in-point in source video
    source_end: float = 0.0        # out-point in source video
    speed: float = 1.0
    effects: list[dict] = field(default_factory=list)


@dataclass
class SubtitleClip:
    """A subtitle / text overlay clip."""
    clip_id: str
    text: str
    start: float = 0.0
    duration: float = 0.0
    style: str = "default"          # default | warning | highlight | header
    font_size: int = 48
    color: str = "#FFFFFF"
    bg_color: str = ""              # empty = transparent
    position: str = "bottom"        # bottom | center | top
    emphasis_words: list[str] = field(default_factory=list)
    highlight_style: str = ""       # bold_color | pop_in | underline


@dataclass
class AudioClip:
    """Audio track clip (TTS or placeholder)."""
    clip_id: str
    source: str = ""
    start: float = 0.0
    duration: float = 0.0
    volume: float = 1.0
    speed: float = 1.0
    is_tts: bool = False
    is_warning: bool = False


@dataclass
class TextCard:
    """Full-screen text card for warnings / summaries."""
    card_id: str
    text: str
    start: float = 0.0
    duration: float = 0.0
    bg_color: str = "#1A1A2E"
    text_color: str = "#FFFFFF"
    font_size: int = 36
    is_warning: bool = False
    emphasis_words: list[str] = field(default_factory=list)


@dataclass
class HighlightStyle:
    """Reusable highlight/animation style definition."""
    name: str
    anim_type: str = "pop_in"       # pop_in | bold_color | underline | pulse
    color: str = "#FFD700"
    duration_frames: int = 15
    applies_to: list[str] = field(default_factory=list)  # block_ids


@dataclass
class Track:
    """A timeline track."""
    track_id: str
    track_type: str                 # video | audio | subtitle | text_card
    muted: bool = False
    clips: list[Clip | SubtitleClip | AudioClip | TextCard] = field(default_factory=list)


@dataclass
class ExportSettings:
    resolution: str = "1080x1920"
    fps: int = 30
    codec: str = "h264"
    bitrate: str = "8M"
    output_path: str = ""


@dataclass
class Project:
    """Complete clip project."""
    project_name: str
    version: str                    # 30s | 60s | 90s
    target_duration: float = 0.0
    tracks: list[Track] = field(default_factory=list)
    highlight_styles: list[HighlightStyle] = field(default_factory=list)
    asset_paths: dict = field(default_factory=dict)
    export_settings: ExportSettings | None = None
    metadata: dict = field(default_factory=dict)
