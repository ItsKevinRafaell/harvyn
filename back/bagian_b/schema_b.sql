-- Tabel tambahan milik bagian B. Tabel di schema.sql tidak diubah.

-- Laporan petani selama percakapan. `panen` mewajibkan berat, jadi laporan yang
-- belum lengkap tinggal di sini. Baris `panen` dibuat setelah laporannya valid.
CREATE TABLE IF NOT EXISTS laporan_panen (
    id              INTEGER PRIMARY KEY,
    petani_id       INTEGER NOT NULL REFERENCES petani(id),
    panen_id        INTEGER REFERENCES panen(id),
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','anomaly','valid','rejected')),
    blok_id         INTEGER REFERENCES blok(id),
    berat_kg        REAL,
    kematangan_hari INTEGER,
    warna           TEXT,
    kondisi         TEXT CHECK (kondisi IN ('normal','memar','kecil')),
    tanggal_panen   DATE NOT NULL,
    sesi            TEXT NOT NULL CHECK (sesi IN ('pagi','siang','sore')),
    tambahan_ok     TEXT,   -- "blok|tanggal|sesi" yang sudah dikonfirmasi sebagai panen tambahan
    lonjakan_ok     TEXT,   -- "blok|berat" yang sudah dikonfirmasi angkanya
    sumber          TEXT NOT NULL DEFAULT 'chat' CHECK (sumber IN ('voice','chat','form')),
    alasan          TEXT,
    dibuat_pada     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- Satu petani hanya punya satu laporan terbuka.
CREATE UNIQUE INDEX IF NOT EXISTS idx_laporan_terbuka ON laporan_panen(petani_id)
    WHERE status IN ('pending','anomaly');

-- Keterangan pesan_wa yang belum punya kolom di schema.sql.
CREATE TABLE IF NOT EXISTS pesan_info (
    pesan_id   INTEGER PRIMARY KEY REFERENCES pesan_wa(id),
    no_wa      TEXT NOT NULL,
    laporan_id INTEGER REFERENCES laporan_panen(id),
    jenis      TEXT,        -- tanya|rangkuman|pengingat|selesai|balas
    hal        TEXT,        -- hal yang ditanyakan, atau sidik isi rangkuman
    galat      TEXT
);
CREATE INDEX IF NOT EXISTS idx_pesan_info_laporan ON pesan_info(laporan_id);
CREATE INDEX IF NOT EXISTS idx_pesan_info_no ON pesan_info(no_wa);

-- Catatan event_log terakhir yang sudah dikerjakan otomatis.py.
CREATE TABLE IF NOT EXISTS penanda_b (
    nama  TEXT PRIMARY KEY,
    nilai INTEGER NOT NULL
);
