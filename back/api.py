"""HARVYN — API endpoints (FastAPI router).

Semua endpoint lewat fungsi penghubung A / solver. Ga ada akses DB langsung
dari luar (kecuali GET, aman dibaca siapa aja yang login).
"""
from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from db import engine
from fungsi_a import catat_event, kembalikan_stok, ubah_parameter
from hitung_margin import InputMargin, hitung_margin
from orchestrator import jalankan_optimasi

router = APIRouter(prefix="/api")


def _assert_to_422(fn):
    """Bungkus fungsi penghubung yang raise AssertionError → HTTP 422."""
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except AssertionError as e:
            raise HTTPException(422, str(e))
    return wrapper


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


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/pesanan")
def buat_pesanan(p: PesananIn):
    """UC-1.3. Status awal validated (admin nyatet langsung, data lengkap)."""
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
    return {"id": pid, "status": "validated"}


@router.post("/rekomendasi")
def susun_rekomendasi(tanggal: str | None = None):
    """UC-2.1 — dipanggil tombol 'Hitung ulang' di dashboard."""
    t = tanggal or date.today().isoformat()
    r = jalankan_optimasi(t)
    if r["status"] != "ok":
        raise HTTPException(409, r)
    return r


@router.get("/rekomendasi", response_model=list[RekomendasiOut])
def daftar_rekomendasi():
    with engine.connect() as c:
        rows = c.execute(text("""
            SELECT id, tanggal, status, keuntungan_perkiraan, versi_data
            FROM rekomendasi ORDER BY id DESC LIMIT 20
        """)).fetchall()
    return [dict(r._mapping) for r in rows]


@router.get("/rekomendasi/{rek_id}")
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


@router.post("/rekomendasi/{rek_id}/setujui")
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


@router.post("/surat-jalan/{sj_id}/batal")
def batal_surat_jalan(sj_id: int, b: BatalIn):
    """UC-1.5 / UC-3.4 batal → stok balik. Lewat fungsi penghubung A."""
    try:
        lots = kembalikan_stok(sj_id, b.alasan)
    except AssertionError as e:
        raise HTTPException(422, str(e))
    return lots


@router.post("/hitung-margin")
def api_hitung_margin(inp: InputMargin):
    return {"margin": hitung_margin(inp)}


class ParameterIn(BaseModel):
    nama: str
    nilai_baru: float
    alasan: str


@router.post("/parameter")
def ubah_param(p: ParameterIn):
    """UC-4.3 — admin terima saran parameter. Lewat fungsi penghubung A."""
    try:
        return ubah_parameter(p.nama, p.nilai_baru, p.alasan)
    except AssertionError as e:
        raise HTTPException(422, str(e))
