from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["configure_logger"] = False  # keep pytest's log capture intact
    return config


@pytest.fixture()
def migrated_database(database):
    """The test database with every migration applied. It is emptied again afterwards."""
    config = alembic_config()
    command.upgrade(config, "head")
    try:
        yield config
    finally:
        command.downgrade(config, "base")


def test_there_is_exactly_one_migration_head():
    # Two heads mean two branches of history, usually after merging work from two places.
    heads = ScriptDirectory.from_config(alembic_config()).get_heads()

    assert len(heads) == 1


def test_migrations_can_be_applied_and_reverted(database):
    config = alembic_config()

    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")  # it must also work again from scratch
    command.downgrade(config, "base")


def test_migrations_match_the_models(migrated_database):
    # Fails if a model was changed without generating a migration (and the other way around).
    command.check(migrated_database)