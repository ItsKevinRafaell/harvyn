"""HARVYN — UC-4.1..4.5: realisasi aktual → selisih → diagnosa → saran → tutup hari.

Rencana vs aktual dihitung pakai rumus yang SAMA (hitung_margin), selisih
dipecah additive: volume → susut → harga → transport (urutan substitusi,
jumlah keempatnya == margin_aktual − margin_rencana, persis).
"""
from sqlalchemy import text

from db import engine
from fungsi_a import catat_event, ubah_parameter
from hitung_margin import InputMargin, hitung_margin


def _param(conn) -> dict:
    row = conn.execute(text("SELECT * FROM parameter_koperasi WHERE id = 1")).fetchone()
    return dict(row._mapping)


def _margin(p: dict, kg_dikirim: float, susut: float, harga: float, transport: float) -> int:
    """Margin satu order: kg_terjual = kg_dikirim*(1−susut). p = parameter_koperasi."""
    return hitung_margin(InputMargin(
        kg_jual=kg_dikirim * (1 - susut),
        kg_dikirim=kg_dikirim,
        harga_jual_per_kg=harga,
        harga_beli_per_kg=p["harga_beli_per_kg"],
        biaya_panen_per_kg=p["biaya_panen_per_kg"],
        biaya_packing_per_kg=p["biaya_packing_per_kg"],
        biaya_transport=transport,
    ))


# Baris rencana yang benar-benar disetujui dan tidak dibatalkan
_DISETUJUI = "SELECT rekomendasi_id FROM surat_jalan WHERE status != 'cancelled'"


def ongkos_rencana(conn, pesanan_id: int) -> int:
    """Bagian ongkos truk untuk satu pesanan. Satu truk satu ongkos, dibagi menurut
    berat pesanan yang diantar. Pesanan ambil sendiri tidak memakai truk → 0."""
    r = conn.execute(text(f"""
        SELECT t.biaya_per_trip AS biaya,
               SUM(CASE WHEN p.id = :i THEN rd.jumlah_kg ELSE 0 END) AS kg,
               SUM(rd.jumlah_kg) AS total
        FROM rekomendasi_detail rd
        JOIN pesanan p ON p.id = rd.pesanan_id AND p.metode = 'dikirim'
        JOIN surat_jalan s ON s.rekomendasi_id = rd.rekomendasi_id AND s.status != 'cancelled'
        JOIN truk t ON t.id = s.truk_id
        WHERE rd.rekomendasi_id = (SELECT MAX(x.rekomendasi_id) FROM rekomendasi_detail x
                                   WHERE x.pesanan_id = :i AND x.rekomendasi_id IN ({_DISETUJUI}))
    """), {"i": pesanan_id}).fetchone()
    return round(r.biaya * r.kg / r.total) if r and r.total else 0


def _cek_terbuka(conn, tanggal: str) -> None:
    """Guard hari ditutup: rekap terkunci, jangan diubah lagi."""
    st = conn.execute(text("SELECT status FROM rekap_harian WHERE tanggal = :t"),
                      {"t": tanggal}).fetchone()
    assert not st or st.status != "ditutup", \
        f"tanggal {tanggal} sudah ditutup — rekap terkunci, buka lagi dulu kalau mau ubah"


