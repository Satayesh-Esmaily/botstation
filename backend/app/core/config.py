"""Application settings.

Values can be overridden with environment variables that start with BOTSTATION_,
for example BOTSTATION_ENVIRONMENT=production.
List values use JSON, for example:
    BOTSTATION_CORS_ORIGINS=["https://app.example.com"]

Task 1.6 will add .env file support plus the database, Redis and security settings.
"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BOTSTATION_")

    app_name: str = "BotStation"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"

    # Browser origins allowed to call the API (CORS). In production the dashboard and the
    # API share one origin behind Nginx, so this list can stay empty there.
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def docs_enabled(self) -> bool:
        """The interactive API docs are hidden in production."""
        return self.environment != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()