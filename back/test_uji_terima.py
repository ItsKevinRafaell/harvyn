"""Uji terima HARVYN — 5 item yang gw (A) pemilikinya. Lihat harvyn_kerjaan_kevin.md."""
import os

for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
    if os.path.exists(f):
        os.remove(f)

from sqlalchemy import text

from db import engine, init_db
from fungsi_a import revisi_rekomendasi, setujui_rekomendasi
from orchestrator import jalankan_optimasi

init_db()


def _pesanan(kg, tgl="2027-01-11"):
    with engine.begin() as c:
        return c.execute(text("""
            INSERT INTO pesanan (pembeli_id, jenis, jumlah_kg, harga_per_kg,
                                 tanggal_kirim, metode, status)
            VALUES (1, 'tomat', :kg, 7000, :tgl, 'dikirim', 'validated')
        """), {"kg": kg, "tgl": tgl}).lastrowid


def _sisa():
    with engine.connect() as c:
        return c.execute(text("SELECT qty_sisa_kg FROM panen WHERE id = 1")).scalar()


# 5. angka terkunci: 300 kg → Rp645.000
pid = _pesanan(300)
r = jalankan_optimasi("2027-01-10")
assert r["keuntungan"] == 645_000, r

# 1. lot 500 kg terpakai 300 kg → sisa 200 kg (revisi biar cuma 300 ke pesanan)
revisi_rekomendasi(r["rekomendasi_id"],
                   [{"panen_id": 1, "pesanan_id": pid, "jumlah_kg": 300}], "uji 1")
setujui_rekomendasi(r["rekomendasi_id"])
assert _sisa() == 200, _sisa()

# 3. setujui 2x → cuma 1 surat jalan
try:
    setujui_rekomendasi(r["rekomendasi_id"])
    raise SystemExit("harusnya gagal: setujui dobel")
except AssertionError as e:
    assert "bukan draft" in str(e), e
with engine.connect() as c:
    assert c.execute(text("SELECT COUNT(*) FROM surat_jalan")).scalar() == 1

# 2. draf stale → ga bisa disetujui (tanggal lain: 2x optimasi, draf pertama jadi stale)
with engine.begin() as c:
    c.execute(text("UPDATE panen SET qty_sisa_kg = 500 WHERE id = 1"))
    c.execute(text("UPDATE pesanan SET status = 'validated' WHERE id = :i"), {"i": pid})
rs1 = jalankan_optimasi("2027-01-09")        # draf versi 1
rs2 = jalankan_optimasi("2027-01-09")        # draf versi 2 → versi 1 jadi stale
assert rs2["rekomendasi_id"] != rs1["rekomendasi_id"]
with engine.connect() as c:
    st_lama = c.execute(text("SELECT status FROM rekomendasi WHERE id = :i"),
                        {"i": rs1["rekomendasi_id"]}).scalar()
assert st_lama == "stale", st_lama
try:
    setujui_rekomendasi(rs1["rekomendasi_id"])
    raise SystemExit("harusnya gagal: setujui draf stale")
except AssertionError as e:
    assert "stale" in str(e), e
# bersihin draf tanggal 2027-01-09 biar sisa tes ga keracunan
with engine.begin() as c:
    c.execute(text("DELETE FROM rekomendasi_detail WHERE rekomendasi_id IN "
                   "(SELECT id FROM rekomendasi WHERE tanggal = '2027-01-09')"))
    c.execute(text("DELETE FROM rekomendasi WHERE tanggal = '2027-01-09'"))

# 4. pasokan kurang → tetap ada draf + daftar kekurangan
with engine.begin() as c:
    c.execute(text("UPDATE pesanan SET jumlah_kg = 900 WHERE id = :i"), {"i": pid})
r3 = jalankan_optimasi("2027-01-10")
with engine.connect() as c:
    rek = c.execute(text("SELECT status FROM rekomendasi WHERE id = :i"),
                    {"i": r3["rekomendasi_id"]}).scalar()
    pk = c.execute(text("SELECT pesanan_id, kurang_kg, lewati_toleransi_kg "
                        "FROM pesanan_kurang WHERE rekomendasi_id = :i"),
                   {"i": r3["rekomendasi_id"]}).fetchone()
assert rek == "needs_parameter", rek
assert pk and pk.pesanan_id == pid and pk.kurang_kg == 400, tuple(pk) if pk else None

# 5. angka terkunci: 150 kg → Rp337.500
with engine.begin() as c:
    c.execute(text("UPDATE panen SET qty_sisa_kg = 500 WHERE id = 1"))
    c.execute(text("UPDATE pesanan SET jumlah_kg = 150 WHERE id = :i"), {"i": pid})
r4 = jalankan_optimasi("2027-01-10")
assert r4["keuntungan"] == 337_500, r4

# 6. pesanan allocated → ga boleh diubah/dibatalkan sebelum SJ dibatalkan
with engine.begin() as c:
    c.execute(text("UPDATE pesanan SET jumlah_kg = 300 WHERE id = :i"), {"i": pid})
    c.execute(text("UPDATE panen SET qty_sisa_kg = 500 WHERE id = 1"))
r5 = jalankan_optimasi("2027-01-11")
setujui_rekomendasi(r5["rekomendasi_id"])
from fungsi_a import ubah_pesanan
try:
    ubah_pesanan(pid, jumlah_kg=100)
    raise SystemExit("harusnya gagal: ubah pesanan allocated")
except AssertionError as e:
    assert "allocated" in str(e), e

print("uji terima OK: 1) sisa 300→200  2) stale ditolak  3) setujui 2x = 1 SJ  "
      "4) kurang 400 kg + draf  5) 645.000 / 337.500  6) allocated terkunci")
