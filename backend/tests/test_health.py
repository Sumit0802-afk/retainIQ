from fastapi.testclient import TestClient
from app.core import code_version
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_notices_an_update_while_running(monkeypatch):
    assert client.get("/api/v1/health").json()["restartNeeded"] is False
    monkeypatch.setattr(code_version, "_started", 0)
    assert client.get("/api/v1/health").json()["restartNeeded"] is True
