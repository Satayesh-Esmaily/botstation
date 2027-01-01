from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.db.models import User
from app.db.models.user import normalize_email


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    """The user if the email and password are right and the account is active, otherwise None.

    The caller cannot tell why it failed, and neither can the person who tried: an unknown email,
    a wrong password and a disabled account all look the same, also in how long they take.
    """
    user = (await db.execute(select(User).where(User.email == normalize_email(email)))).scalar_one_or_none()

    # Always check a password hash, even when there is no such user.
    password_is_right = await verify_password(
        password, user.password_hash if user else DUMMY_PASSWORD_HASH
    )
    if user is None or not password_is_right or not user.is_active:
        return None

    # The plain password is at hand right now, so this is the moment to upgrade an old hash.
    if password_needs_rehash(user.password_hash):
        user.password_hash = await hash_password(password)
        await db.commit()
    return user