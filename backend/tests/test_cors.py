from app.core.config import Settings

ALLOWED_ORIGIN = "http://localhost:3000"


def test_allowed_origin_receives_cors_headers(client):
    response = client.get("/api/v1/health", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"


def test_unknown_origin_gets_no_cors_headers(client):
    response = client.get("/api/v1/health", headers={"Origin": "http://evil.example"})

    assert "access-control-allow-origin" not in response.headers


def test_preflight_request_is_answered(client):
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert "GET" in response.headers["access-control-allow-methods"]


def test_preflight_from_unknown_origin_is_rejected(client):
    response = client.options(
        "/api/v1/health",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"},
    )

    assert response.status_code == 400


def test_cors_origins_can_be_set_from_environment(monkeypatch):
    monkeypatch.setenv("BOTSTATION_CORS_ORIGINS", '["https://app.example.com"]')

    assert Settings(_env_file=None).cors_origins == ["https://app.example.com"]