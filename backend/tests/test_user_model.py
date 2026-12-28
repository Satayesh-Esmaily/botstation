import asyncio
import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.db.models import User, UserRole
from app.db.models.user import normalize_email


def make_user(**overrides) -> User:
    values = {"email": "ann@example.com", "password_hash": "not-a-real-hash"}
    values.update(overrides)
    return User(**values)


# --- no database needed ---

def test_normalize_email_trims_and_lowercases():
    assert normalize_email("  Ann@Example.COM ") == "ann@example.com"


def test_email_is_normalized_when_it_is_assigned():
    assert make_user(email=" Bob@Example.com ").email == "bob@example.com"


def test_repr_never_contains_the_password_hash():
    assert "super-secret-hash" not in repr(make_user(password_hash="super-secret-hash"))


# --- with the real database ---

@pytest.mark.anyio
async def test_a_new_user_gets_sensible_defaults(db_session):
    user = make_user()
    db_session.add(user)
    await db_session.commit()

    assert isinstance(user.id, uuid.UUID)
    assert user.role is UserRole.USER
    assert user.is_active is True
    assert user.created_at.tzinfo is not None
    assert user.updated_at.tzinfo is not None


@pytest.mark.anyio
async def test_a_user_can_be_loaded_back_with_its_role_as_an_enum(db_session):
    db_session.add(make_user(email="admin@example.com", role=UserRole.ADMIN))
    await db_session.commit()
    db_session.expunge_all()  # forget the object, so the next query really reads the database

    found = (await db_session.execute(select(User).where(User.email == "admin@example.com"))).scalar_one()

    assert found.role is UserRole.ADMIN


@pytest.mark.anyio
async def test_a_duplicate_email_is_rejected_even_when_written_differently(db_session):
    db_session.add(make_user(email="ann@example.com"))
    await db_session.commit()

    db_session.add(make_user(email="  ANN@Example.com "))
    with pytest.raises(IntegrityError) as error:
        await db_session.commit()

    assert "uq_users_email" in str(error.value)


@pytest.mark.anyio
async def test_the_database_itself_rejects_a_mixed_case_email(db_session):
    # Plain SQL skips the model's normalization, so only the CHECK constraint can stop this.
    with pytest.raises(IntegrityError) as error:
        await db_session.execute(
            text("INSERT INTO users (email, password_hash) VALUES ('Ann@Example.com', 'x')")
        )

    assert "ck_users_email_lowercase" in str(error.value)


@pytest.mark.anyio
async def test_the_database_itself_rejects_an_unknown_role(db_session):
    with pytest.raises(IntegrityError) as error:
        await db_session.execute(
            text("INSERT INTO users (email, password_hash, role) VALUES ('a@example.com', 'x', 'root')")
        )

    assert "ck_users_role_valid" in str(error.value)


@pytest.mark.anyio
async def test_updated_at_changes_when_a_user_is_updated(session_factory):
    # This test needs real commits (now() is the start time of a transaction), so it cleans up itself.
    async with session_factory() as session:
        user = make_user(email="timestamps@example.com")
        session.add(user)
        await session.commit()
        try:
            first = user.updated_at
            await asyncio.sleep(0.05)
            user.is_active = False
            await session.commit()

            assert user.updated_at > first
        finally:
            await session.delete(user)
            await session.commit()