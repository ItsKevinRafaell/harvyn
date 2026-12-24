"""HARVYN — 5 fungsi kontrak buat bagian B (Hebert).

Signature di file ini PERSIS seperti yang Hebert pakai di workflow-nya.
Isinya cuma pembungkus tipis ke implementasi di `fungsi_a.py` / `hitung_margin.py`
/ `orchestrator.py` — logika aslinya tetap satu sumber, ga diduplikasi.

    from kontrak import (hitung_ulang, kembalikan_stok, hitung_margin,
                         ubah_parameter, catat_event)

Semua pakai 1 DB yang sama: env `HARVYN_DB` (default `back/harvyn.db`).
"""
from sqlalchemy import text

from db import engine
from fungsi_a import catat_event as _catat_event
from fungsi_a import kembalikan_stok as _kembalikan_stok
from fungsi_a import ubah_parameter as _ubah_parameter
from orchestrator import jalankan_optimasi


def hitung_ulang(pemicu: str, nama_tabel: str, baris_id) -> str:
    """Pemicu solver ulang. Returns "diterima" | "gagal".

    pemicu   : "panen_valid" | "order_ready" | "order_batal" | "revisi_order" | ...
    nama_tabel: tabel yang berubah (mis. "panen", "pesanan")
    baris_id : id barisnya (boleh None)
    """
    try:
        r = jalankan_optimasi()
        _catat_event("solver", "hitung_ulang", nama_tabel, baris_id,
                     nilai_baru={"pemicu": pemicu, "hasil": r.get("status"),
                                 "rekomendasi_id": r.get("rekomendasi_id")})
        return "diterima"
    except Exception as e:  # noqa: BLE001 — kontraknya string, bukan exception
        _catat_event("solver", "hitung_ulang_gagal", nama_tabel, baris_id,
                     nilai_baru={"pemicu": pemicu, "error": str(e)})
        return "gagal"


def kembalikan_stok(surat_jalan_id: int, alasan: str) -> list[dict]:
    """Batal surat jalan → stok lot balik. Returns [{panen_id, qty_sisa_kg}].

    Raise AssertionError kalau status surat jalan bukan `issued`.
    """
    return _kembalikan_stok(surat_jalan_id, alasan)["lots"]


def hitung_margin(kg: float, harga: float, susut_pct: float, biaya: float) -> int:
    """Margin 1 pengiriman, rupiah bulat.

    kg       : kg kotor yang dikirim (sebelum susut)
    harga    : harga jual per kg (setelah susut yang dibayar pembeli)
    susut_pct: 0.05 = 5%
    biaya    : TOTAL rupiah (bukan per kg) = beli + panen + packing + transport

    margin = kg * (1 - susut_pct) * harga - biaya
    """
    assert kg > 0, "kg harus > 0"
    assert 0 <= susut_pct < 1, "susut_pct harus 0..<1 (0.05 = 5%)"
    return round(kg * (1 - susut_pct) * harga - biaya)


def ubah_parameter(nama_parameter: str, nilai_baru: float, alasan: str,
                   admin_id: int | None = None) -> int:
    """Update parameter_koperasi (UC-4.4). Returns parameter_id (= 1).

    Raise AssertionError kalau nama_parameter ga dikenal.
    """
    _ubah_parameter(nama_parameter, float(nilai_baru), alasan)
    return 1


def catat_event(pelaku: str, admin_id: int | None, aksi: str, nama_tabel: str,
                baris_id, nilai_lama=None, nilai_baru=None,
                alasan: str | None = None) -> int:
    """Append-only ke event_log. Returns event_id."""
    with engine.begin() as conn:
        row = conn.execute(text("""
            INSERT INTO event_log (pelaku, admin_id, aksi, nama_tabel, baris_id,
                                   nilai_lama, nilai_baru, alasan)
            VALUES (:pelaku, :admin_id, :aksi, :tabel, :baris, :lama, :baru, :alasan)
        """), {
            "pelaku": pelaku, "admin_id": admin_id, "aksi": aksi, "tabel": nama_tabel,
            "baris": str(baris_id) if baris_id is not None else None,
            "lama": _json(nilai_lama), "baru": _json(nilai_baru), "alasan": alasan,
        })
        return row.lastrowid


def _json(v) -> str | None:
    import json
    return json.dumps(v) if v is not None else None


if __name__ == "__main__":
    import os

    for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
        if os.path.exists(f):
            os.remove(f)
    from db import init_db
    init_db()

    # hitung_margin: 300 kg, jual 7000, susut 5%, biaya 1.440.000 → 555.000
    assert hitung_margin(300, 7000, 0.05, 1_440_000) == 555_000
    assert hitung_margin(300, 7000, 0.05, 0) == 1_995_000

    # catat_event balikin event_id, admin_id kesimpan
    eid = catat_event("agent", 1, "tes", "pesanan", 99, None, {"x": 1}, "cek")
    assert isinstance(eid, int) and eid > 0
    with engine.connect() as c:
        assert c.execute(text("SELECT admin_id FROM event_log WHERE id = :i"),
                         {"i": eid}).scalar() == 1

    # ubah_parameter → parameter_id 1, nilai berubah
    assert ubah_parameter("susut_normal_pct", 0.06, "tes", 1) == 1
    with engine.connect() as c:
        assert c.execute(text("SELECT susut_normal_pct FROM parameter_koperasi WHERE id = 1")
                         ).scalar() == 0.06
    ubah_parameter("susut_normal_pct", 0.05, "balikin", 1)

    # hitung_ulang: belum ada pesanan → tetap "diterima" (ga crash)
    with engine.begin() as c:
        c.execute(text("""INSERT INTO pesanan (id, pembeli_id, jenis, jumlah_kg,
                harga_per_kg, tanggal_kirim, metode, status)
                VALUES (1, 1, 'tomat', 300, 7000, '2027-01-11', 'dikirim', 'validated')"""))
    assert hitung_ulang("order_ready", "pesanan", 1) == "diterima"
    with engine.connect() as c:
        assert c.execute(text("SELECT keuntungan_perkiraan FROM rekomendasi "
                              "ORDER BY id DESC LIMIT 1")).scalar() == 645_000

    # kembalikan_stok balikin LIST, dan tolak batal dobel
    from fungsi_a import setujui_rekomendasi
    rk = jalankan_optimasi("2027-01-10")
    sj = setujui_rekomendasi(rk["rekomendasi_id"])["surat_jalan_id"]
    lots = kembalikan_stok(sj, "tes batal")
    assert isinstance(lots, list) and lots[0]["panen_id"] == 1
    # 500 kg (300 pesanan + 200 cadangan) dipotong saat setujui → batal balikin 500
    assert lots[0]["qty_sisa_kg"] == 500, lots
    try:
        kembalikan_stok(sj, "dobel")
        raise SystemExit("harusnya gagal: batal dobel")
    except AssertionError as e:
        assert "bukan issued" in str(e), e

    print("kontrak OK: hitung_margin 555000, catat_event id+admin_id, "
          "ubah_parameter pid=1, hitung_ulang 645000, kembalikan_stok 500 kg")
