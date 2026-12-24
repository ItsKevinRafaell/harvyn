"""HARVYN — master data CRUD (UC-P1 whitelist petani, UC-P2 parameter, UC-P3 blok)
+ UC-3.4 cooldown bot + UC-T2 query audit log.

Semua fungsi raise AssertionError → router mapping ke 422/409.
"""
from sqlalchemy import text

from db import engine
from fungsi_a import catat_event

# kolom yang boleh diisi per tabel (whitelist: ga bisa inject kolom random)
_KOLOM = {
    "petani": {"nama", "no_wa", "aktif"},
    "blok": {"petani_id", "varietas_id", "rute_id", "kode", "kapasitas_kg",
             "tanggal_tanam", "status"},
    "pembeli": {"rute_id", "nama", "no_wa", "kanal", "harga_acuan_per_kg",
                "kondisi_diterima", "is_cadangan", "kapasitas_harian_kg"},
    "truk": {"kode", "kapasitas_kg", "kepemilikan", "biaya_per_trip", "aktif"},
    "varietas": {"nama", "hari_matang_min", "umur_simpan_hari"},
    "rute": {"nama", "jarak_km"},
}

_STATUS_BLOK = {"baru_tanam", "produksi", "panen", "istirahat"}


def _insert(tabel: str, data: dict, admin_id: int | None = None) -> dict:
    assert tabel in _KOLOM, f"tabel master {tabel} ga dikenal"
    kolom = set(data) & _KOLOM[tabel]
    assert kolom, f"ga ada kolom valid buat {tabel}: {sorted(_KOLOM[tabel])}"

    if tabel == "blok" and data.get("status"):
        assert data["status"] in _STATUS_BLOK, f"status blok: {sorted(_STATUS_BLOK)}"

    cols = ", ".join(sorted(kolom))
    vals = ", ".join(f":{k}" for k in sorted(kolom))
    with engine.begin() as conn:
        cur = conn.execute(
            text(f"INSERT INTO {tabel} ({cols}) VALUES ({vals})"),
            {k: data[k] for k in kolom})
        rid = cur.lastrowid
    catat_event("admin", "tambah_master", tabel, rid, nilai_baru=data,
                admin_id=admin_id)
    return {"id": rid, "tabel": tabel, "diisi": sorted(kolom)}


def tambah(tabel: str, data: dict, admin_id: int | None = None) -> dict:
    """Tambah 1 baris master. Duplikat unique → AssertionError."""
    try:
        return _insert(tabel, data, admin_id)
    except Exception as e:  # IntegrityError (unique / FK / check)
        msg = str(getattr(e, "orig", e))
        if "UNIQUE" in msg:
            raise AssertionError(f"duplikat: {msg.split(':')[-1].strip()}") from None
        if "FOREIGN KEY" in msg:
            raise AssertionError("referensi (petani/varietas/rute) ga ada") from None
        if "CHECK" in msg:
            raise AssertionError(f"nilai diluar batas: {msg}") from None
        raise


def ubah(tabel: str, baris_id: int, data: dict, admin_id: int | None = None) -> dict:
    """Update sebagian kolom master. Riwayat mapping lama tetap (UC-P1: blok
    ditimpa petani_id-nya, bukan dihapus)."""
    assert tabel in _KOLOM, f"tabel master {tabel} ga dikenal"
    kolom = set(data) & _KOLOM[tabel]
    assert kolom, f"ga ada kolom valid buat {tabel}"
    if tabel == "blok" and data.get("status"):
        assert data["status"] in _STATUS_BLOK, f"status blok: {sorted(_STATUS_BLOK)}"

    sets = ", ".join(f"{k} = :{k}" for k in sorted(kolom))
    with engine.begin() as conn:
        lama = conn.execute(text(f"SELECT * FROM {tabel} WHERE id = :i"),
                            {"i": baris_id}).fetchone()
        assert lama, f"{tabel} {baris_id} ga ada"
        conn.execute(text(f"UPDATE {tabel} SET {sets} WHERE id = :i"),
                     {**{k: data[k] for k in kolom}, "i": baris_id})

    catat_event("admin", "ubah_master", tabel, baris_id,
                nilai_lama={k: dict(lama._mapping).get(k) for k in kolom},
                nilai_baru={k: data[k] for k in kolom}, admin_id=admin_id)
    return {"id": baris_id, "tabel": tabel, "diubah": sorted(kolom)}


def petani_terdaftar(no_wa: str) -> dict | None:
    """UC-P1 — cek whitelist. Dipakai bot buat nomor asing."""
    with engine.connect() as c:
        r = c.execute(text("SELECT id, nama, aktif FROM petani WHERE no_wa = :n"),
                      {"n": no_wa}).fetchone()
    return dict(r._mapping) if r else None


# --- UC-3.4: bot mundur 30 menit kalau admin (manusia) ikut balas ---
COOLDOWN_MENIT = 30


def catat_pesan_wa(petani_id: int | None, isi: str, pengirim: str,
                   oleh: str = "bot", tipe: str | None = None,
                   kunci_unik: str | None = None) -> dict:
    """Catat pesan keluar/masuk + `oleh` (bot|manusia). Kalau `pengirim`
    bukan petani dan `oleh` manusia → otomatis set cooldown kontak itu."""
    assert pengirim in ("petani", "admin", "bot"), "pengirim: petani|admin|bot"
    assert oleh in ("bot", "manusia"), "oleh: bot|manusia"
    with engine.begin() as conn:
        cur = conn.execute(text("""
            INSERT INTO pesan_wa (petani_id, isi_pesan, pengirim, oleh, tipe, kunci_unik)
            VALUES (:p, :isi, :pg, :o, :t, :k)
        """), {"p": petani_id, "isi": isi, "pg": pengirim, "o": oleh, "t": tipe,
               "k": kunci_unik})
        pid = cur.lastrowid
    return {"id": pid, "oleh": oleh}


def bot_boleh_balas(petani_id: int) -> bool:
    """True kalau bot boleh lanjut; False kalau admin manusia baru aja balas
    (< COOLDOWN_MENIT menit lalu). Pesan sistem ga lewat sini (ga kena cooldown)."""
    with engine.connect() as c:
        r = c.execute(text("""
            SELECT waktu FROM pesan_wa
            WHERE petani_id = :p AND oleh = 'manusia'
            ORDER BY waktu DESC, id DESC LIMIT 1
        """), {"p": petani_id}).fetchone()
        if not r:
            return True
        sisa = c.execute(text(
            "SELECT :menit - (julianday('now') - julianday(:w)) * 1440"
        ), {"menit": COOLDOWN_MENIT, "w": r.waktu}).scalar()
    return sisa is None or sisa <= 0


# --- UC-T2: query audit log ---
def audit(nama_tabel: str | None = None, baris_id: str | None = None,
          aksi: str | None = None, limit: int = 100) -> list[dict]:
    """event_log terbaru, filter opsional. Dipakai juri buat 'kenapa alokasi X'."""
    q = "SELECT * FROM event_log WHERE 1=1"
    p: dict = {"lim": min(int(limit), 500)}
    if nama_tabel:
        q += " AND nama_tabel = :t"
        p["t"] = nama_tabel
    if baris_id is not None:
        q += " AND baris_id = :b"
        p["b"] = str(baris_id)
    if aksi:
        q += " AND aksi = :a"
        p["a"] = aksi
    q += " ORDER BY id DESC LIMIT :lim"
    with engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(text(q), p).fetchall()]
