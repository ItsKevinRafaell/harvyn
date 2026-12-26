"""Pesan keluar (`kirim_pesan`, fungsi kontrak) dan pintu masuk pesan WhatsApp."""
import hashlib
import hmac
import os
import threading
from collections import defaultdict

import httpx
from sqlalchemy import text

from .basis import GalatPengguna, catat, kg, satu, semua, tulis, ubah

TEMPLAT = {
    "bebas": lambda i: i["teks"],
    "sambutan": lambda i: (f"Halo {i['nama']}, nomor ini sudah terdaftar di koperasi untuk blok {i['blok']}. "
                           f"Kirim laporan panen ke sini, boleh suara atau teks. Contoh: {i['blok'].split(',')[0]} 500 28 normal"),
    "pengingat": lambda i: "Laporan panen tadi belum selesai. Mohon balas pertanyaan sebelumnya supaya bisa kami proses hari ini.",
    "jemput": lambda i: f"Halo {i['nama']}, panen blok {i['blok']} sebanyak {kg(i['berat_kg'])} akan dijemput truk {i['truk']}.",
    "diambil": lambda i: f"Halo {i['nama']}, panen blok {i['blok']} sebanyak {kg(i['berat_kg'])} akan diambil langsung oleh pembeli.",
    "pembatalan": lambda i: f"Halo {i['nama']}, penjemputan panen blok {i['blok']} dibatalkan. Jadwal barunya kami kabari lagi.",
    "berangkat": lambda i: (f"Halo {i['nama']}, tomat Anda sebanyak {kg(i['berat_kg'])} sudah berangkat dengan truk {i['truk']}. "
                            f"Perkiraan tiba pukul {i['tiba']} WIB."),
}


def _antar(no_wa: str, isi: str) -> str | None:
    """Mengembalikan galat, atau None jika terkirim. Tanpa WA_SERVICE_URL, pesan hanya tampil di simulator."""
    url = os.getenv("WA_SERVICE_URL")
    if not url:
        return None
    try:
        r = httpx.post(f"{url}/kirim", json={"no_wa": no_wa, "isi": isi}, timeout=10,
                       headers={"X-Rahasia": os.getenv("WA_SERVICE_SECRET", "")})
        return None if r.is_success else f"HTTP {r.status_code}"
    except httpx.HTTPError as e:
        return repr(e)


def kirim_pesan(no_wa: str, templat: str, isian: dict, kunci_unik: str, panen_id: int | None = None,
                pesanan_id: int | None = None, *, laporan_id: int | None = None, jenis: str | None = None,
                hal: str | None = None, oleh: str = "bot") -> str:
    """Mengembalikan 'terkirim' atau 'gagal'.

    Kunci yang sama tidak pernah terkirim dua kali. Pesan yang gagal boleh dicoba lagi dengan kunci yang sama.
    """
    if templat not in TEMPLAT:
        raise GalatPengguna(f"Templat {templat} tidak ada")
    isi = TEMPLAT[templat](isian)
    kunci = f"keluar:{kunci_unik}"
    with tulis() as c:
        pid = c.execute(text("""
            INSERT INTO pesan_wa (petani_id, pesanan_id, kunci_unik, isi_pesan, pengirim, oleh, tipe, status_kirim)
            VALUES ((SELECT id FROM petani WHERE no_wa=:no), :ps, :k, :isi, :pg, :oleh, 'chat', 'antre')
            ON CONFLICT(kunci_unik) DO UPDATE SET status_kirim='antre' WHERE pesan_wa.status_kirim='gagal'
            RETURNING id"""), {"no": no_wa, "ps": pesanan_id, "k": kunci, "isi": isi, "oleh": oleh,
                               "pg": "admin" if oleh == "manusia" else "bot"}).scalar()
        if pid:
            c.execute(text("""INSERT INTO pesan_info (pesan_id, no_wa, laporan_id, jenis, hal) VALUES (:i,:no,:l,:j,:h)
                              ON CONFLICT(pesan_id) DO UPDATE SET galat=NULL"""),
                      {"i": pid, "no": no_wa, "l": laporan_id, "j": jenis, "h": hal})
    if not pid:
        return satu("SELECT status_kirim FROM pesan_wa WHERE kunci_unik=:k", k=kunci)["status_kirim"]
    return _antar_dan_catat(pid, no_wa, satu("SELECT isi_pesan FROM pesan_wa WHERE id=:i", i=pid)["isi_pesan"])


def _antar_dan_catat(pid: int, no_wa: str, isi: str) -> str:
    galat = _antar(no_wa, isi)
    status = "gagal" if galat else "terkirim"
    ubah("UPDATE pesan_wa SET status_kirim=:s WHERE id=:i", s=status, i=pid)
    if galat:
        ubah("UPDATE pesan_info SET galat=:g WHERE pesan_id=:i", g=galat, i=pid)
        catat("sistem", "kirim_pesan_gagal", "pesan_wa", pid, alasan=galat)
    return status


