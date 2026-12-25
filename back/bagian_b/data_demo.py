"""Menyiapkan database untuk naskah demo. Jalankan dari folder back:

  python -m bagian_b.data_demo           membuat database baru di HARVYN_DB
  python -m bagian_b.data_demo --timpa   mengosongkan database yang sudah ada, setelah menyalinnya
"""
import argparse
import os
import sqlite3
import sys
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
    # seed.sql mengisi lot 1 setiap server menyala, jadi barisnya tidak dihapus. Statusnya diubah supaya solver
    # hanya menghitung laporan yang masuk saat demo, dan tanggalnya dimundurkan supaya tidak dikira panen ganda.
    ubah("""UPDATE panen SET status='expired', tanggal_panen=date('now','-30 days'), alasan_anomali='Lot contoh, tidak dipakai saat demo'
            WHERE id=1""")
    return salinan


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--timpa", action="store_true", help="kosongkan database yang sudah ada, setelah disalin")
    timpa, sudah_ada = a.parse_args().timpa, os.path.exists(DB_PATH)
    if sudah_ada and not timpa:
        print(f"{DB_PATH} sudah ada dan tidak diubah. Tambahkan --timpa untuk mengosongkannya. Isinya disalin dulu.")
        sys.exit(1)
    salinan = siapkan(os.path.dirname(os.path.abspath(DB_PATH)))
    if sudah_ada:
        print("Data lama disalin ke:", salinan)
    else:
        os.remove(salinan)  # salinan dari database yang baru saja dibuat, jadi tidak ada gunanya
    print("Data demo siap:", DB_PATH)
