from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import json
import os

import httpx

from app.config import settings


@dataclass
class UnderstandingResult:
    report_text: str
    raw_response_text: str
    response_json: dict


class UnderstandingProvider(ABC):
    @abstractmethod
    async def generate_report(self, *, prompt_text: str, media_input: dict) -> UnderstandingResult:
        raise NotImplementedError


class DoubaoUnderstandingProvider(UnderstandingProvider):
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        max_tokens: int = 8192,
        enable_web_search: bool = True,
        web_search_sources: list[str] | None = None,
        max_tool_calls: int = 5,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = max_tokens
        self.enable_web_search = enable_web_search
        self.web_search_sources = web_search_sources or ["douyin"]
        self.max_tool_calls = max_tool_calls

    async def generate_report(self, *, prompt_text: str, media_input: dict) -> UnderstandingResult:
        payload = build_doubao_payload(
            model=self.model,
            max_tokens=self.max_tokens,
            prompt_text=prompt_text,
            media_input=media_input,
            enable_web_search=self.enable_web_search,
            web_search_sources=self.web_search_sources,
            max_tool_calls=self.max_tool_calls,
        )
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(f"{self.base_url}/responses", json=payload, headers=headers)
            try:
                data = response.json()
            except ValueError:
                response.raise_for_status()
                raise
            if response.is_error:
                raise_doubao_api_error(data, status_code=response.status_code)

        return UnderstandingResult(
            report_text=extract_response_text(data),
            raw_response_text=json.dumps(data, ensure_ascii=False, indent=2),
            response_json=data,
        )


def build_doubao_input_content(*, prompt_text: str, media_input: dict) -> list[dict]:
    """Build input content array based on media kind (L3 > L2 > L1 priority)."""
    content = [{"type": "input_text", "text": prompt_text}]

    kind = media_input.get("media_kind", "")
    url = media_input.get("media_url", "")

    if kind == "input_video_url" and url:
        # L3: direct_video_url → input_video
        fps = media_input.get("fps", settings.video_understanding_fps)
        video_block: dict = {"type": "input_video", "video_url": url}
        if fps:
            video_block["fps"] = fps
        content.append(video_block)
    elif kind == "video_url" and url:
        content.append({"type": "input_video", "video_url": url})
    elif kind == "image_url" and url:
        # L2 fallback: cover image + base64 keyframes
        content.append({"type": "input_image", "image_url": url})
        title = media_input.get("video_title") or ""
        frame_paths = media_input.get("frame_paths") or []
        if frame_paths:
            _append_keyframe_images(content, frame_paths)
        if title:
            content.append({
                "type": "input_text",
                "text": f"视频标题：{title}\n帧数：{len(frame_paths)}\n（以上封面图+关键帧来自此视频，请基于完整视觉序列进行理解分析）",
            })
    elif kind == "douyin_share_url":
        # L1 fallback: web_search
        content.append({
            "type": "input_text",
            "text": (
                "待分析抖音分享链接如下。请优先使用 web_search 工具中的 douyin 搜索源进入对应内容，再按提示词完成理解：\n"
                f"{url}\n"
                f"展开后的页面链接（如有）：{media_input.get('final_url') or '无'}"
            ),
        })
    return content


def _append_keyframe_images(content: list[dict], frame_paths: list[str]) -> None:
    """Append base64-encoded keyframe images to the content list."""
    import base64
    import logging

    _log = logging.getLogger(__name__)

    for i, path in enumerate(frame_paths):
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            content.append({
                "type": "input_image",
                "image_url": f"data:image/jpeg;base64,{b64}",
            })
        except Exception as exc:
            _log.warning("Failed to encode keyframe %s: %s", path, exc)
            continue


def build_doubao_payload(
    *,
    model: str,
    max_tokens: int,
    prompt_text: str,
    media_input: dict,
    enable_web_search: bool,
    web_search_sources: list[str],
    max_tool_calls: int,
) -> dict:
    payload = {
        "model": model,
        "max_output_tokens": max_tokens,
        "input": [
            {
                "role": "user",
                "content": build_doubao_input_content(prompt_text=prompt_text, media_input=media_input),
            }
        ],
    }

    if enable_web_search and media_input.get("media_kind") == "douyin_share_url":
        payload["tools"] = [
            {
                "type": "web_search",
                "sources": web_search_sources,
            }
        ]
        payload["max_tool_calls"] = max_tool_calls

    return payload


