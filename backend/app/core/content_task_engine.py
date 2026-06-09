from __future__ import annotations

import asyncio
import datetime
import json
import logging
from pathlib import Path

from app.config import settings
from app.core.content_prompt_loader import load_prompt_template, render_understanding_prompt
from app.core.content_source import download_and_extract_frames, prepare_media_input, resolve_source
from app.core.understanding_providers import UnderstandingProvider, create_understanding_provider
from app.models import ContentTask

logger = logging.getLogger(__name__)


class ContentTaskEngine:
    def __init__(
        self,
        *,
        session_factory,
        artifacts_root: str | Path | None = None,
        provider: UnderstandingProvider | None = None,
        resolve_source=resolve_source,
        load_prompt_template=load_prompt_template,
    ):
        self.session_factory = session_factory
        self.artifacts_root = Path(artifacts_root or settings.content_tasks_dir)
        self.provider = provider or create_understanding_provider()
        self.resolve_source = resolve_source
        self.load_prompt_template = load_prompt_template
        self._active_tasks: dict[int, asyncio.Task] = {}

    async def start_task(self, task_id: int) -> None:
        if task_id in self._active_tasks:
            return
        bg_task = asyncio.create_task(self._run_task(task_id))
        self._active_tasks[task_id] = bg_task

    async def _run_task(self, task_id: int) -> None:
        async with self.session_factory() as db:
            task = await db.get(ContentTask, task_id)
            if not task:
                return
            task_metadata: dict | None = None
            artifact_dir = self.artifacts_root / f"content_task_{task_id}"

            try:
                task.status = "running"
                task.started_at = datetime.datetime.utcnow()
                await db.commit()

                resolved = await self.resolve_source(task.source_url)

                # Attempt to download the full video and extract keyframes
                artifact_dir.mkdir(parents=True, exist_ok=True)
                video_path, frame_paths, enriched_meta = await download_and_extract_frames(
                    douyin_url=task.source_url,
                    output_dir=str(artifact_dir),
                    metadata=resolved.metadata,
                )
                resolved.video_path = video_path
                resolved.frame_paths = frame_paths
                resolved.metadata.update(enriched_meta)

                media_input = prepare_media_input(resolved)
                prompt_template = self.load_prompt_template(task.prompt_template_id)
                extra_instructions = "无"
                if resolved.video_path:
                    extra_instructions = (
                        f"视频已下载并提取了 {len(frame_paths)} 个关键帧，"
                        f"封面图已提供。请基于封面图+标题+元数据进行完整分析。"
                        f"视频时长约 {enriched_meta.get('duration','未知')} 秒。"
                    )
                prompt_text = render_understanding_prompt(
                    template_text=prompt_template,
                    source_url=task.source_url,
                    analysis_range="完整视频",
                    extra_instructions=extra_instructions,
                )
                task_metadata = {
                    "task_id": task_id,
                    "source": resolved.metadata | {
                        "source_url": resolved.source_url,
                        "final_url": resolved.final_url,
                        "aweme_id": resolved.aweme_id,
                        "direct_video_url": resolved.direct_video_url,
                    },
                    "media_input": media_input,
                    "prompt_template_id": task.prompt_template_id,
                }
                task.source_metadata = json.dumps(task_metadata, ensure_ascii=False, indent=2)
                await db.commit()

                result = await self.provider.generate_report(prompt_text=prompt_text, media_input=media_input)

                artifact_dir.mkdir(parents=True, exist_ok=True)
                report_path = artifact_dir / "understanding_report.md"
                raw_path = artifact_dir / "raw_response.txt"
                meta_path = artifact_dir / "task_meta.json"

                report_path.write_text(result.report_text, encoding="utf-8")
                raw_path.write_text(result.raw_response_text, encoding="utf-8")
                task_metadata["provider_response"] = {
                    "max_tool_calls": result.response_json.get("max_tool_calls"),
                    "output_count": len(result.response_json.get("output", [])),
                }
                meta_path.write_text(json.dumps(task_metadata, ensure_ascii=False, indent=2), encoding="utf-8")

                task.source_metadata = meta_path.read_text(encoding="utf-8")
                task.output_path = str(report_path)
                task.raw_model_response_path = str(raw_path)
                task.next_stage_ready = True
                task.next_stage_input_artifact = str(report_path)
                task.status = "completed"
                task.completed_at = datetime.datetime.utcnow()
                await db.commit()

                # Trigger disk cleanup: remove frames, copy report, enforce retention
                try:
                    from app.core.disk_manager import DiskManager
                    dm = DiskManager()
                    dm.cleanup_after_task(task_id)
                except Exception:
                    logger.exception("Post-task disk cleanup failed for task %d", task_id)
            except Exception as exc:
                logger.exception("Content task %d failed", task_id)
                if task_metadata:
                    artifact_dir.mkdir(parents=True, exist_ok=True)
                    meta_path = artifact_dir / "task_meta.json"
                    failure_metadata = task_metadata | {"error_message": str(exc)}
                    meta_path.write_text(json.dumps(failure_metadata, ensure_ascii=False, indent=2), encoding="utf-8")
                    task.source_metadata = json.dumps(failure_metadata, ensure_ascii=False, indent=2)
                task.status = "failed"
                task.error_message = str(exc)
                task.next_stage_ready = False
                task.completed_at = datetime.datetime.utcnow()
                await db.commit()
            finally:
                self._active_tasks.pop(task_id, None)
