# Memasang HARVYN di server Ubuntu

1. Pasang Caddy dan Python 3.11 atau lebih baru. Arahkan domain ke alamat server.
2. `sudo useradd --system harvyn`, lalu taruh repo ini di `/srv/harvyn`.
3. Di `/srv/harvyn/back`: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
4. Salin `harvyn.env.example` ke `/etc/harvyn.env`, isi, lalu `sudo chmod 600 /etc/harvyn.env`.
   `HARVYN_ADMIN_PASSWORD` wajib diisi. Server menolak menyala jika kosong.
5. Salin `harvyn.service` ke `/etc/systemd/system/`, lalu `sudo systemctl enable --now harvyn`.
6. Ganti domain di `Caddyfile`, salin ke `/etc/caddy/Caddyfile`, lalu `sudo systemctl reload caddy`.
7. Periksa `https://domain/api/health` dan `https://domain/simulator`.

Memasang kunci AI belakangan: isi `AI_BASE_URL`, `AI_API_KEY`, dan `AI_MODEL` (penyedia lain), atau `GEMINI_API_KEY` (Google), di `/etc/harvyn.env`, lalu `sudo systemctl restart harvyn`.
Setelah login, `GET /api/b/status` menunjukkan apakah kuncinya sudah terbaca.

## Data demo

Mengembalikan data ke awal naskah demo. Database lama disalin dulu ke `/var/lib/harvyn/`.

```bash
cd /srv/harvyn/back
sudo systemctl stop harvyn
sudo -u harvyn env HARVYN_DB=/var/lib/harvyn/harvyn.db .venv/bin/python -m bagian_b.data_demo --timpa
sudo systemctl start harvyn
```

## Nomor WhatsApp asli (tidak wajib)

Baca peringatan di `wa-service/README.md` dulu. Butuh Node 20 atau lebih baru dan pustaka sistem untuk Chrome.

1. `cd /srv/harvyn/wa-service && sudo env PUPPETEER_CACHE_DIR=/srv/harvyn/wa-service/.chrome npm ci`
2. Di `/etc/harvyn.env`, isi `WA_SERVICE_URL` dan `WA_SERVICE_SECRET`.
3. Salin `harvyn-wa.service` ke `/etc/systemd/system/`, lalu `sudo systemctl enable --now harvyn-wa`.
4. Pindai kode QR dari `sudo journalctl -u harvyn-wa -f`, lalu `sudo systemctl restart harvyn`.

Cadangan database: `sqlite3 /var/lib/harvyn/harvyn.db ".backup cadangan.db"`.
