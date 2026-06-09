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
    content = [{"type": "input_text", "text": prompt_text}]
    if media_input.get("media_kind") == "video_url":
        content.append({"type": "input_video", "video_url": media_input["media_url"]})
    elif media_input.get("media_kind") == "image_url":
        content.append({"type": "input_image", "image_url": media_input["media_url"]})
        title = media_input.get("video_title") or ""
        frame_paths = media_input.get("frame_paths") or []
        if frame_paths:
            # Encode keyframes as base64 data URIs (Doubao supports data: URIs)
            _append_keyframe_images(content, frame_paths)
        if title:
            content.append({
                "type": "input_text",
                "text": f"视频标题：{title}\n帧数：{len(frame_paths)}\n（以上封面图+关键帧来自此视频，请基于完整视觉序列进行理解分析）",
            })
    else:
        content.append({
            "type": "input_text",
            "text": (
                "待分析抖音分享链接如下。请优先使用 web_search 工具中的 douyin 搜索源进入对应内容，再按提示词完成理解：\n"
                f"{media_input['media_url']}\n"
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
