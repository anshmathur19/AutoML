import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import data
from app.auth import current_user
from app.main import app
from app.samples import SAMPLES, load_sample


def csv(rows=60, columns=3) -> bytes:
    header = ",".join(f"c{i}" for i in range(columns))
    body = "\n".join(",".join(str((r + i) % 7) for i in range(columns)) for r in range(rows))
    return f"{header}\n{body}\n".encode()


@pytest.fixture
def client():
    app.dependency_overrides[current_user] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()


def upload(client, content, name="x.csv", **form):
    return client.post("/datasets/analyze", files={"file": (name, content)}, data=form)


@pytest.mark.parametrize(
    "content, reason",
    [
        (b"", "empty"),
        (b"a,b\n", "no data rows"),
        (b"a\x00b", "not a text CSV"),
        (b"a,b\n\xff,1\n", "UTF-8"),
        (b'a,b\n"1,2\n', "not a valid CSV"),
        (b"a,b\n1,2,3\n", "more values"),
        (b"a;b\n1;2\n", "at least 2"),
        (b"a,b\n" + b"1,2\n" * (data.MAX_BYTES // 4 + 1), "5 MB"),
        (csv(rows=data.MAX_ROWS + 1, columns=2), "rows"),
        (csv(columns=data.MAX_COLUMNS + 1), "columns"),
    ],
)
def test_rejected_files(client, content, reason):
    response = upload(client, content)
    assert response.status_code == 400
    assert reason in response.json()["detail"]


def test_wrong_extension(client):
    assert upload(client, csv(), name="x.xlsx").status_code == 400


def test_edge_sizes_are_accepted(client):
    assert upload(client, csv(rows=data.MAX_ROWS, columns=2)).status_code == 200
    assert upload(client, csv(columns=data.MAX_COLUMNS)).status_code == 200


@pytest.mark.parametrize(
    "name, expected",
    [("breast_cancer", "binary"), ("wine", "multiclass"), ("diabetes", "regression"), ("leaky", "binary")],
)
def test_samples_preview_with_problem_type(client, name, expected):
    body = client.post("/datasets/analyze", data={"sample": name}).json()
    assert body["summary"]["problem_type"] == expected
    assert body["target"] == SAMPLES[name]["target"]


def test_column_kinds():
    n = 100
    cases = {
        "constant": ["a"] * n,
        "empty": [None] * n,
        "id": list(range(n)),
        "numeric": [i + 0.5 for i in range(n)],
        "categorical": ["x", "y"] * (n // 2),
        "date": [f"2026-01-{i % 28 + 1:02d}" for i in range(n)],
        "text": [f"the order number {i} arrived late" for i in range(n)],
    }
    for kind, values in cases.items():
        assert data.column_kind(pd.Series(values)) == kind


@pytest.mark.parametrize(
    "name, values, kind",
    [
        ("salary", range(30_000, 90_000, 600), "numeric"),
        ("paid", range(0, 1000, 10), "numeric"),
        ("row", range(1, 101), "id"),
        ("shuffled", [(i * 37) % 100 for i in range(100)], "id"),
        ("user_id", range(0, 1000, 10), "id"),
        ("CustomerID", range(0, 1000, 10), "id"),
    ],
)
def test_integer_ids(name, values, kind):
    assert data.column_kind(pd.Series(list(values), name=name)) == kind


def test_dates_split_and_bad_targets():
    frame = pd.DataFrame({"when": ["2026-03-02"] * 30 + ["2025-04-05"] * 30, "y": ["a", "b"] * 30})
    features = data.prepare(frame, "y")[0]
    assert list(features.columns) == ["when_year", "when_month", "when_weekday"]
    with pytest.raises(data.DataError, match="not in the file"):
        data.prepare(frame, "nope")
    with pytest.raises(data.DataError, match="No usable"):
        data.prepare(frame.assign(when="same"), "y")
    with pytest.raises(data.DataError, match="numeric target"):
        data.prepare(frame, "y", "regression")
    with pytest.raises(data.DataError, match="at least 5"):
        data.prepare(pd.DataFrame({"x": range(60), "y": ["a"] * 58 + ["b"] * 2}), "y")


def test_samples_load_the_same_twice():
    for name in SAMPLES:
        pd.testing.assert_frame_equal(load_sample(name), load_sample(name))


def test_needs_login():
    assert TestClient(app).get("/samples").status_code == 401
