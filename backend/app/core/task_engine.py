"""TaskEngine - orchestrates task lifecycle and background execution."""

from __future__ import annotations

import asyncio
import json
import logging
import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.device_manager import DeviceManager
from app.core.ai_agent import AIAgent
from app.core.action_executor import ActionExecutor
from app.core.douyin_preflight import DOUYIN_PACKAGE, prepare_douyin_device_for_task
from app.core.ui_parser import UIParser
from app.core.loop import automation_loop, StepResult
from app.models import Task, TaskStep, ExtractedData

logger = logging.getLogger(__name__)


def format_preflight_error(issues: list[str], next_steps: list[str]) -> str:
    parts = []
    if issues:
        parts.append("Preflight failed: " + "; ".join(issues))
    if next_steps:
        parts.append("Next: " + " ".join(next_steps))
    return " ".join(parts) if parts else "Preflight failed"


class TaskEngine:
    """Manages task lifecycle: start, stop, and monitoring."""

    def __init__(
        self,
        device_manager: DeviceManager,
        ai_agent: AIAgent,
        action_executor: ActionExecutor,
        ui_parser: UIParser,
        session_factory,
    ):
        self.dm = device_manager
        self.ai_agent = ai_agent
        self.executor = action_executor
        self.ui_parser = ui_parser
        self.session_factory = session_factory
        self._active_tasks: dict[int, asyncio.Task] = {}
        self._ws_callbacks: dict[int, Any] = {}  # task_id → list of WS send callbacks

    def register_ws(self, task_id: int, callback) -> None:
        if task_id not in self._ws_callbacks:
            self._ws_callbacks[task_id] = []
        self._ws_callbacks[task_id].append(callback)

    def unregister_ws(self, task_id: int, callback) -> None:
        if task_id in self._ws_callbacks:
            self._ws_callbacks[task_id].remove(callback)

    async def _broadcast(self, task_id: int, message: dict) -> None:
        for cb in self._ws_callbacks.get(task_id, []):
            try:
                await cb(message)
            except Exception:
                pass

    async def _run_start_preflight(self, task: Task, device) -> None:
        if task.app_package != DOUYIN_PACKAGE:
            return

        report = await prepare_douyin_device_for_task(
            requested_serial=device.adb_serial,
            adb_path=getattr(self.dm, "adb_path", "adb"),
        )
        if report.ready:
            return

        raise RuntimeError(format_preflight_error(report.issues, report.next_steps))

    async def start_task(self, task_id: int) -> None:
        """Launch a task as a background asyncio task."""
        if task_id in self._active_tasks:
            logger.warning("Task %d is already running", task_id)
            return

        coro = self._run_task(task_id)
        bg_task = asyncio.create_task(coro)
        self._active_tasks[task_id] = bg_task

    async def stop_task(self, task_id: int) -> None:
        """Cancel a running task."""
        if task_id in self._active_tasks:
            self._active_tasks[task_id].cancel()
            del self._active_tasks[task_id]
            logger.info("Task %d cancelled", task_id)

        async with self.session_factory() as db:
            task = await db.get(Task, task_id)
            if task:
                task.status = "stopped"
                task.completed_at = datetime.datetime.utcnow()
                await db.commit()

    async def _run_task(self, task_id: int) -> None:
        """Internal: execute a single task."""
        async with self.session_factory() as db:
            task = await db.get(Task, task_id)
            if not task:
                return

            # Acquire device
            device = await self.dm.acquire_device()
            if not device:
                task.status = "failed"
                task.error_message = "No available device"
                await db.commit()
                await self._broadcast(task_id, {
                    "type": "status",
                    "status": "failed",
                    "error": "No available device",
                })
                return

            task.device_id = device.device_id
            await db.commit()

            # Build on_step callback that saves to DB and broadcasts
            async def on_step(result: StepResult):
                # Save step to DB
                async with self.session_factory() as s:
                    step_record = TaskStep(
                        task_id=task_id,
                        step_number=result.step,
                        action_type=result.action.get("type", "unknown"),
                        action_params=json.dumps(result.action.get("params", {}), ensure_ascii=False),
                        ai_reasoning=result.action.get("reasoning", ""),
                        screenshot_path=f"task_{device.device_id}_step_{result.step}.png",
                        status="success" if result.success else "failed",
                    )
                    s.add(step_record)
                    await s.commit()

                    # Save extracted data
                    if result.extracted_data:
                        for row_idx, row in enumerate(result.extracted_data):
                            for key, value in row.items():
                                s.add(ExtractedData(
                                    task_id=task_id,
                                    step_id=step_record.id,
                                    data_key=key,
                                    data_value=str(value) if value is not None else None,
                                    row_index=row_idx,
                                ))
                        await s.commit()

                    # Update task's data
                    task_data = await s.get(Task, task_id)
                    if task_data:
                        task_data.status = "running"
                        await s.commit()

                # Broadcast to WebSocket clients
                await self._broadcast(task_id, {
                    "type": "step",
                    "step": result.step,
                    "action": result.action,
                    "extracted_data_count": len(result.extracted_data),
                    "screenshot_b64": result.screenshot_b64,
                })

            try:
                await self._run_start_preflight(task, device)

                task.status = "running"
                task.started_at = datetime.datetime.utcnow()
                await db.commit()

                extracted_data, summary = await automation_loop(
                    device=device,
                    task_description=task.description,
                    device_manager=self.dm,
                    ui_parser=self.ui_parser,
                    ai_agent=self.ai_agent,
                    action_executor=self.executor,
                    max_steps=task.max_steps,
                    on_step=on_step,
                )

                # Mark complete
                async with self.session_factory() as s:
                    t = await s.get(Task, task_id)
                    if t:
                        t.status = "completed"
                        t.completed_at = datetime.datetime.utcnow()
                        await s.commit()

                await self._broadcast(task_id, {
                    "type": "status",
                    "status": "completed",
                    "summary": summary,
                })

            except asyncio.CancelledError:
                async with self.session_factory() as s:
                    t = await s.get(Task, task_id)
                    if t:
                        t.status = "stopped"
                        t.completed_at = datetime.datetime.utcnow()
                        await s.commit()
                raise

            except Exception as e:
                logger.exception("Task %d failed", task_id)
                async with self.session_factory() as s:
                    t = await s.get(Task, task_id)
                    if t:
                        t.status = "failed"
                        t.error_message = str(e)
                        t.completed_at = datetime.datetime.utcnow()
                        await s.commit()

                await self._broadcast(task_id, {
                    "type": "status",
                    "status": "failed",
                    "error": str(e),
                })

            finally:
                await self.dm.release_device(device.device_id)
                self._active_tasks.pop(task_id, None)
