"""Time and memory for large synthetic files. Run: python -m app.benchmark"""

import io
import sys
import time

import numpy as np
import pandas as pd

from app import data

ROWS = (1000, 2000, 5000, 10000, 20000)
BUDGET = 150  # seconds


def peak_memory_mb():
    if sys.platform == "win32":
        return None
    import resource

    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)


def make_csv(rows: int, problem_type: str) -> bytes:
    """50 columns: 40 numeric, 9 categorical and a target that depends on them."""
    rng = np.random.default_rng(42)
    frame = pd.DataFrame(rng.normal(size=(rows, 40)).round(2), columns=[f"n{i}" for i in range(40)])
    for i in range(9):
        frame[f"c{i}"] = rng.choice([f"v{j}" for j in range(20)], rows)
    signal = frame[["n0", "n1", "n2"]].sum(axis=1) + rng.normal(size=rows)
    if problem_type == "regression":
        frame["target"] = signal.round(3)
    else:
        classes = 2 if problem_type == "binary" else 20
        frame["target"] = pd.qcut(signal, classes, labels=False)
    return frame.to_csv(index=False).encode()


def run(log=print):
    from app.explain import explain
    from app.train import train

    for problem_type in ("binary", "regression", "multiclass"):
        for rows in ROWS:
            content = make_csv(rows, problem_type)
            start = time.time()
            features, y, kind, _ = data.prepare(data.read_csv(content), "target", problem_type)
            marks = []
            def mark(name):
                marks.append((name, time.time()))

            result = train(features, y, kind, mark)
            # Explain the forest even if it did not win: it is the slowest case.
            summary = data.target_summary(data.read_csv(content), "target", problem_type)
            explain(result, summary, mark, explained="random_forest")
            end = time.time()
            times = [t for _, t in marks] + [end]
            per_model = " ".join(f"{n}={times[i + 1] - t:.1f}s" for i, (n, t) in enumerate(marks))
            log(
                f"{problem_type} rows={rows} mb={len(content) / 1048576:.1f} "
                f"total={end - start:.1f}s {per_model} peak_mb={peak_memory_mb()}"
            )
            # Larger sizes would only be slower.
            if end - start > BUDGET:
                break
    log("done")


if __name__ == "__main__":
    run(lambda line: print(line, flush=True))
