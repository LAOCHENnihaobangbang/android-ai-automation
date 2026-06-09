from __future__ import annotations

from pathlib import Path

from app.config import settings


PROMPT_TEMPLATE_FILES = {
    "doubao_video_understanding_v3_2": "doubao_video_understanding_v3_2.md",
}


def load_prompt_template(template_id: str) -> str:
    filename = PROMPT_TEMPLATE_FILES.get(template_id)
    if not filename:
        raise ValueError(f"Unknown prompt template: {template_id}")

    path = Path(settings.prompts_dir) / filename
    return path.read_text(encoding="utf-8")


def render_understanding_prompt(
    *,
    template_text: str,
    source_url: str,
    analysis_range: str = "完整视频",
    extra_instructions: str = "无",
) -> str:
    runtime_header = "\n".join([
        "# 本次任务上下文",
        "",
        f"- 视频来源链接：{source_url}",
        f"- 分析范围：{analysis_range}",
        f"- 附加说明：{extra_instructions}",
        "",
        "---",
        "",
    ])
    return runtime_header + template_text
