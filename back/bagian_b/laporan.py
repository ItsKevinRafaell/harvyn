"""Laporan panen: penyimpanan, keputusan admin (UC-1.2), form manual, dan pengingat."""
from sqlalchemy import text

from . import validasi as v
from .basis import GalatPengguna, catat, hitung_ulang, kg, satu, sekarang, semua, sesi_sekarang, tulis, ubah
from .wa import kirim_pesan

_PILIH = """SELECT l.*, b.kode AS blok_kode, p.nama AS petani, p.no_wa FROM laporan_panen l
            JOIN petani p ON p.id=l.petani_id LEFT JOIN blok b ON b.id=l.blok_id"""
ISIAN = ("blok_id", "berat_kg", "kematangan_hari", "warna", "kondisi", "tanggal_panen", "sesi")


def ambil(lid: int) -> dict:
    d = satu(f"{_PILIH} WHERE l.id=:i", i=lid)
    if not d:
        raise GalatPengguna("Laporan tidak ditemukan", 404)
    return d


def terbuka(petani_id: int) -> dict | None:
    return satu(f"{_PILIH} WHERE l.petani_id=:p AND l.status IN ('pending','anomaly')", p=petani_id)


def buat(petani_id: int, sumber: str) -> dict:
    with tulis() as c:
        lid = c.execute(text("INSERT INTO laporan_panen (petani_id, tanggal_panen, sesi, sumber) VALUES (:p,:t,:s,:u) RETURNING id"),
                        {"p": petani_id, "t": sekarang().date().isoformat(), "s": sesi_sekarang(), "u": sumber}).scalar()
    return ambil(lid)


def simpan(d: dict, isian: dict) -> dict:
    baru = {k: d[k] for k in ISIAN} | {k: x for k, x in isian.items() if k in ISIAN and x is not None}
    # Hari dan warna saling menggantikan: jawaban terakhir petani yang dipakai.
    if isian.get("kematangan_hari") is not None and isian.get("warna") is None:
        baru["warna"] = None
    if isian.get("warna") is not None and isian.get("kematangan_hari") is None:
        baru["kematangan_hari"] = None
    ubah(f"UPDATE laporan_panen SET {', '.join(f'{k}=:{k}' for k in ISIAN)} WHERE id=:id AND status IN ('pending','anomaly')",
         id=d["id"], **baru)
    return ambil(d["id"])


def blok_petani(petani_id: int) -> list[dict]:
    return semua("""SELECT b.id, b.kode, b.kapasitas_kg, v.hari_matang_min FROM blok b JOIN varietas v ON v.id=b.varietas_id
                    WHERE b.petani_id=:p ORDER BY b.kode""", p=petani_id)


def master_petani() -> dict:
    """UC-P1. Lengkap dengan id, karena GET /api/master hanya memberi nama."""
    return {
        "petani": semua("""SELECT p.id, p.nama, p.no_wa, p.aktif, w.status_kirim AS sambutan FROM petani p
                           LEFT JOIN pesan_wa w ON w.kunci_unik='keluar:sambutan:'||p.id ORDER BY p.aktif DESC, p.nama"""),
        "blok": semua("""SELECT b.id, b.kode, b.petani_id, p.nama AS petani, b.varietas_id, v.nama AS varietas, b.rute_id, r.nama AS rute,
                           b.kapasitas_kg, b.tanggal_tanam, b.status
                         FROM blok b LEFT JOIN petani p ON p.id=b.petani_id JOIN varietas v ON v.id=b.varietas_id JOIN rute r ON r.id=b.rute_id ORDER BY b.kode"""),
        "varietas": semua("SELECT id, nama, hari_matang_min FROM varietas ORDER BY nama"),
        "rute": semua("SELECT id, nama FROM rute ORDER BY nama"),
    }


def riwayat(blok_id: int | None) -> list[dict]:
    return semua("""SELECT tanggal_panen, sesi, berat_kg FROM panen WHERE blok_id=:b AND status IN ('valid','consumed','expired')
                    ORDER BY tanggal_panen DESC, id DESC LIMIT 3""", b=blok_id)


def masalah(d: dict) -> list[v.Masalah]:
    sama = satu("SELECT 1 AS ada FROM panen WHERE blok_id=:b AND tanggal_panen=:t AND sesi=:s AND status<>'rejected' LIMIT 1",
                b=d["blok_id"], t=d["tanggal_panen"], s=d["sesi"])
    r = riwayat(d["blok_id"])
    return v.periksa(d, blok_petani(d["petani_id"]), bool(sama), sum(x["berat_kg"] for x in r) / 3 if len(r) == 3 else None)


