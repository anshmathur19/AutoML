import numpy as np
import pandas as pd
import pytest

from app import data, train
from app.samples import SAMPLES, load_sample


def run(frame, target):
    features, y, problem_type, _ = data.prepare(frame, target)
    result = train.train(features, y, problem_type)
    del result["fitted"], result["train_data"], result["test_data"]
    return result


@pytest.mark.parametrize("name", ["breast_cancer", "wine", "diabetes"])
def test_samples_beat_the_dummy_and_repeat_exactly(name):
    first = run(load_sample(name), SAMPLES[name]["target"])
    assert first == run(load_sample(name), SAMPLES[name]["target"])
    scores = {r["model"]: r["cv_mean"] for r in first["results"]}
    assert first["winner"] != "dummy"
    if first["metric"] == "rmse":
        assert scores[first["winner"]] < scores["dummy"]
    else:
        assert scores[first["winner"]] > scores["dummy"] + 0.3


def test_each_tree_sees_at_most_5000_rows():
    assert train.models("binary", 5000)["random_forest"].max_samples is None
    assert train.models("binary", 5001)["random_forest"].max_samples == 5000


def test_missing_values_categories_and_booleans():
    rng = np.random.default_rng(0)
    frame = pd.DataFrame(
        {
            "number": np.where(rng.random(200) < 0.2, np.nan, rng.random(200)),
            "city": rng.choice(["a", "b", None, *map(str, range(40))], 200),
            "flag": rng.random(200) < 0.5,
            "y": rng.choice(["no", "yes"], 200),
        }
    )
    result = run(frame, "y")
    assert result["train_rows"] == 160 and result["test_rows"] == 40
    assert "roc_auc" in result["results"][0]["test"]
