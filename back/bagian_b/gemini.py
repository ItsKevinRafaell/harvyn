"""Pemanggil AI. Semua pemakaian AI di HARVYN lewat berkas ini.

Ada dua jalur. Isi AI_BASE_URL, AI_API_KEY, dan AI_MODEL untuk penyedia lain yang memakai format OpenAI (/chat/completions).
Jika ketiganya kosong, dipakai Gemini langsung dari Google dengan GEMINI_API_KEY.
"""
import json
import os
import re
import ssl
from functools import lru_cache
from types import SimpleNamespace

import httpx


def penyedia_lain() -> bool:
    return any(os.getenv(k) for k in ("AI_BASE_URL", "AI_API_KEY"))


def kurang() -> list[str]:
    """Pengaturan yang masih kosong. Kosong semua berarti AI siap dipakai."""
    return [k for k in (("AI_BASE_URL", "AI_API_KEY", "AI_MODEL") if penyedia_lain() else ("GEMINI_API_KEY",)) if not os.getenv(k)]


def aktif() -> bool:
    return not kurang()


def model() -> str:
    if penyedia_lain():
        return os.getenv("AI_MODEL") or ""
    return os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"


@lru_cache
def klien():
    from google import genai
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])


@lru_cache
def _sertifikat() -> ssl.SSLContext:
    """Daftar sertifikat milik sistem operasi. Bawaan httpx menolak koneksi yang dipindai antivirus atau proxy kantor."""
    return ssl.create_default_context()


def _isi_pesan(x: dict) -> dict:
    if x["type"] == "text":
        return {"type": "text", "text": x["text"]}
    return {"type": "input_audio", "input_audio": {"data": x["data"], "format": x["mime_type"].split(";")[0].split("/")[-1].replace("mpeg", "mp3")}}


def _argumen(teks: str | None) -> dict | None:
    """None jika JSON-nya rusak. Alatnya tidak dijalankan, dan AI diberi tahu supaya mencoba lagi."""
    try:
        x = json.loads(teks or "{}")
    except ValueError:
        return None
    return x if isinstance(x, dict) else None


def _interaksi_lain(batas_detik: float, system_instruction: str, input, tools=(), previous_interaction_id=None, **_isi):
    """Format OpenAI tidak menyimpan percakapan di server, jadi seluruh pesannya dibawa di `id` untuk giliran berikutnya."""
    pesan = list(previous_interaction_id or [{"role": "system", "content": system_instruction}])
    masukan = [{"type": "text", "text": input}] if isinstance(input, str) else input
    if previous_interaction_id:
        pesan += [{"role": "tool", "tool_call_id": x["call_id"], "content": x["result"]} for x in masukan]
    else:
        pesan.append({"role": "user", "content": [_isi_pesan(x) for x in masukan]})
    badan = {"model": model(), "messages": pesan}
    if tools:
        badan["tools"] = [{"type": "function", "function": {k: t[k] for k in ("name", "description", "parameters")}} for t in tools]
    alamat = os.environ["AI_BASE_URL"].strip().rstrip("/").removesuffix("/chat/completions")
    r = httpx.post(f"{alamat}/chat/completions", json=badan, timeout=batas_detik, verify=_sertifikat(), headers={"Authorization": f"Bearer {os.environ['AI_API_KEY'].strip()}"})
    if r.is_error:
        raise RuntimeError(f"Penyedia AI menjawab {r.status_code}: {r.text[:200]}")
    jawab = r.json()["choices"][0]["message"]
    langkah = [SimpleNamespace(type="function_call", id=t["id"], name=t["function"]["name"], arguments=_argumen(t["function"].get("arguments")))
               for t in jawab.get("tool_calls") or []]
    return SimpleNamespace(id=[*pesan, jawab], steps=langkah, output_text=jawab.get("content"))


def interaksi(batas_detik: float, **isi):
    if penyedia_lain():
        return _interaksi_lain(batas_detik, **isi)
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
