from pathlib import Path
import os

from app.core.device_manager import enforce_screenshot_retention


def test_enforce_screenshot_retention_deletes_oldest_images(tmp_path):
    for i in range(55):
        image = tmp_path / f"shot_{i:02d}.png"
        image.write_bytes(b"png")
        old_time = 1_000 + i
        os.utime(image, (old_time, old_time))

    enforce_screenshot_retention(tmp_path, max_files=50)

    remaining = sorted(p.name for p in tmp_path.glob("*.png"))
    assert len(remaining) == 50
    assert "shot_00.png" not in remaining
    assert "shot_04.png" not in remaining
    assert "shot_05.png" in remaining
    assert "shot_54.png" in remaining


def test_enforce_screenshot_retention_only_counts_images(tmp_path):
    for i in range(51):
        image = tmp_path / f"shot_{i:02d}.jpg"
        image.write_bytes(b"jpg")
        os.utime(image, (1_000 + i, 1_000 + i))

    note = tmp_path / "notes.txt"
    note.write_text("keep me")

    enforce_screenshot_retention(Path(tmp_path), max_files=50)

    assert note.exists()
    assert len(list(tmp_path.glob("*.jpg"))) == 50