def input_realisasi(pesanan_id: int, kg_dikirim: float, kg_diterima: float,
                    harga_final_per_kg: float, biaya_transport: float = 0,
                    hasil: str = "penuh", panen_id: int | None = None) -> dict:
    """UC-4.1 — admin input kenyataan pengiriman. Pesanan → delivered.

    Satu pesanan punya satu realisasi: mencatat lagi berarti mengoreksi yang lama."""
    assert kg_diterima <= kg_dikirim, "kg_diterima ga boleh > kg_dikirim"
    assert kg_dikirim > 0, "kg_dikirim harus > 0"
    with engine.begin() as conn:
        p = _param(conn)
        # hari yang dikunci = tanggal rekomendasi yang disetujui (bukan tanggal_kirim,
        # yang bisa besok), karena realisasi dihitung per rekap harian rekomendasi
        tgl = conn.execute(text("""
            SELECT rk.tanggal FROM rekomendasi rk
            JOIN rekomendasi_detail rd ON rd.rekomendasi_id = rk.id
            WHERE rd.pesanan_id = :i
            ORDER BY rk.id DESC LIMIT 1
        """), {"i": pesanan_id}).fetchone()
        if tgl:
            _cek_terbuka(conn, tgl.tanggal)
        pes = conn.execute(text("SELECT status FROM pesanan WHERE id = :i"),
                           {"i": pesanan_id}).fetchone()
        assert pes, f"pesanan {pesanan_id} ga ada"
        assert pes.status in ("allocated", "dispatched", "delivered"), \
            f"pesanan {pesanan_id} belum disetujui untuk dikirim (status {pes.status})"
        susut = (kg_dikirim - kg_diterima) / kg_dikirim
        margin = hitung_margin(InputMargin(
            kg_jual=kg_diterima, kg_dikirim=kg_dikirim, harga_jual_per_kg=harga_final_per_kg,
            harga_beli_per_kg=p["harga_beli_per_kg"],
            biaya_panen_per_kg=p["biaya_panen_per_kg"],
            biaya_packing_per_kg=p["biaya_packing_per_kg"],
            biaya_transport=biaya_transport,
        ))
        isi = {"pid": pesanan_id, "panen": panen_id, "kd": kg_dikirim, "kt": kg_diterima,
               "h": harga_final_per_kg, "bt": biaya_transport, "hasil": hasil, "m": margin}
        lama = conn.execute(text("SELECT * FROM realisasi WHERE pesanan_id = :pid "
                                 "ORDER BY id DESC LIMIT 1"), isi).fetchone()
        if lama:
            rid = lama.id
            conn.execute(text("""
                UPDATE realisasi SET panen_id = :panen, kg_dikirim = :kd, kg_diterima = :kt,
                       harga_final_per_kg = :h, biaya_transport = :bt, hasil = :hasil,
                       margin_aktual = :m WHERE id = :rid
            """), {**isi, "rid": rid})
            # hitungan dari angka lama tidak berlaku lagi sampai dibandingkan ulang
            conn.execute(text("DELETE FROM selisih WHERE realisasi_id = :rid"), {"rid": rid})
        else:
            rid = conn.execute(text("""
                INSERT INTO realisasi (pesanan_id, panen_id, admin_id, kg_dikirim, kg_diterima,
                                       harga_final_per_kg, biaya_transport, hasil, margin_aktual)
                VALUES (:pid, :panen, 1, :kd, :kt, :h, :bt, :hasil, :m)
            """), isi).lastrowid
        # kontrak: 480 kg dianggep 480 (rugi koperasi doang, cust bayar yg diterima)
        # — selisih kg_dikirim vs kg_diterima = susut, ga ada stok balik.
        conn.execute(text("UPDATE pesanan SET status = 'delivered' WHERE id = :i"),
                     {"i": pesanan_id})
    catat_event("admin", "input_realisasi", "realisasi", rid, nilai_lama={
        "kg_dikirim": lama.kg_dikirim, "kg_diterima": lama.kg_diterima,
        "harga_final_per_kg": lama.harga_final_per_kg,
        "biaya_transport": lama.biaya_transport} if lama else None, nilai_baru={
        "pesanan_id": pesanan_id, "kg_dikirim": kg_dikirim, "kg_diterima": kg_diterima,
        "susut": round(susut, 4), "harga_final_per_kg": harga_final_per_kg,
        "biaya_transport": biaya_transport, "margin_aktual": margin})
    return {"realisasi_id": rid, "susut_aktual_pct": round(susut, 4),
            "margin_aktual": margin}


