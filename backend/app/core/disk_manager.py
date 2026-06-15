"""Disk space management for long-running content tasks.

- Deletes temporary frame jpgs after report generation
- Retains only the most recent N task directories
- Copies final reports to a configurable output directory (e.g., D:/douyin-reports/)
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)


class DiskManager:
    def __init__(
        self,
        *,
        tasks_dir: str | Path | None = None,
        retention: int | None = None,
        output_dir: str | None = None,
    ):
        self.tasks_dir = Path(tasks_dir or settings.content_tasks_dir)
        self.retention = retention if retention is not None else settings.content_task_retention
        self.output_dir = Path(output_dir) if output_dir else (
            Path(settings.report_output_dir) if settings.report_output_dir else None
        )

    def cleanup_on_startup(self) -> int:
        removed = 0
        if not self.tasks_dir.exists():
            return removed

        task_dirs = sorted(
            [d for d in self.tasks_dir.iterdir() if d.is_dir() and d.name.startswith("content_task_")],
            key=lambda d: d.stat().st_mtime,
        )

        # Enforce retention cap
        if len(task_dirs) > self.retention:
            to_remove = task_dirs[: len(task_dirs) - self.retention]
            for d in to_remove:
                try:
                    shutil.rmtree(d)
                    removed += 1
                    logger.info("Disk cleanup: removed old task dir %s", d.name)
                except Exception as exc:
                    logger.warning("Failed to remove %s: %s", d.name, exc)

        return removed

    def cleanup_after_task(self, task_id: int) -> bool:
        task_dir = self.tasks_dir / f"content_task_{task_id}"
        if not task_dir.exists():
            return False

        # Delete frame jpg files (keep video.mp4 and report)
        frames_removed = 0
        for f in task_dir.glob("frame_*.jpg"):
            try:
                f.unlink()
                frames_removed += 1
            except Exception:
                pass

        if frames_removed:
            logger.info("Disk cleanup: removed %d frames from task %d", frames_removed, task_id)

        # Copy report to output dir
        self._copy_report(task_dir, task_id)

        # Re-check retention
        self.cleanup_on_startup()

        return True

    def _copy_report(self, task_dir: Path, task_id: int) -> Optional[Path]:
        if not self.output_dir:
            return None

        report_src = task_dir / "understanding_report.md"
        if not report_src.exists():
            return None

        self.output_dir.mkdir(parents=True, exist_ok=True)

        dest_name = f"task_{task_id}_report.md"
        dest = self.output_dir / dest_name

        try:
            shutil.copy2(report_src, dest)
            logger.info("Report copied to %s", dest)
            return dest
        except Exception as exc:
            logger.warning("Failed to copy report to output dir: %s", exc)
            return None
