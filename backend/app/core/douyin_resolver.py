"""DouyinResolver — extract direct_video_url from Douyin share links via Download API.

v0.3.0: Replaces the ad-hoc URL extraction in content_source.py with a dedicated
resolver that recursively searches the API response for video URLs.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)

# Candidate URL field names for recursive extraction
VIDEO_URL_KEYS: set[str] = {
    "video_url", "play_url", "play_addr", "download_addr",
    "download_url", "nwm_video_url", "no_watermark_url",
    "url", "uri", "nowm", "wm",
}

# Substrings that indicate a URL is likely a video resource
VIDEO_URL_HINTS: set[str] = {
    ".mp4", "douyinvod", "byte", "playwm", "play", "video",
    "mime_type=video", "aweme",
}

# Substrings that indicate a URL is NOT a video (avatar, cover, music, etc.)
NON_VIDEO_URL_HINTS: set[str] = {
    "avatar", "cover", "music", "image", ".jpeg", ".jpg", ".png",
    ".webp", "douyinpic", "live-cover",
}


class DouyinResolveResult(BaseModel):
    ok: bool
    share_url: str
    final_url: str | None = None
    aweme_id: str | None = None
    direct_video_url: str | None = None
    cover_url: str | None = None
    title: str | None = None
    author: str | None = None
    duration_ms: int | None = None
    source: str = "douyin_download_api"
    error_code: str | None = None
    error_message: str | None = None
    raw: dict | None = None


def _looks_like_video_url(key: str, value: str) -> bool:
    """Check if a URL string looks like a video resource."""
    if not isinstance(value, str) or not value.startswith("http"):
        return False

    # Exclude known non-video patterns
    for hint in NON_VIDEO_URL_HINTS:
        if hint in value.lower():
            return False

    # Positive match
    for hint in VIDEO_URL_HINTS:
        if hint in value.lower():
            return True

    # If the key itself suggests video
    key_lower = key.lower()
    for vk in VIDEO_URL_KEYS:
        if vk in key_lower:
            return True

    return False


def _walk_and_find_video_urls(obj: Any) -> list[str]:
    """Recursively walk a JSON structure and find video URL candidates."""
    candidates: list[str] = []

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if isinstance(v, str) and _looks_like_video_url(k, v):
                    candidates.append(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for item in x:
                walk(item)
        elif isinstance(x, str) and _looks_like_video_url("", x):
            candidates.append(x)

    walk(obj)
    return list(dict.fromkeys(candidates))  # dedupe, preserve order


def _rank_video_urls(urls: list[str]) -> list[str]:
    """Rank video URLs by preference (no-watermark > watermark > other)."""
    def score(url: str) -> int:
        s = 0
        if "nowm" in url.lower() or "no_watermark" in url.lower():
            s += 100
        if "playwm" in url.lower() or "wm" in url.lower():
            s += 50
        if "douyinvod" in url.lower():
            s += 30
        if url.endswith(".mp4"):
            s += 20
        return s

    return sorted(urls, key=score, reverse=True)


async def resolve_douyin_url(share_url: str) -> DouyinResolveResult:
    """Resolve a Douyin share link to extract direct_video_url + metadata.

    Calls the Download API's hybrid endpoint and recursively searches
    the response JSON for video URLs.
    """
    base_url = settings.douyin_resolver_base_url or settings.douyin_download_api_base
    if not base_url:
        return DouyinResolveResult(
            ok=False, share_url=share_url,
            error_code="resolver_disabled",
            error_message="Download API not configured",
        )

    try:
        api_url = f"{base_url.rstrip('/')}/api/hybrid/video_data"
        async with httpx.AsyncClient(timeout=settings.douyin_resolver_timeout_seconds) as client:
            resp = await client.get(api_url, params={"url": share_url})
            resp.raise_for_status()
            data = resp.json()
    except httpx.TimeoutException:
        return DouyinResolveResult(
            ok=False, share_url=share_url,
            error_code="resolver_timeout",
            error_message=f"Download API timeout after {settings.douyin_resolver_timeout_seconds}s",
        )
    except httpx.HTTPStatusError as e:
        return DouyinResolveResult(
            ok=False, share_url=share_url,
            error_code="resolver_http_error",
            error_message=f"Download API returned {e.response.status_code}",
        )
    except Exception as e:
        return DouyinResolveResult(
            ok=False, share_url=share_url,
            error_code="resolver_error",
            error_message=str(e),
        )

    # Extract metadata from top-level data field
    video_data = data.get("data", data)
    if not isinstance(video_data, dict):
        return DouyinResolveResult(
            ok=False, share_url=share_url,
            error_code="resolver_no_data",
            error_message="Download API response missing data",
        )

    # Find all video URLs via recursive walk
    candidates = _walk_and_find_video_urls(video_data)
    ranked = _rank_video_urls(candidates)
    direct_video_url = ranked[0] if ranked else None

    # Extract cover
    video_obj = video_data.get("video", {})
    cover_obj = video_obj.get("cover", {}) or {}
    cover_urls = cover_obj.get("url_list", [])
    cover_url = cover_urls[0] if cover_urls else video_data.get("cover_url")

    # Extract title / author
    title = video_data.get("desc") or video_data.get("title")
    author_info = video_data.get("author", {})
    author = author_info.get("nickname") if isinstance(author_info, dict) else None

    # Duration
    duration_ms = None
    try:
        duration_ms = video_data.get("duration") or video_obj.get("duration")
        if duration_ms:
            duration_ms = int(duration_ms)
    except (ValueError, TypeError):
        pass

    if direct_video_url:
        logger.info("Resolver found direct_video_url for %s", share_url)
    else:
        logger.warning("Resolver: no video URL found in response. Candidates: %d", len(candidates))

    return DouyinResolveResult(
        ok=direct_video_url is not None,
        share_url=share_url,
        direct_video_url=direct_video_url,
        cover_url=cover_url,
        title=title,
        author=author,
        duration_ms=duration_ms,
        source="douyin_download_api",
        raw=video_data if direct_video_url is None else None,
    )
