"""Content task engine — v0.4.0: MiMo vision + DeepSeek report architecture."""

from __future__ import annotations

import asyncio
import datetime
import json
import logging
from pathlib import Path

from app.config import settings
from app.core.content_prompt_loader import load_prompt_template, render_understanding_prompt
from app.core.content_source import download_and_extract_frames, prepare_media_input, resolve_source
from app.core.providers.base import ProviderResult
from app.core.providers.xiaomi_mimo_provider import XiaomiMiMoUnderstandingProvider, load_mimo_facts_prompt
from app.core.providers.deepseek_report_provider import DeepSeekReportComposer
from app.core.report_renderer import render_understanding_report, extract_json_from_text
from app.models import ContentTask

logger = logging.getLogger(__name__)


class ContentTaskEngine:
    def __init__(
        self,
        *,
        session_factory,
        artifacts_root: str | Path | None = None,
        resolve_source=resolve_source,
        load_prompt_template=load_prompt_template,
        vision: VisionUnderstandingProvider | None = None,
        composer: DeepSeekReportComposer | None = None,
    ):
        self.session_factory = session_factory
        self.artifacts_root = Path(artifacts_root or settings.content_tasks_dir)
        self.resolve_source = resolve_source
        self.load_prompt_template = load_prompt_template
        self.vision = vision or XiaomiMiMoUnderstandingProvider()
        self.composer = composer or DeepSeekReportComposer()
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
            artifact_dir = self.artifacts_root / f"content_task_{task_id}"

            try:
                task.status = "running"
                task.started_at = datetime.datetime.utcnow()
                await db.commit()
                artifact_dir.mkdir(parents=True, exist_ok=True)

                meta = self._base_meta(task)
                chain: list[dict] = []

                # ── L3: video_url → MiMo ──
                vision_result, chain, meta = await self._try_l3(task, chain, meta)
                if not vision_result or not vision_result.ok:
                    # ── L2.5: video file → MiMo ──
                    vision_result, chain, meta = await self._try_l25(task, artifact_dir, chain, meta)
                if not vision_result or not vision_result.ok:
                    # ── L2: keyframes → MiMo ──
                    vision_result, chain, meta = await self._try_l2(task, artifact_dir, chain, meta)
                if not vision_result or not vision_result.ok:
                    raise RuntimeError("All vision modes failed (L3, L2.5, L2)")

                # ── Vision facts saved ──
                vision_facts = vision_result.parsed_json or {"raw": vision_result.raw_response}
                (artifact_dir / "vision_facts.json").write_text(
                    json.dumps(vision_facts, ensure_ascii=False, indent=2), encoding="utf-8",
                )
                (artifact_dir / "raw_mimo_response.txt").write_text(
                    vision_result.raw_response or "", encoding="utf-8",
                )

                # ── Generate report via DeepSeek ──
                report_data = await self.composer.compose(
                    vision_json=vision_facts,
                    title=meta.get("video_title") or "",
                )
                (artifact_dir / "raw_report_response.txt").write_text(
                    report_data.get("raw_response", ""), encoding="utf-8",
                )

                report_text = report_data.get("report_text", "")
                if not report_text:
                    # Fallback: render from vision JSON directly
                    report_text = render_understanding_report(vision_facts, meta)

                # ── Quality check: validate report has mandatory sections ──
                quality_ok, quality_issues = _validate_report_quality(report_text)
                meta["report_quality_ok"] = quality_ok
                if quality_issues:
                    meta["report_quality_issues"] = quality_issues
                    logger.warning("Report quality issues: %s", quality_issues)

                # ── Save ──
                meta["fallback_chain"] = chain
                meta["vision_provider"] = "xiaomi_mimo"
                meta["vision_model"] = self.vision.model
                meta["report_provider"] = "deepseek"
                meta["report_model"] = self.composer.model
                meta["usage"] = {
                    "vision_input_tokens": (vision_result.usage or {}).get("prompt_tokens"),
                    "vision_output_tokens": (vision_result.usage or {}).get("completion_tokens"),
                    "report_input_tokens": (report_data.get("usage") or {}).get("prompt_tokens"),
                    "report_output_tokens": (report_data.get("usage") or {}).get("completion_tokens"),
                }
                self._save_artifacts(artifact_dir, report_text, vision_result, meta, report_data)
                task.status = "completed"
                await self._finalize(task, db, report_text, artifact_dir)
            except Exception as exc:
                logger.exception("Content task %d failed", task_id)
                task.status = "failed"
                task.error_message = str(exc)
                task.next_stage_ready = False
                task.completed_at = datetime.datetime.utcnow()
                await db.commit()
            finally:
                self._active_tasks.pop(task_id, None)

    # ── L3: direct_video_url → MiMo video_url ──

    async def _try_l3(
        self, task: ContentTask, chain: list[dict], meta: dict
    ) -> tuple[ProviderResult | None, list[dict], dict]:
        t0 = datetime.datetime.utcnow()
        if not settings.content_prefer_direct_video_url:
            self._record(chain, "L3", "mimo_video_url", "failed", "disabled")
            return None, chain, meta

        try:
            from app.core.douyin_resolver import resolve_douyin_url
            resolved = await resolve_douyin_url(task.source_url)
        except Exception as e:
            self._record(chain, "L3", "mimo_video_url", "failed", f"resolver_error:{e}")
            return None, chain, meta

        meta["douyin_resolve"] = resolved.model_dump()
        if not resolved.ok or not resolved.direct_video_url:
            self._record(chain, "L3", "mimo_video_url", "failed", "resolver_no_url")
            return None, chain, meta

        from app.core.video_url_validator import validate_video_url
        validation = await validate_video_url(resolved.direct_video_url)
        meta["video_url_validation"] = validation.model_dump()
        if not validation.ok and not validation.ok_soft:
            self._record(chain, "L3", "mimo_video_url", "failed", "validation_both")
            return None, chain, meta

        meta.update(input_mode="mimo_video_url", confidence_level="L3")
        result = await self.vision.analyze_video_url(
            video_url=resolved.direct_video_url,
            prompt=load_mimo_facts_prompt(),
        )
        status = "success" if result.ok else "failed"
        self._record(chain, "L3", "mimo_video_url", status, result.error, result.latency_ms)
        return result if result.ok else None, chain, meta

    # ── L2.5: video file → MiMo base64 video ──

    async def _try_l25(
        self, task: ContentTask, artifact_dir: Path, chain: list[dict], meta: dict
    ) -> tuple[ProviderResult | None, list[dict], dict]:
        from app.core.video_downloader import download_video
        video_path = await download_video(task.source_url, str(artifact_dir))
        if not video_path:
            self._record(chain, "L2.5", "mimo_video_file", "failed", "download_failed")
            return None, chain, meta

        meta.update(input_mode="mimo_video_file", confidence_level="L2.5")
        result = await self.vision.analyze_video_file(
            file_path=video_path,
            prompt=load_mimo_facts_prompt(),
        )
        status = "success" if result.ok else "failed"
        self._record(chain, "L2.5", "mimo_video_file", status, result.error, result.latency_ms)
        meta["video_path"] = video_path
        return result if result.ok else None, chain, meta

    # ── L2: keyframes → MiMo ──

    async def _try_l2(
        self, task: ContentTask, artifact_dir: Path, chain: list[dict], meta: dict
    ) -> tuple[ProviderResult | None, list[dict], dict]:
        resolved = await self.resolve_source(task.source_url)
        video_path, frame_paths, enriched = await download_and_extract_frames(
            douyin_url=task.source_url,
            output_dir=str(artifact_dir),
            metadata=resolved.metadata,
        )
        if not frame_paths:
            self._record(chain, "L2", "mimo_keyframes", "failed", "no_frames")
            return None, chain, meta

        cover_url = resolved.metadata.get("cover_url") or ""
        meta.update(
            input_mode="mimo_keyframes", confidence_level="L2",
            frame_count=len(frame_paths),
            video_path=video_path, video_title=enriched.get("video_title") or resolved.metadata.get("video_title") or "",
        )
        result = await self.vision.analyze_keyframes(
            frames=frame_paths,
            prompt=load_mimo_facts_prompt(),
            cover_url=cover_url if cover_url else None,
        )
        status = "success" if result.ok else "failed"
        self._record(chain, "L2", "mimo_keyframes", status, result.error, result.latency_ms)
        return result if result.ok else None, chain, meta

    # ── Helpers ──

    @staticmethod
    def _base_meta(task: ContentTask) -> dict:
        return {
            "task_id": task.id, "source_url": task.source_url,
            "vision_provider": "xiaomi_mimo", "vision_model": "",
            "report_provider": "deepseek", "report_model": "",
        }

    @staticmethod
    def _record(chain: list[dict], level: str, mode: str, status: str,
                reason: str | None = None, latency_ms: int | None = None) -> None:
        chain.append({
            "level": level, "mode": mode, "status": status,
            "reason": reason, "started_at": datetime.datetime.utcnow().isoformat(),
            "latency_ms": latency_ms,
        })

    @staticmethod
    def _save_artifacts(
        artifact_dir: Path, report_text: str, vision_result: ProviderResult,
        meta: dict, report_data: dict,
    ) -> None:
        (artifact_dir / "understanding_report.md").write_text(report_text, encoding="utf-8")
        (artifact_dir / "task_meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8",
        )

    async def _finalize(self, task, db, report_text: str, artifact_dir: Path) -> None:
        report_path = artifact_dir / "understanding_report.md"
        meta_path = artifact_dir / "task_meta.json"
        task.source_metadata = meta_path.read_text(encoding="utf-8")
        task.output_path = str(report_path)
        task.raw_model_response_path = str(artifact_dir / "raw_mimo_response.txt")
        task.next_stage_ready = True
        task.next_stage_input_artifact = str(report_path)
        task.completed_at = datetime.datetime.utcnow()
        await db.commit()


# ── Report quality validator ──

REQUIRED_SECTIONS = [
    "一、完整真实口播 SRT",
    "二、视觉事件聚合表 EVT",
    "四、画面+字幕+口播对齐的信息点表 SEG",
    "六、后端处理索引",
]
REQUIRED_IDS = ["SEG_001", "EVT_001"]


def _validate_report_quality(report_text: str) -> tuple[bool, list[str]]:
    """Check that the report contains all mandatory sections and IDs.

    Matches both '## 一、...' and '### 一、...' style headers.
    Returns (ok: bool, issues: list[str]).
    """
    missing: list[str] = []
    for section in REQUIRED_SECTIONS:
        key = section.replace(" ", "")  # normalize spaces
        normalized = report_text.replace(" ", "")
        # Match either ## or ### prefixed
        if f"##{key}" not in normalized and f"###{key}" not in normalized:
            missing.append(section)
    for rid in REQUIRED_IDS:
        if rid not in report_text:
            missing.append(rid)
    if missing:
        return False, missing
    return True, []
    return True, []
