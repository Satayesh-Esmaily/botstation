import re
import uuid

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.csrf import csrf_token_for, csrf_token_is_valid
from app.db.models import UserSession
from app.services.sessions import hash_session_token, new_session_token

KEY = "a-secret-key-with-at-least-32-characters"


def test_a_csrf_token_belongs_to_one_session_and_one_key():
    first, second = uuid.uuid4(), uuid.uuid4()

    assert csrf_token_for(first, KEY) == csrf_token_for(first, KEY)  # stable, nothing is stored
    assert csrf_token_for(first, KEY) != csrf_token_for(second, KEY)
    assert csrf_token_for(first, KEY) != csrf_token_for(first, KEY + "x")


def test_only_the_exact_csrf_token_is_accepted():
    session_id = uuid.uuid4()
    token = csrf_token_for(session_id, KEY)

    assert csrf_token_is_valid(token, session_id, KEY) is True
    assert csrf_token_is_valid(token, uuid.uuid4(), KEY) is False  # another session's token
    assert csrf_token_is_valid(token[:-1], session_id, KEY) is False
    assert csrf_token_is_valid("", session_id, KEY) is False
    assert csrf_token_is_valid(None, session_id, KEY) is False


def test_session_tokens_are_long_random_and_unique():
    tokens = {new_session_token() for _ in range(200)}

    assert len(tokens) == 200
    assert all(len(token) >= 43 for token in tokens)  # 32 random bytes, URL-safe base64


def test_the_stored_value_is_a_sha256_hash_of_the_token():
    stored = hash_session_token("some-token")

    assert re.fullmatch(r"[0-9a-f]{64}", stored)
    assert stored != "some-token"


def test_a_session_repr_never_contains_the_token_hash():
    row = UserSession(user_id=uuid.uuid4(), token_hash="secret-hash-value")

    assert "secret-hash-value" not in repr(row)


def test_session_lifetimes_must_be_positive(monkeypatch):
    monkeypatch.setenv("BOTSTATION_SESSION_LIFETIME_DAYS", "0")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_cookies_are_marked_secure_only_in_production(monkeypatch):
    assert Settings(_env_file=None).cookie_secure is False  # the test environment
    monkeypatch.setenv("BOTSTATION_ENVIRONMENT", "production")
    assert Settings(_env_file=None).cookie_secure is True