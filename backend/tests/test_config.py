from app.config import Settings


def test_settings_support_openai_compatible_ai_provider_config(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai_compatible")
    monkeypatch.setenv("AI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("AI_API_KEY", "test-key")
    monkeypatch.setenv("AI_MODEL", "model-a")

    settings = Settings(_env_file=None)

    assert settings.ai_provider == "openai_compatible"
    assert settings.ai_base_url == "https://example.test/v1"
    assert settings.ai_api_key == "test-key"
    assert settings.ai_model == "model-a"
