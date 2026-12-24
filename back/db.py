"""HARVYN — SQLAlchemy engine + SQLite PRAGMA.

Semua write lewat 1 pool (StaticPool) — SQLite single-writer.
WAL bikin baca (dashboard) ga diblokir tulis (solver nyimpen hasil).
"""
import os

from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

DB_PATH = os.getenv("HARVYN_DB", os.path.join(os.path.dirname(__file__), "harvyn.db"))

engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _record):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL;")
    cur.execute("PRAGMA busy_timeout=5000;")
    cur.execute("PRAGMA foreign_keys=ON;")
    cur.close()


def init_db() -> None:
    """Jalankan schema.sql + seed.sql (kalau ada). Idempotent via IF NOT EXISTS."""
    from sqlalchemy import text

    here = os.path.dirname(__file__)
    with engine.begin() as conn:
        for fname in ("schema.sql", "seed.sql"):
            path = os.path.join(here, fname)
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    conn.execute(text(f.read()))
