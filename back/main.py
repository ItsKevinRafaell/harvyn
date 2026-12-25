"""HARVYN — FastAPI entry point.

Jalankan: env -u PYTHONPATH .venv/bin/uvicorn main:app --reload --port 8000
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import router
from bagian_b import api_b
from db import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    berhenti = api_b.mulai()
    yield
    berhenti()


app = FastAPI(title="HARVYN API", lifespan=lifespan)
# ponytail: allow_origin_regex, biar dev localhost:3000 & production domain 1 rule
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex="http://(localhost|127\\.0\\.0\\.1):.*",
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
api_b.daftarkan(app)
