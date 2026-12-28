import pytest
from alembic import command
from alembic.script import ScriptDirectory


@pytest.fixture()
def migrated_database(migration_database_env, alembic_config):
    """The migration test database with every migration applied. Emptied again afterwards."""
    command.upgrade(alembic_config, "head")
    try:
        yield alembic_config
    finally:
        command.downgrade(alembic_config, "base")


def test_there_is_exactly_one_migration_head(alembic_config):
    # Two heads mean two branches of history, usually after merging work from two places.
    heads = ScriptDirectory.from_config(alembic_config).get_heads()

    assert len(heads) == 1


def test_migrations_can_be_applied_and_reverted(migration_database_env, alembic_config):
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")  # it must also work again from scratch
    command.downgrade(alembic_config, "base")


def test_migrations_match_the_models(migrated_database):
    # Fails if a model was changed without generating a migration (and the other way around).
    command.check(migrated_database)