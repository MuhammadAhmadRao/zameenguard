"""Smoke tests for the Phase 0 FastAPI health endpoint."""

from fastapi.testclient import TestClient

try:
    from backend.api.main import app
except ModuleNotFoundError:
    from api.main import app


def test_health_returns_ok() -> None:
    """Verify GET /health returns HTTP 200 with status ok."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

