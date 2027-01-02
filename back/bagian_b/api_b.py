"""Alamat HTTP bagian B. Semua di bawah /api/b, kecuali halaman /simulator."""
import base64
import json
import os
import threading
import time
import uuid
from collections import deque
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from auth import auth

from . import evaluasi, gemini, jelaskan, laporan, otomatis, pengiriman, transkrip, wa
from .basis import GalatPengguna, init_b, satu, semua
from typing import Callable, Literal

router = APIRouter()
api = APIRouter(prefix="/api/b")
MIME_SUARA = {"audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav", "audio/mp3", "audio/aac", "audio/x-m4a"}
BATAS_SUARA = 3_000_000


# --- simulator: tanpa login supaya juri bisa mencoba ---
_riwayat: deque[float] = deque()


def _simulator():
    """Simulator membuka percakapan tanpa login, jadi mati sendiri begitu nomor WhatsApp asli dipakai."""
    if os.getenv("HARVYN_SIMULATOR", "1") != "1" or os.getenv("WA_SERVICE_URL"):
        raise HTTPException(404, "Simulator dimatikan")


def _batasi(_=Depends(_simulator)):
    kini = time.monotonic()
    while _riwayat and kini - _riwayat[0] > 60:
        _riwayat.popleft()
    if len(_riwayat) >= 40:
        raise HTTPException(429, "Terlalu banyak pesan. Coba lagi sebentar.")
    _riwayat.append(kini)


class PesanSimulator(BaseModel):
    no_wa: str = Field(pattern=r"^\d{6,16}$")
    teks: str | None = Field(None, max_length=1000)
    audio: str | None = None
    mime: str | None = None
    id: str | None = Field(None, max_length=80)


def _suara(data: str, mime: str | None) -> tuple[str, str]:
    jenis = (mime or "").split(";")[0].lower()
    if jenis not in MIME_SUARA:
        raise HTTPException(422, "Jenis rekaman tidak didukung")
    try:
        ukuran = len(base64.b64decode(data, validate=True))
    except ValueError:
        raise HTTPException(422, "Rekaman rusak") from None
    if not 0 < ukuran <= BATAS_SUARA:
        raise HTTPException(413, "Rekaman terlalu besar, paling besar 3 MB")
    return data, jenis


@router.get("/simulator", include_in_schema=False)
def halaman():
    """Simulator dan layar admin bagian B. Datanya tetap dijaga oleh alamat /api/b di bawah."""
    return FileResponse(Path(__file__).with_name("halaman.html"))


@api.get("/simulator/kontak", dependencies=[Depends(_simulator)])
def kontak():
    return {"ai": gemini.aktif(),
            "petani": semua("""SELECT p.nama, p.no_wa, GROUP_CONCAT(b.kode, ', ') AS blok FROM petani p LEFT JOIN blok b ON b.petani_id=p.id
                               WHERE p.aktif=1 GROUP BY p.id ORDER BY p.id"""),
            "pembeli": semua("SELECT nama, no_wa FROM pembeli WHERE no_wa IS NOT NULL ORDER BY id")}


@api.get("/simulator/percakapan/{no_wa}", dependencies=[Depends(_simulator)])
def lihat_percakapan(no_wa: str):
    jejak = semua("""SELECT e.id, e.aksi, e.pelaku, e.nilai_baru, e.alasan, e.baris_id FROM event_log e
                     WHERE e.nama_tabel='pesan_wa' AND e.baris_id IN (SELECT CAST(pesan_id AS TEXT) FROM pesan_info WHERE no_wa=:n)
                     ORDER BY e.id DESC LIMIT 40""", n=no_wa)
    for j in jejak:
        j["nilai_baru"] = json.loads(j["nilai_baru"]) if j["nilai_baru"] else None
    lap = satu("""SELECT l.status, b.kode AS blok, l.berat_kg, l.kematangan_hari, l.warna, l.kondisi, l.tanggal_panen, l.sesi, l.alasan, l.panen_id
                  FROM laporan_panen l JOIN petani p ON p.id=l.petani_id LEFT JOIN blok b ON b.id=l.blok_id
                  WHERE p.no_wa=:n ORDER BY l.id DESC LIMIT 1""", n=no_wa)
    return {"pesan": wa.percakapan(no_wa), "laporan": lap, "jejak": jejak[::-1]}


