"""Mengembalikan database ke awal naskah demo. Jalankan dari folder back: python -m bagian_b.demo

Database lama disalin dulu. Server boleh tetap menyala, asalkan memakai HARVYN_DB yang sama.
"""
import os
import sqlite3
from datetime import datetime

from db import DB_PATH, init_db

from .basis import engine_b, init_b, ubah


def siapkan(folder_salinan: str) -> str:
    """Mengembalikan lokasi salinan database lama."""
    init_db()
    init_b()
    salinan = os.path.join(folder_salinan, f"harvyn-{datetime.now():%Y%m%d-%H%M%S-%f}.db")
    koneksi, tujuan = engine_b.raw_connection(), sqlite3.connect(salinan)
    try:
        asli = koneksi.driver_connection
        asli.backup(tujuan)
        asli.execute("PRAGMA foreign_keys=OFF")
        with asli:
            for (tabel,) in asli.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
                asli.execute(f'DELETE FROM "{tabel}"')
        asli.execute("PRAGMA foreign_keys=ON")
    finally:
        tujuan.close()
        koneksi.close()
    init_db()
    # seed.sql mengisi lot 1 setiap server menyala. Barisnya dibiarkan ada supaya tidak diisi ulang,
    # tetapi ditolak supaya solver hanya menghitung laporan yang masuk saat demo.
    ubah("UPDATE panen SET status='rejected', alasan_anomali='Lot contoh, tidak dipakai saat demo' WHERE id=1")
    return salinan


if __name__ == "__main__":
    print("Data demo siap:", DB_PATH)
    print("Data lama disalin ke:", siapkan(os.path.dirname(os.path.abspath(DB_PATH))))
