"""HARVYN — SQLAlchemy engine + SQLite PRAGMA.

Tiap thread dapet koneksi sendiri (pool bawaan). Jangan StaticPool: 1 koneksi
dipake rame-rame bikin data ilang / Python crash. Tulis tetap antre di SQLite
lewat busy_timeout.
WAL bikin baca (dashboard) ga diblokir tulis (solver nyimpen hasil).
"""
import os

from sqlalchemy import create_engine, event

DB_PATH = os.getenv("HARVYN_DB", os.path.join(os.path.dirname(__file__), "harvyn.db"))

engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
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
    import os

    from sqlalchemy import text

    here = os.path.dirname(__file__)

    def exec_script(conn, path: str) -> None:
        with open(path, encoding="utf-8") as f:
            # sqlite3 ga bisa multi-statement dalam 1 execute → pecah per ";\n"
            # (pecah per titik-koma doang bahaya: angka desimal '0.05' aman karena
            #  diikuti digit, bukan newline — tapi tetap pecah di "; " di akhir baris)
            sql = f.read()
            for stmt in sql.split(";\n"):
                lines = [l for l in stmt.splitlines() if not l.strip().startswith("--")]
                body = "\n".join(lines).strip()
                if body:
                    if not body.endswith(";"):
                        body += ";"
                    conn.execute(text(body))

    with engine.begin() as conn:
        for fname in ("schema.sql", "seed.sql"):
            path = os.path.join(here, fname)
            if os.path.exists(path):
                exec_script(conn, path)
        # ponytail: migrasi manual minim. DB lama belum punya kolom baru →
        # ALTER ... ADD COLUMN; kalau udah ada, sqlite raise "duplicate column",
        # diabaikan. Kalau nambah kolom baru lagi, tambah baris di list ini.
        for ddl in (
            "ALTER TABLE pesan_wa ADD COLUMN oleh TEXT NOT NULL DEFAULT 'bot'",
            "ALTER TABLE rekap_harian ADD COLUMN status TEXT NOT NULL DEFAULT 'terbuka'",
        ):
            try:
                conn.execute(text(ddl))
            except Exception:  # noqa: BLE001 — kolom udah ada
                pass
