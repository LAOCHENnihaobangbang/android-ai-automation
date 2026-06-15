"""Rewrite prompt builder — v0.7.0.

Builds DeepSeek prompts for semantic compression of medical health content.
"""

REWRITE_SYSTEM_PROMPT = """你是医疗健康科普内容的语义压缩专家。

你的任务是将一段中医养生科普视频的内容，重新组织为指定时长的短脚本。

核心规则：
1. 必须保留原视频的核心观点和限制说明。
2. 如果原视频提到方剂(如四物汤)、治疗建议、调理方法, 必须同时保留：
   - 该建议的适用前提
   - 不能滥用的警告
   - "需辨证""不适合所有人""不替代医生诊疗"等安全表述
3. 不得虚构医生资质、疗效、案例。
4. 不得超出原视频的事实范围。
5. 不得把已有限制说明删掉后仅保留建议。
6. 输出格式为JSON，包含 rewritten_script 和 subtitle_blocks。
7. 每个 subtitle_block 包含 start(秒), end(秒), text。
8. 整体时长控制在 {target_duration} 秒以内。

原视频内容摘要：
{source_summary}

原视频核心观点和建议：
{claims}

原视频医疗限制说明（必须全部保留）：
{warnings}

请输出JSON："""


def build_rewrite_prompt(
    target_duration: float,
    source_summary: str,
    claims: list[str],
    warnings: list[str],
) -> str:
    return REWRITE_SYSTEM_PROMPT.format(
        target_duration=target_duration,
        source_summary=source_summary or "中医养生科普, 关于气色调节与心脏功能",
        claims="\n".join(f"- {c}" for c in claims) if claims else "调节气色需调心, 养血调血, 调节心神",
        warnings="\n".join(f"- {w}" for w in warnings) if warnings else "四物汤不能滥用, 需辨证, 不替代医生诊疗",
    )
