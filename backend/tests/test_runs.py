import io
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app import db, runs
from app.main import app
from app.models import Base


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-at-least-32-bytes-long")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "get_engine", lambda: engine)
    monkeypatch.setattr(runs, "start", runs.work)  # run in the request, so tests are repeatable
    yield TestClient(app)
    assert not runs.busy.locked()


def login(client, email="a@example.com"):
    body = {"email": email, "password": "password123"}
    token = client.post("/auth/signup", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def start_sample(client, headers, sample="wine"):
    return client.post("/runs", data={"sample": sample}, headers=headers)


def test_run_saves_a_report_and_history(client):
    headers = login(client)
    response = start_sample(client, headers)
    assert response.status_code == 202
    run = client.get(f"/runs/{response.json()['id']}", headers=headers).json()
    assert run["status"] == "done"
    assert len(run["report"]["models"]["results"]) == 3
    assert "preview" not in run["report"]["data"]
    assert [r["id"] for r in client.get("/runs", headers=headers).json()] == [run["id"]]


def test_only_the_owner_can_see_a_run(client):
    run_id = start_sample(client, login(client)).json()["id"]
    other = login(client, "b@example.com")
    assert client.get(f"/runs/{run_id}", headers=other).status_code == 404
    assert client.get("/runs", headers=other).json() == []
    assert client.get("/runs/999", headers=other).status_code == 404
    for response in (client.get("/runs"), client.get(f"/runs/{run_id}"), client.post("/runs")):
        assert response.status_code == 401


def test_second_run_while_busy(client):
    headers = login(client)
    runs.busy.acquire()
    try:
        response = start_sample(client, headers)
    finally:
        runs.busy.release()
    assert response.status_code == 409
    assert "busy" in response.json()["detail"]


def test_bad_target_releases_the_lock(client):
    response = client.post("/runs", data={"sample": "wine", "target": "nope"}, headers=login(client))
    assert response.status_code == 400


@pytest.mark.parametrize("fail", [False, True])
def test_no_uploaded_file_remains(client, monkeypatch, tmp_path, fail):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    if fail:
        monkeypatch.setattr("app.train.train", lambda *a, **k: 1 / 0)
    headers = login(client)
    # Over 1 MB, so the upload is written to a temporary file.
    rows = "".join(f"{i % 7}.5,{'x' * 700},{i % 2}\n" for i in range(2000))
    content = io.BytesIO(f"a,b,y\n{rows}".encode())
    response = client.post("/runs", files={"file": ("big.csv", content)}, data={"target": "y"}, headers=headers)
    run = client.get(f"/runs/{response.json()['id']}", headers=headers).json()
    assert run["status"] == ("failed" if fail else "done")
    assert list(tmp_path.iterdir()) == []


def test_interrupted_run_shows_as_failed(client, monkeypatch):
    headers = login(client)
    # A thread that never does anything stands in for a server killed mid-run.
    monkeypatch.setattr(runs, "start", lambda *args: runs.busy.release())
    run_id = start_sample(client, headers).json()["id"]
    runs.mark_interrupted()
    run = client.get(f"/runs/{run_id}", headers=headers).json()
    assert run["status"] == "failed" and "restarted" in run["error"]
