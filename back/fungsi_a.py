"""HARVYN — fungsi penghubung milik A (Kevin).

Hebert memanggil ini, ga boleh sentuh internalnya (kontrak final).
Semua aksi tercatat di event_log lewat catat_event.
"""
import json

from sqlalchemy import text

from db import engine


def catat_event(pelaku: str, aksi: str, nama_tabel: str, baris_id,
                nilai_lama=None, nilai_baru=None, alasan: str | None = None) -> int:
    """Append-only ke event_log. Semua use case lewat sini."""
    with engine.begin() as conn:
        row = conn.execute(text("""
            INSERT INTO event_log (pelaku, aksi, nama_tabel, baris_id, nilai_lama, nilai_baru, alasan)
            VALUES (:pelaku, :aksi, :tabel, :baris, :lama, :baru, :alasan)
        """), {
            "pelaku": pelaku, "aksi": aksi, "tabel": nama_tabel,
            "baris": str(baris_id) if baris_id is not None else None,
            "lama": json.dumps(nilai_lama) if nilai_lama is not None else None,
            "baru": json.dumps(nilai_baru) if nilai_baru is not None else None,
            "alasan": alasan,
        })
        return row.lastrowid


def hitung_ulang(pemicu: str, id_data) -> dict:
    """B panggil saat lot jadi valid / pesanan berubah. Draf dibuat belakangan.

    Returns: {"diterima": True, "pemicu": ..., "id_data": ...} — solver jalan async
    via orchestrator (belum ada di skeleton; init udah masuk rekomendasi).
    """
    event_id = catat_event("solver", "hitung_ulang", "rekomendasi", None,
                           nilai_baru={"pemicu": pemicu, "id_data": id_data})
    return {"diterima": True, "event_id": event_id, "pemicu": pemicu, "id_data": id_data}


def kembalikan_stok(surat_jalan_id: int, alasan: str) -> dict:
    """UC-1.5 / UC-3.4: batalin surat jalan → qty_sisa_kg lot balik.

    Returns: daftar {panen_id, qty_sisa_kg} terbaru.
    """
    with engine.begin() as conn:
        # kunci: surat jalan harus issued (ga dispatched/ga sudah dibatalkan)
        sj = conn.execute(text(
            "SELECT status FROM surat_jalan WHERE id = :i"
        ), {"i": surat_jalan_id}).fetchone()
        assert sj, f"surat jalan {surat_jalan_id} ga ada"
        assert sj.status == "issued", f"status {sj.status}, bukan issued — ga bisa dibatalin"

        details = conn.execute(text("""
            SELECT rd.panen_id, rd.jumlah_kg
            FROM surat_jalan_detail sjd
            JOIN rekomendasi_detail rd ON rd.id = sjd.rekomendasi_detail_id
            WHERE sjd.surat_jalan_id = :sjid
        """), {"sjid": surat_jalan_id}).fetchall()

        hasil = []
        for panen_id, kg in details:
            # dedupe: 1 lot bisa muncul di beberapa baris detail (300+200)
            if any(h["panen_id"] == panen_id for h in hasil):
                continue
            conn.execute(text("""
                UPDATE panen SET qty_sisa_kg = COALESCE(qty_sisa_kg, 0) + :kg
                WHERE id = :pid
            """), {"kg": kg, "pid": panen_id})
            sisa = conn.execute(text("SELECT qty_sisa_kg FROM panen WHERE id = :pid"),
                                {"pid": panen_id}).scalar()
            hasil.append({"panen_id": panen_id, "qty_sisa_kg": sisa})

        conn.execute(text("UPDATE surat_jalan SET status = 'cancelled', alasan = :alasan WHERE id = :sjid"),
                     {"alasan": alasan, "sjid": surat_jalan_id})

    catat_event("admin", "kembalikan_stok", "surat_jalan", surat_jalan_id,
                nilai_baru={"lots": hasil}, alasan=alasan)
    return {"lots": hasil}


def ubah_parameter(nama: str, nilai_baru: float, alasan: str) -> dict:
    """B panggil di UC-4.3 setelah admin terima saran. Update parameter_koperasi."""
    kolom_valid = {
        "harga_beli_per_kg", "biaya_panen_per_kg", "biaya_packing_per_kg",
        "biaya_transport_per_km", "margin_min_per_kg", "susut_normal_pct",
        "susut_hujan_pct", "tambahan_transport_hujan",
    }
    assert nama in kolom_valid, f"parameter {nama} ga dikenal"

    with engine.begin() as conn:
        lama = conn.execute(text(f"SELECT {nama} FROM parameter_koperasi WHERE id = 1")).scalar()
        conn.execute(text(f"UPDATE parameter_koperasi SET {nama} = :v WHERE id = 1"), {"v": nilai_baru})

    catat_event("admin", "ubah_parameter", "parameter_koperasi", 1,
                nilai_lama={nama: lama}, nilai_baru={nama: nilai_baru}, alasan=alasan)
    return {"nama": nama, "nilai_lama": lama, "nilai_baru": nilai_baru}
