from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import TaskCreate, TaskResponse, TaskDetail, TaskListResponse, TaskStepResponse
from app.services.task_service import TaskService

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.post("", response_model=TaskResponse, status_code=201)
async def create_task(data: TaskCreate, db: AsyncSession = Depends(get_db)):
    svc = TaskService(db)
    task = await svc.create(data)
    return TaskResponse.model_validate(task)


@router.get("", response_model=TaskListResponse)
async def list_tasks(
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    svc = TaskService(db)
    return await svc.list_tasks(status=status, page=page, page_size=page_size)


@router.get("/{task_id}", response_model=TaskDetail)
async def get_task(task_id: int, db: AsyncSession = Depends(get_db)):
    svc = TaskService(db)
    result = await svc.get(task_id)
    if not result:
        raise HTTPException(404, "Task not found")
    return result


@router.delete("/{task_id}", status_code=204)
async def delete_task(task_id: int, db: AsyncSession = Depends(get_db)):
    svc = TaskService(db)
    task = await svc.get(task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    await svc.delete(task_id)


@router.get("/{task_id}/steps", response_model=list[TaskStepResponse])
async def get_task_steps(task_id: int, db: AsyncSession = Depends(get_db)):
    svc = TaskService(db)
    steps = await svc.get_steps(task_id)
    return [TaskStepResponse.model_validate(s) for s in steps]


@router.get("/{task_id}/data")
async def get_task_data(task_id: int, db: AsyncSession = Depends(get_db)):
    svc = TaskService(db)
    data = await svc.get_data(task_id)
    return {"rows": data, "total": len(data)}


@router.get("/{task_id}/export")
async def export_task_data(
    task_id: int,
    format: str = Query("json", pattern="^(json|csv)$"),
    db: AsyncSession = Depends(get_db),
):
    from fastapi.responses import PlainTextResponse
    svc = TaskService(db)
    if format == "csv":
        content = await svc.export_csv(task_id)
        return PlainTextResponse(content, media_type="text/csv")
    content = await svc.export_json(task_id)
    return PlainTextResponse(content, media_type="application/json")
