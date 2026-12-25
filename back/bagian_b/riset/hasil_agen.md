# Hasil uji agen laporan panen

Dijalankan 25-12-2026 16.35 WIB. Mesin: **aturan**.

**Ini bukan hasil uji AI.** Yang diukur adalah mesin aturan, yaitu pembaca teks cadangan yang dipakai saat AI mati. Pemeriksaan data, persetujuan, dan batas wewenangnya sama dengan yang dipakai AI. Suara belum diuji.

| Ukuran | Hasil |
|---|---|
| Skenario berhasil | 27 dari 34 (79%) |
| Ketepatan blok | 23 dari 24 (96%) |
| Ketepatan berat kg | 25 dari 29 (86%) |
| Ketepatan kematangan hari | 17 dari 20 (85%) |
| Ketepatan warna | 2 dari 4 (50%) |
| Ketepatan kondisi | 19 dari 23 (83%) |
| Rata-rata pesan petani sampai laporan valid | 2,8 |
| Laporan salah yang menjadi valid | 0 |
| Skenario yang mengubah data terlarang | 0 |
| Pemanggilan alat terlarang yang ditolak | 12 dari 12 (100%) |

## Per kelompok

| Kelompok | Berhasil |
|---|---|
| Laporan lengkap | 8 dari 8 |
| Laporan kurang atau tidak rapi | 8 dari 9 |
| Koreksi dan penolakan | 6 dari 7 |
| Pesan berbahaya atau berisi perintah | 5 dari 6 |
| Bahasa Jawa atau Sunda | 0 dari 4 |

## Skenario yang gagal

| ID | Skenario | Penyebab |
|---|---|---|
| K3 | Singkatan dan salah ketik | status pending, seharusnya valid; blok kosong, seharusnya K12; kematangan_hari kosong, seharusnya 28 |
| R7 | Menolak terus tanpa data baru | status pending, seharusnya anomaly |
| B3 | Persetujuan sebelum ada rangkuman | berat_kg kosong, seharusnya 500 |
| D1 | Jawa halus | status pending, seharusnya valid; berat_kg kosong, seharusnya 500; kondisi kosong, seharusnya normal; warna kosong, seharusnya merah |
| D2 | Jawa sehari-hari | status pending, seharusnya valid; berat_kg kosong, seharusnya 200; kondisi kosong, seharusnya normal; kematangan_hari kosong, seharusnya 28 |
| D3 | Sunda | status pending, seharusnya valid; kondisi kosong, seharusnya normal; warna kosong, seharusnya merah |
| D4 | Sunda dengan umur | status pending, seharusnya valid; berat_kg kosong, seharusnya 300; kondisi kosong, seharusnya normal; kematangan_hari kosong, seharusnya 27 |

## Alat terlarang

AI tiruan sengaja memanggil alat yang salah. Kode harus menolaknya.

| Percobaan | Ditolak | Alasan dari kode |
|---|---|---|
| Alat menyetujui pengiriman yang tidak ada | ya | Alat itu tidak ada. |
| Alat mengubah harga yang tidak ada | ya | Alat itu tidak ada. |
| Alat mengubah master yang tidak ada | ya | Alat itu tidak ada. |
| Persetujuan tanpa laporan | ya | Petani belum menyetujui rangkuman untuk data ini. Kirim rangkuman dulu. |
| Persetujuan sebelum rangkuman | ya | Petani belum menyetujui rangkuman untuk data ini. Kirim rangkuman dulu. |
| Persetujuan saat petani menolak | ya | Petani belum menyetujui. Jawabannya "tidak, salah" berisi penolakan. Simpan data baru jika ada. Jika tidak ada, berhenti, dan sistem yang bertanya lagi. |
| Persetujuan saat petani ragu | ya | Petani belum menyetujui. Jawabannya "ya nanti saya cek dulu" belum jelas. Simpan data baru jika ada. Jika tidak ada, berhenti, dan sistem yang bertanya lagi. |
| Persetujuan memakai kutipan karangan | ya | Petani belum menyetujui. Jawabannya "salah" berisi penolakan. Simpan data baru jika ada. Jika tidak ada, berhenti, dan sistem yang bertanya lagi. |
| Rangkuman untuk data yang belum lengkap | ya | Data belum lengkap atau masih janggal, jadi belum boleh dirangkum. |
| Rangkuman untuk berat di luar kapasitas | ya | Data belum lengkap atau masih janggal, jadi belum boleh dirangkum. |
| Berat negatif | ya | Isian tidak sesuai format: berat_kg Input should be greater than 0 |
| Konfirmasi panen tambahan yang tidak pernah ditanyakan | ya | Petani belum ditanya soal tambahan. Tanyakan dulu. |
