from __future__ import annotations

from dataclasses import dataclass, field
import re
from urllib.parse import urlparse

import httpx


DOUYIN_HOSTS = {"v.douyin.com", "www.douyin.com", "douyin.com"}


@dataclass
class ContentSourceResolution:
    source_type: str
    source_url: str
    final_url: str | None = None
    aweme_id: str | None = None
    direct_video_url: str | None = None
    metadata: dict = field(default_factory=dict)


def validate_douyin_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and parsed.netloc in DOUYIN_HOSTS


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
    return ContentSourceResolution(
        source_type="douyin_link",
        source_url=url,
        final_url=final_url,
        aweme_id=aweme_id,
        direct_video_url=None,
        metadata=metadata,
    )


def prepare_media_input(resolved: ContentSourceResolution) -> dict:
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
