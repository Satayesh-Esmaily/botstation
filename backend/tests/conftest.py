"""Shared test setup.

Everything below the imports runs before the application is imported, so the tests never
depend on a developer's real .env files (real environment variables always win over .env files).

Database safety: tests ALWAYS run against the "botstation_test" database, never against the
development database. The PostgreSQL user and password are taken from infra/.env, so the tests
use the same server that Docker Compose starts.
"""
import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import asyncpg
import pytest
from dotenv import dotenv_values

TEST_DATABASE = "botstation_test"
DEV_ENV_FILE = Path(__file__).resolve().parents[2] / "infra" / ".env"
_dev_env = dotenv_values(DEV_ENV_FILE)


def _database_setting(name: str, default: str) -> str:
    """The real environment first, then infra/.env, then a harmless default."""
    return os.environ.get(name) or _dev_env.get(name) or default


_password = _database_setting("POSTGRES_PASSWORD", "test-postgres-password")
if _password.lower().startswith("change-me"):  # the .env.example placeholder was never replaced
    _password = "test-postgres-password"

os.environ["BOTSTATION_ENVIRONMENT"] = "test"
os.environ["BOTSTATION_SECRET_KEY"] = "test-secret-key-0123456789-0123456789-abcdef"
os.environ["BOTSTATION_ENCRYPTION_KEY"] = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
os.environ["POSTGRES_HOST"] = _database_setting("POSTGRES_HOST", "127.0.0.1")
os.environ["POSTGRES_PORT"] = _database_setting("POSTGRES_PORT", "5432")
os.environ["POSTGRES_USER"] = _database_setting("POSTGRES_USER", "botstation")
os.environ["POSTGRES_PASSWORD"] = _password
os.environ["POSTGRES_DB"] = TEST_DATABASE
os.environ["REDIS_PASSWORD"] = "test-redis-password"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.db.session import create_engine, create_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client() -> Iterator[TestClient]:
    # The "with" block runs the application's startup and shutdown code.
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture()
def anyio_backend() -> str:
    return "asyncio"


async def _create_test_database_if_missing(settings: Settings) -> None:
    assert settings.postgres_db == TEST_DATABASE, "refusing to touch any database but the test one"
    connection = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database="postgres",
        timeout=5,
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", settings.postgres_db
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{settings.postgres_db}"')
    finally:
        await connection.close()


@pytest.fixture(scope="session")
def database() -> None:
    """Makes sure the test database exists.

    If PostgreSQL is not running, the tests that need it are skipped. If it runs but refuses the
    password, the tests fail on purpose: that is a configuration mistake, not a missing service.
    """
    try:
        asyncio.run(_create_test_database_if_missing(Settings(_env_file=None)))
    except (OSError, TimeoutError) as error:
        pytest.skip(
            f"PostgreSQL is not reachable ({type(error).__name__}). "
            "Start it with 'docker compose up -d' inside infra/."
        )


@pytest.fixture()
async def session_factory(database) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(Settings(_env_file=None).database_url)
    try:
        yield create_session_factory(engine)
    finally:
        await engine.dispose()