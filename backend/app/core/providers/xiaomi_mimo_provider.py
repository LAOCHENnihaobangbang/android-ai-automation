"""Xiaomi MiMo-v2-omni understanding provider — v0.4.0.

Supports: video_url, base64 keyframes, file upload.
Only outputs compact JSON (not Markdown).
"""

from __future__ import annotations

import base64
import json
import logging
import os
import time

import httpx

from app.config import settings
from app.core.providers.base import ProviderResult, VisionUnderstandingProvider

logger = logging.getLogger(__name__)

def load_mimo_facts_prompt() -> str:
    """Load MiMo facts extraction prompt from file template."""
    from pathlib import Path
    prompt_path = Path(__file__).resolve().parent.parent.parent / "prompts" / "mimo_fact_extraction_v4.md"
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8")
    return (
        "你是短视频素材理解模型。请只基于输入视频/关键帧提取事实，不要编造。"
        "输出严格 JSON，不要 Markdown。无法确认的信息写 null。"
    )


class XiaomiMiMoUnderstandingProvider(VisionUnderstandingProvider):
    """MiMo-v2-omni via OpenAI-compatible Chat Completions API."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        max_tokens: int = 12288,
    ):
        self.api_key = api_key or settings.understanding_ai_api_key
        self.base_url = (base_url or settings.understanding_ai_base_url).rstrip("/")
        self.model = model or settings.understanding_ai_model
        self.max_tokens = max_tokens

    # ── VisionUnderstandingProvider impl ──

    async def analyze_video_url(
        self, video_url: str, prompt: str, options: dict | None = None
    ) -> ProviderResult:
        t0 = time.monotonic()
        try:
            payload = self._build_video_url_payload(video_url, prompt, options)
            data = await self._call_api(payload)
            return ProviderResult.success(
                provider="xiaomi_mimo", model=self.model,
                input_mode="mimo_video_url",
                raw_response=json.dumps(data, ensure_ascii=False),
                parsed_json=self._extract_json(data),
                usage=data.get("usage"),
                latency_ms=int((time.monotonic() - t0) * 1000),
            )
        except Exception as e:
            logger.warning("MiMo video_url failed: %s", e)
            return ProviderResult.failure(
                provider="xiaomi_mimo", model=self.model,
                input_mode="mimo_video_url", error=str(e),
            )

    async def analyze_keyframes(
        self, frames: list[str], prompt: str, cover_url: str | None = None,
        options: dict | None = None,
    ) -> ProviderResult:
        t0 = time.monotonic()
        try:
            payload = self._build_keyframe_payload(frames, prompt, cover_url, options)
            data = await self._call_api(payload)
            return ProviderResult.success(
                provider="xiaomi_mimo", model=self.model,
                input_mode="mimo_keyframes",
                raw_response=json.dumps(data, ensure_ascii=False),
                parsed_json=self._extract_json(data),
                usage=data.get("usage"),
                latency_ms=int((time.monotonic() - t0) * 1000),
            )
        except Exception as e:
            logger.warning("MiMo keyframes failed: %s", e)
            return ProviderResult.failure(
                provider="xiaomi_mimo", model=self.model,
                input_mode="mimo_keyframes", error=str(e),
            )

    async def analyze_video_file(
        self, file_path: str, prompt: str, options: dict | None = None
    ) -> ProviderResult:
        t0 = time.monotonic()
        try:
            # Try base64 video approach (multipart not supported by MiMo OpenAI endpoint)
            size_mb = os.path.getsize(file_path) / (1024 * 1024)
            if size_mb > 50:
                return ProviderResult.failure(
                    provider="xiaomi_mimo", model=self.model,
                    input_mode="mimo_video_file",
                    error=f"Video too large for base64 ({size_mb:.0f}MB > 50MB)",
                )
            with open(file_path, "rb") as f:
                video_b64 = base64.b64encode(f.read()).decode("ascii")
            payload = self._build_video_base64_payload(video_b64, prompt, options)
            data = await self._call_api(payload)
            return ProviderResult.success(
                provider="xiaomi_mimo", model=self.model,
                input_mode="mimo_video_file",
                raw_response=json.dumps(data, ensure_ascii=False),
                parsed_json=self._extract_json(data),
                usage=data.get("usage"),
                latency_ms=int((time.monotonic() - t0) * 1000),
            )
        except Exception as e:
            logger.warning("MiMo video_file failed: %s", e)
            return ProviderResult.failure(
                provider="xiaomi_mimo", model=self.model,
                input_mode="mimo_video_file", error=str(e),
            )

    # ── Payload builders ──

    def _build_video_url_payload(self, url: str, prompt: str, options: dict | None) -> dict:
        return {
            "model": self.model,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "video_url", "video_url": {"url": url}},
                    {"type": "text", "text": prompt},
                ],
            }],
            "max_tokens": self.max_tokens,
            "temperature": 0.2,
        }

    def _build_keyframe_payload(
        self, frames: list[str], prompt: str,
        cover_url: str | None, options: dict | None,
    ) -> dict:
        content: list[dict] = []
        # Cover first
        if cover_url and cover_url.startswith("http"):
            content.append({"type": "image_url", "image_url": {"url": cover_url}})
        # Keyframes as base64
        max_frames = (options or {}).get("max_frames", 30)
        for path in frames[:max_frames]:
            if not os.path.isfile(path):
                continue
            try:
                with open(path, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("ascii")
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                })
            except Exception:
                continue
        content.append({"type": "text", "text": prompt})
        return {
            "model": self.model,
            "messages": [{"role": "user", "content": content}],
            "max_tokens": self.max_tokens,
            "temperature": 0.2,
        }

    def _build_video_base64_payload(self, video_b64: str, prompt: str, options: dict | None) -> dict:
        return {
            "model": self.model,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "video_url", "video_url": {"url": f"data:video/mp4;base64,{video_b64}"}},
                    {"type": "text", "text": prompt},
                ],
            }],
            "max_tokens": self.max_tokens,
            "temperature": 0.2,
        }

    # ── API ──

    async def _call_api(self, payload: dict) -> dict:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=300) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", json=payload, headers=headers,
            )
            data = resp.json()
            if resp.is_error:
                err = data.get("error", {})
                raise RuntimeError(f"MiMo API error: {err.get('message', resp.status_code)}")
            return data

    @staticmethod
    def _extract_json(data: dict) -> dict | None:
        """Extract JSON from MiMo response text."""
        from app.core.report_renderer import extract_json_from_text

        choices = data.get("choices", [])
        if choices:
            text = choices[0].get("message", {}).get("content", "")
            if text:
                parsed = extract_json_from_text(text)
                if parsed:
                    return parsed
                # Return as raw if not valid JSON
                return {"raw_output": text}
        return None
