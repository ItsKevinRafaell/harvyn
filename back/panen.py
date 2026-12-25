"""HARVYN — panen: catat manual, anomaly check, perbaikan, tolak (UC-1.2).

Anomaly rules (dari Figma p.7): berat > kapasitas blok → anomaly.
Solver cuma ambil panen status 'valid'.
"""
from datetime import date

from sqlalchemy import text

from db import engine
from fungsi_a import catat_event


def _blok(conn, blok_id: int) -> dict:
    b = conn.execute(text("""
        SELECT b.id, b.kode, b.kapasitas_kg, b.varietas_id,
               v.hari_matang_min, v.umur_simpan_hari
        FROM blok b JOIN varietas v ON v.id = b.varietas_id
        WHERE b.id = :i
    """), {"i": blok_id}).fetchone()
    assert b, f"blok {blok_id} ga ada"
    return dict(b._mapping)


def catat_panen(blok_id: int, berat_kg: float, kondisi: str = "normal",
                kematangan_hari: int | None = None, sumber: str = "form",
                admin_id: int | None = None) -> dict:
    """UC-1.2 — admin / agent catat panen.

    berat > kapasitas blok → status `anomaly` (perlu admin periksa);
    selain itu langsung `valid` (masuk solver). qty_sisa = berat (belum dipakai).
    """
    assert berat_kg > 0, "berat_kg harus > 0"
    assert kondisi in ("normal", "memar", "hujan"), f"kondisi: normal|memar|hujan"
    with engine.begin() as conn:
        b = _blok(conn, blok_id)
        anomaly = berat_kg > b["kapasitas_kg"]
        alasan = (f"berat {berat_kg:g} kg melebihi kapasitas blok "
                  f"{b['kapasitas_kg']:g} kg") if anomaly else None
        cur = conn.execute(text("""
            INSERT INTO panen (petani_id, blok_id, tanggal_panen, berat_kg,
                               qty_sisa_kg, kematangan_hari, kondisi, status,
                               alasan_anomali, sumber)
            VALUES (:p, :b, date('now'), :kg, :kg, :matang, :kondisi, :st,
                    :alasan, :sumber)
        """), {"p": None, "b": blok_id, "kg": berat_kg, "matang": kematangan_hari,
               "kondisi": kondisi,
               "st": "anomaly" if anomaly else "valid",
               "alasan": alasan, "sumber": sumber})
        pid = cur.lastrowid
    catat_event("agent" if sumber != "form" else "admin", "catat_panen", "panen",
                pid, nilai_baru={"blok_id": blok_id, "berat_kg": berat_kg,
                                 "status": "anomaly" if anomaly else "valid",
                                 "alasan_anomali": alasan},
                admin_id=admin_id)
    return {"id": pid, "status": "anomaly" if anomaly else "valid",
            "alasan_anomali": alasan}


def periksa_panen(panen_id: int, keputusan: str, berat_benar: float | None = None,
                  kondisi: str | None = None, alasan: str = "",
                  admin_id: int | None = None) -> dict:
    """UC-1.2 — admin periksa laporan: terima (valid) / tolak (rejected).

    berat_benar / kondisi = koreksi angka sebelum divalidin (Figma p.7 form).
    """
    assert keputusan in ("terima", "tolak"), "keputusan: terima|tolak"
    if keputusan == "terima":
        assert berat_benar is None or berat_benar > 0, "berat_benar harus > 0"
    assert alasan or keputusan == "terima", "tolak wajib ada alasan"
    with engine.begin() as conn:
        p = conn.execute(text("SELECT status FROM panen WHERE id = :i"),
                         {"i": panen_id}).fetchone()
        assert p, f"panen {panen_id} ga ada"
        assert p.status in ("pending", "anomaly"), \
            f"status {p.status}, bukan pending/anomaly"
        if keputusan == "terima":
            sets, params = "status = 'valid', alasan_anomali = NULL", {}
            if berat_benar is not None:
                sets += ", berat_kg = :kg, qty_sisa_kg = :kg"
                params["kg"] = berat_benar
            if kondisi:
                sets += ", kondisi = :kond"
                params["kond"] = kondisi
            conn.execute(text(f"UPDATE panen SET {sets} WHERE id = :i"),
                         {**params, "i": panen_id})
        else:
            conn.execute(text("""
                UPDATE panen SET status = 'rejected', alasan_anomali = :a
                WHERE id = :i
            """), {"a": alasan, "i": panen_id})
    catat_event("admin", f"panen_{keputusan}", "panen", panen_id,
                nilai_lama={"status": p.status},
                nilai_baru={"status": "valid" if keputusan == "terima"
                            else "rejected", "alasan": alasan},
                alasan=alasan, admin_id=admin_id)
    return {"id": panen_id,
            "status": "valid" if keputusan == "terima" else "rejected"}


def daftar_panen(status: str | None = None) -> list[dict]:
    """Semua laporan panen (Figma p.7 tabel), filter status opsional."""
    q = """
        SELECT p.id, p.tanggal_panen, p.berat_kg, p.qty_sisa_kg,
               p.kematangan_hari, p.kondisi, p.status, p.alasan_anomali,
               b.kode AS blok, b.kapasitas_kg, pt.nama AS petani
        FROM panen p
        JOIN blok b ON b.id = p.blok_id
        LEFT JOIN petani pt ON pt.id = p.petani_id
    """
    params: dict = {}
    if status:
        q += " WHERE p.status = :st"
        params["st"] = status
    q += " ORDER BY p.id DESC LIMIT 100"
    with engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(text(q), params).fetchall()]


if __name__ == "__main__":
    import os

    for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
        if os.path.exists(f):
            os.remove(f)
    from db import init_db
    init_db()

    # normal → langsung valid
    r = catat_panen(1, 500, kematangan_hari=28)
    assert r["status"] == "valid", r

    # melebihi kapasitas (blok 1 = 5000 kg) → anomaly
    r2 = catat_panen(1, 6000, kematangan_hari=25)
    assert r2["status"] == "anomaly" and r2["alasan_anomali"], r2

    # periksa: koreksi berat → valid
    r3 = periksa_panen(r2["id"], "terima", berat_benar=5000, alasan="sesuai kapasitas")
    assert r3["status"] == "valid", r3

    # periksa: tolak
    r4 = catat_panen(1, 9000, kematangan_hari=25)
    r5 = periksa_panen(r4["id"], "tolak", alasan="salah lapor")
    assert r5["status"] == "rejected", r5

    # dobel periksa → 422 (status locked)
    try:
        periksa_panen(r4["id"], "terima")
        raise SystemExit("harusnya ditolak")
    except AssertionError as e:
        assert "bukan pending" in str(e), e

    d = daftar_panen()
    assert len(d) == 4, len(d)  # valid + anomaly→valid + anomaly→rejected + rejected
    print("panen OK: valid → anomaly → perbaiki → tolak → dobel ditolak")
