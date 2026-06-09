from pydantic_settings import BaseSettings
from pathlib import Path

# Project root (backend/../)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PROMPTS_DIR = PROJECT_ROOT / "backend" / "app" / "prompts"


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    # Database
    database_url: str = f"sqlite+aiosqlite:///{DATA_DIR / 'app.db'}"

    # AI provider (default: OpenAI-compatible chat completions)
    ai_provider: str = "openai_compatible"
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_max_tokens: int = 4096

    # Legacy Anthropic API settings
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"
    anthropic_max_tokens: int = 4096

    # Understanding pipeline AI provider (separate from UI automation)
    understanding_ai_provider: str = "doubao"
    understanding_ai_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    understanding_ai_api_key: str = ""
    understanding_ai_model: str = ""
    understanding_ai_max_tokens: int = 8192
    understanding_ai_enable_web_search: bool = True
    understanding_ai_search_sources: str = "douyin"
    understanding_ai_max_tool_calls: int = 5

    # ADB
    adb_path: str = "adb"

    # Task defaults
    default_max_steps: int = 50
    step_delay_ms: int = 800
    human_reaction_enabled: bool = True
    human_reaction_min_ms: int = 1200
    human_reaction_max_ms: int = 2800

    # Data
    data_dir: str = str(DATA_DIR)
    screenshots_dir: str = str(DATA_DIR / "screenshots")
    exports_dir: str = str(DATA_DIR / "exports")
    content_tasks_dir: str = str(DATA_DIR / "content_tasks")
    prompts_dir: str = str(PROMPTS_DIR)
    max_screenshots_per_dir: int = 50

    # Douyin video download API (Evil0ctal/Douyin_TikTok_Download_API)
    douyin_download_api_base: str = ""
    douyin_download_timeout: int = 30

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    # Long-running daemon settings
    report_output_dir: str = ""
    content_task_retention: int = 20
    rules_dir: str = str(DATA_DIR / "rules")



settings = Settings()
