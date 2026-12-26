"""Menyajikan dashboard yang sudah di-build (front/out) di laptop. Di server, tugas ini dikerjakan Caddy.

  python -m bagian_b.tampilan     http://localhost:3000, sementara backend tetap di port 8000
"""
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

FOLDER = Path(__file__).resolve().parents[2] / "front" / "out"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.api_route("/{alamat:path}", methods=["GET", "HEAD"])
def berkas(alamat: str):
    """/login membaca login.html, karena begitu cara Next.js menamai hasil build-nya."""
    for nama in (alamat, f"{alamat}.html") if alamat else ("index.html",):
        f = (FOLDER / nama).resolve()
        if f.is_relative_to(FOLDER) and f.is_file():
            return FileResponse(f)
    raise HTTPException(404, "Halaman tidak ada")


if __name__ == "__main__":
    if not (FOLDER / "index.html").exists():
        raise SystemExit("front/out belum ada. Jalankan dulu di folder front: pnpm install, lalu pnpm build")
    uvicorn.run(app, port=3000, log_level="warning")
