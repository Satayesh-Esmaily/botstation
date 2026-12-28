from sqlalchemy import Column, ForeignKey, Integer, MetaData, String, Table, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.db.base import NAMING_CONVENTION, Base


def test_base_uses_the_naming_convention():
    assert Base.metadata.naming_convention == NAMING_CONVENTION


def test_the_convention_produces_predictable_constraint_names():
    # A throwaway MetaData with the same convention, so Base.metadata is not polluted.
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    users = Table(
        "users",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("email", String(255)),
        UniqueConstraint("email"),
    )
    bots = Table(
        "bots",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("owner_id", ForeignKey("users.id")),
        Column("name", String(100)),
        UniqueConstraint("owner_id", "name"),
    )

    users_sql = str(CreateTable(users).compile(dialect=postgresql.dialect()))
    bots_sql = str(CreateTable(bots).compile(dialect=postgresql.dialect()))

    assert "CONSTRAINT pk_users PRIMARY KEY (id)" in users_sql
    assert "CONSTRAINT uq_users_email UNIQUE (email)" in users_sql
    assert "CONSTRAINT fk_bots_owner_id_users FOREIGN KEY(owner_id) REFERENCES users (id)" in bots_sql
    # a constraint over several columns names all of them
    assert "CONSTRAINT uq_bots_owner_id_name UNIQUE (owner_id, name)" in bots_sql