import asyncio
import hashlib

import pytest
from argon2 import PasswordHasher

from app.core.config import Settings, get_settings
from app.core.security import DUMMY_PASSWORD_HASH
from app.db.session import create_engine, create_session_factory
from app.services import auth as auth_service
from app.services.sessions import SESSION_COOKIE_NAME, revoke_all_sessions

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
LOGOUT = "/api/v1/auth/logout"
EMAIL = "ann@example.com"


def login(client, password, email=EMAIL, **headers):
    return client.post(LOGIN, json={"email": email, "password": password}, headers=headers)


# --- logging in -------------------------------------------------------------

def test_login_returns_the_user_and_a_csrf_token_and_sets_the_session_cookie(client, make_user, password):
    make_user()

    response = login(client, password)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"user", "csrf_token"}
    assert set(body["user"]) == {"id", "email", "role", "is_active", "created_at"}
    assert body["user"]["email"] == EMAIL
    assert len(body["csrf_token"]) == 64

    cookie = response.headers["set-cookie"].lower()
    assert f"{SESSION_COOKIE_NAME}=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "path=/" in cookie
    assert f"max-age={14 * 24 * 3600}" in cookie
    assert "secure" not in cookie  # plain http in the test environment


def test_the_session_token_never_appears_in_the_response_body(client, make_user, password):
    make_user()

    response = login(client, password)

    assert client.cookies[SESSION_COOKIE_NAME] not in response.text
    assert password not in response.text


def test_only_the_hash_of_the_session_token_is_stored(client, make_user, password, sql):
    make_user()
    login(client, password)
    token = client.cookies[SESSION_COOKIE_NAME]

    [(stored_hash,)] = sql("SELECT token_hash FROM user_sessions")

    assert stored_hash == hashlib.sha256(token.encode()).hexdigest()
    assert stored_hash != token


def test_the_email_is_matched_without_regard_to_case_and_spaces(client, make_user, password):
    make_user()

    assert login(client, password, email="  ANN@Example.COM ").status_code == 200


def test_the_cookie_opens_the_door_to_me(client, make_user, password):
    make_user()
    login(client, password)

    response = client.get(ME)

    assert response.status_code == 200
    assert response.json()["user"]["email"] == EMAIL


def test_me_without_a_session_is_refused(client, clean_database):
    assert client.get(ME).status_code == 401
    client.cookies.set(SESSION_COOKIE_NAME, "a-made-up-token")
    assert client.get(ME).status_code == 401


def test_me_gives_the_same_csrf_token_as_login(client, make_user, password):
    make_user()
    from_login = login(client, password).json()["csrf_token"]

    assert client.get(ME).json()["csrf_token"] == from_login


# --- failures look the same --------------------------------------------------

def test_every_kind_of_failure_gets_the_same_answer_and_no_cookie(client, make_user, password):
    make_user(EMAIL)
    make_user("disabled@example.com", is_active=False)

    wrong_password = login(client, "this is the wrong password")
    unknown_email = login(client, password, email="nobody@example.com")
    disabled_account = login(client, password, email="disabled@example.com")  # right password!

    answers = {(r.status_code, r.text) for r in (wrong_password, unknown_email, disabled_account)}
    assert len(answers) == 1
    assert wrong_password.status_code == 401
    assert wrong_password.json() == {"detail": "Invalid email or password."}
    assert all("set-cookie" not in r.headers for r in (wrong_password, unknown_email, disabled_account))


def test_an_unknown_email_is_still_checked_against_a_hash(client, clean_database, password, monkeypatch):
    seen = []
    real = auth_service.verify_password

    async def spy(plain, hashed):
        seen.append(hashed)
        return await real(plain, hashed)

    monkeypatch.setattr(auth_service, "verify_password", spy)

    assert login(client, password, email="nobody@example.com").status_code == 401
    assert seen == [DUMMY_PASSWORD_HASH]  # same amount of work as for a real account


def test_a_huge_password_is_refused_without_hashing_it(client, clean_database):
    response = login(client, "x" * 5000)

    assert response.status_code == 422
    assert "x" * 50 not in response.text


def test_unknown_fields_are_refused(client, clean_database, password):
    response = client.post(LOGIN, json={"email": EMAIL, "password": password, "remember": True})

    assert response.status_code == 422


# --- who may call login --------------------------------------------------------

@pytest.mark.parametrize("origin", [None, "http://localhost:3000", "http://127.0.0.1:3000", "http://testserver"])
def test_login_accepts_the_dashboard_this_server_and_non_browser_clients(client, make_user, password, origin):
    make_user()
    headers = {"Origin": origin} if origin else {}

    assert login(client, password, **headers).status_code == 200


@pytest.mark.parametrize("origin", ["http://evil.example", "https://localhost:3000", "null"])
def test_login_refuses_other_origins(client, make_user, password, origin):
    make_user()

    response = login(client, password, Origin=origin)

    assert response.status_code == 403
    assert "set-cookie" not in response.headers


# --- sessions ---------------------------------------------------------------

def test_a_new_login_ends_the_previous_session_of_the_same_browser(client, make_user, password, sql):
    make_user()
    login(client, password)
    login(client, password)

    rows = sql("SELECT revoked_at IS NOT NULL FROM user_sessions ORDER BY created_at")

    assert [revoked for (revoked,) in rows] == [True, False]


