# HARVYN: API bagian B untuk dashboard

Pelengkap `API_CONTRACT.md`. Semua alamat di sini diawali `/api/b` dan memakai token yang sama (`POST /api/login`).
Bentuk galatnya juga sama: `{"detail": "<pesan yang boleh langsung ditampilkan>"}`. Daftar lengkap yang bisa dicoba ada di `/docs`.

## Yang berjalan sendiri

Dashboard tidak perlu memanggil apa pun untuk hal berikut. Server melihat `event_log` setiap 2 detik.

| Setelah admin | Server otomatis |
|---|---|
| Menyetujui rekomendasi | Mengabari petani bahwa panennya akan dijemput truk, atau diambil pembeli |
| Membatalkan surat jalan | Mengabari petani bahwa penjemputannya batal |
| Mendaftarkan petani dan bloknya | Mengirim pesan sambutan, sekali |
| Menghitung rekomendasi | Mengisi `alasan` tiap baris alokasi selama masih draf. Alasan revisi admin tidak ditimpa |
| Memanggil `/api/rekap/{tanggal}/bandingkan` | Menulis `diagnosis` dalam kalimat biasa |

Karena ada jeda beberapa detik, muat ulang datanya sekitar 3 detik setelah aksi. Jika Gemini dipakai, kalimatnya bisa lebih lama.

## Laporan bermasalah (UC-1.2)

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/laporan` | | `[{id, petani, no_wa, blok_kode, berat_kg, kematangan_hari, warna, kondisi, tanggal_panen, sesi, alasan, masalah:[teks], percakapan:[{id, pengirim, isi, transkrip, waktu, ada_audio}]}]` |
| POST | `/laporan/{id}/loloskan` | `{alasan, koreksi?:{blok_id?, berat_kg?, kematangan_hari?, warna?, kondisi?, tanggal_panen?, sesi?}}` | `{"panen_id":2}` |
| POST | `/laporan/{id}/tolak` | `{alasan}` | `{"status":"rejected"}` |
| POST | `/laporan/{id}/balas` | `{teks}` | `{"status":"terkirim"}` |
| POST | `/panen` | `{petani_id, blok_id, berat_kg, kematangan_hari, kondisi, tanggal_panen?, sesi?, alasan?}` | `{"panen_id":3}`. Form manual, untuk petani yang tidak bisa memakai WhatsApp |
| GET | `/pesan/{id}/suara` | | Berkas suara. Butuh token, jadi ambil dengan `fetch` lalu putar dari blob |
| GET | `/petani`, `/petani/{id}/blok` | | Isi pilihan pada form manual |

`kondisi`: `normal`, `memar`, atau `kecil`. `sesi`: `pagi`, `siang`, atau `sore`.

## Kelengkapan pesanan (UC-1.4)

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/pesanan-kurang` | | `[{id, pembeli, no_wa, kurang:[teks], usulan_teks, terkunci}]` |
| POST | `/pesanan/{id}/minta-kelengkapan` | `{teks}` | `{"status":"terkirim"}`. Terkunci 30 menit setelah terkirim (409) |
| GET | `/pesan-lain` | | Pesan dari pembeli dan nomor tidak dikenal. Bot tidak menjawabnya |

Pakai alamat ini, bukan `/api/pesanan/{id}/minta-data`, karena alamat itu hanya menandai dan tidak mengirim pesan.

## Muat dan berangkat (UC-3.4)

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/surat-jalan` | | `{truk:[{id, nomor, status, truk, rute, muatan:[{id, blok, petani, tujuan, rencana_kg, berat_muat_kg, pesanan_id, panen_id}]}], diambil:[{id, pembeli, jumlah_kg}]}` |
| POST | `/surat-jalan/{id}/berangkat` | `{timbang:{"<id muatan>": kg}, jika_kurang?}` | `{"status":"dispatched","tiba":"14.30","kabar":{"Ibu Rina":"terkirim"}}` |
| POST | `/surat-jalan/{id}/batal-truk` | `{alasan}` | Stok kembali, lalu dihitung ulang |
| POST | `/surat-jalan/{id}/selesai` | | `{"status":"completed"}`. 409 jika realisasinya belum dicatat |
| POST | `/pesanan/{id}/sudah-diambil` | | `{"status":"dispatched"}`. Untuk pesanan yang diambil sendiri |

Pesanan yang diambil sendiri tidak muncul di muatan truk, hanya di `diambil`. Surat jalan yang isinya hanya pesanan seperti itu tidak ditampilkan.

Jika ada berat di bawah rencana, `jika_kurang` wajib diisi `kirim_sebagian` atau `hitung_ulang`. Tanpa itu jawabannya 409, dan dashboard menampilkan dua pilihan itu.

## Realisasi dan diagnosis (UC-4.1, UC-4.2)

Alamatnya ada di `API_CONTRACT.md`. Urutannya:

1. `POST /api/realisasi` untuk setiap pesanan.
2. `POST /api/rekap/{tanggal}/bandingkan`.
3. Tunggu sekitar 3 detik, lalu `GET /api/rekap/{tanggal}` dan tampilkan `rekap.diagnosis`.

`POST /api/b/rekap/{tanggal}/ringkas` menulis ulang kalimat diagnosis saat itu juga, jawabannya `{teks, sumber}` dengan `sumber` `ai` atau `templat`.

`{tanggal}` adalah tanggal rekomendasinya, bukan tanggal kirim.

Bahan layar evaluasi:

| Method | Path | Response |
|---|---|---|
| GET | `/evaluasi` | `{belum, perlu_dibandingkan, riwayat}`. `belum` berisi pesanan yang menunggu realisasi, lengkap dengan isian awal form |
| GET | `/evaluasi/{tanggal}` | `{keuntungan_rencana, keuntungan_aktual, diagnosis, sumber, dampak, pesanan, rencana_meragukan, saran}`. 404 jika belum dibandingkan |

Jika `rencana_meragukan` ada isinya, tampilkan peringatan: rekomendasi lama ikut terjumlah, jadi angka kenyataannya belum benar.

Contoh isi untuk tombol "Muat contoh", cocok dengan pesanan 150 kg di naskah demo:

```json
{"pesanan_id": 1, "kg_dikirim": 150, "kg_diterima": 144, "harga_final_per_kg": 7000, "biaya_transport": 150000}
```

## Petani dan blok (UC-P1)

`GET /master-petani` mengembalikan `{petani, blok, varietas, rute}` untuk layar. Menambah dan mengubah data tetap lewat `/api/master/petani` dan `/api/master/blok` di `API_CONTRACT.md`. Petani tidak dihapus, tetapi dinonaktifkan dengan `aktif: 0`, dan pesannya tidak lagi dijawab bot.

## Pemeriksaan

Di `/status`, `gemini` berarti AI siap dipakai. `penyedia` berisi `google` atau `lain`.

| Method | Path | Response |
|---|---|---|
| GET | `/status` | `{"gemini":false,"penyedia":"google","model":"gemini-3.8-flash","whatsapp":"simulator","pesan_gagal":0}` |
| GET | `/pesan-gagal` | `[{id, no_wa, isi, galat, waktu}]` |
| POST | `/pesan/{id}/kirim-ulang` | `{"status":"terkirim"}` |
