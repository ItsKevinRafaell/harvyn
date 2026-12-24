"""HARVYN — FastAPI entry point.

Jalankan: .venv/bin/uvicorn main:app --reload --port 8000
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from db import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="HARVYN API", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok"}
