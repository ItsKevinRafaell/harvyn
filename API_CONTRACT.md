# HARVYN — API Contract (bagian B / Hebert)

Base URL dev: `http://localhost:8000` — semua path di bawah ini diawali `/api`.
Semua request/response JSON. `tanggal` pakai format `YYYY-MM-DD`.
**Auth**: `POST /api/login` → `{"token": "..."}` → header `Authorization: Bearer <token>`.
Token hilang kalau server restart (in-memory). 401 = login ulang.

## Error format (konsisten)

```json
{"detail": "<pesan bahasa Indonesia>"}
```

- `422` — validasi gagal / assert fungsi penghubung (status salah, data kurang)
- `409` — aksi ga boleh (status udah approved/delivered, dsb)
- `404` — baris ga ada
- `401` — token ga ada / salah

---

## Auth

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/api/health` | — | `{"status":"ok"}` |
| POST | `/api/login` | `{"password":"admin123"}` | `{"token":"e27fd5a9…"}` |

Password dev = env `HARVYN_ADMIN_PASSWORD` (default `admin123`).

## Pesanan (UC-1.3–1.7)

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/api/pesanan` | — | `[{id, pembeli, pembeli_wa, jumlah_kg, harga_per_kg, tanggal_kirim, toleransi_kurang_pct, status, alasan_harga, permintaan_dikirim_pada}]` |
| POST | `/api/pesanan` | `{pembeli_id, jumlah_kg, harga_per_kg, tanggal_kirim?, metode?, toleransi_kurang_pct?, alasan_harga?}` | `{"id":1,"status":"validated"\|"needs_info"}` — tanggal kosong → `needs_info` + masuk alert |
| PATCH | `/api/pesanan/{id}` | `{jumlah_kg? \| harga_per_kg? \| tanggal_kirim? \| metode?}` | `{"id":1,"status":"validated","diubah":["jumlah_kg"]}` + solver jalan lagi |
| POST | `/api/pesanan/{id}/minta-data` | — | `{"id":1,"permintaan_terkirim":true}` — sekali saja, dobel 422 |
| POST | `/api/pesanan/{id}/lengkapi` | `{tanggal_kirim, toleransi_kurang_pct?}` | `{"id":1,"status":"validated"}` + solver |
| POST | `/api/pesanan/{id}/batal` | `{alasan}` | `{"id":1,"status":"cancelled"}` — `dispatched`/`delivered` → 409 |
| GET | `/api/alert` | — | `[{id, pembeli, jumlah_kg, kurang, permintaan_dikirim_pada}]` — panel needs_info |

Validasi form: harga < 4000 wajib `alasan_harga`; tanggal kirim di masa lalu → 422.

