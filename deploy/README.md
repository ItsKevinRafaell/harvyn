# Memasang HARVYN di server Ubuntu

1. Pasang Caddy dan Python 3.11 atau lebih baru. Arahkan domain ke alamat server.
2. `sudo useradd --system harvyn`, lalu taruh repo ini di `/srv/harvyn`.
3. Di `/srv/harvyn/back`: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
4. Salin `harvyn.env.example` ke `/etc/harvyn.env`, isi, lalu `sudo chmod 600 /etc/harvyn.env`.
5. Salin `harvyn.service` ke `/etc/systemd/system/`, lalu `sudo systemctl enable --now harvyn`.
6. Ganti domain di `Caddyfile`, salin ke `/etc/caddy/Caddyfile`, lalu `sudo systemctl reload caddy`.
7. Periksa `https://domain/api/health` dan `https://domain/simulator`.

Cadangan database: `sqlite3 /var/lib/harvyn/harvyn.db ".backup cadangan.db"`.
