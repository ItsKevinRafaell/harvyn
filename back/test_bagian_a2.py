"""HARVYN — self-check UC-1.5/1.6/1.7, 2.4, 3.3 (lewat fungsi + DB nyata)."""
import os

for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
    if os.path.exists(f):
        os.remove(f)

from sqlalchemy import text

from db import engine, init_db
from fungsi_a import (lengkapi_pesanan, minta_data_klien, revisi_rekomendasi,
                      ubah_pesanan)
from orchestrator import jalankan_optimasi

init_db()


def _pesanan(kg=300, tgl="2027-01-11", status="validated", tol=0):
    with engine.begin() as c:
        cur = c.execute(text("""
            INSERT INTO pesanan (pembeli_id, jenis, jumlah_kg, harga_per_kg,
                                 tanggal_kirim, toleransi_kurang_pct, metode, status)
            VALUES (1, 'tomat', :kg, 7000, :tgl, :tol, 'dikirim', :st)
        """), {"kg": kg, "tgl": tgl, "tol": tol, "st": status})
        return cur.lastrowid


# --- UC-1.5: needs_info → minta data (sekali) → lengkapi → validated
pid = _pesanan(kg=300, tgl=None, status="needs_info")
assert minta_data_klien(pid)["permintaan_terkirim"] is True
try:
    minta_data_klien(pid)
    raise SystemExit("harusnya gagal: permintaan dobel")
except AssertionError as e:
    assert "udah dikirim" in str(e), e
assert lengkapi_pesanan(pid, "2027-01-11")["status"] == "validated"

# --- UC-1.7: revisi qty 300 → 150 → lewat orchestrator jadi Rp337.500
r = jalankan_optimasi("2027-01-10")
assert r["keuntungan"] == 645_000, r
ubah_pesanan(pid, jumlah_kg=150)
r = jalankan_optimasi("2027-01-10")
assert r["keuntungan"] == 337_500, r

# --- UC-2.4: qty 900 > lot 500 → shortfall 400, toleransi 0 → needs_parameter
ubah_pesanan(pid, jumlah_kg=900)
r = jalankan_optimasi("2027-01-10")
assert r["status"] == "ok", r
with engine.connect() as c:
    st = c.execute(text("SELECT status FROM rekomendasi WHERE id = :i"),
                   {"i": r["rekomendasi_id"]}).scalar()
    pk = c.execute(text("""SELECT kurang_kg, lewati_toleransi_kg FROM pesanan_kurang
                           WHERE rekomendasi_id = :i"""),
                   {"i": r["rekomendasi_id"]}).fetchone()
assert st == "needs_parameter", st
assert pk.kurang_kg == 400 and pk.lewati_toleransi_kg == 400, tuple(pk)

# toleransi 50% → kurang 400 vs toleransi 450 → ga lewat toleransi → draft
ubah_pesanan(pid, jumlah_kg=900)
with engine.begin() as c:
    c.execute(text("UPDATE pesanan SET toleransi_kurang_pct = 50 WHERE id = :i"), {"i": pid})
r = jalankan_optimasi("2027-01-10")
with engine.connect() as c:
    st = c.execute(text("SELECT status FROM rekomendasi WHERE id = :i"),
                   {"i": r["rekomendasi_id"]}).scalar()
assert st == "draft", st

# --- UC-3.3: revisi alokasi draf → revised, total kg sesuai revisi
rek = r["rekomendasi_id"]
rev = revisi_rekomendasi(rek, [
    {"panen_id": 1, "pesanan_id": pid, "jumlah_kg": 250},
    {"panen_id": 1, "pembeli_cadangan_id": 2, "jumlah_kg": 100},
], "pindahin 100 kg ke cadangan")
assert rev["status"] == "revised" and rev["total_kg"] == 350, rev
with engine.connect() as c:
    n = c.execute(text("SELECT COUNT(*) FROM rekomendasi_detail WHERE rekomendasi_id = :i"),
                  {"i": rek}).scalar()
assert n == 2, n
try:
    revisi_rekomendasi(rek, [{"panen_id": 1, "pesanan_id": pid, "jumlah_kg": 10}], "x")
    raise SystemExit("harusnya gagal: revisi kedua")
except AssertionError as e:
    assert "bukan draft" in str(e), e

print("test_bagian_a2 OK: needs_info→lengkapi, revisi qty 645k→337.5k, "
      "shortfall needs_parameter, revisi alokasi 350 kg")
