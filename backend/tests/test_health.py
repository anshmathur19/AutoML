from fastapi.testclient import TestClient

from app import db
from app.main import app

client = TestClient(app)


def test_health_ok(monkeypatch):
    monkeypatch.setattr(db, "check_database", lambda: None)
    assert client.get("/health").json() == {"api": "ok", "database": "ok"}


def test_health_database_down(monkeypatch):
    def fail():
        raise RuntimeError

    monkeypatch.setattr(db, "check_database", fail)
    assert client.get("/health").json() == {"api": "ok", "database": "error"}
