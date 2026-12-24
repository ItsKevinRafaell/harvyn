"""Self-check UC-2.2 armada: truk kurang → deteksi + sewa → hitung ulang.

Jalanin: env -u PYTHONPATH .venv/bin/python test_armada.py
"""
import os

for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
    if os.path.exists(f):
        os.remove(f)

from sqlalchemy import text

from db import engine, init_db
from solver import solve_dari_db

init_db()

with engine.begin() as c:
    c.execute(text("""
        INSERT INTO pesanan (pembeli_id, jenis, jumlah_kg, harga_per_kg,
                             tanggal_kirim, metode, status)
        VALUES (1, 'tomat', 300, 7000, '2027-01-11', 'dikirim', 'validated')
    """))

# baseline: 1 rute, 1 truk → cukup
h = solve_dari_db("2027-01-10")
assert h["keuntungan"] == 645_000, h
assert h["truk_kurang"] == [], h

# 2 rute, 1 truk → rute 2 ga keangkat
with engine.begin() as c:
    c.execute(text("INSERT INTO rute (id, nama, jarak_km) VALUES (2, 'Rute Pasar Kota', 20)"))
    c.execute(text("""INSERT INTO pembeli (id, rute_id, nama, no_wa, kanal,
                harga_acuan_per_kg, kondisi_diterima, is_cadangan)
                VALUES (3, 2, 'Pembeli Kota', '628133001', 'pasar', 8000, 'normal', 0)"""))
    c.execute(text("""INSERT INTO pesanan (pembeli_id, jumlah_kg, harga_per_kg,
                toleransi_kurang_pct, metode, status)
                VALUES (3, 300, 8000, 0, 'dikirim', 'validated')"""))
    c.execute(text("""INSERT INTO panen (id, petani_id, blok_id, tanggal_panen, sesi,
                urutan, berat_kg, qty_sisa_kg, kematangan_hari, warna, kondisi,
                status, sumber)
                VALUES (2, 1, 1, '2027-01-10', 'siang', 2, 400, 400, 28, 'merah',
                'normal', 'valid', 'form')"""))

h = solve_dari_db("2027-01-10")
assert h["truk_kurang"] == [
    {"rute_id": 2, "muat_kg": 300, "kapasitas_tersedia_kg": 0, "kurang_kg": 300}
], h["truk_kurang"]

# admin sewa truk → solver pake 2 truk, kekurangan ilang
with engine.begin() as c:
    c.execute(text("""INSERT INTO truk (kode, kapasitas_kg, kepemilikan,
                biaya_per_trip, aktif) VALUES ('TRK-SEWA-1', 500, 'sewa', 200000, 1)"""))

h = solve_dari_db("2027-01-10")
assert h["truk_kurang"] == [], h["truk_kurang"]
assert len(h["truk_pakai"]) == 2, h["truk_pakai"]
assert h["truk_pakai"][1]["truk_id"] == 2 and h["truk_pakai"][1]["rute_id"] == 2

print("test_armada OK: baseline 645k → truk_kurang rute 2 (300 kg) → sewa 2 truk")
