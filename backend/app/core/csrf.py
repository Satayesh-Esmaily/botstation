"""CSRF tokens.

The browser sends its session cookie automatically, even from a page on another site. A CSRF
token is a value that only our own pages know, so a forged request cannot include it.

The token is derived from the session id with a secret key (an HMAC), so nothing extra is stored
and each session has its own token. The API gives it to the dashboard in the body of the login
and /auth/me responses; the dashboard sends it back in the X-CSRF-Token header on every request
that changes something.
"""
import hashlib
import hmac
import uuid

CSRF_HEADER = "X-CSRF-Token"


def csrf_token_for(session_id: uuid.UUID, secret_key: str) -> str:
    message = b"csrf:" + session_id.bytes
    return hmac.new(secret_key.encode(), message, hashlib.sha256).hexdigest()


def csrf_token_is_valid(sent: str | None, session_id: uuid.UUID, secret_key: str) -> bool:
    if not sent:
        return False
    return hmac.compare_digest(sent.encode(), csrf_token_for(session_id, secret_key).encode())