import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.core.understanding_providers import UnderstandingResult
from app.models import ContentTask
from app.core.content_source import ContentSourceResolution
from app.core.content_task_engine import ContentTaskEngine


class FakeUnderstandingProvider:
    def __init__(self, response: str = "# 理解报告", error: Exception | None = None):
        self.response = response
        self.error = error
        self.calls = []

    async def generate_report(self, *, prompt_text: str, media_input: dict) -> UnderstandingResult:
        self.calls.append({"prompt_text": prompt_text, "media_input": media_input})
        if self.error:
            raise self.error
        return UnderstandingResult(
            report_text=self.response,
            raw_response_text='{"ok": true}',
            response_json={"output": [{"content": [{"text": self.response}]}]},
        )


@pytest.mark.asyncio
async def test_run_task_writes_report_and_raw_response(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        task = ContentTask(
            name="Understand video",
            source_type="douyin_link",
            source_url="https://v.douyin.com/example/",
            pipeline_stage="understanding",
            prompt_template_id="doubao_video_understanding_v3_2",
            output_format="markdown",
            status="pending",
        )
        db.add(task)
        await db.commit()
        await db.refresh(task)
        task_id = task.id

    async def fake_resolve_source(url: str):
        return ContentSourceResolution(
            source_type="douyin_link",
            source_url=url,
            final_url="https://www.douyin.com/video/1234567890",
            aweme_id="1234567890",
            direct_video_url="https://media.example.com/video.mp4",
            metadata={"resolver": "fake"},
        )

    provider = FakeUnderstandingProvider(response="# 理解报告\n\n这是模型输出。")
    engine_obj = ContentTaskEngine(
        session_factory=session_factory,
        artifacts_root=tmp_path,
        provider=provider,
        resolve_source=fake_resolve_source,
        load_prompt_template=lambda _template_id: "PROMPT TEMPLATE",
    )

    await engine_obj._run_task(task_id)

    async with session_factory() as db:
        stored = await db.get(ContentTask, task_id)
        assert stored is not None
        assert stored.status == "completed"
        assert stored.output_path is not None
        assert stored.raw_model_response_path is not None
        assert stored.next_stage_ready is True
        assert stored.next_stage_input_artifact == stored.output_path

    report_path = tmp_path / f"content_task_{task_id}" / "understanding_report.md"
    raw_path = tmp_path / f"content_task_{task_id}" / "raw_response.txt"
    meta_path = tmp_path / f"content_task_{task_id}" / "task_meta.json"

    assert report_path.exists()
    assert raw_path.exists()
    assert meta_path.exists()
    assert "这是模型输出" in report_path.read_text(encoding="utf-8")
    assert '"ok": true' in raw_path.read_text(encoding="utf-8")
    assert provider.calls[0]["media_input"]["media_url"] == "https://media.example.com/video.mp4"

    await engine.dispose()


@pytest.mark.asyncio
async def test_run_task_marks_failed_when_provider_errors(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        task = ContentTask(
            name="Understand video",
            source_type="douyin_link",
            source_url="https://v.douyin.com/example/",
            pipeline_stage="understanding",
            prompt_template_id="doubao_video_understanding_v3_2",
            output_format="markdown",
            status="pending",
        )
        db.add(task)
        await db.commit()
        await db.refresh(task)
        task_id = task.id

    async def fake_resolve_source(url: str):
        return ContentSourceResolution(
            source_type="douyin_link",
            source_url=url,
            final_url="https://www.douyin.com/video/1234567890",
            aweme_id="1234567890",
            direct_video_url="https://media.example.com/video.mp4",
            metadata={"resolver": "fake"},
        )

    provider = FakeUnderstandingProvider(error=RuntimeError("model failed"))
    engine_obj = ContentTaskEngine(
        session_factory=session_factory,
        artifacts_root=tmp_path,
        provider=provider,
        resolve_source=fake_resolve_source,
        load_prompt_template=lambda _template_id: "PROMPT TEMPLATE",
    )

    await engine_obj._run_task(task_id)

    async with session_factory() as db:
        stored = await db.get(ContentTask, task_id)
        assert stored is not None
        assert stored.status == "failed"
        assert "model failed" in (stored.error_message or "")
        assert stored.next_stage_ready is False

    await engine.dispose()


@pytest.mark.asyncio
async def test_run_task_uses_share_link_when_direct_video_url_is_unavailable(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        task = ContentTask(
            name="Understand video",
            source_type="douyin_link",
            source_url="https://v.douyin.com/example/",
            pipeline_stage="understanding",
            prompt_template_id="doubao_video_understanding_v3_2",
            output_format="markdown",
            status="pending",
        )
        db.add(task)
        await db.commit()
        await db.refresh(task)
        task_id = task.id

    async def fake_resolve_source(url: str):
        return ContentSourceResolution(
            source_type="douyin_link",
            source_url=url,
            final_url="https://www.douyin.com/video/1234567890",
            aweme_id="1234567890",
            direct_video_url=None,
            metadata={"resolver": "fake"},
        )

    provider = FakeUnderstandingProvider(response="# 理解报告")
    engine_obj = ContentTaskEngine(
        session_factory=session_factory,
        artifacts_root=tmp_path,
        provider=provider,
        resolve_source=fake_resolve_source,
        load_prompt_template=lambda _template_id: "PROMPT TEMPLATE",
    )

    await engine_obj._run_task(task_id)

    assert provider.calls[0]["media_input"]["media_url"] == "https://v.douyin.com/example/"
    assert provider.calls[0]["media_input"]["media_kind"] == "douyin_share_url"

    await engine.dispose()
