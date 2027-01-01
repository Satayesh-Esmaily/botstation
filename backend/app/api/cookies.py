"""The session cookie."""
from fastapi import Response

from app.core.config import Settings
from app.services.sessions import SESSION_COOKIE_NAME


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE_NAME,
        token,
        max_age=settings.session_lifetime_days * 24 * 3600,
        httponly=True,  # JavaScript cannot read it, so an XSS bug cannot steal the session
        secure=settings.cookie_secure,  # only sent over HTTPS (always the case in production)
        samesite="lax",  # not sent along with requests started by other sites
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )