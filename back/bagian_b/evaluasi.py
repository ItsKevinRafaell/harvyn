"""Bahan layar evaluasi (UC-4.1 sampai UC-4.3). Hanya membaca: angkanya dihitung rekap.py milik Developer A."""
from rekap import ongkos_rencana

from . import jelaskan
from .basis import GalatPengguna, engine_b, satu, semua

# Muatan yang benar-benar jadi dikirim. Surat jalan yang dibatalkan tidak ikut.
_MUATAN = """JOIN rekomendasi_detail rd ON rd.pesanan_id=p.id JOIN rekomendasi k ON k.id=rd.rekomendasi_id
             JOIN surat_jalan_detail d ON d.rekomendasi_detail_id=rd.id JOIN surat_jalan s ON s.id=d.surat_jalan_id AND s.status<>'cancelled'"""


def daftar() -> dict:
    """Pesanan yang menunggu realisasi, tanggal yang belum dibandingkan, dan rekap lama. Tanggalnya tanggal rekomendasi."""
    belum = semua(f"""SELECT p.id AS pesanan_id, b.nama AS pembeli, p.metode, k.tanggal, SUM(COALESCE(d.berat_muat_kg, rd.jumlah_kg)) AS kg_dikirim,
                             p.harga_per_kg
                           FROM pesanan p JOIN pembeli b ON b.id=p.pembeli_id {_MUATAN}
                           WHERE p.status='dispatched' GROUP BY p.id ORDER BY p.id""")
    with engine_b.connect() as c:
        for b in belum:
            b["biaya_transport"] = ongkos_rencana(c, b["pesanan_id"])  # satu truk satu ongkos, dibagi antar pesanan
    return {
        "belum": belum,
        "perlu_dibandingkan": [x["tanggal"] for x in semua(f"""SELECT DISTINCT k.tanggal FROM realisasi r JOIN pesanan p ON p.id=r.pesanan_id {_MUATAN}
                           WHERE NOT EXISTS (SELECT 1 FROM selisih x WHERE x.realisasi_id=r.id) ORDER BY k.tanggal""")],
        "riwayat": semua("""SELECT tanggal, keuntungan_rencana, keuntungan_aktual FROM rekap_harian
                            WHERE keuntungan_aktual IS NOT NULL ORDER BY tanggal DESC LIMIT 60"""),
    }


def rekap(tanggal: str) -> dict:
    r = satu("SELECT tanggal, keuntungan_rencana, keuntungan_aktual, diagnosis FROM rekap_harian WHERE tanggal=:t AND keuntungan_aktual IS NOT NULL", t=tanggal)
    if not r:
        raise GalatPengguna("Belum ada rekap untuk tanggal itu", 404)
    tulis = satu("""SELECT nilai_baru FROM event_log WHERE aksi='ringkas_selisih' AND baris_id=:t ORDER BY id DESC LIMIT 1""", t=tanggal)
    pesanan = semua(f"""SELECT r.pesanan_id, b.nama AS pembeli, r.kg_dikirim, r.kg_diterima, r.harga_final_per_kg, r.biaya_transport, r.hasil,
                          SUM(rd.jumlah_kg) AS disetujui_kg, (SELECT x.rencana FROM selisih x WHERE x.realisasi_id=r.id AND x.komponen='volume') AS dihitung_kg
                        FROM realisasi r JOIN pesanan p ON p.id=r.pesanan_id JOIN pembeli b ON b.id=p.pembeli_id {_MUATAN}
                        WHERE k.tanggal=:t GROUP BY r.id ORDER BY r.id""", t=tanggal)
    return r | {
        "sumber": None if not tulis or not jelaskan.sudah_diringkas(r["diagnosis"]) else "ai" if '"ai"' in tulis["nilai_baru"] else "templat",
        "dampak": {b["komponen"]: b["dampak"] for b in jelaskan.dampak(tanggal)},
        "pesanan": pesanan,
        # Rencana di tabel selisih harus sama dengan yang disetujui. Jika tidak, angka kenyataannya ikut salah.
        "rencana_meragukan": [{k: p[k] for k in ("pesanan_id", "disetujui_kg", "dihitung_kg")} for p in pesanan
                              if p["dihitung_kg"] is not None and p["dihitung_kg"] != p["disetujui_kg"]],
        "saran": semua("SELECT id, nama_parameter, nilai_lama, nilai_baru, status FROM saran_parameter WHERE tanggal=:t ORDER BY id", t=tanggal),
    }
