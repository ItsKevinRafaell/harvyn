-- HARVYN — seed data demo (angka terkunci dari use case final)
-- Target: solver harus menghasilkan Rp645.000 (pesanan 300 kg) dan
-- Rp337.500 (pesanan 150 kg) dari data ini.

INSERT OR IGNORE INTO admin (id, nama, email, password_hash) VALUES
(1, 'Bu Sari', 'admin@harvyn.local', 'x');
-- hash beneran pas login dipasang

INSERT OR IGNORE INTO varietas (id, nama, hari_matang_min, umur_simpan_hari) VALUES
(1, 'Tomat Sayur', 25, 7);

INSERT OR IGNORE INTO rute (id, nama, jarak_km) VALUES
(1, 'Rute Pasar Induk', 12);

INSERT OR IGNORE INTO petani (id, nama, no_wa, aktif) VALUES
(1, 'Pak Sarno', '628111001', 1);

INSERT OR IGNORE INTO blok (id, petani_id, varietas_id, rute_id, kode, kapasitas_kg, tanggal_tanam, status) VALUES
(1, 1, 1, 1, 'B', 5000, '2026-11-01', 'panen');

INSERT OR IGNORE INTO pembeli (id, rute_id, nama, no_wa, kanal, harga_acuan_per_kg, kondisi_diterima, is_cadangan, kapasitas_harian_kg) VALUES
(1, 1, 'Ibu Rina', '628122001', 'pasar_induk', 7000, 'normal', 0, NULL),
(2, 1, 'Cadangan Toko A', NULL, 'toko', 5000, 'normal', 1, 300);

INSERT OR IGNORE INTO truk (id, kode, kapasitas_kg, kepemilikan, biaya_per_trip, aktif) VALUES
(1, 'TRK-1', 1000, 'milik_sendiri', 150000, 1);

INSERT OR IGNORE INTO parameter_koperasi (id, harga_beli_per_kg, biaya_panen_per_kg, biaya_packing_per_kg,
    biaya_transport_per_km, margin_min_per_kg, susut_normal_pct, susut_hujan_pct,
    tambahan_transport_hujan, cuaca_hari_ini) VALUES
(1, 4000, 0, 300, 0, 0, 0.05, 0.08, 0, 'normal');

-- Lot 500 kg valid (dari contoh terkunci kontrak)
INSERT OR IGNORE INTO panen (id, petani_id, blok_id, tanggal_panen, sesi, urutan, berat_kg,
    qty_sisa_kg, kematangan_hari, warna, kondisi, status, sumber) VALUES
(1, 1, 1, '2027-01-10', 'pagi', 1, 500, 500, 28, 'merah', 'normal', 'valid', 'form');

INSERT OR IGNORE INTO rekap_harian (tanggal, cuaca) VALUES
('2027-01-10', 'normal');
