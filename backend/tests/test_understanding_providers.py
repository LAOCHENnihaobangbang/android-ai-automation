import pytest

from app.core.understanding_providers import build_doubao_input_content, build_doubao_payload, raise_doubao_api_error


def test_build_doubao_input_content_supports_direct_video_url():
    content = build_doubao_input_content(
        prompt_text="PROMPT",
        media_input={"media_kind": "video_url", "media_url": "https://media.example.com/video.mp4"},
    )

    assert content[0] == {"type": "input_text", "text": "PROMPT"}
    assert content[1] == {"type": "input_video", "video_url": "https://media.example.com/video.mp4"}


def test_build_doubao_input_content_prefers_share_link_as_text_context():
    content = build_doubao_input_content(
        prompt_text="PROMPT",
        media_input={
            "media_kind": "douyin_share_url",
            "media_url": "https://v.douyin.com/example/",
            "final_url": "https://www.douyin.com/video/123",
        },
    )

    assert content[0] == {"type": "input_text", "text": "PROMPT"}
    assert "https://v.douyin.com/example/" in content[1]["text"]
    assert "https://www.douyin.com/video/123" in content[1]["text"]


def test_build_doubao_payload_enables_web_search_for_share_links():
    payload = build_doubao_payload(
        model="doubao-seed-1-6-250615",
        max_tokens=4096,
        prompt_text="PROMPT",
        media_input={
            "media_kind": "douyin_share_url",
            "media_url": "https://v.douyin.com/example/",
            "final_url": "https://www.douyin.com/video/123",
        },
        enable_web_search=True,
        web_search_sources=["douyin"],
        max_tool_calls=5,
    )

    assert payload["tools"] == [{"type": "web_search", "sources": ["douyin"]}]
    assert payload["max_tool_calls"] == 5


def test_build_doubao_payload_skips_web_search_for_direct_video():
    payload = build_doubao_payload(
        model="doubao-seed-1-6-250615",
        max_tokens=4096,
        prompt_text="PROMPT",
        media_input={
            "media_kind": "video_url",
            "media_url": "https://media.example.com/video.mp4",
        },
        enable_web_search=True,
        web_search_sources=["douyin"],
        max_tool_calls=5,
    )

    assert "tools" not in payload
    assert "max_tool_calls" not in payload


def test_raise_doubao_api_error_surfaces_tool_not_open_cleanly():
    with pytest.raises(RuntimeError, match="web_search tool is not enabled"):
        raise_doubao_api_error(
            {
                "error": {
                    "code": "ToolNotOpen",
                    "message": "Your account has not activated web search.",
                }
            },
            status_code=404,
        )
