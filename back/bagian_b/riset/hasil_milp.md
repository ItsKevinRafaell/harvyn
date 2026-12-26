# Hasil benchmark solver

10 contoh acak per ukuran, benih 1 sampai 10. Mesin: Windows 11, Intel64 Family 6 Model 170 Stepping 4, GenuineIntel, 14 CPU logis, Python 3.14.5, OR-Tools 9.15.6755.

Contoh dijalankan bergantian, karena satu kali solve sudah memakai semua CPU. Jika dijalankan bersamaan, waktunya menjadi bias.

**Kesimpulan.** Pada 30 contoh acak, kekurangan pesanan di luar toleransi rata-rata 1.133 kg dengan solver dan 1.340 kg dengan cara manual (solver menang 25, kalah 0, sama 5). Keuntungan rupiah solver rata-rata Rp83.664 lebih tinggi (solver menang 10, kalah 16, sama 4). Jadi klaim yang didukung data adalah lebih banyak pesanan terpenuhi, bukan selalu lebih untung. Tanpa penalti, keuntungan solver dibanding cara manual: menang 18, kalah 3, sama 9. Datanya buatan, jadi ini bukan bukti keuntungan koperasi sungguhan.

## Rata-rata per contoh

| Ukuran | Cara | Keuntungan | Kurang di luar toleransi | Nilai tujuan |
|---|---|---:|---:|---:|
| kecil | Solver | Rp3.130.817 | 358 kg | Rp1.339.817 |
| kecil | Manual | Rp3.200.275 | 391 kg | Rp1.245.775 |
| kecil | Solver, penalti 0 | Rp3.167.050 | 388 kg | Rp1.227.550 |
| sedang | Solver | Rp6.770.648 | 508 kg | Rp4.230.648 |
| sedang | Manual | Rp6.474.225 | 757 kg | Rp2.688.725 |
| sedang | Solver, penalti 0 | Rp6.852.975 | 577 kg | Rp3.967.475 |
| besar | Solver | Rp14.469.027 | 2.533 kg | Rp1.803.027 |
| besar | Manual | Rp14.445.000 | 2.872 kg | Rp85.000 |
| besar | Solver, penalti 0 | Rp14.713.500 | 2.775 kg | Rp837.000 |
| semua | Solver | Rp8.123.497 | 1.133 kg | Rp2.457.831 |
| semua | Manual | Rp8.039.833 | 1.340 kg | Rp1.339.833 |
| semua | Solver, penalti 0 | Rp8.244.508 | 1.247 kg | Rp2.010.675 |

Nilai tujuan adalah keuntungan dikurangi penalti Rp5.000 per kg yang kurang di luar toleransi. Inilah yang dimaksimalkan solver.

## Solver dibanding manual (menang / kalah)

| Ukuran | Contoh | Nilai tujuan | Pesanan kurang | Keuntungan | Waktu solver, median | Waktu terlama | Kena batas 10 detik |
|---|---:|---:|---:|---:|---:|---:|---:|
| kecil | 10 | 5 / 1 | 6 / 0 | 0 / 6 | 0,03 detik | 0,05 detik | 0 |
| sedang | 10 | 10 / 0 | 9 / 0 | 6 / 4 | 0,05 detik | 0,11 detik | 0 |
| besar | 10 | 10 / 0 | 10 / 0 | 4 / 6 | 0,20 detik | 0,74 detik | 0 |
| semua | 30 | 25 / 1 | 25 / 0 | 10 / 16 | 0,06 detik | 0,74 detik | 0 |

Cara manual menang nilai tujuan di 1 contoh. Solver memakai truk kosong di 1 contoh di antaranya, lihat bagian Batasan.

## Pemeriksa independen

Setiap hasil dihitung ulang dari alokasinya: stok, permintaan, kapasitas cadangan, kecocokan tomat, kapasitas truk, dan satu truk satu rute. Pelanggaran: 0.

## Cara manual pembanding

Pesanan berharga tertinggi dulu, dari lot paling matang. Truk terbesar yang masih kosong dipakai saat sebuah rute pertama kali dibutuhkan. Sisa stok dijual ke cadangan yang untung, dan truk baru hanya jalan jika biayanya tertutup.

## Batasan

- Data acak buatan, bukan data koperasi. Rentang stok, harga, dan biaya adalah asumsi.
- Solver mewajibkan minimal satu truk di setiap rute yang punya pesanan diantar, walau muatannya kosong. Ini terjadi di 3 dari 30 contoh dan mengurangi keuntungannya.
- Jumlah truk selalu cukup untuk semua rute. Jika kurang, solver mengabaikan batas truk, dan keadaan itu tidak diuji di sini.
