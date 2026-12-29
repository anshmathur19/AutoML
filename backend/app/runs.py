"""Training runs: one at a time, in a background thread, polled by the browser."""

import logging
import threading

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import data, db
from app.auth import current_user
from app.datasets import load_frame
from app.db import get_session
from app.models import Run, User

router = APIRouter(prefix="/runs")
# Held for the whole run: the server has memory and CPU for only one.
busy = threading.Lock()

STEPS = {
    "dummy": "Training the dummy baseline (1 of 3)",
    "linear": "Training the linear model (2 of 3)",
    "random_forest": "Training the random forest (3 of 3)",
    "importance": "Finding which columns matter",
    "warnings": "Checking for problems",
}


def mark_interrupted():
    """At start-up: a run still marked running died with the previous server."""
    with Session(db.get_engine()) as session:
        session.execute(
            update(Run)
            .where(Run.status == "running")
            .values(status="failed", error="The server restarted during this run. Please start it again.")
        )
        session.commit()


def save(run_id: int, **values):
    # A short session per update, so no connection is held while training.
    with Session(db.get_engine()) as session:
        session.execute(update(Run).where(Run.id == run_id).values(**values))
        session.commit()


def work(run_id: int, features, y, problem_type: str, report: dict):
    try:
        # Imported here to keep server start-up fast.
        from app.explain import explain
        from app.train import train

        save(run_id, step="Loading the training library")
        def progress(name):
            save(run_id, step=STEPS[name])

        result = train(features, y, problem_type, progress)
        report.update(explain(result, report["summary"], progress))
        report["models"] = {
            key: result[key] for key in ("metric", "train_rows", "test_rows", "results", "winner")
        }
        save(run_id, status="done", step="Done", report=report, error=None)
    except Exception as error:
        # Type only: the message can quote values from the user's data.
        logging.error("Run %s failed: %s", run_id, type(error).__name__)
        save(run_id, status="failed", error="Training failed on this data.")
    finally:
        busy.release()


def start(*args):
    threading.Thread(target=work, args=args, daemon=True).start()


@router.post("", status_code=202)
def create_run(
    file: UploadFile | None = File(None),
    sample: str | None = Form(None),
    target: str | None = Form(None),
    problem_type: str | None = Form(None),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    if problem_type and problem_type not in data.PROBLEM_TYPES:
        raise HTTPException(422, "Unknown problem type.")
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "The server is busy with another run. Try again in a few minutes.")
    started = False
    try:
        frame, source, target, changes, removed = load_frame(file, sample, target)
        if not target:
            raise HTTPException(400, "Pick a target column.")
        try:
            features, y, kind, _ = data.prepare(frame, target, problem_type)
            summary = data.target_summary(frame, target, problem_type)
        except data.DataError as error:
            raise HTTPException(400, str(error))
        overview = data.overview(frame)
        del overview["preview"]  # raw rows are never stored
        overview["duplicate_rows"] = removed
        summary["duplicates_removed"] = removed
        report = {"data": overview, "summary": summary, "changes": changes}
        run = Run(user_id=user.id, source=source, target=target)
        session.add(run)
        session.commit()
        run_id = run.id
        start(run_id, features, y, kind, report)
        started = True  # the thread now releases the lock
        return {"id": run_id}
    finally:
        if not started:
            busy.release()


def describe(run: Run) -> dict:
    fields = ("id", "source", "target", "status", "step", "error")
    return {**{name: getattr(run, name) for name in fields}, "created_at": run.created_at.isoformat() + "Z"}


@router.get("")
def list_runs(user: User = Depends(current_user), session: Session = Depends(get_session)):
    mine = select(Run).where(Run.user_id == user.id).order_by(Run.id.desc())
    return [describe(run) for run in session.scalars(mine)]


@router.get("/{run_id}")
def get_run(run_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    run = session.get(Run, run_id)
    # Same answer for "not yours" and "does not exist".
    if not run or run.user_id != user.id:
        raise HTTPException(404, "Report not found.")
    return {**describe(run), "report": run.report}
