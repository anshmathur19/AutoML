"""Reading a CSV, deciding how each column is used, and data quality checks."""

import io
import re

import numpy as np
import pandas as pd

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20_000
MAX_COLUMNS = 50
MAX_CLASSES = 20
MIN_ROWS = 50
MIN_PER_CLASS = 5
PROBLEM_TYPES = ("binary", "multiclass", "regression")
DATE_PATTERN = r"^\s*\d{1,4}[-/]\d{1,2}[-/]\d{1,4}"


class DataError(ValueError):
    """A problem with the user's data, with a message meant for them."""


def read_csv(content: bytes) -> pd.DataFrame:
    if len(content) > MAX_BYTES:
        raise DataError("The file is larger than 5 MB.")
    if not content.strip():
        raise DataError("The file is empty.")
    if b"\x00" in content:
        raise DataError("This is not a text CSV file.")
    try:
        frame = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig", nrows=MAX_ROWS + 1)
    except UnicodeDecodeError:
        raise DataError("The file could not be read. Save it as CSV UTF-8 and try again.")
    except (pd.errors.ParserError, pd.errors.EmptyDataError):
        raise DataError("The file is not a valid CSV: check for rows with extra commas or open quotes.")
    # pandas turns surplus leading fields into an index instead of failing.
    if not isinstance(frame.index, pd.RangeIndex):
        raise DataError("Some rows have more values than the header.")
    if len(frame) == 0:
        raise DataError("The file has a header but no data rows.")
    if len(frame) > MAX_ROWS:
        raise DataError(f"The file has more than {MAX_ROWS:,} rows.")
    if frame.shape[1] > MAX_COLUMNS:
        raise DataError(f"The file has more than {MAX_COLUMNS} columns.")
    if frame.shape[1] < 2:
        raise DataError("The file needs at least 2 comma-separated columns.")
    return frame.replace([np.inf, -np.inf], np.nan)


# "id", "index", "user_id", "User ID", "userId"; not "paid" or "humid".
ID_NAME = re.compile(r"(?i:^(id|index|unnamed: 0)$|[_ \-]id$)|[a-z](Id|ID)$")


def looks_like_id(column: pd.Series) -> bool:
    """For mostly unique integers: named like an ID, or simply counting up."""
    if ID_NAME.search(str(column.name)):
        return True
    values = column.dropna()
    # At most 5% gaps, so removed rows do not hide a row counter.
    return values.max() - values.min() + 1 <= values.nunique() / 0.95


def column_kind(column: pd.Series) -> str:
    """numeric, categorical, date, or a reason to drop: constant, id, text, empty."""
    values = column.dropna()
    if values.empty:
        return "empty"
    if values.nunique() == 1:
        return "constant"
    numeric = pd.api.types.is_numeric_dtype(column) and not pd.api.types.is_bool_dtype(column)
    mostly_unique = values.nunique() >= 0.95 * len(values)
    if numeric:
        # Unique salaries or populations are real features, so uniqueness alone is not enough.
        is_id = mostly_unique and pd.api.types.is_integer_dtype(column) and looks_like_id(column)
        return "id" if is_id else "numeric"
    words = values.astype(str)
    if words.str.match(DATE_PATTERN).mean() >= 0.95:
        if pd.to_datetime(words, errors="coerce", format="mixed").notna().mean() >= 0.95:
            return "date"
    if words.str.split().str.len().mean() >= 4 and values.nunique() > 20:
        return "text"
    return "id" if mostly_unique else "categorical"


def infer_problem_type(target: pd.Series) -> str:
    values = target.dropna()
    classes = values.nunique()
    numeric = pd.api.types.is_numeric_dtype(values) and not pd.api.types.is_bool_dtype(values)
    if numeric and not (classes <= MAX_CLASSES and (values % 1 == 0).all()):
        return "regression"
    return "binary" if classes == 2 else "multiclass"


def prepare(frame: pd.DataFrame, target: str, problem_type: str | None = None):
    """Return features, target, problem type and the per-column decisions."""
    if target not in frame.columns:
        raise DataError("That target column is not in the file.")
    frame = frame[frame[target].notna()]
    y = frame[target]
    if len(y) < MIN_ROWS:
        raise DataError(f"At least {MIN_ROWS} rows with a target value are needed.")
    classes = y.nunique()
    if classes < 2:
        raise DataError("The target has only one value, so there is nothing to predict.")

    problem_type = problem_type or infer_problem_type(y)
    if problem_type == "regression":
        if not pd.api.types.is_numeric_dtype(y) or pd.api.types.is_bool_dtype(y):
            raise DataError("Regression needs a numeric target.")
    else:
        if classes > MAX_CLASSES:
            raise DataError(f"The target has {classes} classes; the limit is {MAX_CLASSES}.")
        if y.value_counts().min() < MIN_PER_CLASS:
            raise DataError(f"Every class needs at least {MIN_PER_CLASS} rows.")
        problem_type = "binary" if classes == 2 else "multiclass"

    features, decisions = {}, []
    for name in frame.columns.drop(target):
        column = frame[name]
        kind = column_kind(column)
        decisions.append({"column": name, "kind": kind, "missing": int(column.isna().sum())})
        if kind == "date":
            dates = pd.to_datetime(column, errors="coerce", format="mixed", utc=True)
            for part, values in (("year", dates.dt.year), ("month", dates.dt.month), ("weekday", dates.dt.weekday)):
                features[f"{name}_{part}"] = values
        elif kind in ("numeric", "categorical"):
            features[name] = column
    if not features:
        raise DataError("No usable feature columns are left after dropping the others.")
    return pd.DataFrame(features), y, problem_type, decisions


def overview(frame: pd.DataFrame) -> dict:
    preview = frame.head(10).astype(object).where(frame.head(10).notna(), None)
    return {
        "rows": len(frame),
        "duplicate_rows": int(frame.duplicated().sum()),
        "columns": [{"name": name, "missing": int(frame[name].isna().sum())} for name in frame.columns],
        "preview": preview.values.tolist(),
    }


def target_summary(frame: pd.DataFrame, target: str, problem_type: str | None) -> dict:
    features, y, problem_type, decisions = prepare(frame, target, problem_type)
    summary = {
        "problem_type": problem_type,
        "rows_used": len(y),
        "rows_without_target": len(frame) - len(y),
        "features": features.shape[1],
        "decisions": decisions,
    }
    if problem_type == "regression":
        summary["range"] = {"min": float(y.min()), "median": float(y.median()), "max": float(y.max())}
    else:
        summary["classes"] = [{"label": str(k), "rows": int(v)} for k, v in y.value_counts().items()]
    return summary
