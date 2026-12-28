"""Demo datasets that ship with scikit-learn, so nothing is downloaded."""

import numpy as np

SAMPLES = {
    "breast_cancer": {"title": "Breast cancer (binary)", "target": "diagnosis"},
    "wine": {"title": "Wine cultivars (multiclass)", "target": "cultivar"},
    "diabetes": {"title": "Diabetes progression (regression)", "target": "progression"},
    "leaky": {"title": "Breast cancer with a leaked column", "target": "diagnosis"},
}


def load_sample(name: str):
    # Imported here to keep server start-up fast.
    from sklearn import datasets

    if name == "diabetes":
        frame = datasets.load_diabetes(as_frame=True, scaled=False).frame
        return frame.rename(columns={"target": "progression"})
    if name == "wine":
        bunch = datasets.load_wine(as_frame=True)
        return bunch.frame.assign(target=bunch.target + 1).rename(columns={"target": "cultivar"})

    bunch = datasets.load_breast_cancer(as_frame=True)
    frame = bunch.frame.drop(columns="target")
    frame["diagnosis"] = np.array(bunch.target_names)[bunch.target]
    if name == "leaky":
        # A follow-up value recorded after diagnosis: it gives the answer away.
        noise = np.random.default_rng(42).integers(0, 3, len(frame))
        frame.insert(0, "treatment_sessions", np.where(frame["diagnosis"] == "malignant", 10, 0) + noise)
    return frame
