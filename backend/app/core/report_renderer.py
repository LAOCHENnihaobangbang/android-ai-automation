"""ReportRenderer — render compact JSON analysis into understanding_report.md.

v0.3.0: The model outputs compact JSON, the backend renders the full Markdown
report locally. This saves output tokens and ensures consistent formatting.
"""

from __future__ import annotations

import json
import logging

logger = logging.getLogger(__name__)


def render_understanding_report(analysis_json: dict, task_meta: dict) -> str:
    """Render a compact JSON analysis into a full Markdown report.

    Args:
        analysis_json: The compact JSON output from the understanding model.
        task_meta: Task metadata dict with input_mode, confidence_level, etc.

    Returns:
        Complete Markdown report string.
    """
    input_mode = task_meta.get("input_mode", "unknown")
    confidence = task_meta.get("confidence_level", "?")
    model = task_meta.get("model", "unknown")
    fps = task_meta.get("video_fps", "?")
    fallback_reason = task_meta.get("fallback_reason")

    lines: list[str] = []

    # ── Header ──
    lines.append("# 短视频素材理解报告")
    lines.append("")
    lines.append(f"- **输入模式**：{_mode_label(input_mode)}")
    lines.append(f"- **置信度等级**：{confidence}")
    lines.append(f"- **模型**：{model}")
    if fps not in (None, "?"):
        lines.append(f"- **FPS**：{fps}")
    lines.append(f"- **是否读取原始视频**：{'是' if confidence == 'L3' else '否'}")

    if fallback_reason:
        lines.append(f"- **降级原因**：{fallback_reason}")

    if confidence == "L1":
        lines.append("")
        lines.append("> ⚠️ 注意：本报告未读取原始视频音画流，仅基于公开搜索结果生成，需要人工复核。")
    elif confidence == "L2":
        lines.append("")
        lines.append("> ℹ️ 该报告基于关键帧图片生成，可能遗漏连续动作和完整口播。")
    elif confidence == "L3":
        lines.append("")
        lines.append("> ✅ 该报告基于视频直链生成，置信度较高。")

    lines.append("")
    lines.append("---")

    # ── Input quality ──
    iq = analysis_json.get("input_quality", {})
    if iq:
        lines.append("")
        lines.append("## 输入质量")
        lines.append(f"- 输入模式：{iq.get('input_mode', '?')}")
        lines.append(f"- 置信度：{iq.get('confidence_level', '?')}")
        if iq.get("limitations"):
            lines.append(f"- 局限：{'; '.join(iq['limitations'])}")

    # ── Basic info ──
    bi = analysis_json.get("basic_info", {})
    if bi:
        lines.append("")
        lines.append("## 基本信息")
        if bi.get("one_sentence_summary"):
            lines.append(f"**一句话总结**：{bi['one_sentence_summary']}")
        if bi.get("content_type"):
            lines.append(f"- 内容类型：{bi['content_type']}")
        if bi.get("topic_tags"):
            lines.append(f"- 话题标签：{'、'.join(bi['topic_tags'])}")
        if bi.get("industry_tags"):
            lines.append(f"- 行业标签：{'、'.join(bi['industry_tags'])}")

    # ── SRT (speech_srt from v0.4.1 or legacy timeline) ──
    srt = analysis_json.get("speech_srt", [])
    if srt:
        lines.append("")
        lines.append("## 一、口播 SRT")
        lines.append("```srt")
        for item in srt:
            lines.append(f"{item.get('id', '?')}")
            lines.append(f"{item.get('start', '?')} --> {item.get('end', '?')}")
            lines.append(f"{item.get('text', '')}")
            lines.append("")
        lines.append("```")

    # ── EVT events ──
    evt = analysis_json.get("evt_events", [])
    if evt:
        lines.append("")
        lines.append("## 二、视觉事件聚合表 EVT")
        lines.append("| 事件ID | 开始 | 结束 | 画面状态 | 关键变化 | 功能 | SRT |")
        lines.append("|--------|------|------|---------|---------|------|-----|")
        for e in evt:
            lines.append(
                f"| {e.get('id', '?')} | {e.get('start', '?')} | {e.get('end', '?')} | "
                f"{e.get('visual_state', '')} | {e.get('visual_change', '')} | "
                f"{e.get('function', '')} | {e.get('srt_refs', '')} |"
            )

    # ── SEG info points ──
    seg = analysis_json.get("seg_info_points", [])
    if seg:
        lines.append("")
        lines.append("## 四、信息点表 SEG")
        lines.append("| 信息点ID | 时间段 | 画面 | 字幕 | 口播摘要 | 功能 | 重要度 | 画面置信 | 口播置信 | SRT | EVT |")
        lines.append("|---------|--------|------|------|---------|------|--------|---------|---------|-----|------|")
        for s in seg:
            lines.append(
                f"| {s.get('id', '?')} | {s.get('start', '?')}-{s.get('end', '?')} | "
                f"{s.get('visual', '')[:30]} | {s.get('subtitle', '')[:20]} | "
                f"{s.get('speech_summary', '')[:30]} | {s.get('seg_function', '')} | "
                f"{s.get('importance', '')} | {s.get('visual_confidence', '')} | "
                f"{s.get('speech_confidence', '')} | {s.get('srt_refs', '')} | {s.get('evt_refs', '')} |"
            )

    # ── Timeline (legacy fallback) ──
    timeline = analysis_json.get("timeline", [])
    if timeline:
        lines.append("")
        lines.append("## 时间轴")
        lines.append("| 开始 | 结束 | 画面 | 口播/字幕 | 功能 | 置信度 |")
        lines.append("|------|------|------|----------|------|--------|")
        for seg in timeline:
            lines.append(
                f"| {seg.get('start', '?')} | {seg.get('end', '?')} | "
                f"{seg.get('visual', '')} | {seg.get('audio_or_subtitle', '')} | "
                f"{seg.get('content_function', '')} | {seg.get('confidence', 0):.0%} |"
            )

    # ── Visual analysis ──
    va = analysis_json.get("visual_analysis", {})
    if va:
        lines.append("")
        lines.append("## 画面分析")
        if va.get("main_scene"):
            lines.append(f"- 主场景：{va['main_scene']}")
        if va.get("camera_style"):
            lines.append(f"- 拍摄风格：{va['camera_style']}")
        if va.get("editing_style"):
            lines.append(f"- 剪辑风格：{va['editing_style']}")
        if va.get("people"):
            lines.append(f"- 人物：{'、'.join(va['people'])}")
        if va.get("visual_selling_points"):
            lines.append(f"- 视觉卖点：{'、'.join(va['visual_selling_points'])}")

    # ── Audio/text analysis ──
    ata = analysis_json.get("audio_text_analysis", {})
    if ata:
        lines.append("")
        lines.append("## 口播与字幕")
        if ata.get("spoken_summary"):
            lines.append(f"**口播概要**：{ata['spoken_summary']}")
        if ata.get("visible_text_summary"):
            lines.append(f"**字幕概要**：{ata['visible_text_summary']}")
        if ata.get("key_phrases"):
            lines.append(f"- 关键词：{'、'.join(ata['key_phrases'])}")
        if ata.get("uncertain_parts"):
            lines.append(f"- 不确定部分：{'；'.join(ata['uncertain_parts'])}")

    # ── Content structure ──
    cs = analysis_json.get("content_structure", {})
    if cs:
        lines.append("")
        lines.append("## 内容结构")
        # v0.4.1 new schema: hook/problem/solution/proof/cta
        new_fields = [("Hook", "hook"), ("问题/痛点", "problem"), ("方案", "solution"),
                      ("证明", "proof"), ("CTA", "cta")]
        old_fields = [("开头", "opening"), ("发展", "development"),
                      ("转折", "turning_point"), ("结尾", "ending"),
                      ("CTA", "call_to_action")]
        for label, key in (new_fields + old_fields):
            val = cs.get(key)
            if val:
                lines.append(f"- **{label}**：{val}")

    # ── v0.4.1: Key points / Audience / Risk / Uncertain ──
    kp = analysis_json.get("key_points", [])
    aud = analysis_json.get("audience", [])
    rf = analysis_json.get("risk_flags", [])
    up = analysis_json.get("uncertain_points", [])
    if kp or aud or rf or up:
        lines.append("")
        lines.append("## 关键信息")
        if kp:
            for i, p in enumerate(kp, 1):
                lines.append(f"{i}. {p}")
        if aud:
            lines.append("")
            lines.append("**目标人群**：" + "、".join(aud))
        if rf:
            lines.append("")
            lines.append("**风险标记**：" + "、".join(rf))
        if up:
            lines.append("")
            lines.append("**不确定内容**：" + "；".join(up))

    # ── Business analysis (legacy) ──
    ba = analysis_json.get("business_analysis", {})
    if ba:
        lines.append("")
        lines.append("## 商业分析")
        if ba.get("selling_points"):
            lines.append(f"- 卖点：{'、'.join(ba['selling_points'])}")
        if ba.get("target_audience"):
            lines.append(f"- 目标人群：{'、'.join(ba['target_audience'])}")
        if ba.get("pain_points"):
            lines.append(f"- 痛点：{'、'.join(ba['pain_points'])}")
        if ba.get("conversion_intent"):
            lines.append(f"- 转化意图：{ba['conversion_intent']}")
        if ba.get("reuse_value_score"):
            lines.append(f"- 复用价值：{ba['reuse_value_score']}/10")

    # ── Risk ──
    ra = analysis_json.get("risk_analysis", {})
    if ra:
        lines.append("")
        lines.append("## 风险分析")
        if ra.get("risk_flags"):
            lines.append(f"- 风险标记：{'、'.join(ra['risk_flags'])}")
        if ra.get("compliance_notes"):
            lines.append(f"- 合规提示：{'；'.join(ra['compliance_notes'])}")
        if ra.get("sensitive_claims"):
            lines.append(f"- 敏感声明：{'；'.join(ra['sensitive_claims'])}")

    # ── Rewrite suggestions ──
    rs = analysis_json.get("rewrite_suggestions", {})
    if rs:
        lines.append("")
        lines.append("## 复用建议")
        if rs.get("can_reuse_as_script") is not None:
            lines.append(f"- 可复用为脚本：{'是' if rs['can_reuse_as_script'] else '否'}")
        if rs.get("recommended_angle"):
            lines.append(f"- 建议角度：{rs['recommended_angle']}")
        if rs.get("improvement_points"):
            lines.append(f"- 改进点：{'；'.join(rs['improvement_points'])}")
        if rs.get("alternative_hooks"):
            lines.append(f"- 替代 Hook：{'；'.join(rs['alternative_hooks'])}")

    return "\n".join(lines)


def _mode_label(input_mode: str) -> str:
    labels = {
        "input_video_url": "L3 真视频理解",
        "base64_keyframes": "L2 关键帧理解",
        "douyin_search": "L1 搜索理解",
        "mobile_observer": "L0 手机观测",
    }
    return labels.get(input_mode, input_mode)


def extract_json_from_text(text: str) -> dict | None:
    """Try to extract a JSON object from model output text.

    Handles cases where the model wraps JSON in markdown code blocks
    or adds explanatory text before/after.
    """
    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from ```json ... ``` block
    import re
    patterns = [
        r'```json\s*([\s\S]*?)\s*```',
        r'```\s*([\s\S]*?)\s*```',
        r'\{[\s\S]*\}',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            try:
                return json.loads(match.group(1))
            except (json.JSONDecodeError, IndexError):
                continue

    return None
