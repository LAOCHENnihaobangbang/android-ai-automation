import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.core.task_engine as task_engine_module
from app.core.douyin_preflight import DouyinPreflightReport
from app.core.task_engine import TaskEngine
from app.database import Base
from app.models import Task


class FakeDevice:
    def __init__(self, device_id="c4bcd7ad"):
        self.device_id = device_id
        self.adb_serial = device_id


class FakeDeviceManager:
    def __init__(self, device):
        self.device = device
        self.released = []

    async def acquire_device(self):
        return self.device

    async def release_device(self, device_id):
        self.released.append(device_id)


class FakeAgent:
    pass


class FakeExecutor:
    pass


class FakeUIParser:
    pass


@pytest.mark.asyncio
async def test_run_task_blocks_douyin_task_when_preflight_fails(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        task = Task(
            name="Douyin collect",
            description="Collect videos",
            app_package="com.ss.android.ugc.aweme",
            app_name="Douyin",
            max_steps=10,
            status="pending",
        )
        db.add(task)
        await db.commit()
        await db.refresh(task)
        task_id = task.id

    async def fake_preflight(*args, **kwargs):
        return DouyinPreflightReport(
            requested_serial="c4bcd7ad",
            adb_state="device",
            current_package="com.miui.notes",
            current_activity=".ui.activity.WebViewBrainActivity",
            screen_stage="other_app",
            ready=False,
            issues=["Current foreground app is not Douyin"],
            next_steps=["Launch Douyin before starting the collection task."],
        )

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("automation_loop should not run when Douyin preflight fails")

    monkeypatch.setattr(task_engine_module, "prepare_douyin_device_for_task", fake_preflight)
    monkeypatch.setattr(task_engine_module, "automation_loop", fail_if_called)

    dm = FakeDeviceManager(FakeDevice())
    engine_obj = TaskEngine(
        device_manager=dm,
        ai_agent=FakeAgent(),
        action_executor=FakeExecutor(),
        ui_parser=FakeUIParser(),
        session_factory=session_factory,
    )

    messages = []

    async def capture(message):
        messages.append(message)

    engine_obj.register_ws(task_id, capture)
    await engine_obj._run_task(task_id)

    async with session_factory() as db:
        stored = await db.get(Task, task_id)
        assert stored is not None
        assert stored.status == "failed"
        assert "Current foreground app is not Douyin" in (stored.error_message or "")

    assert dm.released == ["c4bcd7ad"]
    assert any(msg.get("status") == "failed" for msg in messages)
    assert any("Current foreground app is not Douyin" in msg.get("error", "") for msg in messages)

    await engine.dispose()
