import numpy as np
import pandas as pd
import pytest

from app import data, explain, train
from app.samples import SAMPLES, load_sample


def analyse(frame, target):
    features, y, problem_type, _ = data.prepare(frame, target)
    summary = data.target_summary(frame, target, None)
    return explain.explain(train.train(features, y, problem_type), summary)


def codes(result):
    return {w["code"] for w in result["warnings"]}


@pytest.mark.parametrize("name", list(SAMPLES))
def test_every_sample_is_explained(name):
    result = analyse(load_sample(name), SAMPLES[name]["target"])
    assert result["importance"] and result["coefficients"]
    assert ("leakage" in codes(result)) == (name == "leaky")


def test_leaked_column_is_named_and_ranked_first():
    result = analyse(load_sample("leaky"), "diagnosis")
    assert "treatment_sessions" in result["warnings"][0]["message"]
    assert result["importance"][0]["column"] == "treatment_sessions"


def frame(rows, signal=True, minority=0.5, date=False):
    rng = np.random.default_rng(1)
    y = (rng.random(rows) < minority).astype(int)
    x = y * 2 * signal + rng.normal(size=rows)
    result = pd.DataFrame({"x": x, "city": rng.choice(["a", "b"], rows), "y": y})
    if date:
        result["when"] = [f"2026-01-{i % 28 + 1:02d}" for i in range(rows)]
    return result


@pytest.mark.parametrize(
    "code, fires, quiet",
    [
        ("weak", {"signal": False}, {}),
        ("few_rows", {"rows": 150}, {}),
        ("imbalance", {"minority": 0.1}, {}),
        ("time_order", {"date": True}, {}),
    ],
)
def test_warning_fires_only_when_it_should(code, fires, quiet):
    assert code in codes(analyse(frame(**{"rows": 400, **fires}), "y"))
    assert code not in codes(analyse(frame(**{"rows": 400, **quiet}), "y"))


def test_shuffling_processed_columns_keeps_categories_and_dates_together():
    data_frame = frame(400, date=True)
    result = analyse(data_frame, "y")
    assert {item["column"] for item in result["importance"]} == {"x", "city", "when"}
    assert {item["feature"] for item in result["coefficients"]} >= {"x", "city = a", "city = b", "when_month"}


def test_macro_f1_matches_sklearn():
    from sklearn.metrics import f1_score

    truth, predicted = np.random.default_rng(0).integers(0, 4, (2, 200))
    assert explain.macro_f1(truth, predicted) == pytest.approx(f1_score(truth, predicted, average="macro"))


@pytest.mark.parametrize("rescale, leaked", [(lambda y: y * 83.0 + 5, True), (lambda y: y + 2 * np.random.default_rng(3).normal(size=len(y)), False)])
def test_copy_of_a_numeric_target_is_leakage(rescale, leaked):
    y = np.random.default_rng(2).lognormal(size=300)
    result = analyse(pd.DataFrame({"copy": rescale(y), "y": y}), "y")
    assert ("leakage" in codes(result)) == leaked


def test_duplicates_warning():
    summary = {"problem_type": "regression", "rows_used": 500, "decisions": []}
    scores = [{"model": "dummy", "cv_mean": 10}, {"model": "linear", "cv_mean": 1}]
    assert explain.warnings(scores, {**summary, "duplicates_removed": 3}, [])[0]["code"] == "duplicates"
    assert explain.warnings(scores, {**summary, "duplicates_removed": 0}, []) == []
