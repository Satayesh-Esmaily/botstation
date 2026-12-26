"""Shared test setup.

These variables are set before the application is imported, so the tests never depend on a
developer's real .env files (real environment variables always win over .env files).
"""
import os

os.environ["BOTSTATION_ENVIRONMENT"] = "test"
os.environ["BOTSTATION_SECRET_KEY"] = "test-secret-key-0123456789-0123456789-abcdef"
os.environ["BOTSTATION_ENCRYPTION_KEY"] = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
os.environ["POSTGRES_PASSWORD"] = "test-postgres-password"
os.environ["REDIS_PASSWORD"] = "test-redis-password"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())