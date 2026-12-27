import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.main import create_app


def test_tests_never_use_the_development_database():
    assert Settings(_env_file=None).postgres_db == "botstation_test"


@pytest.mark.anyio
async def test_session_runs_a_query(session_factory):
    async with session_factory() as session:
        result = await session.execute(text("SELECT 1"))

    assert result.scalar_one() == 1


@pytest.mark.anyio
async def test_work_that_is_not_committed_is_rolled_back(session_factory):
    async with session_factory() as writer:
        await writer.execute(text("CREATE TABLE rollback_check (id int)"))
        # leaving the block without commit() must undo the CREATE TABLE

    async with session_factory() as reader:
        found = await reader.execute(text("SELECT to_regclass('public.rollback_check')"))

    assert found.scalar_one() is None


def test_readiness_is_ready_when_the_database_answers(client, database):
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok"}}


def test_readiness_is_unavailable_when_the_database_is_down(monkeypatch):
    monkeypatch.setenv("POSTGRES_PORT", "1")  # nothing listens there
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as broken_client:
            response = broken_client.get("/api/v1/health/ready")
    finally:
        get_settings.cache_clear()

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "checks": {"database": "error"}}
    assert os.environ["POSTGRES_PASSWORD"] not in response.text


def test_openapi_lists_the_readiness_endpoint(client):
    response = client.get("/api/openapi.json")

    assert "/api/v1/health/ready" in response.json()["paths"]