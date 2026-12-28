from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import get_session
from app.main import app
from app.models import Base

SECRET = "test-secret-that-is-at-least-32-bytes-long"
USER = {"email": "a@example.com", "password": "password123"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    def session():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = session
    yield TestClient(app)
    app.dependency_overrides.clear()


def me(client, token):
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_signup_then_use_token(client):
    response = client.post("/auth/signup", json=USER)
    assert response.status_code == 201
    assert me(client, response.json()["token"]).json() == {"email": USER["email"]}


def test_login_ignores_email_case(client):
    client.post("/auth/signup", json=USER)
    response = client.post("/auth/login", json={**USER, "email": " A@Example.com "})
    assert response.status_code == 200


def test_duplicate_email(client):
    client.post("/auth/signup", json=USER)
    response = client.post("/auth/signup", json={**USER, "email": "A@example.com"})
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


@pytest.mark.parametrize("change", [{"password": "wrong-password"}, {"email": "b@example.com"}])
def test_bad_login(client, change):
    client.post("/auth/signup", json=USER)
    response = client.post("/auth/login", json={**USER, **change})
    assert response.status_code == 401
    assert response.json()["detail"] == "Wrong email or password."


@pytest.mark.parametrize("change", [{"password": "short"}, {"email": "not-an-email"}])
def test_invalid_signup(client, change):
    assert client.post("/auth/signup", json={**USER, **change}).status_code == 422


def test_protected_route_without_token(client):
    assert client.get("/auth/me").status_code == 401


@pytest.mark.parametrize("secret, days", [(SECRET, -1), ("another-secret-also-32-bytes-long!!", 1)])
def test_expired_or_forged_token(client, secret, days):
    client.post("/auth/signup", json=USER)
    expires = datetime.now(timezone.utc) + timedelta(days=days)
    token = jwt.encode({"sub": "1", "exp": expires}, secret, algorithm="HS256")
    assert me(client, token).status_code == 401
