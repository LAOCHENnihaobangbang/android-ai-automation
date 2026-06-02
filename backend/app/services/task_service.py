import json
import csv
import io
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete
from sqlalchemy.orm import selectinload

from app.models import Task, TaskStep, ExtractedData, Device
from app.schemas import TaskCreate, TaskResponse, TaskDetail, TaskListResponse


class TaskService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, data: TaskCreate) -> Task:
        task = Task(
            name=data.name,
            description=data.description,
            app_package=data.app_package,
            app_name=data.app_name,
            max_steps=data.max_steps,
        )
        self.db.add(task)
        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def list_tasks(self, status: str | None = None, page: int = 1, page_size: int = 20) -> TaskListResponse:
        q = select(Task)
        count_q = select(func.count(Task.id))

        if status:
            q = q.where(Task.status == status)
            count_q = count_q.where(Task.status == status)

        q = q.order_by(Task.created_at.desc()).offset((page - 1) * page_size).limit(page_size)

        total = (await self.db.execute(count_q)).scalar() or 0
        tasks = (await self.db.execute(q)).scalars().all()

        return TaskListResponse(
            items=[TaskResponse.model_validate(t) for t in tasks],
            total=total,
        )

    async def get(self, task_id: int) -> TaskDetail | None:
        task = await self.db.get(Task, task_id)
        if not task:
            return None

        step_count = (await self.db.execute(
            select(func.count(TaskStep.id)).where(TaskStep.task_id == task_id)
        )).scalar() or 0

        data_count = (await self.db.execute(
            select(func.count(ExtractedData.id)).where(ExtractedData.task_id == task_id)
        )).scalar() or 0

        return TaskDetail(
            task=TaskResponse.model_validate(task),
            step_count=step_count,
            data_count=data_count,
        )

    async def get_steps(self, task_id: int) -> list[TaskStep]:
        result = await self.db.execute(
            select(TaskStep).where(TaskStep.task_id == task_id).order_by(TaskStep.step_number)
        )
        return list(result.scalars().all())

    async def get_data(self, task_id: int) -> list[dict]:
        result = await self.db.execute(
            select(ExtractedData)
            .where(ExtractedData.task_id == task_id)
            .order_by(ExtractedData.row_index, ExtractedData.id)
        )
        rows: dict[int, dict] = {}
        for item in result.scalars():
            if item.row_index not in rows:
                rows[item.row_index] = {}
            rows[item.row_index][item.data_key] = item.data_value

        return list(rows.values())

    async def export_json(self, task_id: int) -> str:
        data = await self.get_data(task_id)
        return json.dumps(data, ensure_ascii=False, indent=2)

    async def export_csv(self, task_id: int) -> str:
        data = await self.get_data(task_id)
        if not data:
            return ""

        keys = list(data[0].keys())
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=keys)
        writer.writeheader()
        writer.writerows(data)
        return buf.getvalue()

    async def delete(self, task_id: int) -> None:
        await self.db.execute(delete(Task).where(Task.id == task_id))
        await self.db.commit()


class DeviceService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_all(self) -> list[Device]:
        result = await self.db.execute(select(Device).order_by(Device.created_at.desc()))
        return list(result.scalars().all())

    async def register(self, device: Device) -> Device:
        self.db.add(device)
        await self.db.commit()
        await self.db.refresh(device)
        return device

    async def remove(self, device_id: str) -> None:
        await self.db.execute(delete(Device).where(Device.device_id == device_id))
        await self.db.commit()
