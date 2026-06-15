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
POLL_INTERVAL_SEC = 5
_session_mutex: asyncio.Lock | None = None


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



def _get_session_mutex() -> asyncio.Lock:
    global _session_mutex
    if _session_mutex is None:
        _session_mutex = asyncio.Lock()
    return _session_mutex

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
        import sys; sys.stderr.write(f"[SCHEDULER] Started. Watching {self.rules_dir}\n")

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
        import sys; sys.stderr.write(f"[SCHEDULER] Watch loop started, dir={self.rules_dir}\n")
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
        all_json = sorted(self.rules_dir.glob("*.json"))
        import sys; sys.stderr.write(f"[SCAN] dir={self.rules_dir}, found={len(all_json)}, seen={len(seen)}\n")
        for f in all_json:
            if f.name in seen:
                continue
            seen.add(f.name)
            new_files.append(f)
        return new_files

    async def _handle_rule_file(self, rule_path: Path) -> None:
        import sys; sys.stderr.write(f"[HANDLE] Processing {rule_path.name}\n")
        try:
            async with _get_session_mutex():
                rule = VideoRule.from_file(rule_path)
                if not rule or not rule.search_keywords:
                    logger.warning("Invalid or empty rule file: %s", rule_path.name)
                    self._move_to_processed(rule_path)
                    return

                logger.info("Processing rule file: %s (keywords=%s, max=%d)",
                             rule_path.name, rule.search_keywords, rule.max_videos)

                discovered = await self._run_browsing_session(rule)
                if discovered and self._on_discovered:
                    await self._on_discovered(discovered)
                    logger.info("Session complete: %d videos discovered", len(discovered))
                else:
                    logger.info("Session complete: no matching videos found")
        except Exception as e:
            import traceback
            sys.stderr.write(f"[HANDLE ERROR] {e}\n")
            sys.stderr.write(traceback.format_exc() + "\n")
        self._move_to_processed(rule_path)

    async def _run_browsing_session(self, rule: VideoRule) -> list[DiscoveredVideo]:
        """Run a Douyin browsing session on the connected phone.

        Uses DouyinBrowser (which wraps douyin_preflight + runbook selectors)
        to search, browse, filter, and copy share links.
        """
        # Get device serial from the global device_manager
        try:
            from app import main
            dm = main.device_manager
        except Exception:
            dm = None

        if not dm:
            logger.warning("Device manager not initialized, cannot browse")
            return []

        # Find an online device
        from app.core.device_manager import DeviceStatus
        all_devices = dm.list_all()
        online = [d for d in all_devices if d.status == DeviceStatus.ONLINE]
        if not online:
            logger.warning("No online devices available for browsing")
            return []

        serial = online[0].adb_serial or online[0].device_id
        logger.info(
            "Browsing session starting: serial=%s keywords=%s min_likes=%s max_videos=%d",
            serial, rule.search_keywords, rule.min_likes, rule.max_videos,
        )

        from app.core.douyin_browser import DouyinBrowser
        browser = DouyinBrowser()
        try:
            discovered = await browser.browse(serial, rule)
            return discovered
        except Exception:
            logger.exception("Browsing session failed")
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