@api.post("/simulator/pesan", dependencies=[Depends(_batasi)])
def kirim_simulator(p: PesanSimulator):
    if not p.audio and not (p.teks or "").strip():
        raise HTTPException(422, "Pesan kosong")
    mid = p.id or f"sim-{uuid.uuid4()}"
    return {"id": mid, **wa.terima_pesan(mid, p.no_wa, p.teks, _suara(p.audio, p.mime) if p.audio else None)}


@api.post("/simulator/percepat/{no_wa}", dependencies=[Depends(_batasi)])
def percepat(no_wa: str):
    """Menganggap 2 jam sudah lewat untuk satu petani."""
    return laporan.jalankan_pengingat(2, no_wa)


# Isi percakapan 10 petani sekali jalan, buat demo "sudah ramai".
# Berat & umur divariasikan supaya tiap petani beda; blok diambil dari data petani itu sendiri.
_DEMO_ISI = [(500, 28), (400, 27), (350, 26), (600, 28), (450, 27),
             (300, 26), (250, 28), (500, 27), (550, 28), (400, 26)]


@api.post("/simulator/demo", dependencies=[Depends(_simulator)])
def demo_simulator():
    """Seed percakapan + laporan panen untuk semua petani aktif yang belum pernah chat.

    Idempoten: petani yang sudah punya pesan dilewati. Dipakai halaman simulator
    supaya demo langsung kelihatan ramai (10 petani), bukan satu percakapan kosong.
    """
    from . import wa

    petani = semua("""SELECT p.id, p.no_wa, b.kode AS blok FROM petani p
                      LEFT JOIN blok b ON b.petani_id = p.id
                      WHERE p.aktif = 1
                        AND NOT EXISTS (SELECT 1 FROM pesan_wa w
                                        WHERE w.petani_id = p.id AND w.pengirim = 'petani')
                      ORDER BY p.id""")
    terisi = []
    for i, p in enumerate(petani):
        if not p["blok"]:
            continue
        no = p["no_wa"]
        berat, hari = _DEMO_ISI[i % len(_DEMO_ISI)]
        wa.terima_pesan(f"demo-{no}-1", no, f"{p['blok']} {berat} {hari} normal")
        wa.terima_pesan(f"demo-{no}-2", no, "ya")
        terisi.append(no)
    return {"petani_terisi": len(terisi), "no_wa": terisi}


# --- pesan dari layanan WhatsApp ---
class PesanLayanan(BaseModel):
    id: str = Field(min_length=1, max_length=200)
    no_wa: str = Field(pattern=r"^\d{6,16}$")
    teks: str | None = Field(None, max_length=4000)
    audio: str | None = None
    mime: str | None = None


@api.post("/wa/masuk")
async def wa_masuk(req: Request, x_tanda_tangan: str | None = Header(None)):
    """Badan permintaan ditandatangani HMAC-SHA256 dengan WA_SERVICE_SECRET."""
    badan = await req.body()
    if not wa.tanda_tangan_sah(badan, x_tanda_tangan):
        raise HTTPException(401, "Tanda tangan tidak sah")
    try:
        p = PesanLayanan.model_validate_json(badan)
    except ValueError:
        raise HTTPException(422, "Format pesan tidak sesuai") from None
    audio = _suara(p.audio, p.mime) if p.audio else None
    threading.Thread(target=wa.terima_pesan, args=(p.id, p.no_wa, p.teks, audio), daemon=True).start()
    return {"status": "diterima"}


