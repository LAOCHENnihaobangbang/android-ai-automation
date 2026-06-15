"""Tests for report_renderer.py."""

from __future__ import annotations

import pytest
from app.core.report_renderer import (
    render_understanding_report,
    extract_json_from_text,
    _mode_label,
)


class TestModeLabel:
    def test_l3_label(self):
        assert "真视频理解" in _mode_label("input_video_url")

    def test_l2_label(self):
        assert "关键帧理解" in _mode_label("base64_keyframes")

    def test_l1_label(self):
        assert "搜索理解" in _mode_label("douyin_search")

    def test_unknown_passthrough(self):
        assert _mode_label("unknown_mode") == "unknown_mode"


class TestExtractJsonFromText:
    def test_direct_json(self):
        text = '{"key": "value", "num": 42}'
        result = extract_json_from_text(text)
        assert result == {"key": "value", "num": 42}

    def test_json_in_code_block(self):
        text = 'Here is the analysis:\n```json\n{"score": 100}\n```\nDone.'
        result = extract_json_from_text(text)
        assert result == {"score": 100}

    def test_json_in_bare_code_block(self):
        text = '```\n{"name": "test"}\n```'
        result = extract_json_from_text(text)
        assert result == {"name": "test"}

    def test_non_json_text(self):
        assert extract_json_from_text("This is not JSON") is None

    def test_malformed_json(self):
        assert extract_json_from_text('{broken json') is None


class TestRenderUnderstandingReport:
    def test_l3_report_header(self):
        meta = {"input_mode": "input_video_url", "confidence_level": "L3",
                "model": "doubao-seed-2-0-lite", "video_fps": 0.5}
        analysis = {"basic_info": {"one_sentence_summary": "中医养生科普"}}
        report = render_understanding_report(analysis, meta)
        assert "L3 真视频理解" in report
        assert "置信度较高" in report
        assert "中医养生科普" in report

    def test_l1_report_warning(self):
        meta = {"input_mode": "douyin_search", "confidence_level": "L1",
                "model": "doubao-seed-2-0-lite", "fallback_reason": "resolver_disabled"}
        analysis = {"basic_info": {"one_sentence_summary": "推测性内容"}}
        report = render_understanding_report(analysis, meta)
        assert "L1 搜索理解" in report
        assert "未读取原始视频" in report
        assert "resolver_disabled" in report

    def test_l2_report_hint(self):
        meta = {"input_mode": "base64_keyframes", "confidence_level": "L2",
                "model": "doubao-seed-2-0-lite"}
        analysis = {}
        report = render_understanding_report(analysis, meta)
        assert "L2 关键帧理解" in report
        assert "关键帧图片" in report

    def test_timeline_table(self):
        meta = {"input_mode": "input_video_url", "confidence_level": "L3",
                "model": "doubao-seed-2-0-lite"}
        analysis = {
            "timeline": [
                {"start": "00:00", "end": "00:03", "visual": "opening shot",
                 "audio_or_subtitle": "标题字幕", "content_function": "开头钩子",
                 "confidence": 0.95},
            ]
        }
        report = render_understanding_report(analysis, meta)
        assert "开头钩子" in report
        assert "| 00:00 | 00:03 |" in report

    def test_business_analysis(self):
        meta = {"input_mode": "input_video_url", "confidence_level": "L3",
                "model": "doubao-seed-2-0-lite"}
        analysis = {
            "business_analysis": {
                "selling_points": ["简单易学"],
                "target_audience": ["肝不好人群"],
                "pain_points": ["腰膝酸软"],
                "conversion_intent": "引导关注",
                "reuse_value_score": 8,
            }
        }
        report = render_understanding_report(analysis, meta)
        assert "简单易学" in report
        assert "肝不好人群" in report
        assert "转化意图" in report
