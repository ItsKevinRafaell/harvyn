# HARVYN — Setup Tahap 0 (selesai)

## Yang udah jalan

| Komponen | Status | Check |
|---|---|---|
| Repo `~/harvyn`, branch `main`, `.gitignore` | ✅ | `git status` bersih |
| `back/` venv Python 3.11 + FastAPI + SQLAlchemy + OR-Tools + google-genai | ✅ | import semua OK |
| `back/db.py` — SQLite WAL + busy_timeout + FK | ✅ | `smoke_test.py` OK |
| `back/main.py` — FastAPI + `/api/health` | ✅ | uvicorn jalan |
| `front/` Next.js + shadcn (button/card/table/dialog/input/select/form/badge/sonner) | ✅ | `npm run build` → `out/` |
| `front/next.config.ts` — `output: 'export'` | ✅ | build static sukses |
| `TECH_STACK.md` | ✅ | — |

**Catatan env:** shell ini punya `PYTHONPATH` global ke venv Hermes (Python 3.14) yang nglawan venv project. Selalu jalanin backend pake:

```bash
cd back && env -u PYTHONPATH -u PYTHONHOME .venv/bin/python ...
```

atau `source .venv/bin/activate && unset PYTHONPATH` sekali.

## Cara jalanin

```bash
# backend (terminal 1)
cd back && env -u PYTHONPATH -u PYTHONHOME .venv/bin/uvicorn main:reload --port 8000
# → curl localhost:8000/api/health → {"status":"ok"}

# frontend (terminal 2)
cd front && npm run dev
# → localhost:3000, 4 kartu menu skeleton

# build static (sesekali)
cd front && npm run build   # → out/
```

## Belum ada (sengaja, tahap berikutnya)

- `schema.sql` + `seed.sql` (21 tabel dari ERD) — langkah A berikutnya
- Login admin
- Halaman per UC (cuma kartu menu di `/`)
- `wa-service/` (Hebert) + `deploy/` (Caddyfile + systemd)
- Commit pertama + push ke GitHub
