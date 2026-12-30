"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AgentBench"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    SECRET_KEY: str = "agentbench-dev-secret-key-change-in-production"

    # Primary PostgreSQL URL; defaults to local SQLite only if overridden or testing
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/agentbench.db"
    SYNC_DATABASE_URL: str = "sqlite:///./data/agentbench.db"

    UPLOAD_DIR: str = "./data/uploads"
    REPORT_DIR: str = "./data/reports"
    MAX_UPLOAD_SIZE_MB: int = 25

    DEFAULT_MAX_TOOL_CALLS: int = 12
    DEFAULT_EXECUTION_TIMEOUT_SECONDS: int = 180
    DEFAULT_REQUEST_TIMEOUT_SECONDS: int = 45
    DEFAULT_MAX_RETRIES: int = 2
    DEFAULT_CONCURRENCY_LIMIT: int = 3

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Optional provider API keys from environment
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def report_path(self) -> Path:
        path = Path(self.REPORT_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
