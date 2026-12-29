import asyncio

from sqlalchemy import select

from app.core.config import Settings
from app.db.models import User
from app.db.session import create_engine, create_session_factory

PASSWORD = "correct horse battery"
URL = "/api/v1/auth/register"


def stored_users() -> list[User]:
    """What is really in the database (the API commits for real, so we look from the outside)."""
    async def read():
        engine = create_engine(Settings(_env_file=None).database_url)
        try:
            async with create_session_factory(engine)() as session:
                return list((await session.execute(select(User))).scalars())
        finally:
            await engine.dispose()

    return asyncio.run(read())


def test_registration_is_closed_by_default(client, clean_database):
    response = client.post(URL, json={"email": "ann@example.com", "password": PASSWORD})

    assert response.status_code == 403
    assert stored_users() == []


def test_registering_creates_a_user(client, clean_database, registration_open):
    response = client.post(URL, json={"email": "  Ann@Example.COM ", "password": PASSWORD})

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "email", "role", "is_active", "created_at"}  # nothing else, ever
    assert body["email"] == "ann@example.com"
    assert body["role"] == "user"
    assert body["is_active"] is True

    [user] = stored_users()
    assert str(user.id) == body["id"]
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_the_password_and_its_hash_are_never_sent_back(client, clean_database, registration_open):
    response = client.post(URL, json={"email": "ann@example.com", "password": PASSWORD})

    assert PASSWORD not in response.text
    assert "argon2" not in response.text
    assert "password" not in response.text.lower()


def test_the_same_email_cannot_register_twice_even_when_written_differently(
    client, clean_database, registration_open
):
    first = client.post(URL, json={"email": "ann@example.com", "password": PASSWORD})
    second = client.post(URL, json={"email": "ANN@Example.com", "password": PASSWORD + " 2"})

    assert first.status_code == 201
    assert second.status_code == 409
    assert len(stored_users()) == 1


def test_a_client_cannot_choose_its_own_role(client, clean_database, registration_open):
    response = client.post(
        URL, json={"email": "ann@example.com", "password": PASSWORD, "role": "admin"}
    )

    assert response.status_code == 422
    assert stored_users() == []


def test_a_weak_password_is_refused_with_a_clear_reason(client, clean_database, registration_open):
    response = client.post(URL, json={"email": "ann@example.com", "password": "short-secret"})

    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert problem["loc"] == ["body", "password"]
    assert "at least 15 characters" in problem["msg"]


def test_validation_errors_never_repeat_the_submitted_password(
    client, clean_database, registration_open
):
    secret = "short-secret"
    response = client.post(URL, json={"email": "ann@example.com", "password": secret})

    assert secret not in response.text
    assert all(set(problem) == {"loc", "msg", "type"} for problem in response.json()["detail"])


def test_a_password_containing_the_email_is_refused(client, clean_database, registration_open):
    response = client.post(
        URL, json={"email": "ann.lee@example.com", "password": "my ann.lee password"}
    )

    assert response.status_code == 422
    assert "email" in response.json()["detail"][0]["msg"]


def test_an_invalid_email_is_refused(client, clean_database, registration_open):
    response = client.post(URL, json={"email": "not-an-email", "password": PASSWORD})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "email"]


def test_missing_fields_are_refused(client, clean_database, registration_open):
    assert client.post(URL, json={}).status_code == 422
    assert client.post(URL, json={"email": "ann@example.com"}).status_code == 422


def test_openapi_documents_the_register_endpoint(client):
    paths = client.get("/api/openapi.json").json()["paths"]

    assert "post" in paths["/api/v1/auth/register"]