"""HARVYN — kalimat templat fallback saat AI mati (tahap 3).

Teks deterministik dari DB, tanpa LLM. Dipakai kalau Gemini/WA mati:
- UC-1.5 permintaan data ke pembeli
- UC-3.2 notif petani + pembeli setelah surat jalan terbit
- UC-2.3 ringkasan rekomendasi (pengganti `jelaskan` AI)

Semua fungsi balikin string/dict siap kirim; admin masih bisa edit sebelum kirim.
"""
from sqlalchemy import text

from db import engine


def template_permintaan(pesanan_id: int) -> dict:
    """UC-1.5 — WA ke pembeli yang datanya belum lengkap."""
    with engine.connect() as c:
        r = c.execute(text("""
            SELECT b.nama, p.jumlah_kg,
                   CASE WHEN p.tanggal_kirim IS NULL THEN 'tanggal kirim'
                        ELSE 'toleransi kekurangan' END AS kurang
            FROM pesanan p JOIN pembeli b ON b.id = p.pembeli_id
            WHERE p.id = :i
        """), {"i": pesanan_id}).fetchone()
    assert r, f"pesanan {pesanan_id} ga ada"
    isi = (f"{r.nama}, pesanan {r.jumlah_kg:g} kg tomat udah kami catat. "
           f"Untuk kelengkapan, boleh info {r.kurang} ya?")
    return {"pesanan_id": pesanan_id, "isi": isi}


def template_notif(surat_jalan_id: int) -> dict:
    """UC-3.2 langkah 5 — notif petani (truk ambil) + pembeli (dikirim)."""
    with engine.connect() as c:
        sj = c.execute(text("""
            SELECT sj.nomor, sj.tanggal, t.kode AS truk
            FROM surat_jalan sj LEFT JOIN truk t ON t.id = sj.truk_id
            WHERE sj.id = :i
        """), {"i": surat_jalan_id}).fetchone()
        assert sj, f"surat jalan {surat_jalan_id} ga ada"
        petani = c.execute(text("""
            SELECT DISTINCT pt.nama, pt.no_wa, bk.kode AS blok
            FROM surat_jalan_detail sjd
            JOIN rekomendasi_detail rd ON rd.id = sjd.rekomendasi_detail_id
            JOIN panen pn ON pn.id = rd.panen_id
            JOIN petani pt ON pt.id = pn.petani_id
            JOIN blok bk ON bk.id = pn.blok_id
            WHERE sjd.surat_jalan_id = :i
        """), {"i": surat_jalan_id}).fetchall()
        pembeli = c.execute(text("""
            SELECT DISTINCT pb.nama, pb.no_wa, SUM(rd.jumlah_kg) AS kg,
                   ps.tanggal_kirim
            FROM surat_jalan_detail sjd
            JOIN rekomendasi_detail rd ON rd.id = sjd.rekomendasi_detail_id
            JOIN pesanan ps ON ps.id = rd.pesanan_id
            JOIN pembeli pb ON pb.id = ps.pembeli_id
            WHERE sjd.surat_jalan_id = :i AND rd.pesanan_id IS NOT NULL
            GROUP BY pb.id
        """), {"i": surat_jalan_id}).fetchall()
    return {
        "nomor": sj.nomor,
        "petani": [{"nama": r.nama, "no_wa": r.no_wa,
                    "isi": f"{r.nama}, {sj.tanggal} blok {r.blok} diambil truk "
                           f"{sj.truk} ({sj.nomor})."} for r in petani],
        "pembeli": [{"nama": r.nama, "no_wa": r.no_wa,
                     "isi": f"{r.nama}, pesanan {r.kg:g} kg tomat dikirim "
                            f"{r.tanggal_kirim or sj.tanggal}."} for r in pembeli],
    }


def template_jelasan(rek_id: int) -> dict:
    """UC-2.3 — ringkasan rekomendasi tanpa AI (fallback kalau `jelaskan` mati)."""
    with engine.connect() as c:
        rk = c.execute(text(
            "SELECT keuntungan_perkiraan, status FROM rekomendasi WHERE id = :i"
        ), {"i": rek_id}).fetchone()
        assert rk, f"rekomendasi {rek_id} ga ada"
        baris = c.execute(text("""
            SELECT rd.jumlah_kg, rd.pesanan_id, pb.nama AS cadangan
            FROM rekomendasi_detail rd
            LEFT JOIN pembeli pb ON pb.id = rd.pembeli_cadangan_id
            WHERE rd.rekomendasi_id = :i ORDER BY rd.jumlah_kg DESC
        """), {"i": rek_id}).fetchall()
    bagian = []
    for r in baris:
        if r.pesanan_id:
            bagian.append(f"{r.jumlah_kg:g} kg ke pesanan #{r.pesanan_id}")
        else:
            bagian.append(f"{r.jumlah_kg:g} kg ke cadangan {r.cadangan}")
    untung = rk.keuntungan_perkiraan or 0
    ringkasan = (f"Rekomendasi #{rek_id} ({rk.status}), perkiraan untung "
                 f"Rp{untung:,.0f}. " + "; ".join(bagian) + ".")
    return {"rekomendasi_id": rek_id, "ringkasan": ringkasan}
