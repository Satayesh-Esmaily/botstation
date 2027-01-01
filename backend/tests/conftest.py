"""Shared test setup.

Everything below the imports runs before the application is imported, so the tests never
depend on a developer's real .env files (real environment variables always win over .env files).

Database safety: tests NEVER touch the development database. They use two separate databases
on the same PostgreSQL server (user and password come from infra/.env):

- botstation_test             models and API tests. The schema is created by the real migrations.
- botstation_test_migrations  the migration tests, which apply and revert migrations repeatedly.
"""
import asyncio
import os
import uuid                                                  # new
from collections.abc import AsyncIterator, Callable, Iterator  # Callable is new
from pathlib import Path

import asyncpg
import pytest
from alembic import command
from argon2 import PasswordHasher                            # new
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import text  

TEST_DATABASE = "botstation_test"
MIGRATION_TEST_DATABASE = "botstation_test_migrations"
BACKEND_DIR = Path(__file__).resolve().parents[1]
DEV_ENV_FILE = BACKEND_DIR.parent / "infra" / ".env"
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

from app.db.models import User, UserRole  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker  # noqa: E402

from app.core.config import Settings, get_settings  # noqa: E402
from app.db.session import create_engine, create_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402


def make_alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["configure_logger"] = False  # keep pytest's log capture intact
    return config


@pytest.fixture()
def alembic_config() -> Config:
    return make_alembic_config()


@pytest.fixture()
def client() -> Iterator[TestClient]:
    # The "with" block runs the application's startup and shutdown code.
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture()
def anyio_backend() -> str:
    return "asyncio"


async def _create_database_if_missing(settings: Settings, name: str) -> None:
    assert name.startswith("botstation_test"), "refusing to touch any database but the test ones"
    connection = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database="postgres",
        timeout=5,
    )
    try:
        exists = await connection.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name)
        if not exists:
            await connection.execute(f'CREATE DATABASE "{name}"')
    finally:
        await connection.close()


def _ensure_database(name: str) -> None:
    """If PostgreSQL is not running, the tests that need it are skipped. If it runs but refuses
    the password, the tests fail on purpose: that is a configuration mistake, not a missing service."""
    try:
        asyncio.run(_create_database_if_missing(Settings(_env_file=None), name))
    except (OSError, TimeoutError) as error:
        pytest.skip(
            f"PostgreSQL is not reachable ({type(error).__name__}). "
            "Start it with 'docker compose up -d' inside infra/."
        )


@pytest.fixture(scope="session")
def database() -> None:
    _ensure_database(TEST_DATABASE)


@pytest.fixture(scope="session")
def migration_database() -> None:
    _ensure_database(MIGRATION_TEST_DATABASE)


@pytest.fixture()
def migration_database_env(monkeypatch, migration_database) -> Iterator[None]:
    """Points the settings (and with them Alembic) at the separate migration test database."""
    monkeypatch.setenv("POSTGRES_DB", MIGRATION_TEST_DATABASE)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def schema(database) -> Iterator[None]:
    """The real schema, created by the real migrations, once for the whole test run."""
    config = make_alembic_config()
    command.upgrade(config, "head")
    yield
    command.downgrade(config, "base")


@pytest.fixture()
async def session_factory(schema) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Sessions that really commit. Use only when a test needs that, and clean up afterwards."""
    engine = create_engine(Settings(_env_file=None).database_url)
    try:
        yield create_session_factory(engine)
    finally:
        await engine.dispose()


@pytest.fixture()
async def db_session(schema) -> AsyncIterator[AsyncSession]:
    """A session whose work is rolled back at the end of the test.

    The test may call commit(): it only releases a savepoint. The outer transaction is never
    committed, so tests cannot leave data behind or affect each other.
    """
    engine = create_engine(Settings(_env_file=None).database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            session = AsyncSession(
                bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            )
            try:
                yield session
            finally:
                await session.close()
                await transaction.rollback()
    finally:
        await engine.dispose()



async def _truncate_all_tables() -> None:
    engine = create_engine(Settings(_env_file=None).database_url)
    try:
        async with engine.begin() as connection:
            await connection.execute(text("TRUNCATE users CASCADE"))  # bots go with their users
    finally:
        await engine.dispose()


@pytest.fixture()
def clean_database(schema) -> Iterator[None]:
    """For tests that go through the API: the API really commits, so the tables are emptied
    before and after each such test."""
    asyncio.run(_truncate_all_tables())
    yield
    asyncio.run(_truncate_all_tables())


@pytest.fixture()
def registration_open(client) -> Iterator[None]:
    """Opens public registration for one test (it is closed by default)."""
    open_settings = get_settings().model_copy(update={"registration_open": True})
    client.app.dependency_overrides[get_settings] = lambda: open_settings
    yield
    client.app.dependency_overrides.pop(get_settings, None)



TEST_PASSWORD = "correct horse battery"


@pytest.fixture()
def password() -> str:
    return TEST_PASSWORD


@pytest.fixture(scope="session")
def known_password_hash() -> str:
    """One hash of TEST_PASSWORD for the whole run, so creating users in tests stays fast."""
    return PasswordHasher().hash(TEST_PASSWORD)


@pytest.fixture()
def make_user(clean_database, known_password_hash) -> Callable[..., uuid.UUID]:
    """Inserts a user directly into the database. Returns its id."""

    def make(
        email: str = "ann@example.com",
        *,
        is_active: bool = True,
        role: UserRole = UserRole.USER,
        password_hash: str | None = None,
    ) -> uuid.UUID:
        async def insert() -> uuid.UUID:
            engine = create_engine(Settings(_env_file=None).database_url)
            try:
                async with create_session_factory(engine)() as db:
                    user = User(
                        email=email,
                        password_hash=password_hash or known_password_hash,
                        role=role,
                        is_active=is_active,
                    )
                    db.add(user)
                    await db.commit()
                    return user.id
            finally:
                await engine.dispose()

        return asyncio.run(insert())

    return make


@pytest.fixture()
def sql(clean_database) -> Callable[..., list[tuple]]:
    """Runs one SQL statement on the test database and returns the rows (for sync tests)."""

    def run(statement: str, **params) -> list[tuple]:
        async def execute() -> list[tuple]:
            engine = create_engine(Settings(_env_file=None).database_url)
            try:
                async with engine.begin() as connection:
                    result = await connection.execute(text(statement), params)
                    return [tuple(row) for row in result.fetchall()] if result.returns_rows else []
            finally:
                await engine.dispose()

        return asyncio.run(execute())

    return run


@pytest.fixture()
def second_browser(clean_database) -> Iterator[TestClient]:
    """Another visitor with its own cookies. It is a separate instance of the application (with
    its own database connections), so the two share only the database: exactly like two servers
    behind one load balancer."""
    with TestClient(create_app()) as other:
        yield other