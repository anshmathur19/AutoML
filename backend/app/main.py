import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db

load_dotenv()

app = FastAPI(title="AutoML report API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").rstrip("/")],
    allow_methods=["*"],
    allow_headers=["*"],
)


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