# --- dashboard admin ---
class Keputusan(BaseModel):
    alasan: str = Field(min_length=1, max_length=500)


class Isian(BaseModel):
    blok_id: int | None = None
    berat_kg: float | None = Field(None, gt=0)
    kematangan_hari: int | None = Field(None, ge=0, le=365)
    warna: str | None = Field(None, max_length=30)
    kondisi: Literal["normal", "memar", "kecil"] | None = None
    tanggal_panen: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    sesi: Literal["pagi", "siang", "sore"] | None = None


class Loloskan(Keputusan):
    koreksi: Isian = Isian()


class PanenManual(Isian):
    petani_id: int
    alasan: str | None = None


class TeksIn(BaseModel):
    teks: str = Field(min_length=1, max_length=1000)


class Berangkat(BaseModel):
    timbang: dict[int, float] = {}
    jika_kurang: Literal["kirim_sebagian", "hitung_ulang"] | None = None


@api.get("/laporan", dependencies=[Depends(auth)])
def laporan_bermasalah():
    return laporan.daftar_bermasalah()


@api.get("/petani", dependencies=[Depends(auth)])
def petani_aktif():
    return semua("SELECT id, nama FROM petani WHERE aktif=1 ORDER BY nama")


@api.get("/petani/{petani_id}/blok", dependencies=[Depends(auth)])
def blok_petani(petani_id: int):
    return laporan.blok_petani(petani_id)


@api.post("/laporan/{lid}/loloskan")
def loloskan(lid: int, p: Loloskan, admin_id: int = Depends(auth)):
    return {"panen_id": laporan.loloskan(lid, p.alasan, admin_id, p.koreksi.model_dump(exclude_none=True))}


@api.post("/laporan/{lid}/tolak")
def tolak(lid: int, p: Keputusan, admin_id: int = Depends(auth)):
    laporan.tolak(lid, p.alasan, admin_id)
    return {"status": "rejected"}


@api.post("/laporan/{lid}/balas")
def balas(lid: int, p: TeksIn, admin_id: int = Depends(auth)):
    return {"status": laporan.balas_petani(lid, p.teks, admin_id)}


@api.post("/panen")
def panen_manual(p: PanenManual, admin_id: int = Depends(auth)):
    return {"panen_id": laporan.form_manual(p.petani_id, p.model_dump(exclude={"petani_id", "alasan"}), admin_id, p.alasan)}


@api.get("/pesan/{pesan_id}/suara", dependencies=[Depends(auth)])
def suara(pesan_id: int):
    m = satu("SELECT media_url FROM pesan_wa WHERE id=:i AND media_url IS NOT NULL", i=pesan_id)
    if not m:
        raise HTTPException(404, "Rekaman tidak ada")
    kepala, data = m["media_url"].split(",", 1)
    return Response(base64.b64decode(data), media_type=kepala.removeprefix("data:").split(";")[0])


@api.post("/pesan/{pesan_id}/kirim-ulang", dependencies=[Depends(auth)])
def kirim_ulang(pesan_id: int):
    return {"status": wa.kirim_ulang(pesan_id)}


@api.get("/pesan-gagal", dependencies=[Depends(auth)])
def pesan_gagal():
    return wa.pesan_gagal()


@api.get("/status", dependencies=[Depends(auth)])
def status():
    """Untuk memeriksa pemasangan. Kunci AI hanya dicek ada atau tidak, bukan dicoba."""
    return {"gemini": gemini.aktif(), "penyedia": "lain" if gemini.penyedia_lain() else "google", "model": gemini.model(), "whatsapp": "asli" if os.getenv("WA_SERVICE_URL") else "simulator",
            "pesan_gagal": len(wa.pesan_gagal())}


@api.get("/pesan-lain", dependencies=[Depends(auth)])
def pesan_lain():
    return wa.pesan_tak_dikenal()


