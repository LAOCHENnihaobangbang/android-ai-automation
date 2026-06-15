"""Tests for douyin_resolver.py — direct_video_url extraction."""

from __future__ import annotations

import pytest
from app.core.douyin_resolver import (
    _looks_like_video_url,
    _walk_and_find_video_urls,
    _rank_video_urls,
    DouyinResolveResult,
)


class TestLooksLikeVideoUrl:
    def test_accepts_douyinvod_mp4(self):
        assert _looks_like_video_url("play_addr", "https://v26-web.douyinvod.com/video/tos/abc.mp4")

    def test_rejects_avatar_url(self):
        assert not _looks_like_video_url("avatar_thumb", "https://p3-pc.douyinpic.com/aweme/avatar/abc.jpeg")

    def test_rejects_cover_url(self):
        assert not _looks_like_video_url("cover", "https://p3-pc-sign.douyinpic.com/obj/cover.jpg")

    def test_accepts_url_key_in_dict_key(self):
        assert "video_url" in str(_looks_like_video_url.__globals__.get("VIDEO_URL_KEYS", []))
        assert _looks_like_video_url("video_url", "https://example.com/video.mp4")

    def test_rejects_non_http_string(self):
        assert not _looks_like_video_url("desc", "夏季养生科普内容")

    def test_accepts_playwm_url(self):
        assert _looks_like_video_url("download_url", "https://aweme.snssdk.com/aweme/v1/playwm/")


class TestWalkAndFindVideoUrls:
    def test_finds_url_in_bit_rate_list(self):
        data = {
            "video": {
                "bit_rate": [
                    {"play_addr": {"url_list": ["https://v26-web.douyinvod.com/video/tos/v.mp4"]}},
                    {"play_addr": {"url_list": ["https://v11-weba.douyinvod.com/video/tos/v2.mp4"]}},
                ]
            }
        }
        urls = _walk_and_find_video_urls(data)
        assert len(urls) >= 1
        assert any("douyinvod" in u for u in urls)

    def test_finds_nowm_url_in_download(self):
        data = {
            "download_url": {
                "nowm": "https://aweme.snssdk.com/aweme/v1/play/?video_id=xxx_nowm",
                "wm": "https://aweme.snssdk.com/aweme/v1/playwm/",
            }
        }
        urls = _walk_and_find_video_urls(data)
        assert len(urls) >= 1

    def test_no_urls_in_empty_data(self):
        assert _walk_and_find_video_urls({}) == []
        assert _walk_and_find_video_urls({"desc": "hello", "author": {"name": "test"}}) == []

    def test_dedupes_duplicate_urls(self):
        data = {
            "video": {
                "play_addr": {"url_list": ["https://v.douyinvod.com/v.mp4", "https://v.douyinvod.com/v.mp4"]}
            }
        }
        urls = _walk_and_find_video_urls(data)
        assert len(urls) == 1


class TestRankVideoUrls:
    def test_nowm_ranks_first(self):
        urls = [
            "https://example.com/wm_video",
            "https://example.com/nowm_video",
            "https://example.com/other_video",
        ]
        ranked = _rank_video_urls(urls)
        assert "nowm" in ranked[0].lower()

    def test_mp4_ranks_higher_than_bare_url(self):
        urls = [
            "https://example.com/video",
            "https://example.com/video.mp4",
        ]
        ranked = _rank_video_urls(urls)
        assert ranked[0].endswith(".mp4")


class TestDouyinResolveResult:
    def test_failure_result(self):
        r = DouyinResolveResult(
            ok=False, share_url="https://v.douyin.com/test/",
            error_code="resolver_disabled",
            error_message="Download API not configured",
        )
        assert not r.ok
        assert r.error_code == "resolver_disabled"
        assert r.direct_video_url is None

    def test_success_result(self):
        r = DouyinResolveResult(
            ok=True, share_url="https://v.douyin.com/test/",
            direct_video_url="https://v.douyinvod.com/v.mp4",
            cover_url="https://p3.douyinpic.com/cover.jpg",
            title="测试视频",
            author="测试作者",
        )
        assert r.ok
        assert r.model_dump()["direct_video_url"] == "https://v.douyinvod.com/v.mp4"
