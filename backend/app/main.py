import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import auth, bench_route, datasets, db, runs
from app.models import Base

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.environ["JWT_SECRET"]  # fail at startup, not at the first login
    Base.metadata.create_all(db.get_engine())  # creates missing tables only
    runs.mark_interrupted()
    yield


app = FastAPI(title="AutoML report API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").rstrip("/")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(datasets.router)
app.include_router(runs.router)
app.include_router(bench_route.router)


@app.get("/health")
def health():
    try:
        db.check_database()
        database = "ok"
    except Exception as error:
        # Log the type only: the message can contain the connection string.
        logging.error("Database check failed: %s", type(error).__name__)
        database = "error"
    return {"api": "ok", "database": database}