@api.get("/master-petani", dependencies=[Depends(auth)])
def master_petani():
    return laporan.master_petani()


@api.post("/petani/{petani_id}/sambut", dependencies=[Depends(auth)])
def sambut(petani_id: int):
    """Pesan sambutan UC-P1. Biasanya terkirim sendiri. Alamat ini untuk petani bawaan yang belum pernah disambut."""
    status = otomatis.sambut(petani_id)
    if not status:
        raise GalatPengguna("Petani belum aktif atau belum punya blok")
    return {"status": status}


@api.get("/pesanan-kurang", dependencies=[Depends(auth)])
def pesanan_kurang():
    return pengiriman.kurang_info()


@api.post("/pesanan/{pid}/minta-kelengkapan")
def minta(pid: int, p: TeksIn, admin_id: int = Depends(auth)):
    return {"status": pengiriman.minta_kelengkapan(pid, p.teks, admin_id)}


@api.get("/surat-jalan", dependencies=[Depends(auth)])
def surat_jalan():
    return {"truk": pengiriman.daftar_surat_jalan(), "diambil": pengiriman.siap_diambil()}


@api.post("/surat-jalan/{sj}/berangkat")
def berangkat(sj: int, p: Berangkat, admin_id: int = Depends(auth)):
    return pengiriman.berangkat(sj, p.timbang, p.jika_kurang, admin_id)


@api.post("/surat-jalan/{sj}/batal-truk")
def batal_truk(sj: int, p: Keputusan, admin_id: int = Depends(auth)):
    return pengiriman.batal(sj, p.alasan, admin_id)


@api.post("/surat-jalan/{sj}/kabari-petani", dependencies=[Depends(auth)])
def kabari(sj: int):
    return pengiriman.kabari_petani(sj)


@api.post("/surat-jalan/{sj}/selesai")
def selesai(sj: int, admin_id: int = Depends(auth)):
    pengiriman.selesaikan(sj, admin_id)
    return {"status": "completed"}


@api.post("/pesanan/{pid}/sudah-diambil")
def diambil(pid: int, admin_id: int = Depends(auth)):
    pengiriman.sudah_diambil(pid, admin_id)
    return {"status": "dispatched"}


@api.post("/rekap/{tanggal}/ringkas", dependencies=[Depends(auth)])
def ringkas(tanggal: str):
    return jelaskan.ringkas_selisih(tanggal)


@api.get("/evaluasi", dependencies=[Depends(auth)])
def daftar_evaluasi():
    return evaluasi.daftar()


@api.get("/evaluasi/{tanggal}", dependencies=[Depends(auth)])
def rekap_evaluasi(tanggal: str):
    return evaluasi.rekap(tanggal)


def _penjaga_pengingat(berhenti: threading.Event):
    while not berhenti.wait(300):
        try:
            laporan.jalankan_pengingat()
        except Exception as e:  # noqa: BLE001 - penjaga tidak boleh mati
            print("pengingat gagal:", repr(e))


def mulai() -> Callable[[], None]:
    """Dipanggil main.py saat server menyala, setelah init_db(). Mengembalikan fungsi untuk menghentikannya."""
    init_b()
    berhenti = threading.Event()
    penjaga = [threading.Thread(target=f, args=(berhenti,), name=f"bagian-b-{f.__name__}", daemon=True)
               for f in (_penjaga_pengingat, otomatis.jaga)]
    for t in penjaga:
        t.start()
    threading.Thread(target=transkrip.siapkan, daemon=True).start()

    def hentikan() -> None:
        berhenti.set()
        for t in penjaga:
            t.join(10)
    return hentikan


def daftarkan(app) -> None:
    router.include_router(api)
    app.include_router(router)

    @app.exception_handler(GalatPengguna)
    def _galat(_req, e: GalatPengguna):
        return JSONResponse({"detail": str(e)}, status_code=e.kode)