## Rekomendasi & Surat Jalan (UC-2.1–3.3)

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/api/rekomendasi?tanggal=YYYY-MM-DD` | — | `{"status":"ok","rekomendasi_id":1,"versi":1,"ke_pesanan":300,"ke_cadangan":200,"sisa":0,"keuntungan":645000,"pakai_truk":true}` |
| GET | `/api/rekomendasi` | — | `[{id, tanggal, status, keuntungan_perkiraan, versi_data}]` |
| GET | `/api/rekomendasi/{id}` | — | `{rekomendasi:{...}, detail:[{panen_id, pesanan_id, pembeli_cadangan_id, jumlah_kg, alasan}], kurang:[{pesanan_id, kurang_kg, lewati_toleransi_kg, jumlah_diminta}]}` |
| POST | `/api/rekomendasi/{id}/setujui` | — | `{"surat_jalan_id":1,"nomor":"SJ-0001","status":"issued"}` — idempoten: dobel klik → 409 |
| POST | `/api/rekomendasi/{id}/revisi` | `{alokasi_baru:[{panen_id, pesanan_id\|pembeli_cadangan_id, jumlah_kg}], alasan}` | `{"id":2,"status":"revised","total_kg":350,"jumlah_alokasi":2}` — boleh dari `draft`/`needs_parameter` |
| GET | `/api/surat-jalan` | — | `[{id, nomor, tanggal, status, rekomendasi_id}]` |
| GET | `/api/surat-jalan/{id}` | — | `{surat_jalan:{...}, detail:[{berat_muat_kg, panen_id, pesanan_id}]}` |
| POST | `/api/surat-jalan/{id}/batal` | `{alasan}` | `{"lots":[{panen_id, qty_sisa_kg}]}` — stok balik; dobel → 422 |

Status rekomendasi: `draft` → (`stale` | `approved`) ; `needs_parameter` (shortfall
di luar toleransi) → revisi → `revised` → `approved`.

## Realisasi & Rekap (UC-4.1–4.5)

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/api/realisasi` | `{pesanan_id, kg_dikirim, kg_diterima, harga_final_per_kg, biaya_transport?, hasil?, panen_id?}` | `{"realisasi_id":1,"susut_aktual_pct":0.02,"margin_aktual":618000}` — pesanan → `delivered`. Dipanggil lagi untuk pesanan yang sama = mengoreksi. Petani dihitung dibayar untuk `kg_dikirim`, pembeli membayar `kg_diterima`. `biaya_transport` = bagian ongkos truk untuk pesanan ini |
| POST | `/api/rekap/{tanggal}/bandingkan` | — | `{"keuntungan_rencana":645000,"keuntungan_aktual":683000,"delta":38000,"diagnosis":"Rencana Rp645,000 vs aktual Rp683,000 (Δ Rp38,000 / +5.9%). Transport -25,000 \| susut 2.0% vs target 5.0% (+63,000) …","saran":["tambahan_transport_hujan"],"komponen":{"volume":0,"susut":63000,"harga":0,"transport":-25000}}` |
| GET | `/api/rekap/{tanggal}` | — | `{rekap:{...}, selisih:[{komponen, rencana, aktual, dampak_rupiah, pesanan_id}], saran:[{id, nama_parameter, nilai_lama, nilai_baru, status}]}` |
| POST | `/api/saran/{id}/terima` | — | `{"saran_id":1,"status":"diterima","nama":"tambahan_transport_hujan","nilai_lama":0,"nilai_baru":25000}` — parameter_koperasi keupdate |
| POST | `/api/saran/{id}/tolak` | `{alasan?}` | `{"saran_id":1,"status":"ditolak"}` |
| POST | `/api/rekap/{tanggal}/tutup` | — | `{"tanggal":"2026-12-24","status":"ditutup","keuntungan_aktual":683000,"diagnosis":"…"}` |

## Master & parameter (UC-P1/P2/P3, UC-4.4, UC-3.4, UC-T2)

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/api/master` | — | `{petani[], varietas[], blok[], pembeli[], truk[], parameter[], panen[]}` |
| POST | `/api/master/{tabel}` | `{data:{...}}` — `tabel` ∈ `petani\|blok\|pembeli\|truk\|varietas\|rute` | `{id, tabel, diisi:[kolom]}` — duplikat unique → 422, FK ga ada → 422 |
| PATCH | `/api/master/{tabel}/{id}` | `{data:{...}}` | `{id, tabel, diubah:[kolom]}` — mapping lama tetap, event_log nyimpen nilai_lama |
| GET | `/api/whitelist/{no_wa}` | — | `{terdaftar: bool, petani:{id,nama,aktif}\|null}` |
| POST | `/api/parameter` | `{nama, nilai_baru, alasan}` | `{nama, nilai_lama, nilai_baru}` |
| POST | `/api/wa/pesan` | `{petani_id?, isi, pengirim, oleh?}` | `{id, oleh}` — `oleh=manusia` nyalain cooldown 30 menit (UC-3.4) |
| GET | `/api/wa/boleh-balas/{petani_id}` | — | `{petani_id, boleh, cooldown_menit}` |
| GET | `/api/audit?nama_tabel=&baris_id=&aksi=&limit=` | — | `[{id, waktu, pelaku, admin_id, aksi, nama_tabel, baris_id, nilai_lama, nilai_baru, alasan}]` |

Kolom yang boleh diisi per tabel (`back/master.py` `_KOLOM`):
- `petani`: nama, no_wa, aktif
- `blok`: petani_id, varietas_id, rute_id, kode, kapasitas_kg, tanggal_tanam, status (`baru_tanam|produksi|panen|istirahat`)
- `pembeli`: rute_id, nama, no_wa, kanal, harga_acuan_per_kg, kondisi_diterima, is_cadangan, kapasitas_harian_kg
- `truk`: kode, kapasitas_kg, kepemilikan, biaya_per_trip, aktif
- `varietas`: nama, hari_matang_min, umur_simpan_hari · `rute`: nama, jarak_km

Kolom di luar daftar diabaikan (ga error). Blok tanpa `petani_id` boleh disimpan (UC-P3), tapi ga kepake solver sampai dipetakan.

---

## 5 fungsi penghubung (dipakai Hebert langsung dari Python)

```python
# back/kontrak.py — signature persis seperti yang diminta
from kontrak import (hitung_ulang, kembalikan_stok, hitung_margin,
                     ubah_parameter, catat_event)

