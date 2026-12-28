import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, InvalidRequestError
from sqlalchemy.orm import selectinload

from app.db.models import Bot, BotStatus, User


def make_user(email: str = "ann@example.com") -> User:
    return User(email=email, password_hash="not-a-real-hash")


async def add_user(session, email: str = "ann@example.com") -> User:
    user = make_user(email)
    session.add(user)
    await session.commit()
    return user


# --- no database needed ---

def test_bot_statuses_are_the_agreed_lifecycle_states():
    # The worker manager and the dashboard rely on exactly these names.
    assert [status.value for status in BotStatus] == [
        "stopped", "queued", "starting", "running", "stopping", "failed",
    ]


def test_the_bot_name_is_trimmed():
    assert Bot(name="  Helper  ", owner_id=uuid.uuid4()).name == "Helper"


# --- with the real database ---

@pytest.mark.anyio
async def test_a_new_bot_starts_stopped(db_session):
    owner = await add_user(db_session)
    bot = Bot(owner_id=owner.id, name="Helper")
    db_session.add(bot)
    await db_session.commit()

    assert isinstance(bot.id, uuid.UUID)
    assert bot.status is BotStatus.STOPPED
    assert bot.owner_id == owner.id
    assert bot.created_at.tzinfo is not None


@pytest.mark.anyio
async def test_two_users_can_use_the_same_bot_name(db_session):
    ann = await add_user(db_session, "ann@example.com")
    bob = await add_user(db_session, "bob@example.com")

    db_session.add_all([Bot(owner_id=ann.id, name="Helper"), Bot(owner_id=bob.id, name="Helper")])
    await db_session.commit()  # no error: the name only has to be unique per owner


@pytest.mark.anyio
async def test_one_user_cannot_use_a_bot_name_twice(db_session):
    ann = await add_user(db_session)
    db_session.add(Bot(owner_id=ann.id, name="Helper"))
    await db_session.commit()

    db_session.add(Bot(owner_id=ann.id, name="  Helper "))  # spaces are trimmed, so it is the same name
    with pytest.raises(IntegrityError) as error:
        await db_session.commit()

    assert "uq_bots_owner_id_name" in str(error.value)


@pytest.mark.anyio
async def test_a_bot_needs_an_existing_owner(db_session):
    db_session.add(Bot(owner_id=uuid.uuid4(), name="Orphan"))

    with pytest.raises(IntegrityError) as error:
        await db_session.commit()

    assert "fk_bots_owner_id_users" in str(error.value)


@pytest.mark.anyio
async def test_the_database_itself_rejects_an_unknown_status(db_session):
    owner = await add_user(db_session)

    with pytest.raises(IntegrityError) as error:
        await db_session.execute(
            text("INSERT INTO bots (owner_id, name, status) VALUES (:owner, 'x', 'exploded')"),
            {"owner": owner.id},
        )

    assert "ck_bots_status_valid" in str(error.value)


@pytest.mark.anyio
async def test_the_database_itself_rejects_an_empty_name(db_session):
    owner = await add_user(db_session)

    with pytest.raises(IntegrityError) as error:
        await db_session.execute(
            text("INSERT INTO bots (owner_id, name) VALUES (:owner, '   ')"), {"owner": owner.id}
        )

    assert "ck_bots_name_not_empty" in str(error.value)


@pytest.mark.anyio
async def test_deleting_a_user_deletes_the_bots_of_that_user_only(db_session):
    ann = await add_user(db_session, "ann@example.com")
    bob = await add_user(db_session, "bob@example.com")
    db_session.add_all([Bot(owner_id=ann.id, name="A1"), Bot(owner_id=ann.id, name="A2"), Bot(owner_id=bob.id, name="B1")])
    await db_session.commit()

    await db_session.delete(ann)
    await db_session.commit()

    names = (await db_session.execute(select(Bot.name))).scalars().all()
    assert names == ["B1"]


@pytest.mark.anyio
async def test_the_database_cascades_even_without_the_orm(db_session):
    ann = await add_user(db_session)
    db_session.add(Bot(owner_id=ann.id, name="A1"))
    await db_session.commit()

    await db_session.execute(text("DELETE FROM users WHERE id = :id"), {"id": ann.id})

    assert (await db_session.execute(select(func.count()).select_from(Bot))).scalar_one() == 0


@pytest.mark.anyio
async def test_relationships_must_be_loaded_explicitly(db_session):
    ann = await add_user(db_session)
    db_session.add(Bot(owner_id=ann.id, name="Helper"))
    await db_session.commit()
    db_session.expunge_all()
    ann = (await db_session.execute(select(User))).scalar_one()

    with pytest.raises(InvalidRequestError):  # lazy="raise": no hidden query
        ann.bots

    loaded = (
        await db_session.execute(select(User).options(selectinload(User.bots)))
    ).scalar_one()
    assert [bot.name for bot in loaded.bots] == ["Helper"]


@pytest.mark.anyio
async def test_asking_for_the_bots_of_one_owner_returns_only_those(db_session):
    ann = await add_user(db_session, "ann@example.com")
    bob = await add_user(db_session, "bob@example.com")
    db_session.add_all([Bot(owner_id=ann.id, name="A1"), Bot(owner_id=bob.id, name="B1")])
    await db_session.commit()

    mine = (await db_session.execute(select(Bot).where(Bot.owner_id == ann.id))).scalars().all()

    assert [bot.name for bot in mine] == ["A1"]