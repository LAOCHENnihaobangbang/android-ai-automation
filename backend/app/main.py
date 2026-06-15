"""FastAPI application entry point."""

import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db, async_session
from app.core.device_manager import DeviceManager
from app.core.ui_parser import UIParser
from app.core.ai_agent import AIAgent
from app.core.action_executor import ActionExecutor
from app.core.content_task_engine import ContentTaskEngine
from app.core.task_engine import TaskEngine
from app.core.disk_manager import DiskManager
from app.core.scheduler import RulesScheduler, DiscoveredVideo
from app.core.pipeline import PipelineBridge, PipelineLink
from app.api import tasks, devices, ws, content_tasks

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Global singletons
device_manager: DeviceManager | None = None
task_engine: TaskEngine | None = None
content_task_engine: ContentTaskEngine | None = None
rules_scheduler: RulesScheduler | None = None
pipeline_bridge: PipelineBridge | None = None
disk_manager: DiskManager | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global device_manager, task_engine, content_task_engine, rules_scheduler, pipeline_bridge, disk_manager

    logger.info("Initializing database...")
    await init_db()

    logger.info("Initializing device manager...")
    device_manager = DeviceManager(adb_path=settings.adb_path)

    # Load devices from DB into the device manager
    from app.services.task_service import DeviceService
    from app.core.device_manager import Device as DMDevice, DeviceStatus
    async with async_session() as db:
        svc = DeviceService(db)
        db_devices = await svc.list_all()
        for d in db_devices:
            dm_device = DMDevice(
                device_id=d.device_id,
                name=d.name,
                device_type=d.device_type,
                adb_serial=d.device_id,
                adb_host=d.adb_host,
                avd_name=d.avd_name,
            )
            device_manager.register(dm_device)
            # Try to connect
            try:
                await device_manager.connect(d.device_id)
            except Exception as e:
                logger.warning("Could not connect to device %s: %s", d.device_id, e)
        logger.info("Loaded %d devices from DB", len(db_devices))

    logger.info("Initializing core components...")
    ui_parser = UIParser()
    ai_agent = AIAgent()
    action_executor = ActionExecutor(device_manager)

    task_engine = TaskEngine(
        device_manager=device_manager,
        ai_agent=ai_agent,
        action_executor=action_executor,
        ui_parser=ui_parser,
        session_factory=async_session,
    )
    content_task_engine = ContentTaskEngine(session_factory=async_session)

    logger.info("Server ready on %s:%d", settings.host, settings.port)

    # Long-running daemon: disk manager + rules scheduler + pipeline bridge
    disk_manager = DiskManager()
    disk_manager.cleanup_on_startup()
    logger.info("Disk manager initialized (retention=%d)", disk_manager.retention)

    # Get the first online device serial for Doubao analysis
    device_serial = None
    online_devices = [d for d in device_manager.list_all()
                      if d.status == DeviceStatus.ONLINE]
    if online_devices:
        device_serial = online_devices[0].adb_serial or online_devices[0].device_id

    pipeline_bridge = PipelineBridge(serial=device_serial)
    await pipeline_bridge.start()

    rules_scheduler = RulesScheduler(
        on_discovered=lambda videos: pipeline_bridge.enqueue([
            PipelineLink(
                source_url=v.link,
                author=v.author,
                desc=v.desc,
                likes=v.likes,
                rule_name="auto",
            ) for v in videos
        ]),
    )
    logger.info("[MAIN] Starting rules_scheduler...")
    await rules_scheduler.start()
    logger.info("[MAIN] rules_scheduler started successfully")

    yield

    # Shutdown daemon modules
    if rules_scheduler:
        await rules_scheduler.stop()
    if pipeline_bridge:
        await pipeline_bridge.stop()

    logger.info("Shutting down...")


app = FastAPI(
    title="Android AI Automation",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks.router)
app.include_router(content_tasks.router)
app.include_router(devices.router)
app.include_router(ws.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


# ── Task start/stop endpoints (need access to task_engine) ──
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import Task

task_action_router = APIRouter(prefix="/api/v1/tasks", tags=["task-actions"])


@task_action_router.post("/{task_id}/start")
async def start_task(task_id: int, db: AsyncSession = Depends(get_db)):
    if not task_engine:
        raise HTTPException(500, "Task engine not initialized")

    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    if task.status == "running":
        raise HTTPException(400, "Task is already running")

    task.status = "pending"
    await db.commit()

    await task_engine.start_task(task_id)
    return {"status": "started", "task_id": task_id}


@task_action_router.post("/{task_id}/stop")
async def stop_task(task_id: int):
    if not task_engine:
        raise HTTPException(500, "Task engine not initialized")

    await task_engine.stop_task(task_id)
    return {"status": "stopped", "task_id": task_id}


app.include_router(task_action_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