def kirim_ulang(pesan_id: int) -> str:
    if not ubah("UPDATE pesan_wa SET status_kirim='antre' WHERE id=:i AND status_kirim='gagal'", i=pesan_id):
        raise GalatPengguna("Hanya pesan yang gagal yang bisa dikirim ulang", 409)
    p = satu("SELECT w.isi_pesan, i.no_wa FROM pesan_wa w JOIN pesan_info i ON i.pesan_id=w.id WHERE w.id=:i", i=pesan_id)
    return _antar_dan_catat(pesan_id, p["no_wa"], p["isi_pesan"])


def pesan_gagal() -> list[dict]:
    return semua("""SELECT w.id, i.no_wa, w.isi_pesan AS isi, i.galat, w.waktu FROM pesan_wa w JOIN pesan_info i ON i.pesan_id=w.id
                    WHERE w.status_kirim='gagal' ORDER BY w.id DESC LIMIT 50""")


# --- pesan masuk ---
_kunci_petani: dict[int, threading.Lock] = defaultdict(threading.Lock)


def tanda_tangan_sah(badan: bytes, tanda: str | None) -> bool:
    rahasia = os.getenv("WA_SERVICE_SECRET", "")
    if not rahasia or not tanda:
        return False
    return hmac.compare_digest(hmac.new(rahasia.encode(), badan, hashlib.sha256).hexdigest(), tanda.removeprefix("sha256="))


def terima_pesan(wa_message_id: str, no_wa: str, teks: str | None = None, audio: tuple[str, str] | None = None) -> dict:
    """audio = (base64, tipe mime). Status: ganda | dicatat | menunggu_admin | diproses."""
    from . import agent, laporan, transkrip

    petani = satu("SELECT id, nama, no_wa FROM petani WHERE no_wa=:n AND aktif=1", n=no_wa)
    with tulis() as c:
        pid = c.execute(text("""
            INSERT INTO pesan_wa (petani_id, kunci_unik, isi_pesan, pengirim, oleh, tipe, media_url)
            VALUES (:p, :k, :isi, :pg, 'manusia', :t, :m) ON CONFLICT(kunci_unik) DO NOTHING RETURNING id"""),
            {"p": petani and petani["id"], "k": f"masuk:{wa_message_id}", "isi": teks or "(pesan suara)",
             "pg": "petani" if petani else "lainnya", "t": "voice" if audio else "chat",
             "m": f"data:{audio[1]};base64,{audio[0]}" if audio else None}).scalar()
        if pid:
            c.execute(text("INSERT INTO pesan_info (pesan_id, no_wa) VALUES (:i, :n)"), {"i": pid, "n": no_wa})
    if not pid:
        return {"status": "ganda"}
    if not petani:
        return {"status": "dicatat"}  # nomor asing dan pembeli dijawab admin, bukan bot

    with _kunci_petani[petani["id"]]:  # dua pesan beruntun diproses bergantian
        if audio and (teks := transkrip.baca(audio)):
            ubah("UPDATE pesan_wa SET transkip=:t, is_transkip=1 WHERE id=:i", t=teks, i=pid)
        terbuka = laporan.terbuka(petani["id"])
        if terbuka:
            ubah("UPDATE pesan_info SET laporan_id=:l WHERE pesan_id=:i", l=terbuka["id"], i=pid)
            if terbuka["status"] == "anomaly":
                return {"status": "menunggu_admin"}
        mesin = agent.proses(agent.PesanMasuk(pid, petani, teks, bool(audio)), terbuka)
        return {"status": "diproses", "mesin": mesin}


def percakapan(no_wa: str) -> list[dict]:
    return semua("""SELECT w.id, w.pengirim, w.oleh, w.tipe, w.isi_pesan AS isi, w.transkip AS transkrip, w.status_kirim, w.waktu,
                      w.media_url IS NOT NULL AS ada_audio
                    FROM pesan_wa w JOIN pesan_info i ON i.pesan_id=w.id WHERE i.no_wa=:n ORDER BY w.id DESC LIMIT 60""", n=no_wa)[::-1]


def pesan_tak_dikenal() -> list[dict]:
    return semua("""SELECT w.id, i.no_wa, b.nama AS pembeli, w.isi_pesan AS isi, w.waktu FROM pesan_wa w
                    JOIN pesan_info i ON i.pesan_id=w.id LEFT JOIN pembeli b ON b.no_wa=i.no_wa
                    WHERE w.pengirim='lainnya' ORDER BY w.id DESC LIMIT 50""")
