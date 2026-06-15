"""v0.8.0: Packaging data models — subtitle, visual, highlight, voiceover, export."""

from dataclasses import dataclass, field


@dataclass
class SubtitleBlock:
    block_id: str
    text: str
    start_estimate: float = 0.0          # seconds from start
    duration_estimate: float = 2.0       # seconds
    line_count: int = 1
    char_count: int = 0
    emphasis_words: list[str] = field(default_factory=list)
    medical_warning_flag: bool = False


@dataclass
class VisualMatch:
    block_id: str
    source_seg: str = ""            # SEG_001 style
    source_time_range: str = ""     # "00:00-00:05"
    visual_type: str = "text_card"  # original_clip|freeze_frame|blackboard|doctor_talking|text_card
    crop_mode: str = "center"
    zoom_suggestion: str = ""
    requires_manual_review: bool = False


@dataclass
class HighlightEntry:
    word: str
    block_ids: list[str]     # which subtitle blocks
    style: str = "bold_color"  # bold_color|underline|pop_in|pulse
    color: str = "#FFD700"
    reason: str = ""


@dataclass
class VoiceoverPlan:
    version: str
    script_text: str
    estimated_duration: float = 0.0
    speed: float = 1.0
    pause_points: list[dict] = field(default_factory=list)
    warning_sentence: str = ""
    requires_human_review: bool = True


@dataclass
class PackagingPlan:
    version: str
    target_duration: int  # in seconds
    script_type: str = "semantic_rewrite"  # semantic_rewrite|extractive
    subtitle_blocks: list[SubtitleBlock] = field(default_factory=list)
    visual_plan: list[VisualMatch] = field(default_factory=list)
    highlight_plan: list[HighlightEntry] = field(default_factory=list)
    voiceover_plan: VoiceoverPlan | None = None
    export_settings: dict = field(default_factory=dict)
    total_subtitle_duration: float = 0.0
    medical_warnings_visible: bool = True
    all_blocks_have_visual: bool = False


# ── Export presets ──
EXPORT_PRESETS = {
    "jianying": {
        "resolution": "1080x1920",
        "fps": 30,
        "subtitle_style": "jianying_default",
        "highlight_method": "text_animation",
        "bg_music": "none",
    },
    "davinci": {
        "resolution": "1080x1920",
        "fps": 30,
        "subtitle_style": "fusion_title",
        "highlight_method": "color_grading",
        "bg_music": "optional",
    },
}
