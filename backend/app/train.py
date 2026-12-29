"""Compare a dummy baseline, a linear model and a random forest."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    mean_absolute_error,
    r2_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEED = 42
FOLDS = 3
TREES = 50
ROWS_PER_TREE = 5000


def as_model_input(features: pd.DataFrame):
    """Numbers as float32 (half the memory), everything else as text; return both name lists."""
    columns, numeric, categorical = {}, [], []
    for name, column in features.items():
        if pd.api.types.is_numeric_dtype(column) and not pd.api.types.is_bool_dtype(column):
            columns[name] = column.astype("float32")
            numeric.append(name)
        else:
            text = column.astype(object)
            columns[name] = text.where(text.isna(), text.astype(str)).where(text.notna(), np.nan)
            categorical.append(name)
    return pd.DataFrame(columns, index=features.index), numeric, categorical


def preprocessor(numeric: list, categorical: list) -> ColumnTransformer:
    numbers = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler())
    # 21 output columns: the top 20 categories plus one for all the rest.
    encoder = OneHotEncoder(
        max_categories=21, handle_unknown="infrequent_if_exist", sparse_output=False, dtype=np.float32
    )
    categories = make_pipeline(SimpleImputer(strategy="most_frequent", keep_empty_features=True), encoder)
    return ColumnTransformer([("numeric", numbers, numeric), ("categorical", categories, categorical)])


def models(problem_type: str, rows: int) -> dict:
    """`rows` is how many the model will be fitted on."""
    # Sized for 0.1 CPU: fewer trees, and large files are subsampled for each tree.
    forest = dict(
        n_estimators=TREES,
        max_samples=ROWS_PER_TREE if rows > ROWS_PER_TREE else None,
        max_depth=15,
        min_samples_leaf=2,
        n_jobs=1,
        random_state=SEED,
    )
    if problem_type == "regression":
        return {
            "dummy": DummyRegressor(strategy="mean"),
            "linear": Ridge(),
            # A third of the columns per split (Breiman's advice for regression).
            "random_forest": RandomForestRegressor(max_features=1 / 3, **forest),
        }
    return {
        "dummy": DummyClassifier(strategy="most_frequent"),
        "linear": LogisticRegression(max_iter=1000, class_weight="balanced"),
        "random_forest": RandomForestClassifier(class_weight="balanced", **forest),
    }


def test_scores(model, X, y, problem_type: str) -> dict:
    predicted = model.predict(X)
    if problem_type == "regression":
        return {
            "rmse": float(root_mean_squared_error(y, predicted)),
            "mae": float(mean_absolute_error(y, predicted)),
            "r2": float(r2_score(y, predicted)),
        }
    scores = {
        "macro_f1": float(f1_score(y, predicted, average="macro", zero_division=0)),
        "accuracy": float(accuracy_score(y, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(y, predicted)),
    }
    if problem_type == "binary":
        scores["roc_auc"] = float(roc_auc_score(y, model.predict_proba(X)[:, 1]))
    return scores


def train(features: pd.DataFrame, y: pd.Series, problem_type: str, progress=lambda message: None) -> dict:
    X, numeric, categorical = as_model_input(features)
    regression = problem_type == "regression"
    labels = None
    if regression:
        y = y.astype("float64")
    else:
        # Classes as 0..k-1 in alphabetical order; `labels` maps them back.
        codes, uniques = pd.factorize(y.astype(str), sort=True)
        y, labels = pd.Series(codes, index=y.index), [str(label) for label in uniques]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=SEED, stratify=None if regression else y
    )
    folds = (KFold if regression else StratifiedKFold)(FOLDS, shuffle=True, random_state=SEED)
    scoring = "neg_root_mean_squared_error" if regression else "f1_macro"

    results, fitted = [], {}
    def pipeline(name, rows):
        steps = [("prepare", preprocessor(numeric, categorical)), ("model", models(problem_type, rows)[name])]
        return Pipeline(steps)

    fold_rows = len(X_train) * (FOLDS - 1) // FOLDS
    for name in models(problem_type, fold_rows):
        progress(name)
        cv = cross_val_score(
            pipeline(name, fold_rows), X_train, y_train, cv=folds, scoring=scoring, error_score="raise"
        )
        if regression:
            cv = -cv
        model = fitted[name] = pipeline(name, len(X_train)).fit(X_train, y_train)
        results.append(
            {
                "model": name,
                "cv_mean": float(cv.mean()),
                "cv_std": float(cv.std()),
                "test": test_scores(model, X_test, y_test, problem_type),
            }
        )

    # Chosen on cross-validation only, so the test score stays an honest estimate.
    best = (min if regression else max)(results, key=lambda result: result["cv_mean"])
    return {
        "metric": "rmse" if regression else "macro_f1",
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "results": results,
        "winner": best["model"],
        "classes": labels,
        # For explanations later; not part of the stored report.
        "fitted": fitted,
        "train_data": (X_train, y_train),
        "test_data": (X_test, y_test),
    }
