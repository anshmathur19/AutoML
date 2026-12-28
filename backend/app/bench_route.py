"""TEMPORARY: runs the benchmark on the server. Remove after measuring."""

import hashlib
import os
import threading

from fastapi import APIRouter, Header, HTTPException

from app import benchmark

router = APIRouter()
lines: list[str] = []
KEY_HASH = "03c318282cdc11db278c221cab3f518410405e1f5fc9a9d5791c42882da7a9bc"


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
        lines.append("started v3")
        lines.append(f"reported cpus={os.cpu_count()}")
        threading.Thread(target=work, daemon=True).start()
    return lines
