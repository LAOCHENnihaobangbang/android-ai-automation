import json
import os

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import ContentTaskCreate, ContentTaskDetail, ContentTaskListResponse, ContentTaskResponse
from app.services.content_task_service import ContentTaskService

router = APIRouter(prefix="/api/v1/content-tasks", tags=["content-tasks"])


async def _get_engine():
    from app.main import content_task_engine

    return content_task_engine


@router.post("", response_model=ContentTaskResponse, status_code=201)
async def create_content_task(data: ContentTaskCreate, db: AsyncSession = Depends(get_db)):
    svc = ContentTaskService(db)
    task = await svc.create(data)
    return ContentTaskResponse.model_validate(task)


@router.get("", response_model=ContentTaskListResponse)
async def list_content_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    svc = ContentTaskService(db)
    return await svc.list_tasks(page=page, page_size=page_size)


@router.get("/{task_id}", response_model=ContentTaskDetail)
async def get_content_task(task_id: int, db: AsyncSession = Depends(get_db)):
    svc = ContentTaskService(db)
    task = await svc.get(task_id)
    if not task:
        raise HTTPException(404, "Content task not found")
    return task


@router.post("/{task_id}/start")
async def start_content_task(task_id: int, db: AsyncSession = Depends(get_db)):
    engine = await _get_engine()
    if not engine:
        raise HTTPException(500, "Content task engine not initialized")

    svc = ContentTaskService(db)
    task = await svc.get_model(task_id)
    if not task:
        raise HTTPException(404, "Content task not found")
    if task.status == "running":
        raise HTTPException(400, "Content task is already running")

    task.status = "pending"
    await db.commit()

    await engine.start_task(task_id)
    return {"status": "started", "task_id": task_id}


@router.get("/{task_id}/artifact")
async def get_content_task_artifact(
    task_id: int,
    kind: str = Query("report", pattern="^(report|raw|meta)$"),
    db: AsyncSession = Depends(get_db),
):
    svc = ContentTaskService(db)
    task = await svc.get_model(task_id)
    if not task:
        raise HTTPException(404, "Content task not found")

    path = None
    media_type = "text/plain; charset=utf-8"
    if kind == "report":
        path = task.output_path
        media_type = "text/markdown; charset=utf-8"
    elif kind == "raw":
        path = task.raw_model_response_path
    elif kind == "meta":
        if not task.source_metadata:
            raise HTTPException(404, "Artifact not found")
        try:
            return JSONResponse(content=json.loads(task.source_metadata))
        except json.JSONDecodeError:
            return JSONResponse(content={"task_id": task_id, "metadata": task.source_metadata})

    if not path or not os.path.exists(path):
        raise HTTPException(404, "Artifact not found")

    return FileResponse(path, media_type=media_type, filename=os.path.basename(path))


@router.post("/{task_id}/promote-to-plan")
async def promote_content_task_to_plan(task_id: int):
    raise HTTPException(501, "Second-stage plan generation is not implemented yet")
