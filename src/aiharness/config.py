"""12-factor configuration: everything comes from environment variables."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="HARNESS_", env_file=".env", extra="ignore", populate_by_name=True
    )

    suites_dir: str = "suites"
    db_path: str = "data/harness.db"
    default_provider: str = "mock"
    default_model: str = "claude-sonnet-4-5"
    concurrency: int = 4
    max_retries: int = 3
    timeout_s: float = 30.0
    api_token: str | None = None  # if set, /v1/* requires "Authorization: Bearer <token>"
    log_level: str = "INFO"
    anthropic_api_key: str | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
