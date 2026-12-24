"""Smoke test HARVYN backend — jalan tanpa server.

Check: PRAGMA WAL aktif, FK on, engine connect.
Jalanin: env -u PYTHONPATH .venv/bin/python smoke_test.py
"""
from sqlalchemy import text

from db import engine, init_db


def main() -> None:
    init_db()
    with engine.connect() as c:
        assert c.execute(text("PRAGMA journal_mode")).scalar() == "wal", "WAL ga aktif"
        assert c.execute(text("PRAGMA foreign_keys")).scalar() == 1, "FK ga aktif"
        assert c.execute(text("PRAGMA busy_timeout")).scalar() == 5000, "busy_timeout ga aktif"
    print("smoke_test: OK (wal, fk, busy_timeout)")


if __name__ == "__main__":
    main()
