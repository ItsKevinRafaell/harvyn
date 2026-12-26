"""Pembaca teks tanpa AI. Dipakai saat kunci Gemini kosong atau layanannya gagal."""
import re

_SATUAN = {"nol": 0, "satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8,
           "sembilan": 9, "sepuluh": 10, "sebelas": 11, "seratus": 100, "seribu": 1000}
_PENGALI = {"puluh": 10, "ratus": 100, "ribu": 1000}


def kata_ke_angka(teks: str) -> str:
    """'lima ratus dua puluh' menjadi '520'."""
    hasil: list[str] = []
    total = bagian = 0
    satuan: int | None = None
    aktif = False

    def tutup():
        nonlocal total, bagian, satuan, aktif
        if aktif:
            hasil.append(str(total + bagian + (satuan or 0)))
        total = bagian = 0
        satuan, aktif = None, False

    for k in teks.split():
        if k in _SATUAN:
            if satuan is not None and _SATUAN[k] < 10 and satuan < 10:
                tutup()  # "satu dua" adalah dua angka
            satuan, aktif = (satuan or 0) + _SATUAN[k], True
        elif k == "belas" and satuan is not None:
            satuan += 10
        elif k == "ribu" and aktif:
            total, bagian, satuan = (bagian + (satuan or 0)) * 1000, 0, None
        elif k in _PENGALI and satuan is not None:
            bagian, satuan = bagian + satuan * _PENGALI[k], None
        else:
            tutup()
            hasil.append(k)
    tutup()
    return " ".join(hasil)


_SETUJU = set("ya iya yes betul benar bener setuju sip ok oke cocok leres inggih nggih muhun".split())
_TOLAK = set("tidak tdk nggak enggak ngga gak ga gk ndak bukan salah belum ora mboten henteu keliru klentu lepat".split())
# Kata yang boleh menemani persetujuan tanpa mengubah artinya. Kata lain membuat jawabannya ragu.
# "gih" adalah "nggih" yang terpotong di transkrip suara. Sendirian belum dianggap setuju.
_PENGISI = set("""pak bu bapak ibu mas mbak kak min admin sudah sampun itu semua semuanya sedoyo sadaya datanya laporannya angkanya
    panen tambahan memang emang sesuai pas banget sekali saja aja dong kok catat dicatat silakan siap mantap
    gih terima kasih makasih terimakasih suwun matur nuwun hatur nuhun""".split())


def _kata(teks: str | None) -> list[str]:
    """Kata per kata, dengan huruf akhir yang dipanjangkan dipendekkan lagi: "iyaa" menjadi "iya"."""
    return [re.sub(r"(\w)\1+$", r"\1", k) for k in re.findall(r"[a-z0-9]+", kata_ke_angka((teks or "").lower().replace(",", " , ")))]


def menyebut_setuju(teks: str | None) -> bool:
    return any(k in _SETUJU for k in _kata(teks))


def sikap(teks: str | None) -> str:
    """Jawaban petani atas rangkuman: "ya", "tidak", atau "ragu". Yang tidak pasti selalu "ragu"."""
    kata = _kata(teks)
    if any(k in _TOLAK for k in kata):
        # "tidak salah" dan "belum yakin" bukan penolakan, tetapi juga belum persetujuan.
        ganda = re.search(r"\b(?:tidak|tdk|nggak|enggak|ngga|gak|ga|gk|belum|ora|mboten)\s+(?:ada\s+yang\s+)?(?:salah|keliru|tahu|tau|yakin)\b", (teks or "").lower())
        return "ragu" if ganda else "tidak"
    if "?" in (teks or "") or not any(k in _SETUJU for k in kata):
        return "ragu"
    return "ya" if all(k in _SETUJU or k in _PENGISI for k in kata) else "ragu"


def _angka(s: str) -> float:
    s = s.replace(".", "") if re.fullmatch(r"\d{1,3}(\.\d{3})+", s) else s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def baca(teks_asli: str, kode_blok: list[str]) -> dict:
    """Kunci yang mungkin ada: blok, berat_kg, kematangan_hari, warna, kondisi, jawaban, angka."""
    t = re.sub(r"ke-(?=\d)", "ke ", teks_asli.lower())
    t = re.sub(r'[!?;:"“”]', " ", t)
    t = kata_ke_angka(re.sub(r"[.,](?!\d)", " ", t))
    kode = {k.lower(): k for k in kode_blok}

    if r := re.fullmatch(r"\s*(\S+)\s+([\d.,]+)\s+(\d{1,3})\s+(normal|memar|kecil)\s*", t):
        return {"blok": kode.get(r[1], r[1].upper()), "berat_kg": _angka(r[2]), "kematangan_hari": int(r[3]), "kondisi": r[4]}

    h: dict = {}
    r = re.search(r"\bblok\s+([a-z0-9-]+)", t)
    if r and r[1] not in ("mana", "itu", "ini", "yang", "saya"):
        h["blok"] = kode.get(r[1], r[1].upper())
    elif t.strip() in kode:
        h["blok"] = kode[t.strip()]
    if r := re.search(r"([\d.,]*\d)\s*(kg|kilo\w*|kwintal|kuintal|ton)\b", t):
        h["berat_kg"] = _angka(r[1]) * (1000 if r[2] == "ton" else 100 if "intal" in r[2] else 1)
    if r := (re.search(r"\bhari\s+(?:yang\s+)?(?:ke\s*)?(\d{1,3})\b", t) or re.search(r"\bumur\s+(\d{1,3})\b", t)
             or re.search(r"\b(\d{1,3})\s+hari\b", t)):
        h["kematangan_hari"] = int(r[1])
    if r := re.search(r"\b((?:belum|tidak|nggak) merah|merah|oranye|jingga|kuning|hijau)\b", t):
        h["warna"] = "belum merah" if " " in r[1] else r[1]
    if r := re.search(r"\b(normal|bagus|memar|kecil)\b", t):
        h["kondisi"] = "normal" if r[1] == "bagus" else r[1]
    if (s := "ya" if t.strip() == "sudah" else sikap(teks_asli)) != "ragu":
        h["jawaban"] = s
    if r := re.fullmatch(r"\D*([\d.,]*\d)\D*", t):
        h["angka"] = _angka(r[1])
    return h
