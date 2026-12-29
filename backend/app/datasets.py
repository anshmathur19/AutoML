from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app import data
from app.auth import current_user
from app.clean import clean
from app.samples import SAMPLES, load_sample

# Every route here needs a login. Nothing uploaded is stored.
router = APIRouter(dependencies=[Depends(current_user)])


@router.get("/samples")
def samples():
    return [{"name": name, **info} for name, info in SAMPLES.items()]


def load_frame(file: UploadFile | None, sample: str | None, target: str | None):
    """Return the cleaned data, its name, the target, the changes made and duplicates removed.

    The upload is closed, which deletes it.
    """
    try:
        if sample in SAMPLES:
            info = SAMPLES[sample]
            frame, changes, removed = clean(load_sample(sample))
            return frame, info["title"], target or info["target"], changes, removed
        if file and (file.filename or "").lower().endswith(".csv"):
            frame, changes, removed = clean(data.read_csv(file.file.read(data.MAX_BYTES + 1)))
            return frame, file.filename[-200:], target, changes, removed
        raise data.DataError("Choose a .csv file or a sample.")
    except data.DataError as error:
        raise HTTPException(400, str(error))
    finally:
        if file:
            file.file.close()


@router.post("/datasets/analyze")
def analyze(
    file: UploadFile | None = File(None),
    sample: str | None = Form(None),
    target: str | None = Form(None),
    problem_type: str | None = Form(None),
):
    if problem_type and problem_type not in data.PROBLEM_TYPES:
        raise HTTPException(422, "Unknown problem type.")
    frame, _, target, changes, removed = load_frame(file, sample, target)

    result = {**data.overview(frame), "duplicate_rows": removed, "changes": changes}
    result.update(target=target, summary=None, problem=None)
    if target:
        # A bad target keeps the preview, so the user can pick another.
        try:
            result["summary"] = data.target_summary(frame, target, problem_type)
        except data.DataError as error:
            result["problem"] = str(error)
    return result
