"""HARVYN — API endpoints (FastAPI router).

Semua endpoint (kecuali /health & /login) wajib bearer token.
Semua write lewat fungsi penghubung A / solver.
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from auth import auth, login
from db import engine
from fungsi_a import (catat_event, kembalikan_stok, lengkapi_pesanan,
                      minta_data_klien, revisi_rekomendasi, setujui_rekomendasi,
                      tandai_berangkat, tandai_diambil, ubah_parameter,
                      ubah_pesanan)
from hitung_margin import InputMargin, hitung_margin
from master import (audit, bot_boleh_balas, catat_pesan_wa, petani_terdaftar,
                    tambah, ubah)
from orchestrator import jalankan_optimasi
from panen import catat_panen, daftar_panen, periksa_panen
from rekap import (bandingkan, input_realisasi, terima_saran, tolak_saran,
                   tutup_hari)
from templat import template_jelasan, template_notif, template_permintaan

router = APIRouter(prefix="/api")


def _ok(fn, *args, **kwargs):
    """Panggil fungsi A; AssertionError → 422 (status/validasi)."""
    try:
        return fn(*args, **kwargs)
    except AssertionError as e:
        raise HTTPException(422, str(e))


class PanenIn(BaseModel):
    blok_id: int
    berat_kg: float = Field(gt=0)
    kondisi: str = "normal"
    kematangan_hari: int | None = None
    sumber: str = "form"


@router.post("/panen", dependencies=[Depends(auth)])
def api_catat_panen(p: PanenIn, admin_id: int = Depends(auth)):
    """UC-1.2 — catat panen (manual / dari transkrip voice note).

    berat > kapasitas blok → `anomaly` (perlu diperiksa); selain itu `valid`
    → solver jalan lagi.
    """
    r = _ok(catat_panen, p.blok_id, p.berat_kg, p.kondisi, p.kematangan_hari,
            p.sumber, admin_id=admin_id)
    if r["status"] == "valid":
        jalankan_optimasi(date.today().isoformat())
    return r


class PeriksaPanenIn(BaseModel):
    keputusan: str
    berat_benar: float | None = Field(default=None, gt=0)
    kondisi: str | None = None
    alasan: str = ""


@router.get("/panen", dependencies=[Depends(auth)])
def api_daftar_panen(status: str | None = None):
    """UC-1.2 — tabel laporan panen (Figma p.7), filter status opsional."""
    return daftar_panen(status)


@router.post("/panen/{panen_id}/periksa", dependencies=[Depends(auth)])
def api_periksa_panen(panen_id: int, p: PeriksaPanenIn,
                      admin_id: int = Depends(auth)):
    """UC-1.2 — terima / tolak laporan; boleh koreksi berat & kondisi dulu."""
    return _ok(periksa_panen, panen_id, p.keputusan, p.berat_benar, p.kondisi,
               p.alasan, admin_id=admin_id)


class PesananIn(BaseModel):
    pembeli_id: int
    jumlah_kg: float = Field(gt=0)
    harga_per_kg: float = Field(gt=0)
    tanggal_kirim: str | None = None
    metode: str = "dikirim"
    toleransi_kurang_pct: float = 0
    alasan_harga: str | None = None


class RekomendasiOut(BaseModel):
    id: int
    tanggal: str
    status: str
    keuntungan_perkiraan: float | None
    versi_data: int


class LoginIn(BaseModel):
    password: str


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/login")
def do_login(p: LoginIn):
    return {"token": login(p.password)}


@router.post("/pesanan", dependencies=[Depends(auth)])
def buat_pesanan(p: PesananIn):
    """UC-1.3 + 1.4 + 1.6. Tanggal kirim kosong → needs_info (UC-1.5)."""
    if p.harga_per_kg < 4000 and not p.alasan_harga:
        raise HTTPException(422, "harga di bawah batas, wajib isi alasan_harga")
    if p.tanggal_kirim and p.tanggal_kirim < date.today().isoformat():
        raise HTTPException(422, "tanggal kirim di masa lalu")
    status = "validated" if p.tanggal_kirim else "needs_info"
    with engine.begin() as conn:
        cur = conn.execute(text("""
            INSERT INTO pesanan (pembeli_id, jenis, jumlah_kg, harga_per_kg,
                                 tanggal_kirim, toleransi_kurang_pct, metode,
                                 status, alasan_harga)
            VALUES (:pb, 'tomat', :kg, :h, :tgl, :tol, :m, :st, :alasan)
        """), {"pb": p.pembeli_id, "kg": p.jumlah_kg, "h": p.harga_per_kg,
               "tgl": p.tanggal_kirim, "tol": p.toleransi_kurang_pct, "m": p.metode,
               "st": status, "alasan": p.alasan_harga})
        pid = cur.lastrowid
    catat_event("admin", "buat_pesanan", "pesanan", pid, nilai_baru=p.model_dump())
    # ponytail: auto-recompute inline. Threading/queue kalau solver > 10 dtk.
    if status == "validated":
        jalankan_optimasi(date.today().isoformat())
    return {"id": pid, "status": status}


@router.patch("/pesanan/{pid}", dependencies=[Depends(auth)])
def api_ubah_pesanan(pid: int, body: dict):
    """UC-1.7 — revisi order; solver jalan lagi."""
    r = _ok(ubah_pesanan, pid, **body)
    jalankan_optimasi(date.today().isoformat())
    return r


@router.post("/pesanan/{pid}/minta-data", dependencies=[Depends(auth)])
def api_minta_data(pid: int):
    """UC-1.5 — tandai permintaan data udah dikirim (sekali saja)."""
    return _ok(minta_data_klien, pid)


class LengkapiIn(BaseModel):
    tanggal_kirim: str
    toleransi_kurang_pct: float = 0


@router.post("/pesanan/{pid}/lengkapi", dependencies=[Depends(auth)])
def api_lengkapi_pesanan(pid: int, b: LengkapiIn):
    """UC-1.6 — isi field kurang → validated → solver."""
    r = _ok(lengkapi_pesanan, pid, b.tanggal_kirim, b.toleransi_kurang_pct)
    jalankan_optimasi(date.today().isoformat())
    return r


@router.get("/pesanan", dependencies=[Depends(auth)])
def daftar_pesanan():
    with engine.connect() as c:
        rows = c.execute(text("""
            SELECT p.id, p.jumlah_kg, p.harga_per_kg, p.tanggal_kirim, p.status,
                   p.alasan_harga, p.toleransi_kurang_pct, p.permintaan_dikirim_pada,
                   p.metode,
                   b.nama AS pembeli, b.no_wa AS pembeli_wa
            FROM pesanan p JOIN pembeli b ON b.id = p.pembeli_id
            ORDER BY p.id DESC LIMIT 50
        """)).fetchall()
    return [dict(r._mapping) for r in rows]


@router.get("/alert", dependencies=[Depends(auth)])
def daftar_alert():
    """UC-1.5 — panel alert: pesanan needs_info + status permintaannya."""
    with engine.connect() as c:
        rows = c.execute(text("""
            SELECT p.id, b.nama AS pembeli, p.jumlah_kg,
                   CASE WHEN p.tanggal_kirim IS NULL THEN 'tanggal_kirim'
                        ELSE 'toleransi_kurang_pct' END AS kurang,
                   p.permintaan_dikirim_pada
            FROM pesanan p JOIN pembeli b ON b.id = p.pembeli_id
            WHERE p.status = 'needs_info' ORDER BY p.id
        """)).fetchall()
    return [dict(r._mapping) for r in rows]


@router.post("/pesanan/{pid}/batal", dependencies=[Depends(auth)])
def batal_pesanan(pid: int, b: dict):
    """UC-1.7 batal pesanan. Kalau udah dispatched, ga boleh."""
    with engine.begin() as conn:
        row = conn.execute(text("SELECT status FROM pesanan WHERE id = :i"),
                           {"i": pid}).fetchone()
        if not row:
            raise HTTPException(404, "pesanan ga ada")
        if row.status in ("dispatched", "delivered", "cancelled"):
            raise HTTPException(409, f"status {row.status}, ga bisa dibatalin")
        if row.status == "allocated":
            raise HTTPException(
                409, "status allocated — batalkan surat jalannya dulu (stok masih kepotong)")
        conn.execute(text(
            "UPDATE pesanan SET status='cancelled', alasan_batal=:a WHERE id=:i"
        ), {"a": b.get("alasan", ""), "i": pid})
    catat_event("admin", "batal_pesanan", "pesanan", pid,
                nilai_lama={"status": row.status}, nilai_baru={"status": "cancelled"})
    jalankan_optimasi(date.today().isoformat())
    return {"id": pid, "status": "cancelled"}


@router.post("/rekomendasi", dependencies=[Depends(auth)])
def susun_rekomendasi(tanggal: str | None = None):
    """UC-2.1 — tombol 'Hitung ulang'."""
    t = tanggal or date.today().isoformat()
    r = jalankan_optimasi(t)
    if r["status"] != "ok":
        raise HTTPException(409, r)
    return r


@router.get("/rekomendasi", response_model=list[RekomendasiOut],
            dependencies=[Depends(auth)])
def daftar_rekomendasi():
    with engine.connect() as c:
        rows = c.execute(text("""
            SELECT id, tanggal, status, keuntungan_perkiraan, versi_data
            FROM rekomendasi ORDER BY id DESC LIMIT 20
        """)).fetchall()
    return [dict(r._mapping) for r in rows]


@router.get("/rekomendasi/{rek_id}", dependencies=[Depends(auth)])
def detail_rekomendasi(rek_id: int):
    with engine.connect() as c:
        rek = c.execute(text(
            "SELECT * FROM rekomendasi WHERE id = :i"
        ), {"i": rek_id}).fetchone()
        if not rek:
            raise HTTPException(404, "rekomendasi ga ada")
        detail = [dict(r._mapping) for r in c.execute(text("""
            SELECT rd.*, p.nama AS pembeli_cadangan_nama
            FROM rekomendasi_detail rd
            LEFT JOIN pembeli p ON p.id = rd.pembeli_cadangan_id
            WHERE rd.rekomendasi_id = :i
        """), {"i": rek_id}).fetchall()]
        kurang = [dict(r._mapping) for r in c.execute(text("""
            SELECT pk.pesanan_id, pk.kurang_kg, pk.lewati_toleransi_kg,
                   ps.jumlah_kg AS jumlah_diminta
            FROM pesanan_kurang pk JOIN pesanan ps ON ps.id = pk.pesanan_id
            WHERE pk.rekomendasi_id = :i
        """), {"i": rek_id}).fetchall()]
    return {"rekomendasi": dict(rek._mapping), "detail": detail, "kurang": kurang}


@router.post("/rekomendasi/{rek_id}/setujui", dependencies=[Depends(auth)])
def setujui(rek_id: int):
    """UC-3.2/3.3 — draf → approved + surat jalan. Satu implementasi di fungsi_a."""
    try:
        return setujui_rekomendasi(rek_id)
    except AssertionError as e:
        msg = str(e)
        if "ga ada" in msg:
            raise HTTPException(404, msg)
        raise HTTPException(409, msg)

class RevisiIn(BaseModel):
    alokasi_baru: list[dict]
    alasan: str = ""


@router.post("/rekomendasi/{rek_id}/revisi", dependencies=[Depends(auth)])
def api_revisi_rekomendasi(rek_id: int, r: RevisiIn):
    """UC-3.3 — admin ubah alokasi draf (sebelum setujui)."""
    return _ok(revisi_rekomendasi, rek_id, r.alokasi_baru, r.alasan)


class BatalIn(BaseModel):
    alasan: str


@router.post("/rekomendasi/{rek_id}/batal", dependencies=[Depends(auth)])
def api_batal_rekomendasi(rek_id: int, b: BatalIn):
    """UC-3.4 — batal draf rekomendasi (belum setujui, stok belum kepotong)."""
    with engine.begin() as conn:
        row = conn.execute(text("SELECT status FROM rekomendasi WHERE id = :i"),
                           {"i": rek_id}).fetchone()
        if not row:
            raise HTTPException(404, "rekomendasi ga ada")
        if row.status not in ("draft", "revised"):
            raise HTTPException(409, f"status {row.status}, cuma draft/revised bisa dibatalin")
        conn.execute(text("UPDATE rekomendasi SET status='cancelled', alasan_revisi=:a WHERE id=:i"),
                     {"a": b.alasan, "i": rek_id})
    catat_event("admin", "batal_rekomendasi", "rekomendasi", rek_id,
                nilai_lama={"status": row.status}, nilai_baru={"status": "cancelled"})
    return {"id": rek_id, "status": "cancelled"}


@router.post("/surat-jalan/{sj_id}/batal", dependencies=[Depends(auth)])
def batal_surat_jalan(sj_id: int, b: BatalIn):
    """UC-1.5 / UC-3.4 batal → stok balik. Lewat fungsi penghubung A."""
    return _ok(kembalikan_stok, sj_id, b.alasan)["lots"]


class BerangkatIn(BaseModel):
    timbang: dict[int, float]


@router.post("/surat-jalan/{sj_id}/berangkat", dependencies=[Depends(auth)])
def berangkat_surat_jalan(sj_id: int, b: BerangkatIn, admin_id: int = Depends(auth)):
    """UC-3.3 — input berat timbang per detail + truk berangkat (Figma p.21).

    issued → dispatched; pesanan yang dialokasiin ikut dispatched.
    """
    return _ok(tandai_berangkat, sj_id, b.timbang, admin_id=admin_id)


class DiambilIn(BaseModel):
    alasan: str = ""


@router.post("/pesanan/{pid}/diambil", dependencies=[Depends(auth)])
def tandai_pesanan_diambil(pid: int, b: DiambilIn, admin_id: int = Depends(auth)):
    """UC-1.4 — pembeli ambil sendiri: validated/allocated → dispatched."""
    return _ok(tandai_diambil, pid, admin_id=admin_id)


@router.get("/surat-jalan", dependencies=[Depends(auth)])
def daftar_surat_jalan():
    with engine.connect() as c:
        rows = c.execute(text("""
            SELECT id, nomor, tanggal, status, rekomendasi_id
            FROM surat_jalan ORDER BY id DESC LIMIT 50
        """)).fetchall()
    return [dict(r._mapping) for r in rows]


@router.get("/surat-jalan/{sj_id}", dependencies=[Depends(auth)])
def detail_surat_jalan(sj_id: int):
    with engine.connect() as c:
        sj = c.execute(text("SELECT * FROM surat_jalan WHERE id = :i"),
                       {"i": sj_id}).fetchone()
        if not sj:
            raise HTTPException(404, "surat jalan ga ada")
        detail = [dict(r._mapping) for r in c.execute(text("""
            SELECT sjd.id, sjd.berat_muat_kg, rd.panen_id, rd.pesanan_id,
                   rd.pembeli_cadangan_id
            FROM surat_jalan_detail sjd
            JOIN rekomendasi_detail rd ON rd.id = sjd.rekomendasi_detail_id
            WHERE sjd.surat_jalan_id = :i
        """), {"i": sj_id}).fetchall()]
    return {"surat_jalan": dict(sj._mapping), "detail": detail}


@router.post("/hitung-margin")
def api_hitung_margin(inp: InputMargin):
    return {"margin": hitung_margin(inp)}


class RealisasiIn(BaseModel):
    pesanan_id: int
    kg_dikirim: float = Field(gt=0)
    kg_diterima: float = Field(ge=0)
    harga_final_per_kg: float = Field(gt=0)
    biaya_transport: float = Field(default=0, ge=0)
    hasil: str = "penuh"
    panen_id: int | None = None


@router.post("/realisasi", dependencies=[Depends(auth)])
def api_input_realisasi(r: RealisasiIn):
    """UC-4.1 — input aktual pengiriman."""
    return _ok(input_realisasi, **r.model_dump())


@router.post("/rekap/{tanggal}/bandingkan", dependencies=[Depends(auth)])
def api_bandingkan(tanggal: str):
    """UC-4.2 / 4.3 — hitung selisih + diagnosa + saran parameter."""
    return _ok(bandingkan, tanggal)


@router.get("/rekap/{tanggal}", dependencies=[Depends(auth)])
def api_rekap(tanggal: str):
    with engine.connect() as c:
        r = c.execute(text("SELECT * FROM rekap_harian WHERE tanggal = :t"),
                      {"t": tanggal}).fetchone()
        if not r:
            raise HTTPException(404, "belum ada rekap tanggal itu")
        sel = [dict(x._mapping) for x in c.execute(text("""
            SELECT s.*, r.pesanan_id FROM selisih s
            JOIN realisasi r ON r.id = s.realisasi_id
            WHERE r.pesanan_id IN (
                SELECT rd.pesanan_id FROM rekomendasi_detail rd
                JOIN rekomendasi rk ON rk.id = rd.rekomendasi_id
                JOIN surat_jalan sj ON sj.rekomendasi_id = rk.id AND sj.status != 'cancelled'
                WHERE rk.tanggal = :t)
            ORDER BY s.id DESC
        """), {"t": tanggal}).fetchall()]
        saran = [dict(x._mapping) for x in c.execute(text("""
            SELECT * FROM saran_parameter WHERE tanggal = :t ORDER BY id DESC
        """), {"t": tanggal}).fetchall()]
    return {"rekap": dict(r._mapping), "selisih": sel, "saran": saran}


@router.post("/saran/{saran_id}/terima", dependencies=[Depends(auth)])
def api_terima_saran(saran_id: int):
    return _ok(terima_saran, saran_id)


class TolakIn(BaseModel):
    alasan: str = ""


@router.post("/saran/{saran_id}/tolak", dependencies=[Depends(auth)])
def api_tolak_saran(saran_id: int, t: TolakIn):
    return _ok(tolak_saran, saran_id, t.alasan)


@router.post("/rekap/{tanggal}/tutup", dependencies=[Depends(auth)])
def api_tutup_hari(tanggal: str):
    """UC-4.5 — tutup hari."""
    return _ok(tutup_hari, tanggal)


class TrukSewaIn(BaseModel):
    kode: str
    kapasitas_kg: float = Field(gt=0)
    biaya_per_trip: float = Field(ge=0)


@router.post("/rekomendasi/{rek_id}/sewa-truk", dependencies=[Depends(auth)])
def sewa_truk(rek_id: int, t: TrukSewaIn, admin_id: int = Depends(auth)):
    """UC-2.2 — admin sewa truk tambahan → truk 'sewa' + rekomendasi dihitung ulang.

    Truk masuk master (kepemilikan='sewa', aktif=1) → solver berikutnya pake.
    """
    data = {"kode": t.kode, "kapasitas_kg": t.kapasitas_kg,
            "kepemilikan": "sewa", "biaya_per_trip": t.biaya_per_trip}
    truk = _ok(tambah, "truk", data, admin_id=admin_id)
    catat_event("admin", "sewa_truk", "truk", truk["id"], admin_id=admin_id,
                nilai_baru=data)
    return {"truk_id": truk["id"],
            "rekomendasi": jalankan_optimasi(date.today().isoformat())}


@router.get("/templat/permintaan/{pid}", dependencies=[Depends(auth)])
def api_templat_permintaan(pid: int):
    """UC-1.5 fallback — teks WA ke pembeli, admin bisa edit sebelum kirim."""
    return _ok(template_permintaan, pid)


@router.get("/templat/notif/{sj_id}", dependencies=[Depends(auth)])
def api_templat_notif(sj_id: int):
    """UC-3.2 fallback — notif petani + pembeli setelah SJ terbit."""
    return _ok(template_notif, sj_id)


@router.get("/templat/jelasan/{rek_id}", dependencies=[Depends(auth)])
def api_templat_jelasan(rek_id: int):
    """UC-2.3 fallback — ringkasan rekomendasi tanpa AI."""
    return _ok(template_jelasan, rek_id)


@router.get("/master", dependencies=[Depends(auth)])
def master_data():
    """UC-P2 — semua tabel master sekaligus (1 request, 1 halaman)."""
    with engine.connect() as c:
        def rows(sql: str):
            return [dict(r._mapping) for r in c.execute(text(sql)).fetchall()]

        return {
            "petani": rows("SELECT id, nama, no_wa, aktif FROM petani ORDER BY id"),
            "varietas": rows("SELECT * FROM varietas ORDER BY id"),
            "blok": rows("""
                SELECT b.id, b.kode, b.kapasitas_kg, b.tanggal_tanam, b.status,
                       p.nama AS petani, v.nama AS varietas, r.nama AS rute
                FROM blok b
                LEFT JOIN petani p ON p.id = b.petani_id
                LEFT JOIN varietas v ON v.id = b.varietas_id
                LEFT JOIN rute r ON r.id = b.rute_id ORDER BY b.id
            """),
            "pembeli": rows("""
                SELECT p.id, p.nama, p.kanal, p.harga_acuan_per_kg, p.is_cadangan,
                       p.kapasitas_harian_kg, r.nama AS rute
                FROM pembeli p LEFT JOIN rute r ON r.id = p.rute_id ORDER BY p.id
            """),
            "truk": rows("SELECT * FROM truk ORDER BY id"),
            "rute": rows("SELECT * FROM rute ORDER BY id"),
            "parameter": rows("SELECT * FROM parameter_koperasi ORDER BY id"),
            "panen": rows("""
                SELECT p.id, p.tanggal_panen, p.berat_kg, p.qty_sisa_kg, p.status,
                       p.sumber, p.kematangan_hari, t.nama AS petani
                FROM panen p LEFT JOIN petani t ON t.id = p.petani_id
                ORDER BY p.id DESC LIMIT 50
            """),
        }


class ParameterIn(BaseModel):
    nama: str
    # cuaca_hari_ini = 'normal'|'hujan' (string), parameter lain angka.
    nilai_baru: float | str
    alasan: str


@router.post("/parameter", dependencies=[Depends(auth)])
def ubah_param(p: ParameterIn):
    """UC-4.3 — admin terima saran parameter. Lewat fungsi penghubung A."""
    return _ok(ubah_parameter, p.nama, p.nilai_baru, p.alasan)


@router.get("/parameter/{nama}")
def baca_param(nama: str):
    """Baca 1 parameter (beranda butuh cuaca hari ini)."""
    with engine.begin() as conn:
        row = conn.execute(text(f"SELECT {nama} FROM parameter_koperasi WHERE id = 1")).fetchone()
    if not row:
        raise HTTPException(404, f"parameter {nama} ga ada")
    return {"nama": nama, "nilai": row[0]}


_MASTER_TABEL = {"petani", "blok", "pembeli", "truk", "varietas", "rute"}


class MasterIn(BaseModel):
    data: dict


@router.post("/master/{tabel}")
def api_master_tambah(tabel: str, m: MasterIn, admin_id: int = Depends(auth)):
    """UC-P1 (petani whitelist) / P3 (blok) / P2 (truk, pembeli, varietas, rute)."""
    if tabel not in _MASTER_TABEL:
        raise HTTPException(404, f"tabel master {tabel} ga dikenal")
    return _ok(tambah, tabel, m.data, admin_id=admin_id)


@router.patch("/master/{tabel}/{baris_id}")
def api_master_ubah(tabel: str, baris_id: int, m: MasterIn,
                    admin_id: int = Depends(auth)):
    """Update sebagian kolom. Mapping lama tetap (UC-P1: pindah blok = update)."""
    if tabel not in _MASTER_TABEL:
        raise HTTPException(404, f"tabel master {tabel} ga dikenal")
    return _ok(ubah, tabel, baris_id, m.data, admin_id=admin_id)


@router.get("/whitelist/{no_wa}", dependencies=[Depends(auth)])
def api_cek_whitelist(no_wa: str):
    """UC-P1 — bot cek nomor masuk whitelist atau ngga."""
    r = petani_terdaftar(no_wa)
    return {"terdaftar": bool(r and r["aktif"]), "petani": r}


class PesanWaIn(BaseModel):
    petani_id: int | None = None
    isi: str
    pengirim: str = "admin"
    oleh: str = "manusia"
    tipe: str | None = None
    kunci_unik: str | None = None


@router.post("/wa/pesan", dependencies=[Depends(auth)])
def api_catat_pesan_wa(p: PesanWaIn):
    """UC-3.4 — catat pesan keluar; oleh=manusia nyalain cooldown 30 menit."""
    return _ok(catat_pesan_wa, p.petani_id, p.isi, p.pengirim, p.oleh, p.tipe,
               p.kunci_unik)


@router.get("/wa/boleh-balas/{petani_id}", dependencies=[Depends(auth)])
def api_boleh_balas(petani_id: int):
    """UC-3.4 — bot cek boleh balas atau lagi cooldown."""
    return {"petani_id": petani_id, "boleh": bot_boleh_balas(petani_id),
            "cooldown_menit": 30}


@router.get("/audit", dependencies=[Depends(auth)])
def api_audit(nama_tabel: str | None = None, baris_id: str | None = None,
              aksi: str | None = None, limit: int = 100):
    """UC-T2 — 'kenapa kemarin alokasi A ke pembeli B' → event_log."""
    return audit(nama_tabel=nama_tabel, baris_id=baris_id, aksi=aksi, limit=limit)
