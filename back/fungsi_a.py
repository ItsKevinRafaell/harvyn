"""HARVYN — fungsi penghubung milik A (Kevin).

Hebert memanggil ini, ga boleh sentuh internalnya (kontrak final).
Semua aksi tercatat di event_log lewat catat_event.
"""
import json

from sqlalchemy import text

from db import engine


def catat_event(pelaku: str, aksi: str, nama_tabel: str, baris_id,
                nilai_lama=None, nilai_baru=None, alasan: str | None = None,
                admin_id: int | None = None) -> int:
    """Append-only ke event_log. Semua use case lewat sini."""
    with engine.begin() as conn:
        row = conn.execute(text("""
            INSERT INTO event_log (pelaku, admin_id, aksi, nama_tabel, baris_id,
                                   nilai_lama, nilai_baru, alasan)
            VALUES (:pelaku, :admin_id, :aksi, :tabel, :baris, :lama, :baru, :alasan)
        """), {
            "pelaku": pelaku, "admin_id": admin_id, "aksi": aksi, "tabel": nama_tabel,
            "baris": str(baris_id) if baris_id is not None else None,
            "lama": json.dumps(nilai_lama) if nilai_lama is not None else None,
            "baru": json.dumps(nilai_baru) if nilai_baru is not None else None,
            "alasan": alasan,
        })
        return row.lastrowid


def hitung_ulang(pemicu: str, id_data) -> dict:
    """B panggil saat lot jadi valid / pesanan berubah. Solver jalan langsung.

    Kontrak B: signature lama (pemicu, id_data) → dict; isinya delegasi ke
    orchestrator.jalankan_optimasi (1 sumber solver, bukan duplikat).
    """
    from orchestrator import jalankan_optimasi
    r = jalankan_optimasi()
    catat_event("solver", "hitung_ulang", "rekomendasi", None,
                nilai_baru={"pemicu": pemicu, "id_data": id_data,
                            "rekomendasi_id": r.get("rekomendasi_id"),
                            "status": r.get("status")})
    return {"diterima": True, "pemicu": pemicu, "id_data": id_data, "hasil": r}


def kembalikan_stok(surat_jalan_id: int, alasan: str) -> dict:
    """UC-1.5 / UC-3.4: batalin surat jalan → qty_sisa_kg lot balik.

    Returns: daftar {panen_id, qty_sisa_kg} terbaru.
    """
    with engine.begin() as conn:
        # kunci: surat jalan harus issued (ga dispatched/ga sudah dibatalkan)
        sj = conn.execute(text(
            "SELECT status FROM surat_jalan WHERE id = :i"
        ), {"i": surat_jalan_id}).fetchone()
        assert sj, f"surat jalan {surat_jalan_id} ga ada"
        assert sj.status == "issued", f"status {sj.status}, bukan issued — ga bisa dibatalin"

        details = conn.execute(text("""
            SELECT rd.panen_id, SUM(rd.jumlah_kg) AS kg
            FROM surat_jalan_detail sjd
            JOIN rekomendasi_detail rd ON rd.id = sjd.rekomendasi_detail_id
            WHERE sjd.surat_jalan_id = :sjid
            GROUP BY rd.panen_id
        """), {"sjid": surat_jalan_id}).fetchall()

        hasil = []
        for panen_id, kg in details:
            conn.execute(text("""
                UPDATE panen SET qty_sisa_kg = COALESCE(qty_sisa_kg, 0) + :kg
                WHERE id = :pid
            """), {"kg": kg, "pid": panen_id})
            sisa = conn.execute(text("SELECT qty_sisa_kg FROM panen WHERE id = :pid"),
                                {"pid": panen_id}).scalar()
            hasil.append({"panen_id": panen_id, "qty_sisa_kg": sisa})

        # pesanan yang tadinya allocated balik validated (bisa dialokasiin ulang)
        conn.execute(text("""
            UPDATE pesanan SET status = 'validated'
            WHERE status = 'allocated' AND id IN (
                SELECT rd.pesanan_id FROM surat_jalan_detail sjd
                JOIN rekomendasi_detail rd ON rd.id = sjd.rekomendasi_detail_id
                WHERE sjd.surat_jalan_id = :sjid AND rd.pesanan_id IS NOT NULL)
        """), {"sjid": surat_jalan_id})

        conn.execute(text("UPDATE surat_jalan SET status = 'cancelled', alasan = :alasan WHERE id = :sjid"),
                     {"alasan": alasan, "sjid": surat_jalan_id})

    catat_event("admin", "kembalikan_stok", "surat_jalan", surat_jalan_id,
                nilai_baru={"lots": hasil}, alasan=alasan)
    return {"lots": hasil}


