"""Self-check UC-P1/P3 master CRUD, UC-3.4 cooldown, UC-T2 audit."""
import os

for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
    if os.path.exists(f):
        os.remove(f)

from sqlalchemy import text

from db import engine, init_db
from master import (audit, bot_boleh_balas, catat_pesan_wa, petani_terdaftar,
                    tambah, ubah)

init_db()

# --- UC-P1: tambah petani + cek whitelist (nomor asing → None)
p = tambah("petani", {"nama": "Bu Wati", "no_wa": "628111002"}, admin_id=1)
assert p["id"] == 2 and p["diisi"] == ["nama", "no_wa"], p
assert petani_terdaftar("628111002")["nama"] == "Bu Wati"
assert petani_terdaftar("628999999") is None
try:
    tambah("petani", {"nama": "Dobel", "no_wa": "628111002"})
    raise SystemExit("harusnya gagal: no_wa dobel")
except AssertionError as e:
    assert "duplikat" in str(e), e

# nonaktifkan → whitelist nolak (aktif 0)
ubah("petani", 2, {"aktif": 0}, admin_id=1)
assert petani_terdaftar("628111002")["aktif"] == 0

# --- UC-P3: blok baru tanpa petani boleh, varietas ngawur ditolak
b = tambah("blok", {"kode": "C", "varietas_id": 1, "rute_id": 1,
                    "kapasitas_kg": 1200, "tanggal_tanam": "2026-12-01",
                    "status": "baru_tanam"}, admin_id=1)
assert b["id"] == 2, b
try:
    tambah("blok", {"kode": "D", "varietas_id": 99, "rute_id": 1,
                    "kapasitas_kg": 100})
    raise SystemExit("harusnya gagal: varietas ga ada (FK)")
except AssertionError as e:
    assert "referensi" in str(e), e
try:
    tambah("blok", {"kode": "E", "varietas_id": 1, "rute_id": 1,
                    "kapasitas_kg": 100, "status": "ngawur"})
    raise SystemExit("harusnya gagal: status blok ngawur")
except AssertionError as e:
    assert "status blok" in str(e), e
try:
    tambah("blok", {"kode": "F", "varietas_id": 1, "rute_id": 1,
                    "kapasitas_kg": -5})
    raise SystemExit("harusnya gagal: kapasitas negatif (CHECK)")
except AssertionError as e:
    assert "batas" in str(e), e

# pindah blok ke petani lain = update (history event_log tetep ada)
ubah("blok", 2, {"petani_id": 1, "status": "produksi"}, admin_id=1)
ev = audit(nama_tabel="blok", baris_id="2", aksi="ubah_master")
assert ev and '"petani_id": 1' in ev[0]["nilai_baru"], ev[:1]

# --- UC-P2: truk + pembeli cadangan baru
t = tambah("truk", {"kode": "TRK-2", "kapasitas_kg": 800,
                    "kepemilikan": "sewa", "biaya_per_trip": 120000}, admin_id=1)
assert t["id"] == 2
pb = tambah("pembeli", {"nama": "Toko B", "harga_acuan_per_kg": 5500,
                        "is_cadangan": 1, "kapasitas_harian_kg": 200}, admin_id=1)
assert pb["id"] == 3

# kolom ngawur diabaikan (ga bisa inject kolom)
x = tambah("truk", {"kode": "TRK-3", "kapasitas_kg": 500, "kolom_jahat": 1},
           admin_id=1)
assert x["diisi"] == ["kapasitas_kg", "kode"], x

# --- UC-3.4: cooldown 30 menit setelah admin (manusia) balas
assert bot_boleh_balas(1) is True          # belum ada pesan manusia
catat_pesan_wa(1, "halo pak", "admin", oleh="manusia")
assert bot_boleh_balas(1) is False         # barusan → bot mundur
with engine.begin() as c:                  # majuin waktu 31 menit ke belakang
    c.execute(text("UPDATE pesan_wa SET waktu = datetime('now', '-31 minutes') "
                   "WHERE oleh = 'manusia'"))
assert bot_boleh_balas(1) is True          # cooldown habis → bot lanjut
catat_pesan_wa(1, "notif sistem", "bot", oleh="bot")
assert bot_boleh_balas(2) is True          # kontak lain ga kena cooldown

# --- UC-T2: audit filter
assert len(audit(nama_tabel="petani")) >= 2
assert audit(aksi="aksi_yang_ga_ada") == []
assert len(audit(limit=3)) == 3
row = audit(nama_tabel="petani", aksi="tambah_master")[0]
assert row["admin_id"] == 1 and row["pelaku"] == "admin", row

print("test_master OK: whitelist petani, blok FK/CHECK/status, truk+pembeli, "
      "cooldown 30 mnt, audit filter")
