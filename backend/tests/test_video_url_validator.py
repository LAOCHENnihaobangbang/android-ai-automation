"""Tests for video_url_validator.py."""

from __future__ import annotations

import pytest
from app.core.video_url_validator import VideoURLValidationResult


class TestVideoURLValidationResult:
    def test_ok_result(self):
        r = VideoURLValidationResult(
            ok=True, status_code=200, content_type="video/mp4",
            content_length=7654321, final_url="https://v.douyinvod.com/v.mp4",
        )
        assert r.ok
        assert r.status_code == 200
        assert "video" in r.content_type

    def test_failure_403(self):
        r = VideoURLValidationResult(
            ok=False, status_code=403,
            error_code="http_403", error_message="URL returned 403",
        )
        assert not r.ok
        assert r.error_code == "http_403"

    def test_failure_timeout(self):
        r = VideoURLValidationResult(
            ok=False,
            error_code="timeout", error_message="HEAD request timed out",
        )
        assert not r.ok
        assert r.error_code == "timeout"

    def test_failure_unreachable(self):
        r = VideoURLValidationResult(
            ok=False,
            error_code="unreachable", error_message="URL unreachable",
        )
        assert not r.ok
