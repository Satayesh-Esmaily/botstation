from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models.user import User, UserRole, normalize_email


class EmailAlreadyRegistered(Exception):
    """An account with this email exists (emails are compared after normalization)."""


async def create_user(
    session: AsyncSession, *, email: str, password: str, role: UserRole = UserRole.USER
) -> User:
    """Creates and commits a user. Used by the API now and by the admin command line later."""
    email = normalize_email(email)
    # Hash first, check later: a duplicate email takes as long to answer as a new one, and the
    # UNIQUE constraint (not a lookup) decides, so two simultaneous requests cannot both win.
    password_hash = await hash_password(password)

    user = User(email=email, password_hash=password_hash, role=role)
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        if "uq_users_email" in str(error.orig):
            raise EmailAlreadyRegistered(email) from None
        raise
    return user