def ubah_parameter(nama: str, nilai_baru, alasan: str) -> dict:
    """B panggil di UC-4.3 setelah admin terima saran. Update parameter_koperasi.

    cuaca_hari_ini satu-satunya string ('normal'|'hujan'), sisanya angka.
    """
    kolom_valid = {
        "harga_beli_per_kg", "biaya_panen_per_kg", "biaya_packing_per_kg",
        "biaya_transport_per_km", "margin_min_per_kg", "susut_normal_pct",
        "susut_hujan_pct", "tambahan_transport_hujan", "cuaca_hari_ini",
    }
    assert nama in kolom_valid, f"parameter {nama} ga dikenal"
    if nama == "cuaca_hari_ini":
        assert nilai_baru in ("normal", "hujan"), "cuaca: normal|hujan"
    else:
        nilai_baru = float(nilai_baru)

    with engine.begin() as conn:
        lama = conn.execute(text(f"SELECT {nama} FROM parameter_koperasi WHERE id = 1")).scalar()
        conn.execute(text(f"UPDATE parameter_koperasi SET {nama} = :v WHERE id = 1"), {"v": nilai_baru})

    catat_event("admin", "ubah_parameter", "parameter_koperasi", 1,
                nilai_lama={nama: lama}, nilai_baru={nama: nilai_baru}, alasan=alasan)
    return {"nama": nama, "nilai_lama": lama, "nilai_baru": nilai_baru}


def ubah_pesanan(pesanan_id: int, **fields) -> dict:
    """UC-1.7 — revisi order (jumlah_kg / harga_per_kg / tanggal_kirim / metode).

    Belum dispatched → update + balik ke validated (solver dipanggil router).
    """
    boleh = {"jumlah_kg", "harga_per_kg", "tanggal_kirim", "metode",
             "toleransi_kurang_pct"}
    assert fields and set(fields) <= boleh, f"field boleh: {sorted(boleh)}"
    if "jumlah_kg" in fields:
        assert fields["jumlah_kg"] > 0, "jumlah_kg harus > 0"
    if "harga_per_kg" in fields:
        assert fields["harga_per_kg"] > 0, "harga_per_kg harus > 0"

    with engine.begin() as conn:
        p = conn.execute(text("SELECT status FROM pesanan WHERE id = :i"),
                         {"i": pesanan_id}).fetchone()
        assert p, f"pesanan {pesanan_id} ga ada"
        assert p.status not in ("dispatched", "delivered", "cancelled"), \
            f"status {p.status}, ga bisa diubah"
        # allocated = stoknya udah dipotong surat jalan → batalin SJ dulu
        assert p.status != "allocated", \
            "status allocated — batalkan surat jalannya dulu (stok masih kepotong)"

        sets = ", ".join(f"{k} = :{k}" for k in fields)
        conn.execute(text(f"UPDATE pesanan SET {sets} WHERE id = :i"),
                     {**fields, "i": pesanan_id})
        conn.execute(text("UPDATE pesanan SET status = 'validated' WHERE id = :i"),
                     {"i": pesanan_id})

    catat_event("admin", "ubah_pesanan", "pesanan", pesanan_id,
                nilai_lama={"status": p.status}, nilai_baru=fields)
    return {"id": pesanan_id, "status": "validated", "diubah": list(fields)}


def minta_data_klien(pesanan_id: int) -> dict:
    """UC-1.5 — tombol 'Kirim permintaan pada klien' (sekali saja).

    Yang dicap cuma waktunya; pengiriman WA-nya tugas B (kirim_pesan).
    """
    with engine.begin() as conn:
        p = conn.execute(text(
            "SELECT status, permintaan_dikirim_pada FROM pesanan WHERE id = :i"
        ), {"i": pesanan_id}).fetchone()
        assert p, f"pesanan {pesanan_id} ga ada"
        assert p.status == "needs_info", f"status {p.status}, bukan needs_info"
        assert not p.permintaan_dikirim_pada, "permintaan udah dikirim sebelumnya"
        conn.execute(text("""
            UPDATE pesanan SET permintaan_dikirim_pada = CURRENT_TIMESTAMP
            WHERE id = :i
        """), {"i": pesanan_id})
    catat_event("admin", "minta_data_klien", "pesanan", pesanan_id)
    return {"id": pesanan_id, "permintaan_terkirim": True}


