from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_never_fails():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_chat_runs_offline():
    r = client.post("/chat", json={"message": "explain the interview process at Acme"})
    assert r.status_code == 200
    assert "data" in r.json()
