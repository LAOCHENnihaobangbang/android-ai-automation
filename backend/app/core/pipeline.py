"""Pipeline bridge: connects browsing output to phone-side Doubao analysis.

When the rules scheduler discovers matching Douyin videos, this module
feeds each link to the Doubao app on the phone for analysis, then saves
the response as a Markdown report.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Awaitable, TYPE_CHECKING

from app.config import settings

if TYPE_CHECKING:
    from app.core.doubao_controller import DoubaoController

logger = logging.getLogger(__name__)


@dataclass
class PipelineLink:
    source_url: str
    author: str = ""
    desc: str = ""
    likes: str = ""
    rule_name: str = ""


class PipelineBridge:
    """Receives discovered video links and sends them to Doubao on the phone."""

    def __init__(
        self,
        *,
        max_concurrent: int = 1,
        serial: str | None = None,
        output_dir: str | Path | None = None,
    ):
        self._max_concurrent = max_concurrent
        self._serial = serial
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._queue: asyncio.Queue[PipelineLink] = asyncio.Queue()
        self._consumer_task: asyncio.Task | None = None
        self._total_processed = 0
        self._total_failed = 0
        self._output_dir = Path(output_dir or settings.report_output_dir or settings.content_tasks_dir)

    async def start(self) -> None:
        self._consumer_task = asyncio.create_task(self._consume_loop())
        logger.info("Pipeline bridge started (max concurrent=%d, output=%s)",
                     self._max_concurrent, self._output_dir)

    async def stop(self) -> None:
        if self._consumer_task:
            self._consumer_task.cancel()
            try:
                await self._consumer_task
            except asyncio.CancelledError:
                pass
        logger.info("Pipeline bridge stopped (processed=%d, failed=%d)",
                     self._total_processed, self._total_failed)

    async def enqueue(self, links: list[PipelineLink]) -> int:
        count = 0
        for link in links:
            await self._queue.put(link)
            count += 1
        logger.info("Enqueued %d links for Doubao analysis", count)
        return count

    async def _consume_loop(self) -> None:
        while True:
            try:
                link = await self._queue.get()
                async with self._semaphore:
                    await self._process_link(link)
                self._queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Error in pipeline consumer loop")

    async def _process_link(self, link: PipelineLink) -> None:
        from app.core.doubao_controller import DoubaoController
        from app.core.content_prompt_loader import load_prompt_template, render_understanding_prompt

        try:
            # Load the analysis prompt template
            template = load_prompt_template("doubao_video_understanding_v3_2")
            # Build a compact prompt: link + key analysis instructions
            prompt = render_understanding_prompt(
                template_text=template,
                source_url=link.source_url,
                analysis_range="完整视频",
                extra_instructions=f"视频作者：{link.author}，点赞：{link.likes}。请完整分析此视频。",
            )

            # Resolve the device serial
            serial = self._serial or await self._get_device_serial()
            if not serial:
                logger.error("No device available for Doubao analysis")
                self._total_failed += 1
                return

            # Call Doubao on the phone
            controller = DoubaoController()
            report = await controller.analyze(
                serial=serial,
                share_link=link.source_url,
                prompt_text=prompt,
            )

            if not report:
                logger.warning("Doubao returned empty response for %s", link.source_url)
                self._total_failed += 1
                return

            # Save the report
            self._output_dir.mkdir(parents=True, exist_ok=True)
            import time
            ts = time.strftime("%Y%m%d_%H%M%S")
            safe_author = link.author.replace("@", "").replace("/", "_")[:20] if link.author else "unknown"
            report_path = self._output_dir / f"doubao_{safe_author}_{ts}.md"
            report_path.write_text(report, encoding="utf-8")
            logger.info("Report saved: %s (%d chars)", report_path.name, len(report))

            self._total_processed += 1

        except Exception:
            logger.exception("Failed to process link: %s", link.source_url)
            self._total_failed += 1

    async def _get_device_serial(self) -> str | None:
        """Get the first online device serial from the device manager."""
        try:
            from app import main
            dm = main.device_manager
            if not dm:
                return None
            from app.core.device_manager import DeviceStatus
            all_devices = dm.list_all()
            online = [d for d in all_devices if d.status == DeviceStatus.ONLINE]
            if online:
                return online[0].adb_serial or online[0].device_id
        except Exception:
            pass
        return None
