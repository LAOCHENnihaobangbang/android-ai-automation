"""VideoURLValidator — HEAD + Range GET dual validation for video URLs.

v0.3.1: HEAD 403 no longer immediately fails. Falls through to Range GET.
If Range GET succeeds, marks ok_soft=True so the caller can still attempt
input_video (with failure capture) before falling back to L2.5/L2.
"""

from __future__ import annotations

import logging

import httpx
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)


class VideoURLValidationResult(BaseModel):
    ok: bool
    ok_soft: bool = False  # HEAD blocked but Range GET succeeded
    status_code: int | None = None
    method_used: str | None = None  # "HEAD" or "Range"
    content_type: str | None = None
    content_length: int | None = None
    final_url: str | None = None
    error_code: str | None = None
    error_message: str | None = None


async def validate_video_url(url: str) -> VideoURLValidationResult:
    """Validate that a video URL is accessible.

    Tries HEAD first. If HEAD returns 403/404, tries Range GET.
    Returns ok=False only when BOTH methods fail.
    """
    if not settings.video_url_validate_enabled:
        return VideoURLValidationResult(ok=True, method_used="disabled")

    timeout = settings.video_url_validate_timeout_seconds
    max_redirects = settings.video_url_validate_max_redirects

    async with httpx.AsyncClient(
        follow_redirects=True,
        max_redirects=max_redirects,
    ) as client:
        # ── 1. Try HEAD ──
        head_result = await _try_head(client, url, timeout)
        if head_result and head_result.ok:
            head_result.method_used = "HEAD"
            return head_result

        # ── 2. HEAD failed (403/404/timeout) → try Range GET ──
        logger.info("HEAD %s, trying Range GET for %s",
                     head_result.error_code if head_result else "failed", url[:80])
        range_result = await _try_range(client, url, timeout)

        if range_result and range_result.ok:
            range_result.method_used = "Range"
            range_result.ok_soft = True  # marked: HEAD blocked, Range worked
            return range_result

        # Both failed
        if range_result:
            return range_result
        if head_result:
            return head_result

    return VideoURLValidationResult(
        ok=False, ok_soft=False,
        error_code="unreachable",
        error_message="URL unreachable via HEAD and Range GET",
    )


async def _try_head(client: httpx.AsyncClient, url: str, timeout: int) -> VideoURLValidationResult | None:
    try:
        resp = await client.head(url, timeout=timeout)
        if resp.status_code in (200, 206):
            ct = resp.headers.get("content-type", "").lower()
            cl = resp.headers.get("content-length")
            return VideoURLValidationResult(
                ok=True, status_code=resp.status_code,
                content_type=ct,
                content_length=int(cl) if cl else None,
                final_url=str(resp.url),
            )
        return VideoURLValidationResult(
            ok=False, status_code=resp.status_code,
            error_code=f"http_{resp.status_code}",
            error_message=f"HEAD returned {resp.status_code}",
        )
    except httpx.TimeoutException:
        return VideoURLValidationResult(
            ok=False, error_code="timeout",
            error_message=f"HEAD timed out after {timeout}s",
        )
    except Exception:
        return None


async def _try_range(client: httpx.AsyncClient, url: str, timeout: int) -> VideoURLValidationResult | None:
    try:
        resp = await client.get(
            url,
            headers={"Range": "bytes=0-1023"},
            timeout=timeout,
        )
        if resp.status_code in (200, 206):
            ct = resp.headers.get("content-type", "").lower()
            return VideoURLValidationResult(
                ok=True, status_code=resp.status_code,
                content_type=ct,
                final_url=str(resp.url),
            )
        return VideoURLValidationResult(
            ok=False, status_code=resp.status_code,
            error_code=f"http_{resp.status_code}",
            error_message=f"Range GET returned {resp.status_code}",
        )
    except Exception:
        return None
