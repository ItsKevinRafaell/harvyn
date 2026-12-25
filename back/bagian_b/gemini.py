"""Pemanggil Gemini. Semua pemakaian AI di HARVYN lewat berkas ini."""
import json
import os
import re
from functools import lru_cache


def aktif() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))


def model() -> str:
    return os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"


@lru_cache
def klien():
    from google import genai
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def interaksi(batas_detik: float, **isi):
    return klien().interactions.create(model=model(), timeout=batas_detik, **isi)


def tulis_teks(perintah: str, data, batas_detik: float) -> str:
    r = interaksi(batas_detik, system_instruction=perintah, input=json.dumps(data, ensure_ascii=False), store=False)
    teks = (r.output_text or "").strip()
    if not teks:
        raise RuntimeError("AI memberi jawaban kosong")
    return teks


def angka_bersumber(teks: str, sumber: str) -> bool:
    """Benar jika setiap angka di teks memang ada di data. Mencegah AI mengarang angka."""
    ambil = lambda s: {x.rstrip(".,") for x in re.findall(r"\d[\d.,]*", s)}  # noqa: E731
    return ambil(teks) <= ambil(sumber)
