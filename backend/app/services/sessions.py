"""Login sessions: create, look up, end."""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import Settings
from app.db.models import User, UserSession

SESSION_COOKIE_NAME = "botstation_session"
# last_seen_at is written at most this often, not on every request.
TOUCH_INTERVAL = timedelta(minutes=5)


@dataclass(frozen=True)
class AuthenticatedSession:
    session: UserSession
    user: User


def new_session_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits from the operating system's random source


def hash_session_token(token: str) -> str:
    # A plain SHA-256 is enough: the token is 256 random bits, so there is nothing to brute-force.
    return hashlib.sha256(token.encode()).hexdigest()


async def create_session(db: AsyncSession, user: User, settings: Settings) -> tuple[str, UserSession]:
    """Starts a session. Returns the token for the cookie (it is stored only as a hash)."""
    token = new_session_token()
    row = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(token),
        expires_at=func.now() + timedelta(days=settings.session_lifetime_days),
    )
    db.add(row)
    # Tidy up: this user's sessions that ended long ago are no longer needed.
    await db.execute(
        delete(UserSession).where(
            UserSession.user_id == user.id,
            or_(
                UserSession.expires_at < func.now() - timedelta(days=1),
                and_(UserSession.revoked_at.is_not(None), UserSession.revoked_at < func.now() - timedelta(days=1)),
            ),
        )
    )
    await db.commit()
    return token, row


async def authenticate(db: AsyncSession, token: str, settings: Settings) -> AuthenticatedSession | None:
    """The session and user behind a cookie value, or None if it is unknown, ended or expired."""
    statement = (
        select(UserSession)
        .options(joinedload(UserSession.user))
        .where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > func.now(),
            UserSession.last_seen_at > func.now() - timedelta(hours=settings.session_idle_timeout_hours),
        )
    )
    row = (await db.execute(statement)).scalar_one_or_none()
    # Checked on every request, so disabling an account ends its access at once.
    if row is None or not row.user.is_active:
        return None

    if datetime.now(UTC) - row.last_seen_at > TOUCH_INTERVAL:
        await db.execute(update(UserSession).where(UserSession.id == row.id).values(last_seen_at=func.now()))
        await db.commit()
    return AuthenticatedSession(session=row, user=row.user)


async def revoke_session(db: AsyncSession, session_id) -> None:
    await db.execute(
        update(UserSession)
        .where(UserSession.id == session_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    await db.commit()


async def revoke_session_by_token(db: AsyncSession, token: str) -> None:
    await db.execute(
        update(UserSession)
        .where(UserSession.token_hash == hash_session_token(token), UserSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    await db.commit()


async def revoke_all_sessions(db: AsyncSession, user_id) -> None:
    """Logs a user out everywhere (password change, account disabled, "log out all devices")."""
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    await db.commit()