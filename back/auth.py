"""HARVYN — login admin. 1 password env var (keputusan TECH_STACK).

Token = random hex, hidup di memori. Restart server = login ulang.
"""
import os
import secrets

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# ponytail: token di memori, single-process uvicorn. Redis/db kalau multi-worker.
_tokens: set[str] = set()

PASSWORD = os.getenv("HARVYN_ADMIN_PASSWORD", "admin123")

bearer = HTTPBearer(auto_error=False)


def login(password: str) -> str:
    if not secrets.compare_digest(password, PASSWORD):
        raise HTTPException(401, "password salah")
    t = secrets.token_hex(16)
    _tokens.add(t)
    return t


def auth(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> int:
    """Balikin admin_id (single admin = 1) — dipakai router buat catat_event."""
    if cred is None or cred.credentials not in _tokens:
        raise HTTPException(401, "login dulu")
    return 1
