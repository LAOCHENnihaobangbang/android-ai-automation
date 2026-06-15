from __future__ import annotations

from dataclasses import dataclass, field
import logging
import re
from urllib.parse import urlparse

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

DOUYIN_HOSTS = {"v.douyin.com", "www.douyin.com", "douyin.com"}


@dataclass
class ContentSourceResolution:
    source_type: str
    source_url: str
    final_url: str | None = None
    aweme_id: str | None = None
    direct_video_url: str | None = None
    metadata: dict = field(default_factory=dict)
    video_path: str | None = None
    frame_paths: list[str] = field(default_factory=list)


def validate_douyin_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and parsed.netloc in DOUYIN_HOSTS


async def resolve_video_url(douyin_url: str) -> dict:
    """
    Call Douyin_TikTok_Download_API to extract the watermark-free video URL.

    Returns a dict with keys:
        video_url: direct video download URL, or None if unavailable
        cover_url: video cover image URL, or None
        title: video title, or empty string
        error: error message if the call failed, or None
    """
    result: dict = {"video_url": None, "cover_url": None, "title": "", "error": None}

    if not settings.douyin_download_api_base:
        logger.info("Download API not configured, skipping video URL resolution")
        return result

    try:
        api_url = f"{settings.douyin_download_api_base.rstrip('/')}/api/hybrid/video_data"
        async with httpx.AsyncClient(timeout=settings.douyin_download_timeout) as client:
            resp = await client.get(api_url, params={"url": douyin_url})
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as e:
        result["error"] = f"Download API HTTP {e.response.status_code}"
        logger.warning("Download API returned status %d for %s", e.response.status_code, douyin_url)
        return result
    except httpx.RequestError as e:
        result["error"] = f"Download API unreachable: {e}"
        logger.warning("Download API unreachable: %s", e)
        return result
    except ValueError:
        result["error"] = "Download API returned non-JSON response"
        logger.warning("Download API returned non-JSON for %s", douyin_url)
        return result

    video_data = data.get("data") or data.get("video_data") or {}
    if not isinstance(video_data, dict):
        result["error"] = "Download API response missing data"
        return result

    if video_data.get("code") and video_data["code"] != 200:
        result["error"] = f"Download API error code {video_data['code']}"
        return result

    video_obj = video_data.get("video", {})
    bit_rates = video_obj.get("bit_rate") or []
    if isinstance(bit_rates, list) and bit_rates:
        play_addr = bit_rates[0].get("play_addr", {})
        url_list = play_addr.get("url_list") or []
        if url_list:
            result["video_url"] = url_list[0]

    if not result["video_url"]:
        download_urls = video_data.get("download_url") or video_data.get("download") or {}
        if isinstance(download_urls, dict):
            result["video_url"] = (
                download_urls.get("nowm")
                or download_urls.get("wm")
                or download_urls.get("video")
            )
        else:
            result["video_url"] = video_data.get("video_url") or video_data.get("play_url")

    cover_obj = video_obj.get("cover") or {}
    cover_urls = cover_obj.get("url_list") if isinstance(cover_obj, dict) else None
    if cover_urls and isinstance(cover_urls, list) and cover_urls:
        result["cover_url"] = cover_urls[0]
    if not result["cover_url"]:
        result["cover_url"] = video_data.get("cover_url") or video_data.get("cover")

    result["title"] = video_data.get("desc") or video_data.get("title") or ""

    if result["video_url"]:
        logger.info("Download API resolved video URL for %s", douyin_url)
    else:
        result["error"] = "Download API returned no usable video URL"
        logger.warning("Download API returned no video URL for %s", douyin_url)

    return result


