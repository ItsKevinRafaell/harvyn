"""Test end-to-end fungsi penghubung A: seed DB → kembalikan_stok → ubah_parameter.

Jalanin: env -u PYTHONPATH .venv/bin/python test_fungsi_a.py
"""
import os
import sys

from sqlalchemy import text

from db import engine, init_db
from fungsi_a import catat_event, kembalikan_stok, ubah_parameter


def main() -> None:
    for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
        if os.path.exists(f):
            os.remove(f)

    init_db()  # schema + seed

    # --- surat jalan dummy: lot 1 dipakai 300 kg, lalu dibatalin ---
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO rekomendasi (id, tanggal, parameter_id, versi_data, status)
            VALUES (1, '2027-01-10', 1, 1, 'draft')
        """))
        conn.execute(text("""
            INSERT INTO rekomendasi_detail (id, rekomendasi_id, panen_id, pesanan_id, jumlah_kg, alasan)
            VALUES (1, 1, 1, NULL, 300, 'demo')
        """))
        conn.execute(text("""
            INSERT INTO surat_jalan (id, rekomendasi_id, truk_id, rute_id, nomor, tanggal, status)
            VALUES (1, 1, 1, 1, 'SJ-001', '2027-01-10', 'issued')
        """))
        conn.execute(text("""
            INSERT INTO surat_jalan_detail (id, surat_jalan_id, rekomendasi_detail_id, berat_muat_kg)
            VALUES (1, 1, 1, 300)
        """))
        conn.execute(text("UPDATE panen SET qty_sisa_kg = 200 WHERE id = 1"))  # udah dipakai 300

    hasil = kembalikan_stok(1, "tes batal")
    assert hasil["lots"] == [{"panen_id": 1, "qty_sisa_kg": 500.0}], hasil
    with engine.connect() as c:
        assert c.execute(text("SELECT status FROM surat_jalan WHERE id=1")).scalar() == "cancelled"
    print("kembalikan_stok OK: 200 → 500 kg, surat jalan cancelled")

    # --- ubah_parameter ---
    r = ubah_parameter("susut_normal_pct", 0.06, "tes ubah")
    assert r == {"nama": "susut_normal_pct", "nilai_lama": 0.05, "nilai_baru": 0.06}, r
    r2 = ubah_parameter("susut_normal_pct", 0.05, "balikin")
    assert r2["nilai_lama"] == 0.06
    print("ubah_parameter OK: 0.05 → 0.06 → 0.05")

    # --- catat_event: event_log append-only ---
    eid = catat_event("agent", "tes", "panen", 1, nilai_lama={"a": 1}, nilai_baru={"a": 2})
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM event_log")).scalar() >= 3
        pelaku = c.execute(text("SELECT pelaku FROM event_log WHERE id = :e"), {"e": eid}).scalar()
        assert pelaku == "agent"
    print("catat_event OK")

    print("test_fungsi_a: SEMUA LOLOS")


if __name__ == "__main__":
    main()