def jadikan_valid(d: dict, pelaku: str, admin_id: int | None = None, alasan: str | None = None) -> int:
    """Membuat baris `panen` berstatus valid, lalu meminta Developer A menghitung ulang."""
    with tulis() as c:
        if not c.execute(text("UPDATE laporan_panen SET status='valid' WHERE id=:i AND status IN ('pending','anomaly')"), {"i": d["id"]}).rowcount:
            raise GalatPengguna("Laporan ini sudah diputuskan", 409)
        pid = c.execute(text("""
            INSERT INTO panen (petani_id, blok_id, tanggal_panen, sesi, urutan, berat_kg, qty_sisa_kg, kematangan_hari, warna, kondisi,
                               status, alasan_anomali, sumber)
            VALUES (:petani_id, :blok_id, :tanggal_panen, :sesi,
                    (SELECT COALESCE(MAX(urutan),0)+1 FROM panen WHERE blok_id=:blok_id AND tanggal_panen=:tanggal_panen AND sesi=:sesi),
                    :berat_kg, :berat_kg, :kematangan_hari, :warna, :kondisi, 'valid', :alasan, :sumber) RETURNING id"""), d).scalar()
        c.execute(text("UPDATE laporan_panen SET panen_id=:p WHERE id=:i"), {"p": pid, "i": d["id"]})
    catat(pelaku, "panen_valid", "panen", pid, admin_id=admin_id, alasan=alasan,
          baru={"laporan_id": d["id"], "blok": d["blok_kode"], "berat_kg": d["berat_kg"], "kondisi": d["kondisi"]})
    hitung_ulang("panen_valid", "panen", pid)
    return pid


def jadikan_anomali(d: dict, alasan: str, pelaku: str = "agent") -> None:
    if ubah("UPDATE laporan_panen SET status='anomaly', alasan=:a WHERE id=:i AND status='pending'", a=alasan, i=d["id"]):
        catat(pelaku, "teruskan_ke_admin", "laporan_panen", d["id"], lama={"status": "pending"}, baru={"status": "anomaly"}, alasan=alasan)


# --- UC-1.2, dipakai dashboard ---
def daftar_bermasalah() -> list[dict]:
    hasil = semua(f"{_PILIH} WHERE l.status='anomaly' ORDER BY l.id")
    for d in hasil:
        d["masalah"] = [m.catatan for m in masalah(d)]
        d["percakapan"] = semua("""SELECT w.id, w.pengirim, w.isi_pesan AS isi, w.transkip AS transkrip, w.waktu, w.media_url IS NOT NULL AS ada_audio
            FROM pesan_wa w JOIN pesan_info i ON i.pesan_id=w.id WHERE i.laporan_id=:l ORDER BY w.id""", l=d["id"])
    return hasil


def _kabari(d: dict, teks: str) -> None:
    kirim_pesan(d["no_wa"], "bebas", {"teks": teks}, f"selesai:{d['id']}:keputusan", laporan_id=d["id"], jenis="selesai", oleh="manusia")


def _untuk_diputuskan(lid: int, alasan: str) -> dict:
    if not alasan.strip():
        raise GalatPengguna("Alasan wajib diisi")
    d = ambil(lid)
    if d["status"] != "anomaly":
        raise GalatPengguna("Laporan ini sudah diputuskan atau belum diteruskan ke admin", 409)
    return d


def loloskan(lid: int, alasan: str, admin_id: int, koreksi: dict | None = None) -> int:
    """Koreksi atau loloskan. Data harus lengkap, tetapi keputusan admin mengalahkan aturan kewajaran."""
    lama = _untuk_diputuskan(lid, alasan)
    koreksi = {k: x for k, x in (koreksi or {}).items() if x is not None}
    if koreksi.get("berat_kg", 1) <= 0:
        raise GalatPengguna("Berat harus lebih dari 0")
    if koreksi.get("blok_id") and koreksi["blok_id"] not in [b["id"] for b in blok_petani(lama["petani_id"])]:
        raise GalatPengguna("Blok itu bukan milik petani ini")
    d = simpan(lama, koreksi) if koreksi else lama
    kosong = [m.catatan for m in masalah(d) if m.jenis == "kosong" or m.hal == "blok"]
    if kosong:
        if koreksi:
            simpan_ulang(lama)
        raise GalatPengguna("Lengkapi dulu: " + "; ".join(kosong))
    if koreksi:
        catat("admin", "koreksi_laporan", "laporan_panen", lid, admin_id=admin_id, alasan=alasan,
              lama={k: lama[k] for k in koreksi}, baru=koreksi)
    pid = jadikan_valid(d, "admin", admin_id, alasan)
    _kabari(d, f"Laporan panen blok {d['blok_kode']} sebanyak {kg(d['berat_kg'])} sudah diperiksa admin dan kami catat. Terima kasih.")
    return pid


