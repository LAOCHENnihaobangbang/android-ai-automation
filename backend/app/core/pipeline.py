"""Pipeline bridge: connects browsing output to content understanding queue.

When the rules scheduler discovers matching Douyin videos, this module
feeds each link into the content understanding pipeline asynchronously.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Callable, Awaitable, TYPE_CHECKING

if TYPE_CHECKING:
    from app.core.content_task_engine import ContentTaskEngine

logger = logging.getLogger(__name__)


@dataclass
class PipelineLink:
    source_url: str
    author: str = ""
    desc: str = ""
    likes: str = ""
    rule_name: str = ""


class PipelineBridge:
    """Receives discovered video links and feeds them into content understanding."""

    def __init__(
        self,
        *,
        engine_factory: Callable[[], Awaitable["ContentTaskEngine"]] | None = None,
        max_concurrent: int = 2,
    ):
        self._engine_factory = engine_factory
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._queue: asyncio.Queue[PipelineLink] = asyncio.Queue()
        self._consumer_task: asyncio.Task | None = None
        self._total_processed = 0
        self._total_failed = 0

    async def start(self) -> None:
        self._consumer_task = asyncio.create_task(self._consume_loop())
        logger.info("Pipeline bridge started (max concurrent=%d)", self._max_concurrent)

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
        logger.info("Enqueued %d links for content understanding", count)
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
        from app.database import async_session
        from app.models import ContentTask
        from app.core.content_task_engine import ContentTaskEngine
        from app.services.content_task_service import ContentTaskService

        try:
            # Create a new content task for this link
            async with async_session() as db:
                svc = ContentTaskService(db)
                task = ContentTask(
                    name=f"auto:{link.rule_name}:{link.author[:20]}",
                    source_type="douyin_link",
                    source_url=link.source_url,
                    pipeline_stage="understanding",
                    prompt_template_id="doubao_video_understanding_v3_2",
                    output_format="markdown",
                    status="pending",
                )
                db.add(task)
                await db.commit()
                await db.refresh(task)
                task_id = task.id
                logger.info("Created content task %d for %s (author=%s)", task_id, link.source_url, link.author)

            # Start the content understanding task
            engine = await self._get_engine()
            if engine:
                await engine.start_task(task_id)
                self._total_processed += 1
            else:
                logger.error("Content task engine not available for task %d", task_id)
                self._total_failed += 1

        except Exception:
            logger.exception("Failed to process link: %s", link.source_url)
            self._total_failed += 1

    async def _get_engine(self):
        if self._engine_factory:
            return await self._engine_factory()
        # Fallback: import from main (set once during startup)
        from app import main
        return main.content_task_engine
