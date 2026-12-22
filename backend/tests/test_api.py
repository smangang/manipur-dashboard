from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_disclaimer_is_configurable(monkeypatch):
    monkeypatch.setenv("DISCLAIMER_TEXT", "custom text")
    body = client.get("/api/v1/meta/disclaimer").json()
    assert body == {"disclaimer": "custom text", "meta": {"disclaimer": "custom text"}}


def test_health_reports_database(engine):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "ok"
    assert "not affiliated" in response.json()["meta"]["disclaimer"]


def test_health_stays_live_without_dependencies(monkeypatch):
    monkeypatch.setattr("app.routers.meta._database_ok", lambda: False)
    monkeypatch.setattr("app.routers.meta._cache_ok", lambda: False)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["database"] == "unavailable"
