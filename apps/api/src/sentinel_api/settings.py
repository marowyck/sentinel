"""Configuration from environment variables. See .env.example."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTINEL_", extra="ignore")

    database_url: str = "postgresql+psycopg://sentinel:sentinel@localhost:5432/sentinel"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: SecretStr = Field(min_length=32)
    public_url: str = "http://localhost:3000"
    data_dir: Path = Path("/data")
    allow_registration: bool = True
    proxies_in_front: int = 0  # reverse proxies between visitors and the web container
    session_days: int = 14

    max_upload_bytes: int = 100 * 1024 * 1024
    max_extracted_bytes: int = 500 * 1024 * 1024
    max_archive_files: int = 50_000
    max_compression_ratio: int = 200
    clone_timeout_seconds: int = 300
    analysis_timeout_seconds: int = 1800

    github_client_id: str = ""
    github_client_secret: SecretStr = SecretStr("")

    ai_max_input_tokens: int = 24_000
    ai_compatible_base_url: str = ""  # set by the operator, never by users

    @property
    def secure_cookies(self) -> bool:
        return self.public_url.startswith("https://")

    @property
    def github_enabled(self) -> bool:
        return bool(self.github_client_id and self.github_client_secret.get_secret_value())

    @model_validator(mode="after")
    def _refuse_example_secret(self) -> Settings:
        if self.secret_key.get_secret_value().startswith("change-me"):
            raise ValueError("SENTINEL_SECRET_KEY still has the example value")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
