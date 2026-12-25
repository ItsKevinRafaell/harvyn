"""Akses database dan waktu untuk bagian B.

Bagian B memakai engine sendiri ke berkas yang sama. Engine di db.py memakai satu
koneksi untuk semua thread (StaticPool), dan tulisan bersamaan di sana saling merusak.
Aturan: jangan memanggil kontrak.py di dalam blok `tulis()`, karena keduanya akan saling tunggu.
"""
import os
import threading
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, event, text

import kontrak
from db import DB_PATH

WIB = ZoneInfo("Asia/Jakarta")
engine_b = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False, "timeout": 10})
_kunci_kontrak = threading.RLock()


@event.listens_for(engine_b, "connect")
def _pragma(koneksi, _):
    koneksi.execute("PRAGMA journal_mode=WAL")
    koneksi.execute("PRAGMA busy_timeout=10000")
    koneksi.execute("PRAGMA foreign_keys=ON")


class GalatPengguna(Exception):
    """Pesan yang boleh ditampilkan apa adanya. `kode` menjadi status HTTP."""

    def __init__(self, pesan: str, kode: int = 422):
        super().__init__(pesan)
        self.kode = kode


def init_b() -> None:
    with open(os.path.join(os.path.dirname(__file__), "schema_b.sql"), encoding="utf-8") as f:
        sql = "\n".join(b.split("--")[0] for b in f.read().splitlines())
    with engine_b.begin() as c:
        for perintah in filter(str.strip, sql.split(";")):
            c.execute(text(perintah))


def tulis():
    return engine_b.begin()


def semua(sql: str, **nilai) -> list[dict]:
    with engine_b.connect() as c:
        return [dict(r._mapping) for r in c.execute(text(sql), nilai)]


def satu(sql: str, **nilai) -> dict | None:
    hasil = semua(sql, **nilai)
    return hasil[0] if hasil else None


def ubah(sql: str, **nilai) -> int:
    """Menjalankan satu perintah tulis. Mengembalikan jumlah baris yang berubah."""
    with tulis() as c:
        return c.execute(text(sql), nilai).rowcount


def catat(pelaku: str, aksi: str, tabel: str, baris_id, *, lama=None, baru=None, alasan=None, admin_id=None) -> int:
    with _kunci_kontrak:
        return kontrak.catat_event(pelaku, admin_id, aksi, tabel, baris_id, lama, baru, alasan)


def hitung_ulang(pemicu: str, tabel: str, baris_id) -> str:
    with _kunci_kontrak:
        return kontrak.hitung_ulang(pemicu, tabel, baris_id)


def kembalikan_stok(surat_jalan_id: int, alasan: str) -> list[dict]:
    with _kunci_kontrak:
        try:
            return kontrak.kembalikan_stok(surat_jalan_id, alasan)
        except AssertionError as e:
            raise GalatPengguna(str(e), 409) from None


def sekarang() -> datetime:
    return datetime.now(WIB)


def sesi_sekarang() -> str:
    jam = sekarang().hour
    return "pagi" if jam < 11 else "siang" if jam < 15 else "sore"


def kg(n: float) -> str:
    teks = f"{n:,.2f}".rstrip("0").rstrip(".")
    return teks.translate(str.maketrans(",.", ".,")) + " kg"


def rupiah(n: float) -> str:
    return ("-" if n < 0 else "") + "Rp" + f"{abs(round(n)):,}".replace(",", ".")
