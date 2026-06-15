"""v0.9.0: Asset manager — tracks all file paths used in a project."""

from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class AssetManifest:
    video_source: str = ""
    clips_dir: str = ""
    tts_audio: str = ""             # generated TTS file path
    tts_placeholder: str = ""       # silence/beep fallback
    text_cards_dir: str = ""
    output_dir: str = ""
    subtitle_srt: str = ""          # optional SRT output

    @staticmethod
    def from_task_dir(task_dir: Path, version: str) -> "AssetManifest":
        return AssetManifest(
            video_source=str(task_dir / "video.mp4"),
            clips_dir=str(task_dir / "clips"),
            tts_audio=str(task_dir / f"tts_{version}.mp3"),
            tts_placeholder=str(task_dir / f"tts_placeholder_{version}.mp3"),
            text_cards_dir=str(task_dir / "text_cards"),
            output_dir=str(task_dir / f"output_{version}"),
            subtitle_srt=str(task_dir / f"subtitle_{version}.srt"),
        )

    def ensure_dirs(self) -> None:
        for d in [self.clips_dir, self.text_cards_dir, self.output_dir]:
            Path(d).mkdir(parents=True, exist_ok=True)

    def to_dict(self) -> dict:
        return {
            "video_source": self.video_source,
            "clips_dir": self.clips_dir,
            "tts_audio": self.tts_audio,
            "tts_placeholder": self.tts_placeholder,
            "text_cards_dir": self.text_cards_dir,
            "output_dir": self.output_dir,
            "subtitle_srt": self.subtitle_srt,
        }
