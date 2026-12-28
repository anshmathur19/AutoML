from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app import data
from app.auth import current_user
from app.samples import SAMPLES, load_sample

# Every route here needs a login. Nothing uploaded is stored.
router = APIRouter(dependencies=[Depends(current_user)])


@router.get("/samples")
def samples():
    return [{"name": name, **info} for name, info in SAMPLES.items()]


@router.post("/datasets/analyze")
def analyze(
    file: UploadFile | None = File(None),
    sample: str | None = Form(None),
    target: str | None = Form(None),
    problem_type: str | None = Form(None),
):
    if problem_type and problem_type not in data.PROBLEM_TYPES:
        raise HTTPException(422, "Unknown problem type.")
    try:
        if sample in SAMPLES:
            frame = load_sample(sample)
            target = target or SAMPLES[sample]["target"]
        elif file and (file.filename or "").lower().endswith(".csv"):
            frame = data.read_csv(file.file.read(data.MAX_BYTES + 1))
        else:
            raise data.DataError("Choose a .csv file or a sample.")
    except data.DataError as error:
        raise HTTPException(400, str(error))

    result = {**data.overview(frame), "target": target, "summary": None, "problem": None}
    if target:
        # A bad target keeps the preview, so the user can pick another.
        try:
            result["summary"] = data.target_summary(frame, target, problem_type)
        except data.DataError as error:
            result["problem"] = str(error)
    return result
