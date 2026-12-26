"""Mengubah pesan suara menjadi teks dengan Whisper di komputer ini. Rekaman tidak dikirim ke pihak lain.

Agent hanya menerima teksnya. Isi WHISPER_MODEL untuk menyalakan. Jika kosong, petani diminta mengetik.
"""
import base64
import io
import os
import threading
from functools import lru_cache

from .basis import catat

# Contoh kalimat membantu Whisper mengenali kata yang sering dipakai petani.
CONTOH = "Lapor panen tomat blok B, lima ratus kilo, tiga kuintal, umur 28 hari, sudah merah, kondisi normal, memar, kecil. Ya, benar. Nggih, leres."
_giliran = threading.Lock()  # satu rekaman sekali jalan, supaya server tidak kewalahan


@lru_cache
def _model(nama: str):
    from faster_whisper import WhisperModel
    return WhisperModel(nama, device="cpu", compute_type="int8")


def aktif() -> bool:
    return bool(os.getenv("WHISPER_MODEL"))


def siapkan() -> None:
    """Memuat model saat server menyala, supaya pesan suara pertama tidak menunggu."""
    if aktif():
        try:
            _model(os.environ["WHISPER_MODEL"])
        except Exception as e:  # noqa: BLE001 - server tetap jalan tanpa suara
            catat("sistem", "transkrip_gagal", "pesan_wa", None, alasan=repr(e)[:300])


def baca(audio: tuple[str, str]) -> str | None:
    """audio = (base64, tipe mime). None jika suaranya tidak jelas atau Whisper tidak bisa dipakai."""
    if not aktif():
        return None
    try:
        with _giliran:
            potongan, _ = _model(os.environ["WHISPER_MODEL"]).transcribe(
                io.BytesIO(base64.b64decode(audio[0])), language="id", initial_prompt=CONTOH, vad_filter=True,
                condition_on_previous_text=False)
            potongan = list(potongan)
    except Exception as e:  # noqa: BLE001 - petani tetap harus dijawab
        catat("sistem", "transkrip_gagal", "pesan_wa", None, alasan=repr(e)[:300])
        return None
    # Whisper bisa mengarang kalimat dari suara bising. Lebih baik petani diminta mengulang.
    if any(p.no_speech_prob > 0.6 or p.avg_logprob < -1 for p in potongan):
        return None
    return "".join(p.text for p in potongan).strip()[:2000] or None
