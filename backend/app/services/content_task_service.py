import json

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ContentTask
from app.schemas import ContentTaskCreate, ContentTaskDetail, ContentTaskListResponse, ContentTaskResponse


class ContentTaskService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, data: ContentTaskCreate) -> ContentTask:
        task = ContentTask(
            name=data.name,
            source_type=data.source_type,
            source_url=data.source_url,
            pipeline_stage="understanding",
            prompt_template_id=data.prompt_template_id,
            output_format=data.output_format,
            status="pending",
        )
        self.db.add(task)
        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def list_tasks(self, page: int = 1, page_size: int = 20) -> ContentTaskListResponse:
        q = select(ContentTask).order_by(ContentTask.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        total = (await self.db.execute(select(func.count(ContentTask.id)))).scalar() or 0
        items = (await self.db.execute(q)).scalars().all()
        return ContentTaskListResponse(items=[ContentTaskResponse.model_validate(item) for item in items], total=total)

    async def get(self, task_id: int) -> ContentTaskDetail | None:
        task = await self.db.get(ContentTask, task_id)
        if not task:
            return None

        metadata = {}
        if task.source_metadata:
            try:
                metadata = json.loads(task.source_metadata)
            except json.JSONDecodeError:
                metadata = {"raw": task.source_metadata}

        return ContentTaskDetail(
            task=ContentTaskResponse.model_validate(task),
            source_metadata=metadata,
        )

    async def get_model(self, task_id: int) -> ContentTask | None:
        return await self.db.get(ContentTask, task_id)

    async def delete(self, task_id: int) -> None:
        await self.db.execute(delete(ContentTask).where(ContentTask.id == task_id))
        await self.db.commit()
