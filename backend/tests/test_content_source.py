from app.core.content_source import ContentSourceResolution, parse_aweme_id, prepare_media_input, validate_douyin_url


def test_validate_douyin_url_accepts_short_share_url():
    assert validate_douyin_url("https://v.douyin.com/abc123/")


def test_validate_douyin_url_rejects_other_hosts():
    assert validate_douyin_url("https://example.com/video/1") is False


def test_parse_aweme_id_extracts_numeric_id_from_final_video_url():
    assert parse_aweme_id("https://www.douyin.com/video/7645957278322986266") == "7645957278322986266"


def test_prepare_media_input_prefers_direct_video_url():
    resolved = ContentSourceResolution(
        source_type="douyin_link",
        source_url="https://v.douyin.com/abc123/",
        final_url="https://www.douyin.com/video/7645957278322986266",
        aweme_id="7645957278322986266",
        direct_video_url="https://media.example.com/video.mp4",
        metadata={"resolver": "test"},
    )

    media_input = prepare_media_input(resolved)

    assert media_input["media_url"] == "https://media.example.com/video.mp4"
    assert media_input["media_kind"] == "video_url"
    assert media_input["is_direct_media"] is True


def test_prepare_media_input_prefers_original_share_link_when_direct_video_missing():
    resolved = ContentSourceResolution(
        source_type="douyin_link",
        source_url="https://v.douyin.com/abc123/",
        final_url="https://www.douyin.com/video/7645957278322986266",
        aweme_id="7645957278322986266",
        direct_video_url=None,
        metadata={"resolver": "test"},
    )

    media_input = prepare_media_input(resolved)

    assert media_input["media_url"] == "https://v.douyin.com/abc123/"
    assert media_input["is_direct_media"] is False
    assert media_input["media_kind"] == "douyin_share_url"