hitung_ulang(pemicu: str, nama_tabel: str, baris_id) -> "diterima" | "gagal"
kembalikan_stok(surat_jalan_id: int, alasan: str) -> [{panen_id, qty_sisa_kg}]
hitung_margin(kg, harga, susut_pct, biaya) -> int   # rupiah; biaya = TOTAL (bukan per kg)
ubah_parameter(nama_parameter, nilai_baru, alasan, admin_id=None) -> int  # parameter_id
catat_event(pelaku, admin_id, aksi, nama_tabel, baris_id, nilai_lama, nilai_baru, alasan) -> int
```

Lengkap + contoh: `back/kontrak.py` (self-test: `python kontrak.py`).

## Koneksi DB

SQLite satu file: `back/harvyn.db` (env `HARVYN_DB` buat override path).
SQLAlchemy engine di `back/db.py` — `sqlite:///` + `StaticPool`, PRAGMA
`journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=5000`. Skema: `back/schema.sql`
(21 tabel, idempotent `IF NOT EXISTS`) + `back/seed.sql` (data demo terkunci).
Lewat 1 process: `engine.begin()` transaksi; jangan buka koneksi kedua yang nulis.

Bikin DB dari nol (idempotent, aman dijalanin ulang):

```bash
cd ~/harvyn/back && env -u PYTHONPATH -u PYTHONHOME .venv/bin/python -c "from db import init_db; init_db()"
```

Init jalan otomatis tiap uvicorn start (lifespan `main.py`). Habis tes: `rm -f back/harvyn.db*`.

## Struktur folder

```
harvyn/
├── API_CONTRACT.md      # dokumen ini
├── TECH_STACK.md        # alasan pemilihan stack
├── SETUP_STATUS.md      # catatan setup + jebakan
├── deploy/              # (kosong, tugas B)
└── back/
    ├── main.py          # FastAPI app + CORS + lifespan init_db
    ├── api.py           # 26 route /api/* (router)
    ├── auth.py          # login 1 password + bearer token in-memory
    ├── db.py            # engine SQLite WAL + init_db()
    ├── schema.sql       # 21 tabel
    ├── seed.sql         # data demo (angka terkunci 645k)
    ├── solver.py        # OR-Tools CP-SAT
    ├── orchestrator.py  # UC-2.1 snapshot → solver → draf
    ├── hitung_margin.py # 1 rumus margin (rencana & aktual)
    ├── rekap.py         # UC-4.1..4.5
    ├── fungsi_a.py      # logika A (pesanan, setujui, revisi, parameter, stok)
    ├── kontrak.py       # 5 fungsi buat Hebert (signature persis)
    ├── master.py       # CRUD master (UC-P1/P3), cooldown bot (3.4), audit (T2)
    └── test_*.py, smoke_test.py, *_test self-check (__main__)
```

## Stack

| Layer | Teknologi |
|---|---|
| API | FastAPI + uvicorn (port 8000) |
| DB | SQLite (WAL) + SQLAlchemy 2.0 core (`text()` SQL, tanpa ORM model) |
| Solver | OR-Tools CP-SAT, time limit 10 dtk |
| Auth | 1 password env var + bearer token in-memory |
| Frontend | Next.js + shadcn/ui (dibangun paling akhir, lagi ga ada di repo) |
| Deploy | Caddy + static export (tugas B) |

Cara jalanin: `cd back && env -u PYTHONPATH -u PYTHONHOME .venv/bin/uvicorn main:app --port 8000`
(wajib `env -u PYTHONPATH -u PYTHONHOME`, PYTHONPATH global ngerusak venv).
