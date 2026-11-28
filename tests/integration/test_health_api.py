"""Integration tests for Phase 1 FastAPI health endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api.v1.endpoints import health as health_endpoint
from app.main import app


def test_root_endpoint() -> None:
    """Root endpoint should expose service metadata and health path."""
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "ProjectPulse AI"
    assert payload["health"] == "/api/v1/health"


def test_health_liveness_endpoint() -> None:
    """Liveness probe should return HTTP 200 and service status."""
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "ProjectPulse AI"
    assert "timestamp" in payload


def test_health_db_endpoint_when_connected(monkeypatch) -> None:
    """Database health check should return HTTP 200 when engine responds."""
    sqlite_engine = create_engine("sqlite:///:memory:")
    original_check = health_endpoint.check_database_connection
    monkeypatch.setattr(
        health_endpoint,
        "check_database_connection",
        lambda: original_check(sqlite_engine),
    )

    client = TestClient(app)
    response = client.get("/api/v1/health/db")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["connected"] is True
    sqlite_engine.dispose()


def test_security_and_request_id_headers_present() -> None:
    """Responses must include X-Request-ID and hardening security headers."""
    client = TestClient(app)
    response = client.get("/api/v1/health", headers={"X-Request-ID": "req-test-123"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-test-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_health_db_endpoint_when_unavailable(monkeypatch) -> None:
    """Database health check should return HTTP 503 when database is unreachable."""
    monkeypatch.setattr(
        health_endpoint,
        "check_database_connection",
        lambda: {
            "connected": False,
            "dialect": "mysql",
            "server_version": None,
            "database": "projectpulse_ai",
            "error": "OperationalError: connection refused",
        },
    )

    client = TestClient(app)
    response = client.get("/api/v1/health/db")
    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "unavailable"
    assert payload["connected"] is False
