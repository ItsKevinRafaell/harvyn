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
from fungsi_a import catat_event, kembalikan_stok, ubah_parameter
from hitung_margin import InputMargin, hitung_margin
from orchestrator import jalankan_optimasi
from rekap import (bandingkan, input_realisasi, terima_saran, tolak_saran,
                   tutup_hari)

router = APIRouter(prefix="/api")


class PesananIn(BaseModel):
    pembeli_id: int
    jumlah_kg: float = Field(gt=0)
    harga_per_kg: float = Field(gt=0)
    tanggal_kirim: str
    metode: str = "dikirim"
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
    """UC-1.3. Status awal validated. Harga di bawah batas wajib alasan."""
    if p.harga_per_kg < 4000 and not p.alasan_harga:
        raise HTTPException(422, "harga di bawah batas, wajib isi alasan_harga")
    with engine.begin() as conn:
        cur = conn.execute(text("""
            INSERT INTO pesanan (pembeli_id, jenis, jumlah_kg, harga_per_kg,
                                 tanggal_kirim, metode, status, alasan_harga)
            VALUES (:pb, 'tomat', :kg, :h, :tgl, :m, 'validated', :alasan)
        """), {"pb": p.pembeli_id, "kg": p.jumlah_kg, "h": p.harga_per_kg,
               "tgl": p.tanggal_kirim, "m": p.metode, "alasan": p.alasan_harga})
        pid = cur.lastrowid
    catat_event("admin", "buat_pesanan", "pesanan", pid, nilai_baru=p.model_dump())
    # ponytail: auto-recompute inline. Threading/queue kalau solver > 10 dtk.
    jalankan_optimasi(date.today().isoformat())
    return {"id": pid, "status": "validated"}


@router.get("/pesanan", dependencies=[Depends(auth)])
def daftar_pesanan():
    with engine.connect() as c:
        rows = c.execute(text("""
            SELECT p.id, p.jumlah_kg, p.harga_per_kg, p.tanggal_kirim, p.status,
                   p.alasan_harga, b.nama AS pembeli
            FROM pesanan p JOIN pembeli b ON b.id = p.pembeli_id
            ORDER BY p.id DESC LIMIT 50
        """)).fetchall()
    return [dict(r._mapping) for r in rows]


@router.post("/pesanan/{pid}/batal", dependencies=[Depends(auth)])
def batal_pesanan(pid: int, b: dict):
    """UC-1.5 batal pesanan. Kalau udah dispatched, ga boleh."""
    with engine.begin() as conn:
        row = conn.execute(text("SELECT status FROM pesanan WHERE id = :i"),
                           {"i": pid}).fetchone()
        if not row:
            raise HTTPException(404, "pesanan ga ada")
        if row.status in ("dispatched", "delivered"):
            raise HTTPException(409, f"status {row.status}, ga bisa dibatalin")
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
    return {"rekomendasi": dict(rek._mapping), "detail": detail}


@router.post("/rekomendasi/{rek_id}/setujui", dependencies=[Depends(auth)])
def setujui(rek_id: int):
    """UC-3.3 — setujui draf → terbitkan surat jalan. Idempoten via status check."""
    with engine.begin() as conn:
        row = conn.execute(text(
            "SELECT status FROM rekomendasi WHERE id = :i"
        ), {"i": rek_id}).fetchone()
        if not row:
            raise HTTPException(404, "rekomendasi ga ada")
        if row.status != "draft":
            raise HTTPException(409, f"status {row.status}, bukan draft — tombol dikunci")

        nomor = conn.execute(text(
            "SELECT 'SJ-' || printf('%04d', COALESCE(MAX(id), 0) + 1) FROM surat_jalan"
        )).scalar()
        cur = conn.execute(text("""
            INSERT INTO surat_jalan (rekomendasi_id, truk_id, rute_id, nomor, tanggal, status)
            VALUES (:rid, 1, 1, :no, date('now'), 'issued')
        """), {"rid": rek_id, "no": nomor})
        sj_id = cur.lastrowid
        conn.execute(text("""
            INSERT INTO surat_jalan_detail (surat_jalan_id, rekomendasi_detail_id, berat_muat_kg)
            SELECT :sj, rd.id, rd.jumlah_kg FROM rekomendasi_detail rd
            WHERE rd.rekomendasi_id = :rid
        """), {"sj": sj_id, "rid": rek_id})
        conn.execute(text(
            "UPDATE rekomendasi SET status='approved', disetujui_pada=CURRENT_TIMESTAMP WHERE id=:i"
        ), {"i": rek_id})
    catat_event("admin", "setujui_rekomendasi", "rekomendasi", rek_id,
                nilai_baru={"surat_jalan_id": sj_id, "nomor": nomor})
    return {"surat_jalan_id": sj_id, "nomor": nomor, "status": "issued"}


