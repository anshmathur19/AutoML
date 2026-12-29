"""Which columns mattered, and plain-language warnings about the result."""

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

SEED = 42
IMPORTANCE_ROWS = 2000
REPEATS = 5
TOP = 15
LEAK_SCORE = 0.98
LEAK_RANK_CORRELATION = 0.99
MIN_F1_ABOVE_CHANCE = 0.05
MIN_RMSE_GAIN = 0.10
FEW_ROWS = 200
IMBALANCE_SHARE = 0.4  # of an equal share


def macro_f1(truth, predicted) -> float:
    """Same as sklearn's f1_score(average="macro") for integer classes, without its overhead."""
    k = int(max(truth.max(), predicted.max())) + 1
    hits = np.bincount(truth[truth == predicted], minlength=k)
    totals = np.bincount(truth, minlength=k) + np.bincount(predicted, minlength=k)
    present = totals > 0
    return float(np.mean(2 * hits[present] / totals[present]))


def layout(prepare_step, decisions: list) -> tuple[dict, list]:
    """Map each original column to its processed columns, and name every processed column."""
    numeric, categorical = (list(columns) for _, _, columns in prepare_step.transformers_[:2])
    where, names = {}, []
    for name in numeric:
        where[name] = [len(names)]
        names.append(name)
    if categorical:
        encoder = prepare_step.named_transformers_["categorical"][-1]
        for name, output in zip(categorical, encoder.categories_):
            rare = encoder.infrequent_categories_[categorical.index(name)]
            kept = [value for value in output if rare is None or value not in set(rare)]
            labels = [f"{name} = {value}" for value in kept] + ([] if rare is None else [f"{name} = other values"])
            where[name] = list(range(len(names), len(names) + len(labels)))
            names += labels

    # A date was split into three parts; treat them as one column again.
    for decision in decisions:
        if decision["kind"] == "date":
            column = decision["column"]
            where[column] = sum((where.pop(f"{column}_{part}", []) for part in ("year", "month", "weekday")), [])
    return where, names


def importance(pipeline, X_test, y_test, decisions: list, regression: bool) -> list:
    """Permutation importance: how much the test score worsens when one column is shuffled.

    The data is processed once and the processed columns of one original column are
    shuffled together, which equals shuffling the original but is far faster.
    """
    rng = np.random.default_rng(SEED)
    rows = rng.permutation(len(X_test))[:IMPORTANCE_ROWS]
    where, _ = layout(pipeline["prepare"], decisions)
    matrix = pipeline["prepare"].transform(X_test.iloc[rows])
    truth = np.asarray(y_test)[rows]
    model = pipeline["model"]

    def score(predicted):
        if regression:
            return -float(np.sqrt(np.mean((truth - predicted) ** 2)))
        return macro_f1(truth, predicted)

    baseline = score(model.predict(matrix))
    n = len(rows)
    # All repeats go into one predict call: a forest has a fixed cost per call.
    repeated = np.tile(matrix, (REPEATS, 1))
    result = []
    for column, positions in where.items():
        for i in range(REPEATS):
            repeated[i * n : (i + 1) * n, positions] = matrix[:, positions][rng.permutation(n)]
        predicted = model.predict(repeated)
        repeated[:, positions] = np.tile(matrix[:, positions], (REPEATS, 1))
        drops = [baseline - score(predicted[i * n : (i + 1) * n]) for i in range(REPEATS)]
        result.append({"column": column, "drop": float(np.mean(drops))})
    return sorted(result, key=lambda item: -item["drop"])[:TOP]


def coefficients(pipeline, decisions: list, classes: list | None) -> list:
    """The largest weights of the linear model (numbers are per standard deviation)."""
    _, names = layout(pipeline["prepare"], decisions)
    weights = np.atleast_2d(pipeline["model"].coef_)
    result = []
    for i, name in enumerate(names):
        column = weights[:, i]
        if classes is None:
            result.append({"feature": name, "weight": float(column[0]), "toward": None})
        elif len(classes) == 2:
            toward = classes[1] if column[0] >= 0 else classes[0]
            result.append({"feature": name, "weight": float(abs(column[0])), "toward": toward})
        else:
            best = int(np.argmax(column))
            result.append({"feature": name, "weight": float(column[best]), "toward": classes[best]})
    return sorted(result, key=lambda item: -abs(item["weight"]))[:TOP]


