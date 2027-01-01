"""Dependencies shared by the API routes."""
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.csrf import CSRF_HEADER, csrf_token_is_valid
from app.db.models import User
from app.services.sessions import SESSION_COOKIE_NAME, AuthenticatedSession, authenticate

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One database session per request.

    Routes call `await session.commit()` themselves when they change data. If a route fails
    before committing, leaving this block rolls the transaction back.
    """
    async with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


async def get_current_auth(
    request: Request, db: SessionDep, settings: SettingsDep
) -> AuthenticatedSession:
    """The logged-in session and user, or a 401 answer."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    auth = await authenticate(db, token, settings) if token else None
    if auth is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated.")
    return auth


CurrentAuthDep = Annotated[AuthenticatedSession, Depends(get_current_auth)]


async def get_current_user(auth: CurrentAuthDep) -> User:
    return auth.user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def check_csrf(request: Request, session_id, settings: Settings) -> None:
    sent = request.headers.get(CSRF_HEADER)
    if not csrf_token_is_valid(sent, session_id, settings.secret_key.get_secret_value()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid or missing CSRF token.")


async def require_csrf(request: Request, auth: CurrentAuthDep, settings: SettingsDep) -> None:
    """For routes that need a login. Requests that change something must carry the CSRF token.
    Put it on a router with `dependencies=[Depends(require_csrf)]`."""
    if request.method not in SAFE_METHODS:
        check_csrf(request, auth.session.id, settings)


async def require_trusted_origin(request: Request, settings: SettingsDep) -> None:
    """For the login route, where no session (and so no CSRF token) exists yet.

    Browsers state which site a request comes from in the Origin header. Only the dashboard
    (the CORS origins) and this server itself are accepted. Requests without an Origin header
    do not come from a browser page, so they cannot be cross-site requests.
    """
    origin = request.headers.get("origin")
    if origin is None:
        return
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin != own_origin and origin not in settings.cors_origins:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Untrusted origin.")