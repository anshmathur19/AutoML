"""TEMPORARY: runs the benchmark on the server. Remove after measuring."""

import hashlib
import os
import threading

from fastapi import APIRouter, Header, HTTPException

from app import benchmark

router = APIRouter()
lines: list[str] = []
KEY_HASH = "4c5af6d2600fa78aba5564284c3b4f6dcb5d8a3f061023605ddde43986d2a8bd"


def work():
    try:
        benchmark.run(lines.append)
    except Exception as error:
        lines.append(f"failed: {type(error).__name__}: {error}")


@router.post("/bench")
def bench(x_key: str = Header("")):
    if hashlib.sha256(x_key.encode()).hexdigest() != KEY_HASH:
        raise HTTPException(404)
    if not lines:
        lines.append("started v4")
        lines.append(f"reported cpus={os.cpu_count()}")
        threading.Thread(target=work, daemon=True).start()
    return lines
