"""DeepSeek Report Composer — takes MiMo compact JSON, outputs Markdown report.

v0.4.0: DeepSeek负责纯文本报告生成。不允许新增视频事实。
"""

from __future__ import annotations

import json
import logging
import time

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

def load_deepseek_report_prompt() -> str:
    """Load DeepSeek report rendering prompt from file template."""
    from pathlib import Path
    prompt_path = Path(__file__).resolve().parent.parent.parent / "prompts" / "report_composer_v4.md"
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8")
    return _FALLBACK_REPORT_PROMPT


_FALLBACK_REPORT_PROMPT = """你是短视频解构报告撰写员。

请只基于以下 MiMo 视觉模型提取的 JSON 事实数据生成一份完整的短视频素材解构报告。

规则：
1. 只能基于 MiMo JSON 中的事实生成报告。
2. 不得编造画面、口播、字幕。
3. 不确定信息必须标记为"无法确认"。
4. 报告格式为 Markdown，包含以下章节：
   - 基本信息（作者、主题、时长）
   - 口播/字幕内容
   - 时间轴与画面序列
   - 内容结构（Hook → 问题 → 方案 → 证明 → CTA）
   - 关键信息点
   - 目标人群分析
   - 风险与不确定信息
   - 素材价值判断与复用建议

MiMo 视觉事实数据：
{vision_json}

请输出 Markdown 报告："""


class DeepSeekReportComposer:
    """Generate Markdown reports from vision provider JSON facts."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        max_tokens: int = 32768,
    ):
        self.api_key = api_key or getattr(settings, 'report_ai_api_key', '') or settings.understanding_ai_api_key
        self.base_url = (base_url or getattr(settings, 'report_ai_base_url', '') or "https://api.deepseek.com").rstrip("/")
        self.model = model or getattr(settings, 'report_ai_model', '') or "deepseek-chat"
        self.max_tokens = max_tokens

    async def compose(self, vision_json: dict, title: str = "") -> dict:
        """Generate Markdown report from vision facts.

        Returns dict with keys: report_text, raw_response, usage
        """
        t0 = time.monotonic()
        prompt = load_deepseek_report_prompt().format(
            vision_json=json.dumps(vision_json, ensure_ascii=False, indent=2),
        )
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": self.max_tokens,
            "temperature": 0.3,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions", json=payload, headers=headers,
                )
                data = resp.json()
                if resp.is_error:
                    err = data.get("error", {})
                    raise RuntimeError(f"DeepSeek API error: {err.get('message', resp.status_code)}")

            report_text = ""
            choices = data.get("choices", [])
            if choices:
                report_text = choices[0].get("message", {}).get("content", "")

            return {
                "ok": True,
                "report_text": report_text,
                "raw_response": json.dumps(data, ensure_ascii=False, indent=2),
                "usage": data.get("usage"),
                "latency_ms": int((time.monotonic() - t0) * 1000),
            }
        except Exception as e:
            logger.warning("DeepSeek report composition failed: %s", e)
            return {
                "ok": False,
                "report_text": "",
                "raw_response": str(e),
                "usage": None,
                "error": str(e),
                "latency_ms": int((time.monotonic() - t0) * 1000),
            }