def lengkapi_pesanan(pesanan_id: int, tanggal_kirim: str,
                     toleransi_kurang_pct: float = 0) -> dict:
    """UC-1.6 — field yang kurang diisi → status validated (siap masuk solver)."""
    assert tanggal_kirim, "tanggal_kirim wajib"
    with engine.begin() as conn:
        p = conn.execute(text("SELECT status FROM pesanan WHERE id = :i"),
                         {"i": pesanan_id}).fetchone()
        assert p, f"pesanan {pesanan_id} ga ada"
        assert p.status == "needs_info", f"status {p.status}, bukan needs_info"
        conn.execute(text("""
            UPDATE pesanan SET tanggal_kirim = :t, toleransi_kurang_pct = :tol,
                   status = 'validated' WHERE id = :i
        """), {"t": tanggal_kirim, "tol": toleransi_kurang_pct, "i": pesanan_id})
    catat_event("admin", "lengkapi_pesanan", "pesanan", pesanan_id,
                nilai_lama={"status": "needs_info"},
                nilai_baru={"tanggal_kirim": tanggal_kirim,
                            "toleransi_kurang_pct": toleransi_kurang_pct})
    return {"id": pesanan_id, "status": "validated"}


_STOK_LEBIH = """
    SELECT p.id, COALESCE(p.qty_sisa_kg, p.berat_kg) AS sisa, SUM(rd.jumlah_kg) AS minta
    FROM rekomendasi_detail rd JOIN panen p ON p.id = rd.panen_id
    WHERE rd.rekomendasi_id = :i GROUP BY p.id
    HAVING SUM(rd.jumlah_kg) > COALESCE(p.qty_sisa_kg, p.berat_kg)
"""


def setujui_rekomendasi(rek_id: int) -> dict:
    """UC-3.2/3.3 — draf → approved + surat jalan `issued`.

    Idempoten via status check: bukan draft/revised → AssertionError.
    """
    with engine.begin() as conn:
        row = conn.execute(text(
            "SELECT status FROM rekomendasi WHERE id = :i"
        ), {"i": rek_id}).fetchone()
        assert row, f"rekomendasi {rek_id} ga ada"
        assert row.status in ("draft", "revised"), \
            f"status {row.status}, bukan draft — tombol dikunci"
        lebih = conn.execute(text(_STOK_LEBIH), {"i": rek_id}).fetchone()
        assert not lebih, "stok lot ga cukup — hitung ulang dulu"

        nomor = conn.execute(text(
            "SELECT 'SJ-' || printf('%04d', COALESCE(MAX(id), 0) + 1) FROM surat_jalan"
        )).scalar()
        cur = conn.execute(text("""
            INSERT INTO surat_jalan (rekomendasi_id, truk_id, rute_id, nomor, tanggal, status)
            VALUES (:rid, 1, 1, :no, date('now', 'localtime'), 'issued')
        """), {"rid": rek_id, "no": nomor})
        sj_id = cur.lastrowid
        conn.execute(text("""
            INSERT INTO surat_jalan_detail (surat_jalan_id, rekomendasi_detail_id, berat_muat_kg)
            SELECT :sj, rd.id, rd.jumlah_kg FROM rekomendasi_detail rd
            WHERE rd.rekomendasi_id = :rid
        """), {"sj": sj_id, "rid": rek_id})

        # stok lot dipotong di sini (1x per panen, jumlah semua baris detail);
        # kembalikan_stok mbatalin ini. Tanpa ini batal SJ malah nambah stok.
        for pid, kg in conn.execute(text("""
            SELECT panen_id, SUM(jumlah_kg) FROM rekomendasi_detail
            WHERE rekomendasi_id = :rid GROUP BY panen_id
        """), {"rid": rek_id}).fetchall():
            conn.execute(text("""
                UPDATE panen SET qty_sisa_kg = COALESCE(qty_sisa_kg, berat_kg) - :kg
                WHERE id = :pid
            """), {"kg": kg, "pid": pid})

        # pesanan yang dialokasiin → allocated (status sah gw, bukan B)
        conn.execute(text("""
            UPDATE pesanan SET status = 'allocated'
            WHERE status = 'validated' AND id IN (
                SELECT pesanan_id FROM rekomendasi_detail
                WHERE rekomendasi_id = :rid AND pesanan_id IS NOT NULL)
        """), {"rid": rek_id})

        conn.execute(text(
            "UPDATE rekomendasi SET status='approved', disetujui_pada=CURRENT_TIMESTAMP "
            "WHERE id=:i"), {"i": rek_id})

    catat_event("admin", "setujui_rekomendasi", "rekomendasi", rek_id,
                nilai_baru={"surat_jalan_id": sj_id, "nomor": nomor})
    return {"surat_jalan_id": sj_id, "nomor": nomor, "status": "issued"}