def bandingkan(tanggal: str) -> dict:
    """UC-4.2 + 4.3 — rencana vs aktual: tulis selisih, rekap_harian, saran_parameter."""
    with engine.begin() as conn:
        _cek_terbuka(conn, tanggal)
        p = _param(conn)
        truk = conn.execute(text(
            "SELECT biaya_per_trip FROM truk WHERE aktif = 1 ORDER BY id LIMIT 1")).scalar()
        rows = conn.execute(text("""
            SELECT r.id AS realisasi_id, r.pesanan_id, r.kg_dikirim, r.kg_diterima,
                   r.harga_final_per_kg, r.biaya_transport,
                   ps.harga_per_kg AS harga_rencana,
                   (SELECT COALESCE(SUM(rd.jumlah_kg), 0)
                    FROM rekomendasi_detail rd
                    JOIN rekomendasi rk ON rk.id = rd.rekomendasi_id
                    WHERE rk.tanggal = :t AND rd.pesanan_id = r.pesanan_id
                      AND rk.id IN (SELECT rekomendasi_id FROM surat_jalan WHERE status != 'cancelled')) AS kg_rencana
            FROM realisasi r
            JOIN pesanan ps ON ps.id = r.pesanan_id
            WHERE EXISTS (SELECT 1 FROM rekomendasi_detail rd
                          JOIN rekomendasi rk ON rk.id = rd.rekomendasi_id
                          WHERE rk.tanggal = :t AND rd.pesanan_id = r.pesanan_id
                            AND rk.id IN (SELECT rekomendasi_id FROM surat_jalan WHERE status != 'cancelled'))
        """), {"t": tanggal}).fetchall()
        assert rows, f"ga ada realisasi buat rekomendasi tanggal {tanggal}"

        susut_target = p["susut_normal_pct"]
        rencana_order = aktual_order = 0
        agg = {"volume": 0, "susut": 0, "harga": 0, "transport": 0}
        total_dikirim = total_diterima = 0

        for r in rows:
            kr = r.kg_rencana or r.kg_dikirim      # rencana kg ke order ini
            ka = r.kg_dikirim
            sr = susut_target
            sa = (r.kg_dikirim - r.kg_diterima) / r.kg_dikirim
            hr, ha = r.harga_rencana, r.harga_final_per_kg
            tr, ta = ongkos_rencana(conn, r.pesanan_id), r.biaya_transport

            # substitusi berurutan: volume → susut → harga → transport
            m0 = _margin(p, kr, sr, hr, tr)
            m1 = _margin(p, ka, sr, hr, tr)
            m2 = _margin(p, ka, sa, hr, tr)
            m3 = _margin(p, ka, sa, ha, tr)
            m4 = _margin(p, ka, sa, ha, ta)

            pecah = [
                ("volume", kr, ka, m1 - m0),
                ("susut", sr, sa, m2 - m1),
                ("harga", hr, ha, m3 - m2),
                ("transport", tr, ta, m4 - m3),
            ]
            conn.execute(text("DELETE FROM selisih WHERE realisasi_id = :i"),
                         {"i": r.realisasi_id})
            for komponen, ren, akt, dampak in pecah:
                conn.execute(text("""
                    INSERT INTO selisih (realisasi_id, komponen, rencana, aktual, dampak_rupiah)
                    VALUES (:rid, :k, :r, :a, :d)
                """), {"rid": r.realisasi_id, "k": komponen, "r": ren, "a": akt, "d": dampak})
                agg[komponen] += dampak
            rencana_order += m0
            aktual_order += m4
            total_dikirim += r.kg_dikirim
            total_diterima += r.kg_diterima

        # total koperasi = angka rekomendasi (termasuk penjualan cadangan, yang ga
        # punya realisasi jadi aktual = rencana) + delta dari order yang diukur
        rencana_total = conn.execute(text("""
            SELECT SUM(rk.keuntungan_perkiraan) FROM rekomendasi rk
            WHERE rk.tanggal = :t
              AND rk.id IN (SELECT rekomendasi_id FROM surat_jalan WHERE status != 'cancelled')
        """), {"t": tanggal}).scalar() or rencana_order
        delta = aktual_order - rencana_order
        aktual_total = rencana_total + delta
        susut_avg = (total_dikirim - total_diterima) / total_dikirim
        transport_naik = -agg["transport"]
        persen = (delta / rencana_total * 100) if rencana_total else 0
        diagnosa = (
            f"Rencana Rp{rencana_total:,} vs aktual Rp{aktual_total:,} "
            f"(Δ Rp{delta:,} / {persen:+.1f}%). "
            f"Transport {agg['transport']:+,} | susut {susut_avg * 100:.1f}% vs target "
            f"{susut_target * 100:.1f}% ({agg['susut']:+,}) | harga {agg['harga']:+,} | "
            f"volume {agg['volume']:+,}."
        )

        cuaca = conn.execute(text("SELECT cuaca FROM rekap_harian WHERE tanggal = :t"),
                             {"t": tanggal}).scalar() or p["cuaca_hari_ini"]
        conn.execute(text("""
            INSERT INTO rekap_harian (tanggal, cuaca, keuntungan_rencana,
                                      keuntungan_aktual, diagnosis)
            VALUES (:t, :c, :r, :a, :d)
            ON CONFLICT(tanggal) DO UPDATE SET
                cuaca = excluded.cuaca,
                keuntungan_rencana = excluded.keuntungan_rencana,
                keuntungan_aktual = excluded.keuntungan_aktual,
                diagnosis = excluded.diagnosis
        """), {"t": tanggal, "c": cuaca, "r": rencana_total, "a": aktual_total, "d": diagnosa})

        # UC-4.3 — saran parameter, idempoten per tanggal (yang menunggu dibuang dulu)
        conn.execute(text(
            "DELETE FROM saran_parameter WHERE tanggal = :t AND status = 'menunggu'"),
            {"t": tanggal})
        saran = []
        if transport_naik > (truk or 0) * 0.10:
            saran.append(("tambahan_transport_hujan", p["tambahan_transport_hujan"],
                          float(round(transport_naik))))
        if susut_avg > susut_target + 0.005:
            saran.append(("susut_normal_pct", p["susut_normal_pct"], round(susut_avg, 3)))
        for nama, lama, baru in saran:
            conn.execute(text("""
                INSERT INTO saran_parameter (tanggal, admin_id, nama_parameter,
                                             nilai_lama, nilai_baru, alasan)
                VALUES (:t, 1, :n, :l, :b, :a)
            """), {"t": tanggal, "n": nama, "l": lama, "b": baru,
                   "a": f"{nama}: {lama} → {baru} (dari {diagnosa[:80]}…)"})

    catat_event("agent", "diagnosa_selisih", "rekap_harian", tanggal,
                nilai_baru={"rencana": rencana_total, "aktual": aktual_total,
                            "delta": delta, "saran": [s[0] for s in saran]},
                alasan=diagnosa)
    return {"tanggal": tanggal, "keuntungan_rencana": rencana_total,
            "keuntungan_aktual": aktual_total, "delta": delta,
            "diagnosis": diagnosa, "saran": [s[0] for s in saran],
            "komponen": agg}


