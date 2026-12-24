# HARVYN — Tech Stack (final, disepakati)

| Layer | Pilihan | Catatan |
|---|---|---|
| Frontend | Next.js (App Router) + shadcn/ui + Tailwind | `output: 'export'` → static, 0 RAM di server |
| Backend | FastAPI + Pydantic | Python 3.11, solver + agent 1 bahasa |
| ORM | SQLAlchemy 2.0 | migrasi ke Postgres = ganti connection string |
| Database | SQLite (WAL) | `harvyn.db`, backup = `cp` |
| Solver | OR-Tools CP-SAT | time limit 10 detik built-in |
| Agent | Gemini 2.0 Flash (`google-genai`) | audio + parse + diagnosa, 1 API |
| WA | whatsapp-web.js (Node 20) | service terpisah, mati saat demo (simulator) |
| Proxy | Caddy | `/api/*` → :8000, sisanya static |
| Background | threading + queue (stdlib) | tanpa Celery |
| Auth | 1 password via env var | tanpa JWT |

## Resource server (demo mode)

| Proses | RAM |
|---|---|
| Caddy + static | ~20 MB |
| FastAPI | 60–150 MB |
| SQLite | 0 (in-process) |
| CP-SAT solve | 200–300 MB (burst 10 dtk) |
| Chromium WA | 0 saat demo (simulator) / 300–600 MB kalau jalan |
| **Total demo** | **~100–200 MB** |

## Struktur repo

```
harvyn/
  front/     ← Next.js static export (Kevin)
  back/      ← FastAPI + solver + agent (Kevin)
  wa-service/← whatsapp-web.js (Hebert)
  deploy/    ← Caddyfile + systemd units (Hebert)
```

## Config kunci

```js
// front/next.config.mjs
const nextConfig = { output: 'export', images: { unoptimized: true } };
export default nextConfig;
```

```python
# back/db.py — WAL + busy_timeout, jangan dilupain
```

## Keluar (sengaja)

Docker, Celery/Redis, JWT, Postgres (sampai multitenant kepicu), MongoDB, LangChain, API routes Next.js.
