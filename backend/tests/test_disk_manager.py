"""Tests for disk_manager.py"""

import pytest
from pathlib import Path
from app.core.disk_manager import DiskManager


class TestDiskManager:
    def test_cleanup_on_startup_empty_dir(self, tmp_path):
        dm = DiskManager(tasks_dir=tmp_path, retention=20, output_dir=None)
        removed = dm.cleanup_on_startup()
        assert removed == 0

    def test_cleanup_on_startup_enforces_retention(self, tmp_path):
        dm = DiskManager(tasks_dir=tmp_path, retention=3, output_dir=None)

        # Create 6 task dirs, oldest first
        for i in range(1, 7):
            d = tmp_path / f"content_task_{i}"
            d.mkdir()
            (d / "test.txt").write_text(f"task {i}")

        removed = dm.cleanup_on_startup()
        assert removed == 3  # removed the 3 oldest

        remaining = sorted(d.name for d in tmp_path.iterdir() if d.is_dir())
        # Should keep tasks 4, 5, 6
        assert remaining == ["content_task_4", "content_task_5", "content_task_6"]

    def test_cleanup_on_startup_below_retention(self, tmp_path):
        dm = DiskManager(tasks_dir=tmp_path, retention=10, output_dir=None)

        for i in range(1, 4):
            d = tmp_path / f"content_task_{i}"
            d.mkdir()

        removed = dm.cleanup_on_startup()
        assert removed == 0

    def test_cleanup_after_task_removes_frames(self, tmp_path):
        dm = DiskManager(tasks_dir=tmp_path, retention=10, output_dir=None)

        task_dir = tmp_path / "content_task_1"
        task_dir.mkdir()
        (task_dir / "frame_000.jpg").write_text("frame data")
        (task_dir / "frame_001.jpg").write_text("frame data")
        (task_dir / "video.mp4").write_text("video data")
        (task_dir / "understanding_report.md").write_text("# Report")

        dm.cleanup_after_task(1)

        # Frames should be gone
        assert not (task_dir / "frame_000.jpg").exists()
        assert not (task_dir / "frame_001.jpg").exists()

        # Video and report should remain
        assert (task_dir / "video.mp4").exists()
        assert (task_dir / "understanding_report.md").exists()

    def test_cleanup_after_task_copies_report(self, tmp_path):
        output_dir = tmp_path / "reports"
        dm = DiskManager(tasks_dir=tmp_path / "tasks", retention=10, output_dir=output_dir)

        task_dir = dm.tasks_dir / "content_task_42"
        task_dir.mkdir(parents=True)
        (task_dir / "understanding_report.md").write_text("# Report 42")

        result = dm._copy_report(task_dir, 42)
        assert result is not None
        assert result.exists()
        assert result.read_text() == "# Report 42"

    def test_ignores_non_content_task_dirs(self, tmp_path):
        dm = DiskManager(tasks_dir=tmp_path, retention=1, output_dir=None)

        # Create a non-task dir and a content task dir
        (tmp_path / "other_stuff").mkdir()
        (tmp_path / "content_task_1").mkdir()

        removed = dm.cleanup_on_startup()
        assert removed == 0  # below retention
        assert (tmp_path / "other_stuff").exists()  # untouched
