from pydantic_settings import BaseSettings
from pathlib import Path

# Project root (backend/../)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    # Database
    database_url: str = f"sqlite+aiosqlite:///{DATA_DIR / 'app.db'}"

    # Claude API
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"
    anthropic_max_tokens: int = 4096

    # ADB
    adb_path: str = "adb"

    # Task defaults
    default_max_steps: int = 50
    step_delay_ms: int = 800

    # Data
    data_dir: str = str(DATA_DIR)
    screenshots_dir: str = str(DATA_DIR / "screenshots")
    exports_dir: str = str(DATA_DIR / "exports")

    # Server
    host: str = "0.0.0.0"
    port: int = 8000


settings = Settings()
