"""The declarative base that every database model inherits from."""
from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Fixed names for constraints and indexes. Without a convention the database invents names,
# which makes migrations hard to write ("drop which constraint?") and differ between machines.
# "column_0_N_name" joins the names of ALL columns of the constraint, so a unique constraint on
# (owner_id, name) is called uq_bots_owner_id_name. For a single column the result is unchanged.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    # Values that the database creates (ids, timestamps) are fetched in the same INSERT or UPDATE
    # statement with RETURNING. Without this, reading them afterwards would trigger a hidden
    # query, which is not allowed in async code (MissingGreenlet).
    __mapper_args__ = {"eager_defaults": True}