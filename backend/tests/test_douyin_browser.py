"""Tests for douyin_browser.py — pure parsing/logic functions."""

import pytest
from app.core.douyin_browser import (
    _parse_likes_number,
    _extract_video_metadata,
    _video_matches_rules,
    _parse_bounds_safe,
    DOUYIN_SHORT_LINK,
)
from app.core.scheduler import VideoRule


class TestParseLikesNumber:
    def test_wan(self):
        assert _parse_likes_number("2.5万") == 25000
        assert _parse_likes_number("1.1万") == 11000
        assert _parse_likes_number("258.8万") == 2588000

    def test_plain(self):
        assert _parse_likes_number("1141") == 1141
        assert _parse_likes_number("0") == 0

    def test_empty(self):
        assert _parse_likes_number("") == 0

    def test_with_text(self):
        assert _parse_likes_number("赞2.5万") == 25000


class TestExtractVideoMetadata:
    def test_simple_ui_tree(self):
        xml = '''<?xml version="1.0"?>
<hierarchy>
  <node text="@测试作者" resource-id="com.ss.android.ugc.aweme:id/title" content-desc="" />
  <node text="赞3.5万" clickable="true" content-desc="" />
  <node text="评论1234" clickable="true" content-desc="" />
  <node text="这是视频描述内容" resource-id="com.ss.android.ugc.aweme:id/desc" content-desc="" />
</hierarchy>'''
        meta = _extract_video_metadata(xml)
        assert meta["author"] == "@测试作者"
        assert meta["desc"] == "这是视频描述内容"
        assert meta["likes_num"] == 35000
        assert meta["likes"] == "赞3.5万"

    def test_empty_tree(self):
        meta = _extract_video_metadata("<hierarchy></hierarchy>")
        assert meta["author"] == ""
        assert meta["likes_num"] == 0

    def test_focused_author(self):
        xml = '''<?xml version="1.0"?>
<hierarchy>
  <node text="@fallback_author" focused="true" content-desc="" />
</hierarchy>'''
        meta = _extract_video_metadata(xml)
        assert meta["author"] == "@fallback_author"


class TestVideoMatchesRules:
    def test_likes_threshold(self):
        meta = {"likes_num": 25000, "desc": "中医养生知识", "author": "@中医万波"}
        rule = VideoRule(search_keywords=["中医"], min_likes=10000)
        assert _video_matches_rules(meta, rule)

        below = {"likes_num": 500, "desc": "", "author": ""}
        assert not _video_matches_rules(below, rule)

    def test_content_hints(self):
        meta = {"likes_num": 25000, "desc": "中医夏季养生方法", "author": "@test"}
        rule = VideoRule(search_keywords=["中医"], min_likes=None, content_hints=["养生"])
        assert _video_matches_rules(meta, rule)

        no_hint = {"likes_num": 25000, "desc": "完全不相关的内容", "author": "@test"}
        assert not _video_matches_rules(no_hint, rule)

    def test_no_rules(self):
        meta = {"likes_num": 0, "desc": "", "author": ""}
        rule = VideoRule(search_keywords=["anything"])
        assert _video_matches_rules(meta, rule)


class TestParseBoundsSafe:
    def test_valid(self):
        assert _parse_bounds_safe("[0,0][1080,2221]") == (0, 0, 1080, 2221)

    def test_invalid(self):
        assert _parse_bounds_safe("invalid") == (None, None, None, None)
        assert _parse_bounds_safe("") == (None, None, None, None)


class TestDouyinShortLink:
    def test_extract(self):
        text = "复制全文: 夏季养生 https://v.douyin.com/Hwln7oG6voc/ 分享给你"
        match = DOUYIN_SHORT_LINK.search(text)
        assert match is not None
        assert match.group(0) == "https://v.douyin.com/Hwln7oG6voc/"

    def test_no_link(self):
        assert DOUYIN_SHORT_LINK.search("无链接文本") is None
