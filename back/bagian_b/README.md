# Bagian B

Agent laporan panen, pesan WhatsApp, laporan bermasalah, kelengkapan pesanan, dan keberangkatan.
Kode Developer A tidak diubah, kecuali tiga baris di `main.py` yang menyambungkan folder ini.

Menjalankan: `cd back && uvicorn main:app --port 8000`, lalu buka http://localhost:8000/simulator
Menguji: `cd back && python -m pytest test_bagian_b.py`

| Berkas | Isi | Use case |
|---|---|---|
| `agent.py` | Agent Gemini dan alatnya. Kode yang memutuskan apakah alat boleh berjalan | UC-1.1 |
| `aturan.py` | Pembaca teks tanpa AI, dipakai saat Gemini mati | UC-1.1 |
| `validasi.py` | Aturan data janggal | UC-1.1 |
| `laporan.py` | Penyimpanan laporan, keputusan admin, form manual, pengingat | UC-1.1, UC-1.2 |
| `wa.py` | `kirim_pesan` dan pintu pesan masuk | semua |
| `pengiriman.py` | Kelengkapan pesanan, berangkat, batal truk | UC-1.4, UC-3.4 |
| `jelaskan.py` | `jelaskan` dan `ringkas_selisih` | UC-2.1, UC-4.2 |
| `api_b.py`, `halaman.html` | Alamat `/api/b` dan layar | semua |

## Yang bisa dipakai Developer A

```python
from bagian_b.wa import kirim_pesan
from bagian_b.jelaskan import jelaskan            # tidak pernah gagal, paling lama 5 detik per baris
from bagian_b.pengiriman import kabari_petani     # panggil setelah rekomendasi disetujui, di luar transaksi
```

## Layanan WhatsApp asli (belum dibuat)

- Masuk: `POST /api/b/wa/masuk` berisi `{"id","no_wa","teks","audio","mime"}` dengan header `X-Tanda-Tangan`,
  yaitu HMAC-SHA256 (hex) dari badan permintaan memakai `WA_SERVICE_SECRET`. `audio` dalam base64.
- Keluar: server memanggil `POST {WA_SERVICE_URL}/kirim` berisi `{"no_wa","isi"}` dengan header `X-Rahasia`.