class BatalIn(BaseModel):
    alasan: str


@router.post("/surat-jalan/{sj_id}/batal", dependencies=[Depends(auth)])
def batal_surat_jalan(sj_id: int, b: BatalIn):
    """UC-1.5 / UC-3.4 batal → stok balik. Lewat fungsi penghubung A."""
    try:
        lots = kembalikan_stok(sj_id, b.alasan)
    except AssertionError as e:
        raise HTTPException(422, str(e))
    return lots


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
    kg_diterima: float = Field(gt=0)
    harga_final_per_kg: float = Field(gt=0)
    biaya_transport: float = 0
    hasil: str = "penuh"
    panen_id: int | None = None


@router.post("/realisasi", dependencies=[Depends(auth)])
def api_input_realisasi(r: RealisasiIn):
    """UC-4.1 — input aktual pengiriman."""
    try:
        return input_realisasi(**r.model_dump())
    except AssertionError as e:
        raise HTTPException(422, str(e))


@router.post("/rekap/{tanggal}/bandingkan", dependencies=[Depends(auth)])
def api_bandingkan(tanggal: str):
    """UC-4.2 / 4.3 — hitung selisih + diagnosa + saran parameter."""
    try:
        return bandingkan(tanggal)
    except AssertionError as e:
        raise HTTPException(422, str(e))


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
            ORDER BY s.id DESC LIMIT 100
        """)).fetchall()]
        saran = [dict(x._mapping) for x in c.execute(text("""
            SELECT * FROM saran_parameter WHERE tanggal = :t ORDER BY id DESC
        """), {"t": tanggal}).fetchall()]
    return {"rekap": dict(r._mapping), "selisih": sel, "saran": saran}


@router.post("/saran/{saran_id}/terima", dependencies=[Depends(auth)])
def api_terima_saran(saran_id: int):
    try:
        return terima_saran(saran_id)
    except AssertionError as e:
        raise HTTPException(422, str(e))


class TolakIn(BaseModel):
    alasan: str = ""


@router.post("/saran/{saran_id}/tolak", dependencies=[Depends(auth)])
def api_tolak_saran(saran_id: int, t: TolakIn):
    try:
        return tolak_saran(saran_id, t.alasan)
    except AssertionError as e:
        raise HTTPException(422, str(e))


@router.post("/rekap/{tanggal}/tutup", dependencies=[Depends(auth)])
def api_tutup_hari(tanggal: str):
    """UC-4.5 — tutup hari."""
    try:
        return tutup_hari(tanggal)
    except AssertionError as e:
        raise HTTPException(422, str(e))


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
    nilai_baru: float
    alasan: str


@router.post("/parameter", dependencies=[Depends(auth)])
def ubah_param(p: ParameterIn):
    """UC-4.3 — admin terima saran parameter. Lewat fungsi penghubung A."""
    try:
        return ubah_parameter(p.nama, p.nilai_baru, p.alasan)
    except AssertionError as e:
        raise HTTPException(422, str(e))