def tandai_berangkat(surat_jalan_id: int, timbang: dict[int, float],
                     admin_id: int | None = None) -> dict:
    """UC-3.3 — input berat timbang per detail + truk berangkat.

    timbang = {surat_jalan_detail_id: berat_timbang_kg} (dari Figma p.21).
    issued → dispatched. Timbang menimpa estimasi (berat_muat_kg).
    """
    assert timbang, "timbang ga boleh kosong"
    with engine.begin() as conn:
        sj = conn.execute(text("SELECT status FROM surat_jalan WHERE id = :i"),
                          {"i": surat_jalan_id}).fetchone()
        assert sj, f"surat jalan {surat_jalan_id} ga ada"
        assert sj.status == "issued", f"status {sj.status}, bukan issued"
        # guard hari ditutup: SJ udah issued berarti rekapnya masih terbuka —
        # kalau tanggal rekomendasinya udah ditutup, jangan biarkan berangkat
        tgl = conn.execute(text("""
            SELECT rk.tanggal FROM surat_jalan sj
            JOIN rekomendasi rk ON rk.id = sj.rekomendasi_id
            WHERE sj.id = :i
        """), {"i": surat_jalan_id}).fetchone()
        if tgl:
            st = conn.execute(text("SELECT status FROM rekap_harian WHERE tanggal = :t"),
                              {"t": tgl.tanggal}).fetchone()
            assert not st or st.status != "ditutup", \
                f"tanggal {tgl.tanggal} sudah ditutup — surat jalan terkunci"
        for det_id, kg in timbang.items():
            assert kg > 0, f"berat timbang {kg} harus > 0"
            n = conn.execute(text("""
                UPDATE surat_jalan_detail SET berat_muat_kg = :kg
                WHERE id = :d AND surat_jalan_id = :s
            """), {"kg": kg, "d": det_id, "s": surat_jalan_id}).rowcount
            assert n, f"surat_jalan_detail {det_id} ga ada di SJ ini"
        conn.execute(text("""
            UPDATE surat_jalan SET status = 'dispatched', berangkat_pada =
            CURRENT_TIMESTAMP WHERE id = :i
        """), {"i": surat_jalan_id})
        # pesanan yang dialokasiin → dispatched (udah bener-bener jalan)
        conn.execute(text("""
            UPDATE pesanan SET status = 'dispatched'
            WHERE status = 'allocated' AND id IN (
                SELECT rd.pesanan_id FROM surat_jalan_detail sjd
                JOIN rekomendasi_detail rd ON rd.id = sjd.rekomendasi_detail_id
                WHERE sjd.surat_jalan_id = :s AND rd.pesanan_id IS NOT NULL)
        """), {"s": surat_jalan_id})
    catat_event("admin", "tandai_berangkat", "surat_jalan", surat_jalan_id,
                nilai_lama={"status": "issued"},
                nilai_baru={"status": "dispatched", "timbang": timbang},
                admin_id=admin_id)
    return {"id": surat_jalan_id, "status": "dispatched"}


def tandai_diambil(pesanan_id: int, admin_id: int | None = None) -> dict:
    """UC-1.4 — pembeli ambil sendiri (metode 'diambil'): validated → dispatched
    (tanpa SJ / truk). Kontrak final: diambil sendiri = dispatched saat diambil."""
    with engine.begin() as conn:
        p = conn.execute(text("SELECT status, metode FROM pesanan WHERE id = :i"),
                         {"i": pesanan_id}).fetchone()
        assert p, f"pesanan {pesanan_id} ga ada"
        assert p.metode == "diambil", \
            f"metode {p.metode}, bukan diambil — lewat surat jalan"
        assert p.status in ("validated", "allocated"), \
            f"status {p.status}, ga bisa ditandai diambil"
        conn.execute(text(
            "UPDATE pesanan SET status = 'dispatched' WHERE id = :i"
        ), {"i": pesanan_id})
    catat_event("admin", "tandai_diambil", "pesanan", pesanan_id,
                nilai_lama={"status": p.status},
                nilai_baru={"status": "dispatched"}, admin_id=admin_id)
    return {"id": pesanan_id, "status": "dispatched"}


