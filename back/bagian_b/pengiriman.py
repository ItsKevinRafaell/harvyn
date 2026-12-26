"""Kelengkapan pesanan (UC-1.4) serta muat dan berangkat (UC-3.4)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from .basis import GalatPengguna, catat, hitung_ulang, kembalikan_stok, kg, satu, sekarang, semua, tulis, ubah
from .wa import kirim_pesan

KECEPATAN_KMJ = 30  # perkiraan truk bermuatan, untuk estimasi tiba


# --- UC-1.4 ---
def kurang_info() -> list[dict]:
    hasil = semua("""SELECT p.id, b.nama AS pembeli, b.no_wa, p.jumlah_kg, p.harga_per_kg, p.tanggal_kirim, p.permintaan_dikirim_pada,
                       p.permintaan_dikirim_pada > datetime('now','-30 minutes') AS terkunci
                     FROM pesanan p JOIN pembeli b ON b.id=p.pembeli_id WHERE p.status='needs_info' ORDER BY p.id""")
    label = {"jumlah_kg": "jumlah (kg)", "harga_per_kg": "harga per kg", "tanggal_kirim": "tanggal kirim"}
    for p in hasil:
        p["terkunci"] = bool(p["terkunci"])
        p["kurang"] = [n for k, n in label.items() if p[k] is None]
        jumlah = f" {kg(p['jumlah_kg'])}" if p["jumlah_kg"] else ""
        p["usulan_teks"] = (f"Halo {p['pembeli']}, pesanan tomat{jumlah} sudah kami catat. "
                            f"Untuk melengkapinya, boleh kami tahu {' dan '.join(p['kurang']) or 'berapa persen kekurangan yang masih bisa diterima'}?")
    return hasil


def minta_kelengkapan(pesanan_id: int, teks: str, admin_id: int) -> str:
    if not teks.strip():
        raise GalatPengguna("Isi pesan tidak boleh kosong")
    p = satu("SELECT p.status, p.permintaan_dikirim_pada AS lama, b.no_wa FROM pesanan p JOIN pembeli b ON b.id=p.pembeli_id WHERE p.id=:i", i=pesanan_id)
    if not p:
        raise GalatPengguna("Pesanan tidak ditemukan", 404)
    if p["status"] != "needs_info":
        raise GalatPengguna("Pesanan ini sudah lengkap", 409)
    if not p["no_wa"]:
        raise GalatPengguna("Pembeli ini belum punya nomor WA")
    # Mengunci dan mencatat waktu dalam satu perintah, jadi klik ganda hanya mengirim satu pesan.
    if not ubah("""UPDATE pesanan SET permintaan_dikirim_pada=CURRENT_TIMESTAMP WHERE id=:i AND status='needs_info'
                   AND (permintaan_dikirim_pada IS NULL OR permintaan_dikirim_pada <= datetime('now','-30 minutes'))""", i=pesanan_id):
        raise GalatPengguna("Permintaan sudah dikirim. Tunggu 30 menit sebelum mengirim lagi.", 409)
    n = satu("SELECT COUNT(*) AS n FROM pesan_wa WHERE pesanan_id=:i AND status_kirim='terkirim'", i=pesanan_id)["n"]
    hasil = kirim_pesan(p["no_wa"], "bebas", {"teks": teks}, f"kelengkapan:{pesanan_id}:{n}", pesanan_id=pesanan_id, oleh="manusia")
    if hasil == "gagal":
        ubah("UPDATE pesanan SET permintaan_dikirim_pada=:l WHERE id=:i", l=p["lama"], i=pesanan_id)
        raise GalatPengguna("Pesan gagal terkirim. Coba lagi.", 502)
    catat("admin", "minta_kelengkapan", "pesanan", pesanan_id, admin_id=admin_id, baru={"teks": teks})
    return hasil


# --- UC-3.4 ---
_MUATAN = """SELECT d.id, d.surat_jalan_id, rd.jumlah_kg AS rencana_kg, d.berat_muat_kg, d.estimasi_tiba, rd.pesanan_id, rd.panen_id,
               b.kode AS blok, pt.nama AS petani, pt.no_wa AS wa_petani, pb.nama AS tujuan, pb.no_wa AS wa_tujuan, COALESCE(ps.metode,'dikirim') AS metode
             FROM surat_jalan_detail d JOIN rekomendasi_detail rd ON rd.id=d.rekomendasi_detail_id
             JOIN panen pn ON pn.id=rd.panen_id LEFT JOIN blok b ON b.id=pn.blok_id LEFT JOIN petani pt ON pt.id=pn.petani_id
             LEFT JOIN pesanan ps ON ps.id=rd.pesanan_id
             JOIN pembeli pb ON pb.id=COALESCE(ps.pembeli_id, rd.pembeli_cadangan_id)"""
# Pesanan ambil sendiri ikut tercatat di surat jalan, tetapi tidak naik truk.
_DI_TRUK = "d.surat_jalan_id=:s AND COALESCE(ps.metode,'dikirim')<>'diambil'"
_SURAT = """SELECT s.id, s.nomor, s.tanggal, s.status, s.berangkat_pada, t.kode AS truk, t.kapasitas_kg, r.nama AS rute, r.jarak_km
            FROM surat_jalan s JOIN truk t ON t.id=s.truk_id JOIN rute r ON r.id=s.rute_id"""


def daftar_surat_jalan() -> list[dict]:
    hasil = semua(f"{_SURAT} WHERE s.status IN ('issued','dispatched') ORDER BY s.status DESC, s.id")
    for s in hasil:
        s["muatan"] = semua(f"{_MUATAN} WHERE {_DI_TRUK} ORDER BY d.id", s=s["id"])
    return [s for s in hasil if s["muatan"]]


def _surat(sj_id: int) -> tuple[dict, list[dict]]:
    s = satu(f"{_SURAT} WHERE s.id=:i", i=sj_id)
    if not s:
        raise GalatPengguna("Surat jalan tidak ditemukan", 404)
    return s, semua(f"{_MUATAN} WHERE d.surat_jalan_id=:s ORDER BY d.id", s=sj_id)


def berangkat(sj_id: int, timbang: dict[int, float], jika_kurang: str | None, admin_id: int) -> dict:
    """timbang = {detail_id: kg}. jika_kurang: 'kirim_sebagian' atau 'hitung_ulang', wajib jika ada berat di bawah rencana."""
    s, _ = _surat(sj_id)
    muatan = semua(f"{_MUATAN} WHERE {_DI_TRUK} ORDER BY d.id", s=sj_id)
    if s["status"] != "issued":
        raise GalatPengguna("Surat jalan ini sudah berangkat atau dibatalkan", 409)
    if set(timbang) - {m["id"] for m in muatan}:
        raise GalatPengguna("Ada muatan yang bukan bagian dari surat jalan ini")
    for m in muatan:
        m["berat"] = timbang.get(m["id"], m["rencana_kg"])
        if not 0 <= m["berat"] <= m["rencana_kg"]:
            raise GalatPengguna(f"Berat untuk {m['tujuan']} harus antara 0 dan {kg(m['rencana_kg'])}")
    if not sum(m["berat"] for m in muatan):
        raise GalatPengguna("Tidak ada muatan. Batalkan truk jika memang tidak jadi berangkat.")
    if any(m["berat"] < m["rencana_kg"] for m in muatan):
        if jika_kurang == "hitung_ulang":
            return batal(sj_id, "Berat timbang kurang dari rencana, dihitung ulang", admin_id)
        if jika_kurang != "kirim_sebagian":
            raise GalatPengguna("Berat kurang dari rencana. Pilih kirim sebagian atau hitung ulang.", 409)
    with tulis() as c:
        if not c.execute(text("UPDATE surat_jalan SET status='dispatched', berangkat_pada=CURRENT_TIMESTAMP WHERE id=:i AND status='issued'"), {"i": sj_id}).rowcount:
            raise GalatPengguna("Surat jalan ini sudah berangkat atau dibatalkan", 409)
        for m in muatan:
            c.execute(text("UPDATE surat_jalan_detail SET berat_muat_kg=:b WHERE id=:i"), {"b": m["berat"], "i": m["id"]})
            if m["pesanan_id"]:
                c.execute(text("UPDATE pesanan SET status='dispatched' WHERE id=:i AND status='allocated'"), {"i": m["pesanan_id"]})
    catat("admin", "berangkat", "surat_jalan", sj_id, admin_id=admin_id, lama={"status": "issued"},
          baru={"status": "dispatched", "muatan": {m["id"]: m["berat"] for m in muatan}})
    return {"status": "dispatched"} | kabari_pembeli(sj_id)


def kabari_pembeli(sj_id: int) -> dict:
    """Kabar truk berangkat, dari layar bagian B maupun dashboard. Aman dipanggil berulang."""
    s, _ = _surat(sj_id)
    muatan = semua(f"{_MUATAN} WHERE {_DI_TRUK} ORDER BY d.id", s=sj_id)
    berangkat_utc = datetime.fromisoformat(s["berangkat_pada"]).replace(tzinfo=timezone.utc)
    tiba_utc = berangkat_utc + timedelta(hours=s["jarak_km"] / KECEPATAN_KMJ)
    tiba = tiba_utc.astimezone(sekarang().tzinfo)
    ubah("UPDATE surat_jalan_detail SET estimasi_tiba=:t WHERE surat_jalan_id=:s", t=tiba_utc.strftime("%Y-%m-%d %H:%M:%S"), s=sj_id)
    per_tujuan: dict[str, dict] = {}
    for m in muatan:
        t = per_tujuan.setdefault(m["tujuan"], {"no_wa": m["wa_tujuan"], "berat_kg": 0, "pesanan_id": m["pesanan_id"]})
        t["berat_kg"] += m["berat_muat_kg"]
    kabar = {}
    for nama, t in per_tujuan.items():
        kabar[nama] = kirim_pesan(t["no_wa"], "berangkat", {"nama": nama, "berat_kg": t["berat_kg"], "truk": s["truk"], "tiba": tiba.strftime("%H.%M")},
                                  f"berangkat:{sj_id}:{nama}", pesanan_id=t["pesanan_id"]) if t["no_wa"] and t["berat_kg"] else "tanpa_nomor" if not t["no_wa"] else "tidak_dikirim"
    return {"tiba": tiba.strftime("%H.%M"), "kabar": kabar}


def kabari_petani(sj_id: int, templat: str = "jemput") -> dict:
    """Notifikasi jemput (setelah disetujui) atau pembatalan. Aman dipanggil berulang."""
    s, muatan = _surat(sj_id)
    total: dict[tuple, float] = {}
    for m in muatan:
        # Yang diambil pembeli sendiri tidak dijemput truk, jadi kabarnya berbeda.
        k = (m["petani"], m["wa_petani"], m["blok"], "diambil" if templat == "jemput" and m["metode"] == "diambil" else templat)
        total[k] = total.get(k, 0) + m["rencana_kg"]
    return {nama: kirim_pesan(no, t, {"nama": nama, "blok": blok, "berat_kg": berat, "truk": s["truk"]}, f"{t}:{sj_id}:{no}:{blok}")
            for (nama, no, blok, t), berat in total.items() if no}


def batal(sj_id: int, alasan: str, admin_id: int) -> dict:
    if not alasan.strip():
        raise GalatPengguna("Alasan wajib diisi")
    lot = kembalikan_stok(sj_id, alasan)
    catat("admin", "batal_truk", "surat_jalan", sj_id, admin_id=admin_id, alasan=alasan)
    kabari_petani(sj_id, "pembatalan")
    return {"status": "cancelled", "lot": lot, "hitung_ulang": hitung_ulang("surat_jalan_batal", "surat_jalan", sj_id)}


def siap_diambil() -> list[dict]:
    return semua("""SELECT p.id, b.nama AS pembeli, p.jumlah_kg FROM pesanan p JOIN pembeli b ON b.id=p.pembeli_id
                    WHERE p.metode='diambil' AND p.status='allocated' ORDER BY p.id""")


def sudah_diambil(pesanan_id: int, admin_id: int) -> None:
    if not ubah("UPDATE pesanan SET status='dispatched' WHERE id=:i AND metode='diambil' AND status='allocated'", i=pesanan_id):
        raise GalatPengguna("Pesanan ini bukan pesanan ambil sendiri yang sudah disetujui", 409)
    catat("admin", "sudah_diambil", "pesanan", pesanan_id, admin_id=admin_id, baru={"status": "dispatched"})


def selesaikan(sj_id: int, admin_id: int) -> None:
    """Dipanggil setelah realisasi semua pesanannya dicatat."""
    s, _ = _surat(sj_id)
    belum = semua("""SELECT 1 FROM surat_jalan_detail d JOIN rekomendasi_detail rd ON rd.id=d.rekomendasi_detail_id
                     JOIN pesanan p ON p.id=rd.pesanan_id WHERE d.surat_jalan_id=:s AND p.metode<>'diambil' AND p.status<>'delivered'""", s=sj_id)
    if s["status"] != "dispatched" or belum:
        raise GalatPengguna("Catat realisasi semua pesanan di truk ini dulu", 409)
    ubah("UPDATE surat_jalan SET status='completed' WHERE id=:i AND status='dispatched'", i=sj_id)
    catat("admin", "surat_jalan_selesai", "surat_jalan", sj_id, admin_id=admin_id)