def terima_saran(saran_id: int) -> dict:
    """UC-4.4 — terima saran → ubah_parameter (fungsi penghubung A)."""
    with engine.begin() as conn:
        s = conn.execute(text("SELECT * FROM saran_parameter WHERE id = :i"),
                         {"i": saran_id}).fetchone()
        assert s, f"saran {saran_id} ga ada"
        assert s.status == "menunggu", f"saran status {s.status}"
    hasil = ubah_parameter(s.nama_parameter, s.nilai_baru, s.alasan or "")
    with engine.begin() as conn:
        conn.execute(text("UPDATE saran_parameter SET status = 'diterima' WHERE id = :i"),
                     {"i": saran_id})
    catat_event("admin", "terima_saran", "saran_parameter", saran_id, nilai_baru=hasil)
    return {"saran_id": saran_id, "status": "diterima", **hasil}


def tolak_saran(saran_id: int, alasan: str = "") -> dict:
    """UC-4.4 — tolak saran: arsip, parameter ga berubah."""
    with engine.begin() as conn:
        s = conn.execute(text("SELECT status FROM saran_parameter WHERE id = :i"),
                         {"i": saran_id}).fetchone()
        assert s, f"saran {saran_id} ga ada"
        assert s.status == "menunggu", f"saran status {s.status}"
        conn.execute(text("UPDATE saran_parameter SET status = 'ditolak' WHERE id = :i"),
                     {"i": saran_id})
    catat_event("admin", "tolak_saran", "saran_parameter", saran_id, alasan=alasan)
    return {"saran_id": saran_id, "status": "ditolak"}


