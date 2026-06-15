"""Tests for pipeline.py"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.core.pipeline import PipelineBridge, PipelineLink


class TestPipelineLink:
    def test_defaults(self):
        link = PipelineLink(source_url="https://v.douyin.com/test/")
        assert link.source_url == "https://v.douyin.com/test/"
        assert link.author == ""
        assert link.desc == ""
        assert link.rule_name == ""

    def test_full(self):
        link = PipelineLink(
            source_url="https://v.douyin.com/test/",
            author="@author",
            desc="description",
            likes="1.5万",
            rule_name="test_rule",
        )
        assert link.author == "@author"
        assert link.likes == "1.5万"


@pytest.mark.asyncio
class TestPipelineBridge:
    async def test_enqueue_adds_to_queue(self):
        bridge = PipelineBridge()
        links = [
            PipelineLink(source_url="https://v.douyin.com/1/"),
            PipelineLink(source_url="https://v.douyin.com/2/"),
        ]
        count = await bridge.enqueue(links)
        assert count == 2
        assert bridge._queue.qsize() == 2

    async def test_start_stop(self):
        bridge = PipelineBridge(max_concurrent=1)
        await bridge.start()
        assert bridge._consumer_task is not None
        assert not bridge._consumer_task.done()
        await bridge.stop()
        assert bridge._consumer_task.done()

    async def test_total_counts(self):
        bridge = PipelineBridge()
        bridge._total_processed = 5
        bridge._total_failed = 2
        await bridge.start()
        # Process counts survive start
        assert bridge._total_processed == 5
        await bridge.stop()

    async def test_max_concurrent_semaphore(self):
        bridge = PipelineBridge(max_concurrent=3)
        assert bridge._semaphore._value == 3

    @pytest.mark.skip(reason="v0.4.0: ContentTaskEngine no longer exposes _get_engine")
    async def test_get_engine_fallback(self, monkeypatch):
        bridge = PipelineBridge()
        fake_engine = MagicMock()
        monkeypatch.setattr("app.main.content_task_engine", fake_engine)

        result = await bridge._get_engine()
        assert result is fake_engine

    @pytest.mark.skip(reason="v0.4.0: ContentTaskEngine no longer accepts engine_factory")
    async def test_get_engine_with_factory(self):
        fake_engine = MagicMock()
        async def factory():
            return fake_engine
        bridge = PipelineBridge(engine_factory=factory)

        result = await bridge._get_engine()
        assert result is fake_engine