async def download_and_extract_frames(
    douyin_url: str,
    output_dir: str,
    metadata: dict | None = None,
) -> tuple[str | None, list[str], dict]:
    """
    Download the video from Download API and extract keyframes.

    Returns (video_path, frame_paths, enriched_metadata).
    """
    from app.core.video_downloader import download_video, extract_keyframes

    enriched: dict = dict(metadata or {})

    video_path = await download_video(douyin_url, output_dir)
    if not video_path:
        enriched["download_status"] = "failed"
        return None, [], enriched

    enriched["download_status"] = "ok"

    # Dynamically calculate frame extraction params based on video duration
    # Target: 1 frame per second, capped at 60 frames to avoid oversized API payload
    from app.core.video_downloader import _get_duration
    duration = await _get_duration(video_path)
    enriched["duration"] = round(duration, 1)

    max_frames = 60
    interval_sec = max(1.0, duration / max_frames) if duration > max_frames else 1.0

    frame_paths = await extract_keyframes(
        video_path, output_dir,
        interval_sec=interval_sec,
        max_frames=max_frames,
    )
    enriched["frame_count"] = len(frame_paths)

    return video_path, frame_paths, enriched


def parse_aweme_id(url: str) -> str | None:
    match = re.search(r"/video/(\d+)", url)
    return match.group(1) if match else None


async def resolve_source(url: str) -> ContentSourceResolution:
    if not validate_douyin_url(url):
        raise ValueError("Only Douyin share links are supported in this MVP")

    headers = {"User-Agent": "Mozilla/5.0"}
    async with httpx.AsyncClient(follow_redirects=True, timeout=30, headers=headers) as client:
        response = await client.get(url)

    final_url = str(response.url)
    aweme_id = parse_aweme_id(final_url)
    metadata = {
        "resolver": "http_redirect",
        "http_status": response.status_code,
        "final_url": final_url,
    }

    direct_video_url: str | None = None
    video_info = await resolve_video_url(url)
    if video_info["video_url"]:
        direct_video_url = video_info["video_url"]
        metadata["video_resolver"] = "download_api"
        metadata["cover_url"] = video_info["cover_url"] or ""
        metadata["video_title"] = video_info["title"] or ""
    elif video_info["error"]:
        logger.info("Video URL resolution skipped or failed: %s", video_info["error"])
        metadata["video_resolver_error"] = video_info["error"]

    return ContentSourceResolution(
        source_type="douyin_link",
        source_url=url,
        final_url=final_url,
        aweme_id=aweme_id,
        direct_video_url=direct_video_url,
        metadata=metadata,
    )


def prepare_media_input(resolved: ContentSourceResolution) -> dict:
    cover_url = resolved.metadata.get("cover_url") or ""

    # When we have actual video content (downloaded + frames extracted):
    # send the cover image to Doubao + enriched text context
    if resolved.video_path and resolved.metadata.get("download_status") == "ok":
        if cover_url:
            return {
                "media_kind": "image_url",
                "media_url": cover_url,
                "is_direct_media": True,
                "source_type": resolved.source_type,
                "aweme_id": resolved.aweme_id,
                "final_url": resolved.final_url,
                "video_title": resolved.metadata.get("video_title") or "",
                "has_full_video": True,
                "frame_count": resolved.metadata.get("frame_count", 0),
                "video_path": resolved.video_path,
                "frame_paths": resolved.frame_paths,
            }
        # No cover, but we have video content — use text-only enrichment
        return {
            "media_kind": "douyin_share_url",
            "media_url": resolved.source_url,
            "is_direct_media": False,
            "source_type": resolved.source_type,
            "aweme_id": resolved.aweme_id,
            "final_url": resolved.final_url,
            "has_full_video": True,
            "frame_count": resolved.metadata.get("frame_count", 0),
        }

    # Cover-only fallback (no video download)
    if resolved.direct_video_url and cover_url:
        return {
            "media_kind": "image_url",
            "media_url": cover_url,
            "is_direct_media": True,
            "source_type": resolved.source_type,
            "aweme_id": resolved.aweme_id,
            "final_url": resolved.final_url,
            "video_title": resolved.metadata.get("video_title") or "",
        }

    media_url = resolved.direct_video_url or resolved.source_url or resolved.final_url
    if not media_url:
        raise ValueError("Unable to prepare media input from the provided source")

    return {
        "media_kind": "video_url" if resolved.direct_video_url else "douyin_share_url",
        "media_url": media_url,
        "is_direct_media": resolved.direct_video_url is not None,
        "source_type": resolved.source_type,
        "aweme_id": resolved.aweme_id,
        "final_url": resolved.final_url,
    }
