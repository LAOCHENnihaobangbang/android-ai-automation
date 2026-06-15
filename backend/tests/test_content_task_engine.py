"""Content task engine tests — v0.4.0."""
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.models import ContentTask
from app.core.content_source import ContentSourceResolution
from app.core.content_task_engine import ContentTaskEngine
from app.core.providers.base import ProviderResult


class FakeVisionProvider:
    def __init__(self, ok: bool = True, error: str | None = None):
        self.ok = ok; self.error = error; self.calls = []

    async def analyze_video_url(self, video_url, prompt, options=None):
        self.calls.append("video_url")
        return ProviderResult.failure(provider="f", model="f", input_mode="v", error=self.error or "fail") if not self.ok else \
               ProviderResult.success(provider="f", model="f", input_mode="v", raw_response='{}', parsed_json={})

    async def analyze_keyframes(self, frames, prompt, cover_url=None, options=None):
        self.calls.append("keyframes")
        return ProviderResult.failure(provider="f", model="f", input_mode="k", error=self.error or "fail") if not self.ok else \
               ProviderResult.success(provider="f", model="f", input_mode="k", raw_response='{"test":1}', parsed_json={"test": 1})

    async def analyze_video_file(self, file_path, prompt, options=None):
        self.calls.append("video_file")
        return ProviderResult.failure(provider="f", model="f", input_mode="vf", error=self.error or "fail")


class FakeComposer:
    async def compose(self, vision_json, title=""):
        return {"ok": True, "report_text": "# Report\ncontent", "raw_response": "{}", "usage": None, "latency_ms": 100}


@pytest.mark.asyncio
async def test_engine_all_failures_marks_failed(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with sf() as db:
        t = ContentTask(name="T", source_type="douyin_link", source_url="https://v.douyin.com/x/",
                        pipeline_stage="understanding", prompt_template_id="t", output_format="md", status="pending")
        db.add(t); await db.commit(); await db.refresh(t); tid = t.id

    async def fake_resolve(url):
        return ContentSourceResolution(source_type="douyin_link", source_url=url,
            final_url="https://douyin.com/v/1", aweme_id="1", direct_video_url=None, metadata={})

    obj = ContentTaskEngine(session_factory=sf, artifacts_root=tmp_path,
        resolve_source=fake_resolve, load_prompt_template=lambda tid: "P",
        vision=FakeVisionProvider(ok=False), composer=FakeComposer())
    await obj._run_task(tid)
    async with sf() as db:
        s = await db.get(ContentTask, tid)
        assert s.status == "failed"
    await engine.dispose()

