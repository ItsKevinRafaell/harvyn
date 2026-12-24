-- HARVYN — schema v1 (dari ERD 21 tabel, final)
-- SQLite. Semua CREATE TABLE IF NOT EXISTS biar idempotent.

CREATE TABLE IF NOT EXISTS admin (
    id            INTEGER PRIMARY KEY,
    nama          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS petani (
    id     INTEGER PRIMARY KEY,
    nama   TEXT NOT NULL,
    no_wa  TEXT NOT NULL UNIQUE,
    aktif  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS varietas (
    id               INTEGER PRIMARY KEY,
    nama             TEXT NOT NULL UNIQUE,
    hari_matang_min  INTEGER NOT NULL,
    umur_simpan_hari INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS rute (
    id       INTEGER PRIMARY KEY,
    nama     TEXT NOT NULL UNIQUE,
    jarak_km REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS blok (
    id            INTEGER PRIMARY KEY,
    petani_id     INTEGER REFERENCES petani(id),
    varietas_id   INTEGER NOT NULL REFERENCES varietas(id),
    rute_id       INTEGER NOT NULL REFERENCES rute(id),
    kode          TEXT NOT NULL UNIQUE,
    kapasitas_kg  REAL NOT NULL CHECK (kapasitas_kg > 0),
    tanggal_tanam DATE,
    status        TEXT NOT NULL DEFAULT 'baru_tanam'
);

CREATE TABLE IF NOT EXISTS pembeli (
    id                 INTEGER PRIMARY KEY,
    rute_id            INTEGER REFERENCES rute(id),
    nama               TEXT NOT NULL UNIQUE,
    no_wa              TEXT UNIQUE,
    kanal              TEXT,
    harga_acuan_per_kg REAL NOT NULL,
    kondisi_diterima   TEXT,
    is_cadangan        INTEGER NOT NULL DEFAULT 0,
    kapasitas_harian_kg REAL
);

CREATE TABLE IF NOT EXISTS truk (
    id           INTEGER PRIMARY KEY,
    kode         TEXT NOT NULL UNIQUE,
    kapasitas_kg REAL NOT NULL,
    kepemilikan  TEXT NOT NULL DEFAULT 'milik_sendiri', -- milik_sendiri | sewa
    biaya_per_trip REAL NOT NULL DEFAULT 0,
    aktif        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS parameter_koperasi (
    id                       INTEGER PRIMARY KEY,
    harga_beli_per_kg        REAL NOT NULL,
    biaya_panen_per_kg       REAL NOT NULL DEFAULT 0,
    biaya_packing_per_kg     REAL NOT NULL DEFAULT 0,
    biaya_transport_per_km   REAL NOT NULL DEFAULT 0,
    margin_min_per_kg        REAL NOT NULL DEFAULT 0,
    susut_normal_pct         REAL NOT NULL DEFAULT 0.05,
    susut_hujan_pct          REAL NOT NULL DEFAULT 0.08,
    tambahan_transport_hujan REAL NOT NULL DEFAULT 0,
    cuaca_hari_ini           TEXT NOT NULL DEFAULT 'normal' -- normal | hujan
);

CREATE TABLE IF NOT EXISTS panen (
    id             INTEGER PRIMARY KEY,
    petani_id      INTEGER REFERENCES petani(id),
    blok_id        INTEGER REFERENCES blok(id),
    tanggal_panen  DATE NOT NULL,
    sesi           TEXT,
    urutan         INTEGER,
    berat_kg       REAL NOT NULL CHECK (berat_kg > 0),
    qty_sisa_kg    REAL,
    kematangan_hari INTEGER,
    warna          TEXT,
    kondisi        TEXT,
    status         TEXT NOT NULL DEFAULT 'pending', -- pending|valid|anomaly|rejected|consumed|expired
    alasan_anomali TEXT,
    sumber         TEXT,                             -- voice|chat|form
    dibuat_pada    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pesan_wa (
    id          INTEGER PRIMARY KEY,
    petani_id   INTEGER REFERENCES petani(id),
    pesan_id    INTEGER REFERENCES pesan_wa(id),      -- self-ref: balasan
    pesanan_id  INTEGER REFERENCES pesanan(id),
    kunci_unik  TEXT UNIQUE,                          -- idempotency WA
    isi_pesan   TEXT NOT NULL,
    pengirim    TEXT NOT NULL,                        -- petani|admin|bot
    oleh        TEXT NOT NULL DEFAULT 'bot',          -- bot|manusia (UC-3.4)
    tipe        TEXT,                                 -- voice|chat
    is_transkip INTEGER DEFAULT 0,
    media_url   TEXT,
    transkip    TEXT,
    status_kirim TEXT,
    waktu       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pesanan (
    id                     INTEGER PRIMARY KEY,
    pembeli_id             INTEGER NOT NULL REFERENCES pembeli(id),
    admin_id               INTEGER REFERENCES admin(id),
    jenis                  TEXT,
    jumlah_kg              REAL,
    harga_per_kg           REAL,
    tanggal_kirim          DATE,
    jam_mulai              TIME,
    jam_selesai            TIME,
    toleransi_kurang_pct   REAL NOT NULL DEFAULT 0,
    metode                 TEXT NOT NULL DEFAULT 'dikirim', -- dikirim|diambil
    status                 TEXT NOT NULL DEFAULT 'needs_info', -- needs_info|validated|allocated|dispatched|delivered|cancelled
    alasan_harga           TEXT,                          -- wajib kalau harga di bawah batas
    permintaan_dikirim_pada TIMESTAMPTZ,
    alasan_batal           TEXT,
    dibuat_pada            TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rekomendasi (
    id                   INTEGER PRIMARY KEY,
    tanggal              DATE NOT NULL,
    parameter_id         INTEGER NOT NULL REFERENCES parameter_koperasi(id),
    rute_id              INTEGER REFERENCES rute(id),
    jenis                TEXT,
    versi_data           INTEGER NOT NULL DEFAULT 1,
    snapshot_jsonb       TEXT,                          -- JSON snapshot data saat solve
    batasan_admin_jsonb  TEXT,                          -- JSON revisi admin (UC-3.2)
    alasan_revisi        TEXT,
    keuntungan_perkiraan REAL,
    status               TEXT NOT NULL DEFAULT 'draft', -- draft|stale|approved|executed
    disetujui_pada       TIMESTAMPTZ,
    dibuat_pada          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rekomendasi_detail (
    id                   INTEGER PRIMARY KEY,
    rekomendasi_id       INTEGER NOT NULL REFERENCES rekomendasi(id) ON DELETE CASCADE,
    panen_id             INTEGER NOT NULL REFERENCES panen(id),
    pesanan_id           INTEGER REFERENCES pesanan(id),
    pembeli_cadangan_id  INTEGER REFERENCES pembeli(id),
    truk_id              INTEGER REFERENCES truk(id),
    jumlah_kg            REAL NOT NULL,
    alasan               TEXT
);

CREATE TABLE IF NOT EXISTS pesanan_kurang (
    id                  INTEGER PRIMARY KEY,
    rekomendasi_id      INTEGER NOT NULL REFERENCES rekomendasi(id) ON DELETE CASCADE,
    pesanan_id          INTEGER NOT NULL REFERENCES pesanan(id),
    kurang_kg           REAL NOT NULL,
    lewati_toleransi_kg REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS surat_jalan (
    id             INTEGER PRIMARY KEY,
    rekomendasi_id INTEGER NOT NULL REFERENCES rekomendasi(id),
    truk_id        INTEGER NOT NULL REFERENCES truk(id),
    rute_id        INTEGER NOT NULL REFERENCES rute(id),
    nomor          TEXT NOT NULL UNIQUE,
    tanggal        DATE NOT NULL,
    status         TEXT NOT NULL DEFAULT 'issued',     -- issued|dispatched|completed|cancelled
    berangkat_pada TIMESTAMPTZ,
    alasan         TEXT
);

CREATE TABLE IF NOT EXISTS surat_jalan_detail (
    id                INTEGER PRIMARY KEY,
    surat_jalan_id    INTEGER NOT NULL REFERENCES surat_jalan(id) ON DELETE CASCADE,
    rekomendasi_detail_id INTEGER NOT NULL REFERENCES rekomendasi_detail(id),
    berat_muat_kg     REAL,
    estimasi_tiba     TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS realisasi (
    id                  INTEGER PRIMARY KEY,
    pesanan_id          INTEGER NOT NULL REFERENCES pesanan(id),
    panen_id            INTEGER REFERENCES panen(id),
    admin_id            INTEGER REFERENCES admin(id),
    kg_dikirim          REAL NOT NULL,
    kg_diterima         REAL NOT NULL,
    harga_final_per_kg  REAL NOT NULL,
    biaya_transport     REAL NOT NULL DEFAULT 0,
    hasil               TEXT NOT NULL,                 -- penuh|sebagian|ditolak|gagal_kirim
    margin_aktual       REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS selisih (
    id             INTEGER PRIMARY KEY,
    realisasi_id   INTEGER NOT NULL REFERENCES realisasi(id) ON DELETE CASCADE,
    komponen       TEXT NOT NULL,                      -- volume|harga|susut|transport
    rencana        REAL NOT NULL,
    aktual         REAL NOT NULL,
    dampak_rupiah  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS rekap_harian (
    tanggal            DATE PRIMARY KEY,
    cuaca              TEXT,
    keuntungan_rencana REAL,
    keuntungan_aktual  REAL,
    diagnosis          TEXT
);

CREATE TABLE IF NOT EXISTS saran_parameter (
    id            INTEGER PRIMARY KEY,
    tanggal       DATE NOT NULL REFERENCES rekap_harian(tanggal),
    admin_id      INTEGER REFERENCES admin(id),
    nama_parameter TEXT NOT NULL,
    nilai_lama    REAL NOT NULL,
    nilai_baru    REAL NOT NULL,
    alasan        TEXT,
    status        TEXT NOT NULL DEFAULT 'menunggu'     -- menunggu|diterima|ditolak
);

CREATE TABLE IF NOT EXISTS event_log (
    id         INTEGER PRIMARY KEY,
    admin_id   INTEGER REFERENCES admin(id),
    pelaku     TEXT NOT NULL,                          -- admin|agent|solver|sistem
    aksi       TEXT NOT NULL,
    nama_tabel TEXT NOT NULL,
    baris_id   TEXT,
    nilai_lama TEXT,                                   -- JSON
    nilai_baru TEXT,                                   -- JSON
    alasan     TEXT,
    waktu      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_panen_status ON panen(status);
CREATE INDEX IF NOT EXISTS idx_pesanan_status ON pesanan(status);
CREATE INDEX IF NOT EXISTS idx_rekomendasi_status ON rekomendasi(status);
CREATE INDEX IF NOT EXISTS idx_detail_rekomendasi ON rekomendasi_detail(rekomendasi_id);
CREATE INDEX IF NOT EXISTS idx_event_log_tabel ON event_log(nama_tabel, baris_id);