def tutup_hari(tanggal: str) -> dict:
    """UC-4.5 — kunci rekap harian: harus sudah ada hasil bandingkan."""
    with engine.begin() as conn:
        r = conn.execute(text("SELECT * FROM rekap_harian WHERE tanggal = :t"),
                         {"t": tanggal}).fetchone()
        assert r, f"tanggal {tanggal} belum dibanding — jalanin bandingkan dulu"
        assert r.status != "ditutup", f"tanggal {tanggal} sudah ditutup"
        conn.execute(text("UPDATE rekap_harian SET status = 'ditutup' WHERE tanggal = :t"),
                     {"t": tanggal})
    catat_event("admin", "tutup_hari", "rekap_harian", tanggal,
                nilai_baru={"keuntungan_aktual": r.keuntungan_aktual})
    return {"tanggal": tanggal, "status": "ditutup",
            "keuntungan_aktual": r.keuntungan_aktual, "diagnosis": r.diagnosis}


if __name__ == "__main__":
    import os

    for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
        if os.path.exists(f):
            os.remove(f)
    from db import init_db
    init_db()
    from orchestrator import jalankan_optimasi

    with engine.begin() as c:
        c.execute(text("""
            INSERT INTO pesanan (id, pembeli_id, jenis, jumlah_kg, harga_per_kg,
                                 tanggal_kirim, metode, status)
            VALUES (1, 1, 'tomat', 300, 7000, '2027-01-11', 'dikirim', 'validated')
        """))
    rk = jalankan_optimasi("2027-01-10")
    assert rk["keuntungan"] == 645_000

    from fungsi_a import setujui_rekomendasi
    setujui_rekomendasi(rk["rekomendasi_id"])   # rencana = yang disetujui, bukan draf

    # aktual: 300 dikirim (petani dibayar 300), 294 diterima (susut 2%), transport naik 175rb (hujan)
    ir = input_realisasi(1, 300, 294, 7000, 175_000)
    print("realisasi:", ir)
    expected = hitung_margin(InputMargin(kg_jual=294, kg_dikirim=300, harga_jual_per_kg=7000,
                                         harga_beli_per_kg=4000, biaya_packing_per_kg=300,
                                         biaya_transport=175_000))
    assert ir["margin_aktual"] == expected, (ir, expected)

    b = bandingkan("2027-01-10")
    print("bandingkan:", b)
    assert sum(b["komponen"].values()) == b["delta"], b
    assert b["keuntungan_aktual"] - b["keuntungan_rencana"] == b["delta"]
    assert "tambahan_transport_hujan" in b["saran"], b["saran"]
    with engine.connect() as c:
        s = c.execute(text("SELECT id, nama_parameter, nilai_baru FROM saran_parameter "
                           "WHERE status = 'menunggu'")).fetchall()
    assert s and s[0].nama_parameter == "tambahan_transport_hujan", s

    t = terima_saran(s[0].id)
    print("terima_saran:", t)
    with engine.connect() as c:
        v = c.execute(text("SELECT tambahan_transport_hujan FROM parameter_koperasi "
                           "WHERE id = 1")).scalar()
    assert v == float(s[0].nilai_baru), (v, s[0].nilai_baru)

    # idempotent: bandingkan ulang → selisih ga dobel, saran menunggu ga dobel
    b2 = bandingkan("2027-01-10")
    with engine.connect() as c:
        n_sel = c.execute(text("SELECT COUNT(*) FROM selisih")).scalar()
        n_sar = c.execute(text("SELECT COUNT(*) FROM saran_parameter WHERE status='menunggu'")).scalar()
    assert n_sel == 4, n_sel
    assert n_sar <= 1, n_sar

    th = tutup_hari("2027-01-10")
    assert th["status"] == "ditutup"
    print("rekap OK:", b["keuntungan_rencana"], "→", b["keuntungan_aktual"],
          "| delta", b["delta"], "| saran", b["saran"])