def _untung_rencana(conn, rek_id: int) -> int:
    """Keuntungan alokasi yang diubah admin, dengan rumus yang sama seperti solver."""
    p = conn.execute(text("SELECT * FROM parameter_koperasi WHERE id = 1")).fetchone()
    baris = conn.execute(text("""
        SELECT rd.jumlah_kg AS kg, COALESCE(ps.harga_per_kg, c.harga_acuan_per_kg, 0) AS harga,
               COALESCE(ps.metode, 'dikirim') AS metode,
               COALESCE(pb.rute_id, c.rute_id) AS rute_id
        FROM rekomendasi_detail rd
        LEFT JOIN pesanan ps ON ps.id = rd.pesanan_id
        LEFT JOIN pembeli pb ON pb.id = ps.pembeli_id
        LEFT JOIN pembeli c ON c.id = rd.pembeli_cadangan_id
        WHERE rd.rekomendasi_id = :i
    """), {"i": rek_id}).fetchall()
    biaya_kg = p.harga_beli_per_kg + p.biaya_panen_per_kg + p.biaya_packing_per_kg
    rute = {b.rute_id for b in baris if b.metode == "dikirim"}   # satu rute satu truk
    truk = [t.biaya_per_trip for t in conn.execute(text(
        "SELECT biaya_per_trip FROM truk WHERE aktif = 1 ORDER BY biaya_per_trip"))]
    return round(sum(b.kg * ((1 - p.susut_normal_pct) * b.harga - biaya_kg) for b in baris)
                 - sum(truk[:len(rute)]))


def revisi_rekomendasi(rek_id: int, alokasi_baru: list[dict], alasan: str) -> dict:
    """UC-3.3 — admin ubah alokasi draf sebelum setujui.

    alokasi_baru = [{panen_id, pesanan_id | pembeli_cadangan_id, jumlah_kg}]
    Draf jadi `revised`; alokasi lama diganti total, tercatat di batasan_admin_jsonb.
    """
    assert alokasi_baru, "alokasi_baru ga boleh kosong"
    with engine.begin() as conn:
        rek = conn.execute(text("SELECT status FROM rekomendasi WHERE id = :i"),
                           {"i": rek_id}).fetchone()
        assert rek, f"rekomendasi {rek_id} ga ada"
        assert rek.status in ("draft", "needs_parameter"), \
            f"status {rek.status}, bukan draft — kunci"

        conn.execute(text("DELETE FROM rekomendasi_detail WHERE rekomendasi_id = :i"),
                     {"i": rek_id})
        for a in alokasi_baru:
            kg = float(a["jumlah_kg"])
            assert kg > 0, "jumlah_kg harus > 0"
            oid, cid = a.get("pesanan_id"), a.get("pembeli_cadangan_id")
            assert bool(oid) != bool(cid), "isi pesanan_id ATAU pembeli_cadangan_id"
            conn.execute(text("""
                INSERT INTO rekomendasi_detail
                    (rekomendasi_id, panen_id, pesanan_id, pembeli_cadangan_id,
                     truk_id, jumlah_kg, alasan)
                VALUES (:rid, :pid, :oid, :cid, 1, :kg, :alasan)
            """), {"rid": rek_id, "pid": a["panen_id"], "oid": oid, "cid": cid,
                   "kg": kg, "alasan": f"revisi admin: {alasan}"})
        conn.execute(text("""
            UPDATE rekomendasi SET status = 'revised', alasan_revisi = :a,
                   batasan_admin_jsonb = :j WHERE id = :i
        """), {"a": alasan, "j": json.dumps(alokasi_baru), "i": rek_id})
        lebih = conn.execute(text(_STOK_LEBIH), {"i": rek_id}).fetchone()
        assert not lebih, (f"lot {lebih.id} cuma sisa {lebih.sisa:g} kg, "
                           f"diminta {lebih.minta:g} kg") if lebih else ""
        total = conn.execute(text(
            "SELECT COALESCE(SUM(jumlah_kg), 0) FROM rekomendasi_detail "
            "WHERE rekomendasi_id = :i"), {"i": rek_id}).scalar()
        untung = _untung_rencana(conn, rek_id)
        conn.execute(text("UPDATE rekomendasi SET keuntungan_perkiraan = :u WHERE id = :i"),
                     {"u": untung, "i": rek_id})

    catat_event("admin", "revisi_rekomendasi", "rekomendasi", rek_id,
                nilai_baru={"alokasi": alokasi_baru}, alasan=alasan)
    return {"id": rek_id, "status": "revised", "total_kg": total,
            "jumlah_alokasi": len(alokasi_baru), "keuntungan": untung}
