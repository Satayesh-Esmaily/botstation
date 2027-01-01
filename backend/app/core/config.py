"""Application settings.

Where values come from (later sources win):
    1. defaults in this file
    2. infra/.env       Docker Compose variables shared with the backend (POSTGRES_*, REDIS_*)
    3. backend/.env     backend-only settings (BOTSTATION_*)
    4. real environment variables (this is how production containers are configured)

Variables that Docker Compose also needs keep their plain names (POSTGRES_PASSWORD, ...).
Everything else uses the BOTSTATION_ prefix. List values use JSON, for example:
    BOTSTATION_CORS_ORIGINS=["https://app.example.com"]
"""
import base64
import binascii
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from pydantic import AliasChoices, Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent
ENV_FILES = (PROJECT_DIR / "infra" / ".env", BACKEND_DIR / ".env")

ENV_PREFIX = "BOTSTATION_"
PLACEHOLDER_PREFIX = "change-me"  # the value used in the .env.example files


def _shared(name: str) -> AliasChoices:
    """A variable shared with Docker Compose: plain name, or the BOTSTATION_ form."""
    return AliasChoices(name, f"{ENV_PREFIX}{name}")


class ConfigurationError(RuntimeError):
    """The application cannot start because its configuration is missing or invalid."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=ENV_FILES,
        env_file_encoding="utf-8-sig",  # also accepts files saved with a BOM (Windows Notepad)
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "BotStation"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"

    # Browser origins allowed to call the API (CORS). In production the dashboard and the
    # API share one origin behind Nginx, so this list can stay empty there.
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Login sessions (see docs/decisions.md). A session ends after this much inactivity, and in
    # any case after the absolute lifetime.
    session_idle_timeout_hours: int = Field(24, ge=1)
    session_lifetime_days: int = Field(14, ge=1)

    # Public sign-up. Closed by default: accounts are created by an administrator until the
    # platform can safely run code from strangers (see docs/decisions.md).
    registration_open: bool = False

    # --- Security (no defaults on purpose: the app refuses to start without them) ---
    secret_key: SecretStr  # signs CSRF tokens now, other signed links later. At least 32 characters
    encryption_key: SecretStr  # encrypts bot tokens and variables at rest (phase 4)

    # --- PostgreSQL ---
    postgres_host: str = Field("127.0.0.1", validation_alias=_shared("POSTGRES_HOST"))
    postgres_port: int = Field(5432, validation_alias=_shared("POSTGRES_PORT"))
    postgres_user: str = Field("botstation", validation_alias=_shared("POSTGRES_USER"))
    postgres_password: SecretStr = Field(validation_alias=_shared("POSTGRES_PASSWORD"))
    postgres_db: str = Field("botstation", validation_alias=_shared("POSTGRES_DB"))

    # --- Redis ---
    redis_host: str = Field("127.0.0.1", validation_alias=_shared("REDIS_HOST"))
    redis_port: int = Field(6379, validation_alias=_shared("REDIS_PORT"))
    redis_password: SecretStr = Field(validation_alias=_shared("REDIS_PASSWORD"))

    @model_validator(mode="after")
    def _check_secrets(self) -> "Settings":
        problems: list[str] = []

        for name in ("secret_key", "encryption_key", "postgres_password", "redis_password"):
            if getattr(self, name).get_secret_value().lower().startswith(PLACEHOLDER_PREFIX):
                problems.append(f"{env_name(name)} still has the placeholder value from .env.example")

        if len(self.secret_key.get_secret_value()) < 32:
            problems.append(f"{env_name('secret_key')} must be at least 32 characters long")

        try:
            raw = base64.urlsafe_b64decode(self.encryption_key.get_secret_value().encode())
            valid_key = len(raw) == 32
        except (binascii.Error, ValueError):
            valid_key = False
        if not valid_key:
            problems.append(
                f"{env_name('encryption_key')} must be a URL-safe base64 string of 32 bytes"
            )

        if problems:
            raise ValueError("; ".join(problems))
        return self

    @property
    def cookie_secure(self) -> bool:
        """Browsers only send "Secure" cookies over HTTPS. Production always uses HTTPS."""
        return self.environment == "production"

    @property
    def docs_enabled(self) -> bool:
        """The interactive API docs are hidden in production."""
        return self.environment != "production"

    # The two URLs below contain passwords. Use them to connect, never log them.
    @property
    def database_url(self) -> str:
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password.get_secret_value(), safe="")
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        password = quote(self.redis_password.get_secret_value(), safe="")
        return f"redis://:{password}@{self.redis_host}:{self.redis_port}/0"


def env_name(field_name: str) -> str:
    """The environment variable that sets a field, for readable error messages."""
    alias = Settings.model_fields[field_name].validation_alias
    if isinstance(alias, AliasChoices):
        return str(alias.choices[0])
    return f"{ENV_PREFIX}{field_name.upper()}"


def format_validation_error(error: ValidationError) -> str:
    """Turns a validation error into a short message. It never prints the values."""
    lines = []
    for item in error.errors():
        message = str(item["msg"]).removeprefix("Value error, ")
        if item["loc"]:
            field = str(item["loc"][0])
            label = env_name(field) if field in Settings.model_fields else field
            lines.append(f"  - {label}: {message}")
        else:  # problems found by the cross-field checks already name their variable
            lines.append(f"  - {message}")
    return (
        "BotStation cannot start because its configuration is invalid:\n"
        + "\n".join(lines)
        + "\nSee docs/configuration.md for how to set these values."
    )


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        raise ConfigurationError(format_validation_error(error)) from None