import pytest
from pydantic import ValidationError

from app.core.config import ConfigurationError, Settings, format_validation_error, get_settings

SECRET_KEYS = [
    "BOTSTATION_SECRET_KEY",
    "BOTSTATION_ENCRYPTION_KEY",
    "POSTGRES_PASSWORD",
    "REDIS_PASSWORD",
]


def load(**overrides) -> Settings:
    """Settings built only from the environment (never from the developer's .env files)."""
    return Settings(_env_file=None, **overrides)


def test_database_url_is_built_from_parts_and_encodes_special_characters(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "bot")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss:w/rd")
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_DB", "stationdb")

    assert load().database_url == "postgresql+psycopg://bot:p%40ss%3Aw%2Frd@db:5433/stationdb"


def test_redis_url_is_built_from_parts(monkeypatch):
    monkeypatch.setenv("REDIS_PASSWORD", "p@ss")
    monkeypatch.setenv("REDIS_HOST", "cache")
    monkeypatch.setenv("REDIS_PORT", "6380")

    assert load().redis_url == "redis://:p%40ss@cache:6380/0"


def test_botstation_prefix_also_works_for_shared_variables(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD")
    monkeypatch.setenv("BOTSTATION_POSTGRES_PASSWORD", "prefixed-password")

    assert load().postgres_password.get_secret_value() == "prefixed-password"


def test_secrets_do_not_appear_in_repr():
    text = repr(load())

    assert "test-postgres-password" not in text
    assert "test-redis-password" not in text
    assert "test-secret-key" not in text


def test_placeholder_values_are_rejected(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "change-me")

    with pytest.raises(ValidationError) as error:
        load()

    message = format_validation_error(error.value)
    assert "POSTGRES_PASSWORD" in message
    assert "placeholder" in message


def test_short_secret_key_is_rejected(monkeypatch):
    monkeypatch.setenv("BOTSTATION_SECRET_KEY", "too-short")

    with pytest.raises(ValidationError) as error:
        load()

    assert "at least 32 characters" in format_validation_error(error.value)


def test_invalid_encryption_key_is_rejected(monkeypatch):
    monkeypatch.setenv("BOTSTATION_ENCRYPTION_KEY", "not-a-valid-key")

    with pytest.raises(ValidationError) as error:
        load()

    assert "BOTSTATION_ENCRYPTION_KEY" in format_validation_error(error.value)


def test_missing_secrets_are_listed_by_variable_name_without_values(monkeypatch):
    for name in SECRET_KEYS:
        monkeypatch.delenv(name)

    with pytest.raises(ValidationError) as error:
        load()

    message = format_validation_error(error.value)
    for name in SECRET_KEYS:
        assert name in message
    assert "docs/configuration.md" in message


def test_get_settings_raises_a_readable_error(monkeypatch):
    monkeypatch.setattr("app.core.config.ENV_FILES", ())
    monkeypatch.delenv("BOTSTATION_SECRET_KEY")
    monkeypatch.setitem(Settings.model_config, "env_file", ())
    get_settings.cache_clear()
    try:
        with pytest.raises(ConfigurationError) as error:
            get_settings()
        assert "BOTSTATION_SECRET_KEY" in str(error.value)
    finally:
        get_settings.cache_clear()


def test_env_files_are_loaded_and_real_environment_wins(monkeypatch, tmp_path):
    for name in SECRET_KEYS:
        monkeypatch.delenv(name)
    infra_file = tmp_path / "infra.env"
    infra_file.write_text("POSTGRES_PASSWORD=from-infra\nREDIS_PASSWORD=from-infra-redis\n", encoding="utf-8")
    backend_file = tmp_path / "backend.env"
    backend_file.write_text(
        "BOTSTATION_SECRET_KEY=from-backend-file-0123456789-0123456789\n"
        "BOTSTATION_ENCRYPTION_KEY=MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=\n"
        "REDIS_PASSWORD=backend-file-wins-over-infra-file\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=(infra_file, backend_file))
    assert settings.postgres_password.get_secret_value() == "from-infra"
    assert settings.redis_password.get_secret_value() == "backend-file-wins-over-infra-file"

    monkeypatch.setenv("POSTGRES_PASSWORD", "from-real-environment")
    settings = Settings(_env_file=(infra_file, backend_file))
    assert settings.postgres_password.get_secret_value() == "from-real-environment"


def test_env_file_saved_with_a_bom_is_read_correctly(monkeypatch, tmp_path):
    monkeypatch.delenv("BOTSTATION_ENVIRONMENT")  # the real environment would win over the file
    env_file = tmp_path / "bom.env"
    env_file.write_bytes(b"\xef\xbb\xbfBOTSTATION_ENVIRONMENT=production\n")

    assert Settings(_env_file=env_file).environment == "production"


def test_docs_are_hidden_in_production(monkeypatch):
    monkeypatch.setenv("BOTSTATION_ENVIRONMENT", "production")

    assert load().docs_enabled is False