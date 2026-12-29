import pandas as pd
import pytest

from app.clean import clean
from app.samples import SAMPLES, load_sample


def run(**columns):
    return clean(pd.DataFrame({"row": range(len(next(iter(columns.values())))), **columns}))


@pytest.mark.parametrize(
    "values, expected",
    [
        (["$1,223,000", "538300", "$ 90"], [1223000, 538300, 90]),
        (["450 sqft", "3047sqft", "12"], [450, 3047, 12]),
        (["₹12,34,567", "-₹5", "7.5"], [1234567, -5, 7.5]),
    ],
)
def test_reads_prices_and_units(values, expected):
    frame, changes, _ = run(x=values)
    assert frame["x"].tolist() == expected
    assert "read as numbers" in changes[0]


@pytest.mark.parametrize(
    "values",
    [["5 km", "300 m"], ["$5", "€6"], ["2026-01-02", "2026-02-03"], ["12", "A12"], ["3 bed flat", "2 bed flat"]],
)
def test_leaves_other_text_alone(values):
    assert run(x=values)[0]["x"].tolist() == values


def test_placeholders_become_missing():
    frame, changes, _ = run(x=["?", "-", "None", "unknown", "Tile"], n=["1", "?", "3", "4", "5"])
    assert frame["x"].isna().sum() == 4
    assert frame["n"].tolist()[2:] == [3, 4, 5]
    assert "4 placeholders" in changes[0]


def test_merges_capitals_and_spacing():
    frame, changes, _ = run(x=["Single Family", "Single Family", "single family", "  SINGLE   FAMILY "])
    assert set(frame["x"]) == {"Single Family"}
    assert "2 values changed" in changes[0]


def test_removes_duplicates_after_cleaning():
    frame, changes, removed = clean(pd.DataFrame({"a": ["x", " X ", "y"], "b": ["$1", "1", "2"]}))
    assert removed == 1 and len(frame) == 2
    assert changes[-1] == "1 exact duplicate rows removed."


@pytest.mark.parametrize("name", list(SAMPLES))
def test_samples_need_no_cleaning(name):
    assert clean(load_sample(name))[1] == []