def leaks(pipeline, X_train, y_train, decisions: list, regression: bool) -> list:
    """Columns that predict the target almost perfectly on their own."""
    where, _ = layout(pipeline["prepare"], decisions)
    matrix = pipeline["prepare"].transform(X_train)
    tree = (DecisionTreeRegressor if regression else DecisionTreeClassifier)(max_depth=3, random_state=SEED)
    folds = (KFold if regression else StratifiedKFold)(3, shuffle=True, random_state=SEED)
    scoring = "r2" if regression else "f1_macro"
    found = []
    for column, positions in where.items():
        score = cross_val_score(tree, matrix[:, positions], y_train, cv=folds, scoring=scoring).mean()
        # A shallow tree misses exact copies of a numeric target, so also compare rank order.
        copied = (
            regression
            and column in X_train
            and pd.api.types.is_numeric_dtype(X_train[column])
            and abs(X_train[column].rank().corr(y_train.rank())) >= LEAK_RANK_CORRELATION
        )
        if score >= LEAK_SCORE or copied:
            found.append(column)
    return found


def warnings(results: list, summary: dict, leaked: list) -> list:
    found = []

    def warn(code, message):
        found.append({"code": code, "message": message})

    for column in leaked:
        warn(
            "leakage",
            f"Possible leakage: “{column}” predicts the target almost perfectly on its own. "
            "Check that it is known before the outcome happens; if not, remove it and run again.",
        )

    scores = {r["model"]: r["cv_mean"] for r in results}
    dummy = scores.pop("dummy")
    if summary["problem_type"] == "regression":
        weak = dummy == 0 or (dummy - min(scores.values())) / dummy < MIN_RMSE_GAIN
    else:
        # Random guessing scores about 1/classes on macro F1, above the dummy's score.
        weak = max(scores.values()) < 1 / len(summary["classes"]) + MIN_F1_ABOVE_CHANCE
    if weak:
        warn(
            "weak",
            "The models are barely better than guessing without looking at the data. "
            "These columns may not contain what is needed to predict the target.",
        )

    if removed := summary.get("duplicates_removed"):
        warn(
            "duplicates",
            f"{removed} exact duplicate rows were removed, so copies could not appear in both training "
            "and test data. If they were real repeat records, the scores may not reflect them.",
        )

    if summary["rows_used"] < FEW_ROWS:
        warn(
            "few_rows",
            f"Only {summary['rows_used']} rows. Scores from so little data can change a lot with a few new rows.",
        )

    if classes := summary.get("classes"):
        rarest = min(classes, key=lambda c: c["rows"])
        share = rarest["rows"] / summary["rows_used"]
        if share < IMBALANCE_SHARE / len(classes):
            warn(
                "imbalance",
                f"Class imbalance: “{rarest['label']}” is only {share:.0%} of the rows. "
                "Judge the models by macro F1, not accuracy.",
            )

    if any(d["kind"] == "date" for d in summary["decisions"]):
        warn(
            "time_order",
            "The data has dates, but rows were split at random. If you want to predict the future, "
            "real performance is likely to be worse than shown.",
        )
    return found


def explain(trained: dict, summary: dict, progress=lambda message: None, explained: str | None = None) -> dict:
    """Everything the report needs beyond the scores. `explained` defaults to the winner."""
    regression = trained["metric"] == "rmse"
    decisions = summary["decisions"]
    fitted = trained["fitted"]
    model = explained or trained["winner"]

    progress("importance")
    X_test, y_test = trained["test_data"]
    important = [] if model == "dummy" else importance(fitted[model], X_test, y_test, decisions, regression)
    progress("warnings")
    leaked = leaks(fitted["linear"], *trained["train_data"], decisions, regression)
    return {
        "importance": important,
        "coefficients": coefficients(fitted["linear"], decisions, trained["classes"]),
        "warnings": warnings(trained["results"], summary, leaked),
    }
