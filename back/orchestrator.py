"""HARVYN — orchestrator UC-2.1: event → snapshot → solver penuh → draf rekomendasi.

Solver sinkron (10 dtk time limit). Snapshot versi dipakai solver, hasilnya
disimpen ke rekomendasi + detail + pesanan_kurang.
"""
import json
from datetime import date

from sqlalchemy import text

from db import engine
from fungsi_a import catat_event
from solver import solve_dari_db


def _snapshot(conn, tanggal: str) -> dict:
    """Salinan data bernomor versi: lot valid, pesanan validated, parameter."""
    lots = [dict(r._mapping) for r in conn.execute(text("""
        SELECT p.id, p.berat_kg, p.qty_sisa_kg, p.kematangan_hari, p.kondisi
        FROM panen p WHERE p.status = 'valid'
          AND (p.qty_sisa_kg IS NULL OR p.qty_sisa_kg > 0)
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
    3 solver penuh (multi lot/pesanan/cadangan/truk)
    4 simpan rekomendasi + detail + pesanan_kurang
    """
    tanggal = tanggal or date.today().isoformat()

    with engine.begin() as conn:
        # ponytail: stale per tanggal — draf hari lain tetap draft. Demo 1 hari,
        # kalau multi-hari ganti ke "draf tanpa solusi terbaru jadi stale".
        conn.execute(text("""
            UPDATE rekomendasi SET status = 'stale'
            WHERE status IN ('draft', 'revised', 'needs_parameter') AND id != COALESCE(
                (SELECT baris_id FROM event_log
                 WHERE aksi = 'setujui_rekomendasi' AND nama_tabel = 'rekomendasi'
                 ORDER BY id DESC LIMIT 1), -1)
        """))
        snap = _snapshot(conn, tanggal)

    # --- solver penuh: baca ulang DB (lot + pesanan + cadangan + truk + param) ---
    if not snap["lots"] or not snap["pesanan"]:
        return {"status": "ga_cukup_data", "snapshot": snap}

    hasil = solve_dari_db(tanggal)
    if hasil["status"] != "ok":
        return {"status": hasil["status"], "snapshot": snap, **hasil}

    kirim = {o["id"]: 0 for o in snap["pesanan"]}
    for a in hasil["alokasi"]:
        if a.get("pesanan_id"):
            kirim[a["pesanan_id"]] += a["jumlah_kg"]

    # --- simpan draf + detail + kekurangan ---
    with engine.begin() as conn:
        cur = conn.execute(text("""
            INSERT INTO rekomendasi (tanggal, parameter_id, jenis, versi_data,
                                     snapshot_jsonb, keuntungan_perkiraan, status)
            VALUES (:t, 1, 'harian', :v, :snap, :untung, :st)
        """), {
            "t": tanggal, "v": snap["versi"],
            "snap": json.dumps(snap, default=str), "untung": hasil["keuntungan"],
            "st": "needs_parameter" if any(k["lewati_toleransi_kg"] > 0
                                           for k in hasil["kurang"]) else "draft",
        })
        rek_id = cur.lastrowid

        for k in hasil["kurang"]:
            conn.execute(text("""
                INSERT INTO pesanan_kurang (rekomendasi_id, pesanan_id, kurang_kg,
                                            lewati_toleransi_kg)
                VALUES (:rid, :oid, :kg, :lew)
            """), {"rid": rek_id, "oid": k["pesanan_id"], "kg": k["kurang_kg"],
                   "lew": k["lewati_toleransi_kg"]})

        for a in hasil["alokasi"]:
            conn.execute(text("""
                INSERT INTO rekomendasi_detail
                    (rekomendasi_id, panen_id, pesanan_id, pembeli_cadangan_id,
                     truk_id, jumlah_kg, alasan)
                VALUES (:rid, :pid, :oid, :cid, :tid, :kg, :alasan)
            """), {
                "rid": rek_id, "pid": a["panen_id"], "oid": a.get("pesanan_id"),
                "cid": a.get("pembeli_cadangan_id"),
                "tid": (hasil["truk_pakai"][0]["truk_id"] if hasil["truk_pakai"] else 1),
                "kg": a["jumlah_kg"], "alasan": a["alasan"],
            })
        # sisa lot tetap di lot — ga ada baris detail

        # UC-2.2 armada: kebutuhan truk tambahan dicatet di snapshot_jsonb
        # (rekomendasi_detail.truk_id NULL = belum ada truknya)
        if hasil.get("truk_kurang"):
            snap = {**snap, "truk_kurang": hasil["truk_kurang"]}
            conn.execute(text(
                "UPDATE rekomendasi SET snapshot_jsonb = :s WHERE id = :i"
            ), {"s": json.dumps(snap, default=str), "i": rek_id})

    catat_event("solver", "susun_rekomendasi", "rekomendasi", rek_id,
                nilai_baru={"versi": snap["versi"], "hasil": hasil,
                            "jumlah_pesanan": len(snap["pesanan"])})
    return {"status": "ok", "rekomendasi_id": rek_id, "versi": snap["versi"],
            "keuntungan": hasil["keuntungan"],
            "ke_pesanan": sum(kirim.values()),
            "ke_cadangan": sum(a["jumlah_kg"] for a in hasil["alokasi"]
                               if a.get("pembeli_cadangan_id")),
            "kurang": hasil["kurang"], "truk_pakai": hasil["truk_pakai"],
            "truk_kurang": hasil.get("truk_kurang", []),
            "pakai_truk": bool(hasil["truk_pakai"])}


if __name__ == "__main__":
    import os

    for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
        if os.path.exists(f):
            os.remove(f)
    from db import init_db
    init_db()

    # pesanan 300 kg validated → Rp645.000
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
