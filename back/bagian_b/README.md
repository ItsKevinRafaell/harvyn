# Bagian B

Agent laporan panen, pesan WhatsApp, laporan bermasalah, kelengkapan pesanan, dan keberangkatan.
Kode Developer A tidak diubah, kecuali beberapa baris di `main.py` yang menyambungkan folder ini.
Alamat HTTP untuk dashboard ada di `API_CONTRACT_B.md`.

Menjalankan: `cd back && uvicorn main:app --port 8000`, lalu buka http://localhost:8000/simulator

Dashboard: di folder `front` jalankan `pnpm install` dan `pnpm build`, lalu di folder `back` jalankan `python -m bagian_b.tampilan` dan buka http://localhost:3000. Backend harus tetap hidup.
Menguji: `cd back && python -m pytest test_bagian_b.py`
Data demo: `cd back && python -m bagian_b.data_demo`. Tambahkan `--timpa` jika databasenya sudah ada (disalin dulu)

## Memasang kunci AI

1. Salin `back/.env.example` menjadi `back/.env`, lalu isi `AI_BASE_URL`, `AI_API_KEY`, dan `AI_MODEL` untuk penyedia lain berformat OpenAI, atau `GEMINI_API_KEY` untuk Google. Berkas `.env` tidak ikut git.
2. `python uji_gemini.py` untuk mencoba 10 percakapan. Tambahkan `--suara <folder>` untuk rekaman.
3. `uvicorn main:app --port 8000 --env-file .env`

## Memasang pesan suara

Suara petani diubah menjadi teks dulu, lalu agent membaca teksnya. Lebih murah daripada mengirim audio ke AI, dan rekamannya tidak keluar dari server.

1. `pip install -r requirements-suara.txt`
2. Isi `WHISPER_MODEL` di `back/.env`. Modelnya terunduh sendiri saat server pertama kali menyala.

## Isi folder

| Berkas | Isi | Use case |
|---|---|---|
| `agent.py` | Agent Gemini dan alatnya. Kode yang memutuskan apakah alat boleh berjalan | UC-1.1 |
| `transkrip.py` | Suara menjadi teks dengan Whisper di komputer ini, sebelum masuk ke agent. AI tidak pernah menerima rekaman | UC-1.1 |
| `aturan.py` | Pembaca teks tanpa AI, dipakai saat Gemini mati | UC-1.1 |
| `validasi.py` | Aturan data janggal | UC-1.1 |
| `laporan.py` | Penyimpanan laporan, keputusan admin, form manual, pengingat | UC-1.1, UC-1.2 |
| `wa.py` | `kirim_pesan` dan pintu pesan masuk | semua |
| `pengiriman.py` | Kelengkapan pesanan, berangkat, batal truk | UC-1.4, UC-3.4 |
| `tampilan.py` | Menyajikan dashboard dari `front/out` di laptop. Di server dikerjakan Caddy | |
| `otomatis.py` | Mengabari petani, menulis alasan, dan meringkas selisih setelah ada catatan baru di `event_log` | UC-P1, 2.1, 3.3, 4.2 |
| `data_demo.py` | Database untuk naskah demo | |
| `evaluasi.py` | Bahan layar evaluasi | UC-4.1 sampai 4.3 |
| `jelaskan.py` | `jelaskan` dan `ringkas_selisih` | UC-2.1, UC-4.2 |
| `api_b.py`, `halaman.html` | Alamat `/api/b` dan layar | semua |

## Bahan untuk proposal

| Perintah (dari folder `back`) | Hasil di `bagian_b/riset/` |
|---|---|
| `python -m bagian_b.riset.uji_agen` | `hasil_agen.csv`, `hasil_agen.md`. Mengukur mesin aturan, bukan AI |
| `python -m bagian_b.riset.uji_agen --mesin gemini` | `hasil_agen_gemini.*`. Butuh kunci dan memakai kuota |
| `python -m bagian_b.riset.benchmark_milp` | `hasil_milp.csv`, `hasil_milp.md` |
| `python -m bagian_b.riset.dampak` | `hasil_dampak.md`, dihitung dari `asumsi.json` |

## Yang bisa dipakai Developer A

`kirim_pesan` untuk pesan lain. Kabar jemput, pembatalan, dan `jelaskan` sudah dipanggil sendiri oleh `otomatis.py`.

```python
from bagian_b.wa import kirim_pesan
```

## Layanan WhatsApp asli

Kodenya di `wa-service/`. Kontraknya:

- Masuk: `POST /api/b/wa/masuk` berisi `{"id","no_wa","teks","audio","mime"}` dengan header `X-Tanda-Tangan`,
  yaitu HMAC-SHA256 (hex) dari badan permintaan memakai `WA_SERVICE_SECRET`. `audio` dalam base64.
- Keluar: server memanggil `POST {WA_SERVICE_URL}/kirim` berisi `{"no_wa","isi"}` dengan header `X-Rahasia`.