def extract_response_text(data: dict) -> str:
    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        return data["output_text"]

    for output in data.get("output", []):
        for content in output.get("content", []):
            text = content.get("text")
            if isinstance(text, str) and text.strip():
                return text

    raise ValueError("No text content found in understanding model response")


def raise_doubao_api_error(data: dict, *, status_code: int) -> None:
    error = data.get("error") if isinstance(data, dict) else None
    if not isinstance(error, dict):
        raise RuntimeError(f"Doubao Responses API request failed with status {status_code}")

    code = error.get("code") or "UnknownError"
    message = error.get("message") or f"Doubao Responses API request failed with status {status_code}"
    if code == "ToolNotOpen":
        raise RuntimeError(
            "Doubao web_search tool is not enabled for this Ark account yet. "
            "Please activate web search in the Volcengine console, then retry the content task."
        )

    raise RuntimeError(f"Doubao Responses API error [{code}]: {message}")


def create_understanding_provider() -> UnderstandingProvider:
    provider_name = settings.understanding_ai_provider.lower()
    if provider_name == "mimo":
        return MiMoUnderstandingProvider(
            api_key=settings.understanding_ai_api_key,
            base_url=settings.understanding_ai_base_url,
            model=settings.understanding_ai_model,
            max_tokens=settings.understanding_ai_max_tokens,
        )
    if provider_name == "doubao":
        web_search_sources = [item.strip() for item in settings.understanding_ai_search_sources.split(",") if item.strip()]
        return DoubaoUnderstandingProvider(
            api_key=settings.understanding_ai_api_key,
            base_url=settings.understanding_ai_base_url,
            model=settings.understanding_ai_model,
            max_tokens=settings.understanding_ai_max_tokens,
            enable_web_search=settings.understanding_ai_enable_web_search,
            web_search_sources=web_search_sources,
            max_tool_calls=settings.understanding_ai_max_tool_calls,
        )

    raise ValueError(f"Unsupported UNDERSTANDING_AI_PROVIDER: {settings.understanding_ai_provider}")


class MiMoUnderstandingProvider(UnderstandingProvider):
    """MiMo-v2-omni via OpenAI-compatible Chat Completions API."""

    def __init__(self, *, api_key: str, base_url: str, model: str, max_tokens: int = 8192):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = max_tokens

    async def generate_report(self, *, prompt_text: str, media_input: dict) -> UnderstandingResult:
        messages = build_mimo_messages(prompt_text=prompt_text, media_input=media_input)
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": 0.2,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            try:
                data = response.json()
            except ValueError:
                response.raise_for_status()
                raise
            if response.is_error:
                error = data.get("error", {})
                msg = error.get("message", f"MiMo API failed with status {response.status_code}")
                raise RuntimeError(f"MiMo API error: {msg}")

        return UnderstandingResult(
            report_text=extract_openai_response_text(data),
            raw_response_text=json.dumps(data, ensure_ascii=False, indent=2),
            response_json=data,
        )


def build_mimo_messages(*, prompt_text: str, media_input: dict) -> list[dict]:
    """Build OpenAI-compatible messages for MiMo-v2-omni."""
    content: list[dict] = [{"type": "text", "text": prompt_text}]

    frame_paths = media_input.get("frame_paths") or []
    cover_url = media_input.get("media_url") or ""

    # Add cover image if available
    if cover_url and media_input.get("media_kind") in ("image_url",):
        if cover_url.startswith("http"):
            content.append({"type": "image_url", "image_url": {"url": cover_url}})
        elif cover_url.startswith("data:"):
            content.append({"type": "image_url", "image_url": {"url": cover_url}})

    # Add keyframe images as base64
    import base64
    for path in frame_paths[:30]:  # cap at 30 for OpenAI format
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

    return [{"role": "user", "content": content}]


def extract_openai_response_text(data: dict) -> str:
    """Extract text from OpenAI-compatible chat completion response."""
    choices = data.get("choices", [])
    if choices:
        msg = choices[0].get("message", {})
        text = msg.get("content", "")
        if text:
            return text
    raise ValueError("No text content found in MiMo response")


def load_compact_json_prompt() -> str:
    """Load the compact JSON prompt template (v0.3.0)."""
    from pathlib import Path
    prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "doubao_video_understanding_v0_3_compact.json.md"
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8")
    return ""