def test_two_browsers_have_independent_sessions(client, second_browser, make_user, password):
    make_user()
    other = second_browser
    login(client, password)
    login(other, password)

    client.post(LOGOUT, headers={"X-CSRF-Token": client.get(ME).json()["csrf_token"]})

    assert client.get(ME).status_code == 401
    assert other.get(ME).status_code == 200


def test_sessions_that_ended_long_ago_are_tidied_up_at_the_next_login(client, second_browser, make_user, password, sql):
    make_user()
    login(client, password)
    sql("UPDATE user_sessions SET expires_at = now() - interval '3 days'")

    login(second_browser, password)

    assert sql("SELECT count(*) FROM user_sessions") == [(1,)]


@pytest.mark.parametrize(
    "ending",
    [
        "UPDATE user_sessions SET expires_at = now() - interval '1 minute'",  # absolute lifetime over
        "UPDATE user_sessions SET last_seen_at = now() - interval '25 hours'",  # idle for too long
        "UPDATE user_sessions SET revoked_at = now()",  # logged out somewhere
    ],
    ids=["expired", "idle", "revoked"],
)
def test_a_session_that_has_ended_is_refused(client, make_user, password, sql, ending):
    make_user()
    login(client, password)
    assert client.get(ME).status_code == 200

    sql(ending)

    assert client.get(ME).status_code == 401


def test_last_seen_is_moved_forward_only_when_it_is_stale(client, make_user, password, sql):
    make_user()
    login(client, password)

    sql("UPDATE user_sessions SET last_seen_at = now() - interval '1 minute'")
    [(fresh_before,)] = sql("SELECT last_seen_at FROM user_sessions")
    client.get(ME)
    [(fresh_after,)] = sql("SELECT last_seen_at FROM user_sessions")
    assert fresh_after == fresh_before  # seen a minute ago: no write

    sql("UPDATE user_sessions SET last_seen_at = now() - interval '10 minutes'")
    [(stale_before,)] = sql("SELECT last_seen_at FROM user_sessions")
    client.get(ME)
    [(stale_after,)] = sql("SELECT last_seen_at FROM user_sessions")
    assert stale_after > stale_before  # seen ten minutes ago: moved forward


def test_disabling_an_account_ends_its_access_at_once(client, make_user, password, sql):
    user_id = make_user()
    login(client, password)
    assert client.get(ME).status_code == 200

    sql("UPDATE users SET is_active = false WHERE id = :id", id=user_id)

    assert client.get(ME).status_code == 401


def test_revoking_all_sessions_logs_a_user_out_everywhere(client, second_browser, make_user, password):
    user_id = make_user()
    other = second_browser
    login(client, password)
    login(other, password)

    async def revoke():
        engine = create_engine(Settings(_env_file=None).database_url)
        try:
            async with create_session_factory(engine)() as db:
                await revoke_all_sessions(db, user_id)
        finally:
            await engine.dispose()

    asyncio.run(revoke())

    assert client.get(ME).status_code == 401
    assert other.get(ME).status_code == 401


def test_an_old_password_hash_is_upgraded_at_login(client, second_browser, make_user, password, sql):
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(password)
    make_user(password_hash=weak)

    assert login(client, password).status_code == 200

    [(stored,)] = sql("SELECT password_hash FROM users")
    assert stored.startswith("$argon2id$v=19$m=65536,t=3,p=4$")
    assert login(second_browser, password).status_code == 200  # and it still works


def test_the_cookie_is_marked_secure_in_production(client, make_user, password):
    make_user()
    production = get_settings().model_copy(update={"environment": "production"})
    client.app.dependency_overrides[get_settings] = lambda: production
    try:
        response = login(client, password)
    finally:
        client.app.dependency_overrides.pop(get_settings, None)

    assert "secure" in response.headers["set-cookie"].lower()


# --- logging out ------------------------------------------------------------

def test_logout_needs_the_csrf_token(client, make_user, password):
    make_user()
    login(client, password)

    without_token = client.post(LOGOUT)
    wrong_token = client.post(LOGOUT, headers={"X-CSRF-Token": "0" * 64})

    assert without_token.status_code == 403
    assert wrong_token.status_code == 403
    assert client.get(ME).status_code == 200  # still logged in


def test_the_csrf_token_of_another_session_does_not_work(client, second_browser, make_user, password):
    make_user()
    other = second_browser
    login(client, password)
    other_token = login(other, password).json()["csrf_token"]

    response = client.post(LOGOUT, headers={"X-CSRF-Token": other_token})

    assert response.status_code == 403


def test_logout_ends_the_session_and_clears_the_cookie(client, make_user, password, sql):
    make_user()
    token = login(client, password).json()["csrf_token"]

    response = client.post(LOGOUT, headers={"X-CSRF-Token": token})

    assert response.status_code == 204
    assert response.content == b""
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert sql("SELECT revoked_at IS NOT NULL FROM user_sessions") == [(True,)]
    assert client.get(ME).status_code == 401


def test_logout_without_a_session_is_not_an_error(client, clean_database):
    response = client.post(LOGOUT)

    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()