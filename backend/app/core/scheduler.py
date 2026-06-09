"""Rules-file-driven browsing scheduler.

Watches data/rules/ for new JSON rule files. When a new file appears,
triggers a Douyin browsing session on the connected phone, then feeds
discovered links into the content understanding pipeline.

Rule file format:
{
  "search_keywords": ["中医夏季养生"],
  "min_likes": 10000,
  "max_videos": 20,
  "content_hints": ["中医", "养生"]
}
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Awaitable

from app.config import settings

logger = logging.getLogger(__name__)

RULES_DIR = Path(settings.rules_dir)
PROCESSED_DIR = RULES_DIR / "processed"
POLL_INTERVAL_SEC = 30
SESSION_MUTEX = asyncio.Lock()


@dataclass
class VideoRule:
    search_keywords: list[str] = field(default_factory=list)
    min_likes: int | None = None
    max_videos: int = 20
    content_hints: list[str] = field(default_factory=list)

    @classmethod
    def from_file(cls, path: Path) -> "VideoRule | None":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Failed to read rule file %s: %s", path.name, exc)
            return None

        return cls(
            search_keywords=data.get("search_keywords", []),
            min_likes=data.get("min_likes"),
            max_videos=int(data.get("max_videos", 20)),
            content_hints=data.get("content_hints", []),
        )


@dataclass
class DiscoveredVideo:
    author: str = ""
    desc: str = ""
    likes: str = ""
    likes_num: int = 0
    link: str = ""
    captured_at: str = ""


class RulesScheduler:
    def __init__(
        self,
        *,
        rules_dir: str | Path | None = None,
        on_discovered: Callable[[list[DiscoveredVideo]], Awaitable[None]] | None = None,
    ):
        self.rules_dir = Path(rules_dir or RULES_DIR)
        self.processed_dir = self.rules_dir / "processed"
        self.rules_dir.mkdir(parents=True, exist_ok=True)
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        self._on_discovered = on_discovered
        self._stop_event = asyncio.Event()
        self._watcher_task: asyncio.Task | None = None

    async def start(self) -> None:
        self._stop_event.clear()
        self._watcher_task = asyncio.create_task(self._watch_loop())
        logger.info("Rules scheduler started, watching %s", self.rules_dir)

    async def stop(self) -> None:
        self._stop_event.set()
        if self._watcher_task:
            self._watcher_task.cancel()
            try:
                await self._watcher_task
            except asyncio.CancelledError:
                pass
        logger.info("Rules scheduler stopped")

    async def _watch_loop(self) -> None:
        seen: set[str] = set()
        while not self._stop_event.is_set():
            try:
                new_files = self._scan_for_new_rules(seen)
                for rule_path in new_files:
                    await self._handle_rule_file(rule_path)
            except Exception:
                logger.exception("Error in rules watch loop")
            await asyncio.sleep(POLL_INTERVAL_SEC)

    def _scan_for_new_rules(self, seen: set[str]) -> list[Path]:
        new_files: list[Path] = []
        for f in sorted(self.rules_dir.glob("*.json")):
            if f.name in seen:
                continue
            seen.add(f.name)
            new_files.append(f)
        return new_files

    async def _handle_rule_file(self, rule_path: Path) -> None:
        async with SESSION_MUTEX:
            rule = VideoRule.from_file(rule_path)
            if not rule or not rule.search_keywords:
                logger.warning("Invalid or empty rule file: %s", rule_path.name)
                self._move_to_processed(rule_path)
                return

            logger.info("Processing rule file: %s (keywords=%s, max=%d)",
                         rule_path.name, rule.search_keywords, rule.max_videos)

            try:
                discovered = await self._run_browsing_session(rule)
                if discovered and self._on_discovered:
                    await self._on_discovered(discovered)
                    logger.info("Session complete: %d videos discovered", len(discovered))
                else:
                    logger.info("Session complete: no matching videos found")
            except Exception:
                logger.exception("Browsing session failed for rule %s", rule_path.name)

            self._move_to_processed(rule_path)

    async def _run_browsing_session(self, rule: VideoRule) -> list[DiscoveredVideo]:
        """Run a Douyin browsing session on the phone.

        This is a placeholder that will be filled in with the real UI automation
        logic from douyin_preflight.py and the existing automation loop.
        For now, it returns an empty list so the pipeline can be wired up.
        """
        # TODO: Integrate with device_manager + automation_loop to:
        #   1. Launch Douyin on connected phone
        #   2. Search for each keyword via deep link
        #   3. Enter single-video detail page
        #   4. Swipe through feed, extract author/desc/likes from UI tree
        #   5. Filter by min_likes and content_hints
        #   6. Copy share link for each matching video
        #   7. Return list of DiscoveredVideo
        logger.info(
            "Browsing session: keywords=%s, min_likes=%s, max_videos=%d, hints=%s",
            rule.search_keywords, rule.min_likes, rule.max_videos, rule.content_hints,
        )
        return []

    def _move_to_processed(self, rule_path: Path) -> None:
        try:
            dest = self.processed_dir / rule_path.name
            if dest.exists():
                dest = self.processed_dir / f"{int(time.time())}_{rule_path.name}"
            rule_path.rename(dest)
            logger.info("Moved rule to processed: %s", dest.name)
        except OSError as exc:
            logger.warning("Failed to move rule file: %s", exc)
