"""HARVYN — orchestrator UC-2.1: event → snapshot → solver → draf rekomendasi.

Versi demo: solver keranjang kecil (lot 500, 1 pembeli + cadangan, 1 truk).
Ga pakai threading dulu — hitung_ulang sinkron, 10 dtk time limit cukup.
"""
import json
from datetime import date

from sqlalchemy import text

from db import engine
from fungsi_a import catat_event
from solver import solve_demo


def _snapshot(conn, tanggal: str) -> dict:
    """Salinan data bernomor versi: lot valid, pesanan validated, parameter."""
    lots = [dict(r._mapping) for r in conn.execute(text("""
        SELECT id, berat_kg, qty_sisa_kg, kematangan_hari, kondisi
        FROM panen WHERE status = 'valid' AND (qty_sisa_kg IS NULL OR qty_sisa_kg > 0)
    """))]
    pesanan = [dict(r._mapping) for r in conn.execute(text("""
        SELECT id, jumlah_kg, harga_per_kg, metode, toleransi_kurang_pct
        FROM pesanan WHERE status = 'validated'
    """))]
    row = conn.execute(text("SELECT * FROM parameter_koperasi WHERE id = 1")).fetchone()
    param = dict(row._mapping)
    versi = conn.execute(text(
        "SELECT COALESCE(MAX(versi_data), 0) + 1 FROM rekomendasi WHERE tanggal = :t"
    ), {"t": tanggal}).scalar()
    return {"versi": versi, "lots": lots, "pesanan": pesanan, "param": param}


def jalankan_optimasi(tanggal: str | None = None) -> dict:
    """Panggil saat lot jadi valid / pesanan validated (fungsi hitung_ulang).

    1 draf lama draft → stale
    2 snapshot versi baru
    3 solver
    4 simpan rekomendasi + detail + pesanan_kurang
    """
    tanggal = tanggal or date.today().isoformat()

    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE rekomendasi SET status = 'stale'
            WHERE tanggal = :t AND status = 'draft'
        """), {"t": tanggal})
        snap = _snapshot(conn, tanggal)

    # --- solver demo: lot pertama, pesanan pertama ---
    if not snap["lots"] or not snap["pesanan"]:
        return {"status": "ga_cukup_data", "snapshot": snap}

    lot = snap["lots"][0]
    pesanan = snap["pesanan"][0]
    param = snap["param"]
    truk = conn_truk()  # (kapasitas, biaya_trip)

    hasil = solve_demo(
        pesanan_kg=int(pesanan["jumlah_kg"]),
        lot_kg=int(lot["qty_sisa_kg"] or lot["berat_kg"]),
        cadangan_kapasitas=300,
        biaya_trip=truk["biaya_trip"],
    )

    # --- simpan draf + detail ---
    shortfall = max(0, int(pesanan["jumlah_kg"]) - int(hasil["ke_pesanan"]))
    toleransi_kg = pesanan["jumlah_kg"] * (pesanan.get("toleransi_kurang_pct") or 0) / 100
    kurang_di_luar_toleransi = max(0.0, shortfall - toleransi_kg)

    with engine.begin() as conn:
        cur = conn.execute(text("""
            INSERT INTO rekomendasi (tanggal, parameter_id, jenis, versi_data,
                                     snapshot_jsonb, keuntungan_perkiraan, status)
            VALUES (:t, 1, 'harian', :v, :snap, :untung, :st)
        """), {
            "t": tanggal, "v": snap["versi"],
            "snap": json.dumps(snap, default=str), "untung": hasil["keuntungan"],
            "st": "needs_parameter" if kurang_di_luar_toleransi > 0 else "draft",
        })
        rek_id = cur.lastrowid

        if shortfall > 0:
            conn.execute(text("""
                INSERT INTO pesanan_kurang (rekomendasi_id, pesanan_id, kurang_kg,
                                            lewati_toleransi_kg)
                VALUES (:rid, :oid, :kg, :lew)
            """), {"rid": rek_id, "oid": pesanan["id"], "kg": shortfall,
                   "lew": kurang_di_luar_toleransi})

        if hasil["ke_pesanan"] > 0:
            conn.execute(text("""
                INSERT INTO rekomendasi_detail
                    (rekomendasi_id, panen_id, pesanan_id, truk_id, jumlah_kg, alasan)
                VALUES (:rid, :pid, :oid, :tid, :kg, :alasan)
            """), {
                "rid": rek_id, "pid": lot["id"], "oid": pesanan["id"],
                "tid": 1, "kg": hasil["ke_pesanan"],
                "alasan": (f"Lot {lot['id']} {int(hasil['ke_pesanan'])} kg ke pesanan "
                           f"#{pesanan['id']} — harga jual tertinggi, 1 rute sama cadangan."),
            })
        if hasil["ke_cadangan"] > 0:
            conn.execute(text("""
                INSERT INTO rekomendasi_detail
                    (rekomendasi_id, panen_id, pembeli_cadangan_id, truk_id, jumlah_kg, alasan)
                VALUES (:rid, :pid, 2, :tid, :kg, :alasan)
            """), {
                "rid": rek_id, "pid": lot["id"], "tid": 1, "kg": hasil["ke_cadangan"],
                "alasan": (f"Sisa {int(hasil['ke_cadangan'])} kg dijual ke cadangan "
                           f"(kapasitas 300) daripada expired."),
            })
        if hasil["sisa"] > 0:
            # sisa tetap di lot — ga ada baris detail
            pass

    catat_event("solver", "susun_rekomendasi", "rekomendasi", rek_id,
                nilai_baru={"versi": snap["versi"], "hasil": hasil,
                            "jumlah_pesanan": len(snap["pesanan"])})
    return {"status": "ok", "rekomendasi_id": rek_id, "versi": snap["versi"], **hasil}


def conn_truk() -> dict:
    with engine.connect() as c:
        row = c.execute(text(
            "SELECT kapasitas_kg, biaya_per_trip FROM truk WHERE aktif = 1 ORDER BY id LIMIT 1"
        )).fetchone()
    return {"kapasitas": row[0], "biaya_trip": row[1]}


if __name__ == "__main__":
    import os

    for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
        if os.path.exists(f):
            os.remove(f)
    init_db = None
    from db import init_db
    init_db()

    # pesanan 300 kg validated
    with engine.begin() as c:
        c.execute(text("""
            INSERT INTO pesanan (id, pembeli_id, jenis, jumlah_kg, harga_per_kg,
                                 tanggal_kirim, metode, status)
            VALUES (1, 1, 'tomat', 300, 7000, '2027-01-11', 'dikirim', 'validated')
        """))
    r = jalankan_optimasi("2027-01-10")
    print(r)
    assert r["keuntungan"] == 645_000, r

    # pesanan berubah → 150 kg → draf lama stale, draf baru Rp337.500
    with engine.begin() as c:
        c.execute(text("UPDATE pesanan SET jumlah_kg = 150 WHERE id = 1"))
    r2 = jalankan_optimasi("2027-01-10")
    print(r2)
    assert r2["keuntungan"] == 337_500, r2

    with engine.connect() as c:
        stale = c.execute(text(
            "SELECT COUNT(*) FROM rekomendasi WHERE status = 'stale'"
        )).scalar()
        draft = c.execute(text(
            "SELECT COUNT(*) FROM rekomendasi WHERE status = 'draft'"
        )).scalar()
        assert stale == 1 and draft == 1, (stale, draft)
    print("orchestrator OK: 645k → 337.5k, draf lama stale, event tercatat")
