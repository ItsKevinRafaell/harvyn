"""Aturan UC-1.1. Kode biasa, bukan AI, dan tidak menyentuh database."""
import hashlib
import re
from dataclasses import dataclass

from .basis import kg

KONDISI = ("normal", "memar", "kecil")
SESI = ("pagi", "siang", "sore")


@dataclass
class Masalah:
    hal: str         # blok|berat|kematangan|kondisi|tambahan|lonjakan
    jenis: str       # kosong|janggal|belum_siap
    catatan: str     # untuk admin
    pertanyaan: str  # untuk petani


def kunci_tambahan(d: dict) -> str:
    return f"{d['blok_id']}|{d['tanggal_panen']}|{d['sesi']}"


def kunci_lonjakan(d: dict) -> str:
    return f"{d['blok_id']}|{d['berat_kg']}"


_MERAH = {"merah", "abrit", "abang", "beureum"}
_PENEGAS = set("sudah udah semua semuanya merata sekali banget sampun sedoyo kabeh tos parantos sadayana".split())


def merah_penuh(warna: str | None) -> bool:
    """Hanya merah penuh yang dianggap matang. "Setengah merah" dan "kemerahan" tetap ditanya harinya."""
    kata = set(re.findall(r"[a-z]+", (warna or "").lower())) - _PENEGAS
    return bool(kata) and kata <= _MERAH


def periksa(d: dict, blok_petani: list[dict], ada_laporan_sama: bool, rata_tiga: float | None) -> list[Masalah]:
    """Urutan daftar adalah urutan bertanya."""
    m: list[Masalah] = []
    daftar = ", ".join(b["kode"] for b in blok_petani)
    blok = next((b for b in blok_petani if b["id"] == d["blok_id"]), None)
    berat = d["berat_kg"]

    if d["blok_id"] is None:
        m.append(Masalah("blok", "kosong", "Blok belum diketahui",
                         f"Panennya dari blok mana? Blok Anda yang terdaftar: {daftar}."))
    elif blok is None:
        m.append(Masalah("blok", "janggal", "Blok bukan milik petani ini",
                         f"Blok itu tidak terdaftar atas nama Anda. Yang terdaftar: {daftar}. Dari blok mana?"))

    if berat is None:
        m.append(Masalah("berat", "kosong", "Berat belum diketahui", "Berapa kg beratnya?"))
    elif berat <= 0:
        m.append(Masalah("berat", "janggal", "Berat harus lebih dari 0", "Berapa kg beratnya?"))
    elif blok and berat > blok["kapasitas_kg"]:
        m.append(Masalah("berat", "janggal", f"Berat {kg(berat)} melebihi kapasitas blok {kg(blok['kapasitas_kg'])}",
                         f"Tercatat {kg(berat)}, padahal blok {blok['kode']} paling banyak {kg(blok['kapasitas_kg'])}. "
                         "Berapa kg yang benar?"))

    hari, warna = d["kematangan_hari"], (d["warna"] or "").lower()
    if hari is None and not merah_penuh(warna):
        m.append(Masalah("kematangan", "kosong",
                         f"Warna {warna} belum cukup untuk menilai kematangan" if warna else "Kematangan belum diketahui",
                         "Tomatnya sudah hari ke berapa, atau sudah merah?"))
    elif hari is not None and blok and hari < blok["hari_matang_min"]:
        m.append(Masalah("kematangan", "belum_siap", f"Hari ke-{hari}, batas varietas hari ke-{blok['hari_matang_min']}", ""))

    if d["kondisi"] is None:
        m.append(Masalah("kondisi", "kosong", "Kondisi belum diketahui", "Kondisi tomatnya normal, memar, atau kecil?"))

    if blok and ada_laporan_sama and d["tambahan_ok"] != kunci_tambahan(d):
        m.append(Masalah("tambahan", "janggal", "Sudah ada laporan untuk blok, tanggal, dan sesi yang sama",
                         f"Blok {blok['kode']} sudah dilaporkan untuk panen {d['sesi']} itu. Apakah ini panen tambahan?"))
    if (blok and berat and rata_tiga and berat <= blok["kapasitas_kg"] and berat > 2 * rata_tiga
            and d["lonjakan_ok"] != kunci_lonjakan(d)):
        m.append(Masalah("lonjakan", "janggal", f"Berat {kg(berat)} lebih dari 2 kali rata-rata {kg(rata_tiga)}",
                         f"Biasanya blok {blok['kode']} sekitar {kg(rata_tiga)}, sekarang {kg(berat)}. Angkanya sudah benar?"))
    return m


def rangkuman(d: dict, ajakan: str = 'Benar? Balas "ya" atau "tidak".') -> str:
    matang = f"hari ke-{d['kematangan_hari']}" if d["kematangan_hari"] is not None else f"warna {d['warna']}"
    return (f"Panen {d['sesi']} blok {d['blok_kode']}, {kg(d['berat_kg'])}, {matang}, kondisi {d['kondisi']}. " + ajakan)


def sidik(d: dict) -> str:
    """Persetujuan petani hanya berlaku untuk rangkuman dengan sidik yang sama."""
    isi = "|".join(str(d[k]) for k in ("blok_id", "tanggal_panen", "sesi", "berat_kg", "kematangan_hari", "warna", "kondisi"))
    return hashlib.sha256(isi.encode()).hexdigest()[:12]
