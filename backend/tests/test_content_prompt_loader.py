from app.core.content_prompt_loader import load_prompt_template, render_understanding_prompt


def test_load_prompt_template_reads_bundled_doubao_prompt():
    text = load_prompt_template("doubao_video_understanding_v3_2")

    assert "豆包视频素材理解阶段通用提示词" in text
    assert "提示词 A：完整视频素材理解报告 V3.2" in text


def test_render_understanding_prompt_includes_runtime_source_context():
    prompt = render_understanding_prompt(
        template_text="BASE TEMPLATE",
        source_url="https://v.douyin.com/example/",
        analysis_range="完整视频",
        extra_instructions="无",
    )

    assert "https://v.douyin.com/example/" in prompt
    assert "完整视频" in prompt
    assert "BASE TEMPLATE" in prompt
