"""Self-check UC templat fallback: permintaan + notif + jelasan.

Jalanin: env -u PYTHONPATH .venv/bin/python test_templat.py
"""
import os

for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
    if os.path.exists(f):
        os.remove(f)

from sqlalchemy import text

from db import engine, init_db
from templat import template_jelasan, template_notif, template_permintaan

init_db()

# UC-1.5: pesanan needs_info (tanggal kosong)
with engine.begin() as c:
    c.execute(text("""
        INSERT INTO pesanan (pembeli_id, jenis, jumlah_kg, harga_per_kg,
                             metode, status)
        VALUES (1, 'tomat', 300, 7000, 'dikirim', 'needs_info')
    """))
r = template_permintaan(1)
assert r["pesanan_id"] == 1
assert "300 kg" in r["isi"] and "tanggal kirim" in r["isi"], r["isi"]
print("permintaan OK:", r["isi"])

# UC-3.2: surat jalan → notif petani + pembeli
with engine.begin() as c:
    c.execute(text("INSERT INTO pesanan (id, pembeli_id, jenis, jumlah_kg, "
                   "harga_per_kg, tanggal_kirim, metode, status) "
                   "VALUES (2, 1, 'tomat', 300, 7000, '2027-01-11', "
                   "'dikirim', 'validated')"))
    c.execute(text("INSERT INTO rekomendasi (id, tanggal, parameter_id, "
                   "keuntungan_perkiraan, status) "
                   "VALUES (1, '2027-01-10', 1, 645000, 'draft')"))
    c.execute(text("INSERT INTO rekomendasi_detail (rekomendasi_id, panen_id, "
                   "pesanan_id, truk_id, jumlah_kg, alasan) "
                   "VALUES (1, 1, 2, 1, 300, 'x')"))
    c.execute(text("INSERT INTO surat_jalan (id, rekomendasi_id, truk_id, "
                   "rute_id, nomor, tanggal, status) "
                   "VALUES (1, 1, 1, 1, 'SJ-0001', '2027-01-10', 'issued')"))
    c.execute(text("INSERT INTO surat_jalan_detail (surat_jalan_id, "
                   "rekomendasi_detail_id, berat_muat_kg) VALUES (1, 1, 300)"))
r = template_notif(1)
assert r["nomor"] == "SJ-0001"
assert len(r["petani"]) == 1 and "blok B" in r["petani"][0]["isi"], r
assert len(r["pembeli"]) == 1, r
assert "300 kg" in r["pembeli"][0]["isi"], r
assert any("300 kg" in p["isi"] for p in r["pembeli"]), r
print("notif OK:", r["petani"][0]["isi"], "|", r["pembeli"][0]["isi"])

# UC-2.3: jelasan rekomendasi
r = template_jelasan(1)
assert "645,000" in r["ringkasan"] and "pesanan #2" in r["ringkasan"], r
print("jelasan OK:", r["ringkasan"])

print("test_templat OK")