def simpan_ulang(lama: dict) -> None:
    ubah(f"UPDATE laporan_panen SET {', '.join(f'{k}=:{k}' for k in ISIAN)} WHERE id=:id", id=lama["id"], **{k: lama[k] for k in ISIAN})


def tolak(lid: int, alasan: str, admin_id: int) -> None:
    d = _untuk_diputuskan(lid, alasan)
    if not ubah("UPDATE laporan_panen SET status='rejected' WHERE id=:i AND status='anomaly'", i=lid):
        raise GalatPengguna("Laporan ini sudah diputuskan", 409)
    catat("admin", "tolak_laporan", "laporan_panen", lid, admin_id=admin_id, lama={"status": "anomaly"}, baru={"status": "rejected"}, alasan=alasan)
    _kabari(d, "Laporan panen Anda belum bisa kami terima. Admin akan menjelaskan, atau kirim laporan baru jika datanya sudah benar.")


def balas_petani(lid: int, teks: str, admin_id: int) -> str:
    d = ambil(lid)
    urut = satu("SELECT COUNT(*) AS n FROM pesan_info WHERE laporan_id=:l", l=lid)["n"]
    hasil = kirim_pesan(d["no_wa"], "bebas", {"teks": teks}, f"admin:{lid}:{urut}", laporan_id=lid, jenis="balas", oleh="manusia")
    catat("admin", "balas_petani", "laporan_panen", lid, admin_id=admin_id, baru={"teks": teks})
    return hasil


def form_manual(petani_id: int, isian: dict, admin_id: int, alasan: str | None = None) -> int:
    """Jalur cadangan saat WhatsApp atau AI mati. Data janggal hanya lolos jika admin menulis alasan."""
    if terbuka(petani_id):
        raise GalatPengguna("Petani ini masih punya laporan yang belum selesai", 409)
    d = simpan(buat(petani_id, "form"), isian)
    m = masalah(d)
    tahan = [x.catatan for x in m if x.jenis == "kosong" or x.hal == "blok" or (d["berat_kg"] or 0) <= 0 or not alasan]
    if tahan:
        ubah("DELETE FROM laporan_panen WHERE id=:i AND status='pending'", i=d["id"])
        raise GalatPengguna("Belum bisa disimpan: " + "; ".join(tahan) + ("" if alasan else ". Isi alasan jika datanya memang benar."))
    return jadikan_valid(d, "admin", admin_id, alasan)


def jalankan_pengingat(geser_jam: int = 0, no_wa: str | None = None) -> dict:
    """Pengingat setelah 2 jam tanpa balasan, lalu ke admin 2 jam kemudian. geser_jam hanya untuk simulator."""
    tunggu = semua("""
        SELECT l.id, i.no_wa, i.jenis, w.id AS pesan_id FROM laporan_panen l
        JOIN pesan_info i ON i.laporan_id=l.id JOIN pesan_wa w ON w.id=i.pesan_id
        WHERE l.status='pending' AND (:n IS NULL OR i.no_wa=:n)
          AND w.id=(SELECT MAX(pesan_id) FROM pesan_info WHERE laporan_id=l.id)
          AND w.pengirim='bot' AND w.waktu <= datetime('now', :g)""", n=no_wa, g=f"{geser_jam - 2:+d} hours")
    hasil = {"diingatkan": 0, "diteruskan": 0}
    for t in tunggu:
        if t["jenis"] == "pengingat":
            jadikan_anomali(ambil(t["id"]), "Petani tidak membalas setelah diingatkan", "sistem")
            hasil["diteruskan"] += 1
        else:
            kirim_pesan(t["no_wa"], "pengingat", {}, f"pengingat:{t['pesan_id']}", laporan_id=t["id"], jenis="pengingat")
            hasil["diingatkan"] += 1
    return hasil
