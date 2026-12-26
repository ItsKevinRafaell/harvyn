"""Pekerjaan otomatis: mengabari petani, menulis alasan alokasi, dan meringkas selisih.

Pemicunya `event_log`, yang selalu diisi kode Developer A setelah transaksinya selesai. Jadi kode
Developer A tidak perlu memanggil apa pun dari sini. Semua pekerjaan aman diulang: pesan punya
kunci unik, dan alasan hanya ditulis selama rekomendasinya masih draf.
"""
import json
import threading
from concurrent.futures import ThreadPoolExecutor

from . import jelaskan, laporan, pengiriman
from .basis import catat, satu, semua, ubah
from .wa import kirim_pesan

JEDA = 2.0  # detik


def sambut(petani_id: int) -> str | None:
    """Pesan sambutan UC-P1, sekali per petani. None jika petani belum aktif atau belum punya blok."""
    p = satu("SELECT nama, no_wa FROM petani WHERE id=:i AND aktif=1", i=petani_id)
    blok = ", ".join(b["kode"] for b in laporan.blok_petani(petani_id))
    if not p or not blok:
        return None
    return kirim_pesan(p["no_wa"], "sambutan", {"nama": p["nama"], "blok": blok}, f"sambutan:{petani_id}")


def _disetujui(_, isi: dict) -> None:
    if satu("SELECT 1 AS ada FROM surat_jalan WHERE id=:i AND status='issued'", i=isi["surat_jalan_id"]):
        pengiriman.kabari_petani(isi["surat_jalan_id"])


def _dibatalkan(sj_id: str, _) -> None:
    pengiriman.kabari_petani(int(sj_id), "pembatalan")


def _berangkat(sj_id: str, _) -> None:
    pengiriman.kabari_pembeli(int(sj_id))


def _master(baris_id: str, isi: dict, tabel: str) -> None:
    petani_id = isi.get("petani_id") if tabel == "blok" else baris_id if tabel == "petani" else None
    if petani_id:
        sambut(int(petani_id))


_MASIH_DRAF = "alasan NOT LIKE 'revisi admin%' AND rekomendasi_id IN (SELECT id FROM rekomendasi WHERE status IN ('draft','needs_parameter'))"


def _alasan(rek_id: str, _) -> None:
    fakta = {}
    for d in semua(f"SELECT id FROM rekomendasi_detail WHERE rekomendasi_id=:r AND {_MASIH_DRAF} ORDER BY id", r=int(rek_id)):
        f = satu("""SELECT b.kode AS blok, pb.nama AS tujuan, rd.jumlah_kg, COALESCE(ps.harga_per_kg, pb.harga_acuan_per_kg) AS harga_per_kg,
                      pn.kematangan_hari, r.nama AS rute, rd.pesanan_id IS NULL AS cadangan
                    FROM rekomendasi_detail rd JOIN panen pn ON pn.id=rd.panen_id JOIN blok b ON b.id=pn.blok_id
                    LEFT JOIN pesanan ps ON ps.id=rd.pesanan_id JOIN pembeli pb ON pb.id=COALESCE(ps.pembeli_id, rd.pembeli_cadangan_id)
                    LEFT JOIN rute r ON r.id=pb.rute_id WHERE rd.id=:i""", i=d["id"])
        if f:
            fakta[d["id"]] = f | {"cadangan": bool(f["cadangan"])}
    with ThreadPoolExecutor(4) as bersamaan:  # hanya AI yang jalan bersamaan, database tetap satu per satu
        for i, teks in zip(fakta, bersamaan.map(lambda f: jelaskan.jelaskan(**f), fakta.values())):
            ubah(f"UPDATE rekomendasi_detail SET alasan=:a WHERE id=:i AND {_MASIH_DRAF}", a=teks, i=i)


def _ringkas(tanggal: str, _) -> None:
    r = satu("SELECT diagnosis FROM rekap_harian WHERE tanggal=:t", t=tanggal)
    if r and not jelaskan.sudah_diringkas(r["diagnosis"]):  # layar evaluasi mungkin sudah memintanya lebih dulu
        jelaskan.ringkas_selisih(tanggal)


# Urutannya penting: pesan ke petani didahulukan, karena kalimat dari AI bisa makan beberapa detik.
_KERJA = {
    "setujui_rekomendasi": _disetujui,
    "kembalikan_stok": _dibatalkan,
    "tandai_berangkat": _berangkat,
    "tambah_master": _master,
    "ubah_master": _master,
    "susun_rekomendasi": _alasan,
    "diagnosa_selisih": _ringkas,
}


def jalankan() -> int:
    """Mengerjakan semua catatan baru. Yang gagal dicatat dan tidak menahan yang lain."""
    awal = (satu("SELECT nilai FROM penanda_b WHERE nama='event_log'") or {"nilai": 0})["nilai"]
    akhir = satu("SELECT COALESCE(MAX(id),0) AS n FROM event_log")["n"]
    if akhir <= awal:
        return 0
    baru = [e for e in semua("SELECT id, aksi, nama_tabel, baris_id, nilai_baru FROM event_log WHERE id>:a AND id<=:z ORDER BY id", a=awal, z=akhir)
            if e["aksi"] in _KERJA]
    urutan = list(_KERJA)
    for e in sorted(baru, key=lambda e: (urutan.index(e["aksi"]), e["id"])):
        f, isi = _KERJA[e["aksi"]], json.loads(e["nilai_baru"] or "{}")
        try:
            f(e["baris_id"], isi, e["nama_tabel"]) if f is _master else f(e["baris_id"], isi)
        except Exception as x:  # noqa: BLE001 - satu kegagalan tidak boleh menahan pesan lain
            catat("sistem", "otomatis_gagal", e["nama_tabel"], e["baris_id"], alasan=repr(x)[:300], baru={"aksi": e["aksi"]})
    ubah("INSERT INTO penanda_b (nama, nilai) VALUES ('event_log', :n) ON CONFLICT(nama) DO UPDATE SET nilai=excluded.nilai", n=akhir)
    return len(baru)


def jaga(berhenti: threading.Event) -> None:
    while not berhenti.wait(JEDA):
        try:
            jalankan()
        except Exception as e:  # noqa: BLE001 - penjaga tidak boleh mati
            print("pekerjaan otomatis gagal:", repr(e))
