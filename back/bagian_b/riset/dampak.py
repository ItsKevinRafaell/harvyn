"""Perkiraan dampak ekonomi untuk proposal, dihitung dari asumsi.json.

  python -m bagian_b.riset.dampak

Angka tanpa sumber dianggap kosong. Hasil yang butuh angka kosong ditulis "belum bisa dihitung". Hasilnya hasil_dampak.md.
"""
import json
from pathlib import Path

FOLDER = Path(__file__).parent
SKENARIO = ("rendah", "sedang", "tinggi")
HASIL = {"tomat_selamat_kg_per_hari": "Tomat terselamatkan per hari (kg)", "tomat_selamat_kg_per_bulan": "Tomat terselamatkan per bulan (kg)",
         "keuntungan_per_hari": "Tambahan keuntungan per hari (Rp)", "keuntungan_per_bulan": "Tambahan keuntungan per bulan (Rp)",
         "jam_admin_per_hari": "Waktu admin yang dihemat per hari (jam)", "jam_admin_per_bulan": "Waktu admin yang dihemat per bulan (jam)"}


def baca() -> list[dict]:
    return json.loads((FOLDER / "asumsi.json").read_text(encoding="utf-8"))


def _terisi(a: dict) -> bool:
    return bool(a["sumber"].strip()) and all(a[s] is not None for s in SKENARIO)


def hitung(asumsi: list[dict]) -> dict:
    siap = {a["kunci"]: a for a in asumsi if _terisi(a)}

    def rumus(s: str, butuh: tuple, f):
        return f(*(siap[k][s] for k in butuh)) if all(k in siap for k in butuh) else None

    selamat = ("volume_kg_per_hari", "tidak_terjual_pct", "bisa_dicegah_pct")
    kg = lambda v, t, c: v * t * c / 10_000  # noqa: E731
    skenario = {s: {
        "tomat_selamat_kg_per_hari": rumus(s, selamat, kg),
        "tomat_selamat_kg_per_bulan": rumus(s, (*selamat, "hari_operasi_per_bulan"), lambda v, t, c, h: kg(v, t, c) * h),
        "keuntungan_per_hari": rumus(s, (*selamat, "hari_operasi_per_bulan", "nilai_bersih_per_kg", "biaya_sistem_per_bulan"),
                                     lambda v, t, c, h, n, b: kg(v, t, c) * n - b / h),
        "keuntungan_per_bulan": rumus(s, (*selamat, "hari_operasi_per_bulan", "nilai_bersih_per_kg", "biaya_sistem_per_bulan"),
                                      lambda v, t, c, h, n, b: kg(v, t, c) * n * h - b),
        "jam_admin_per_hari": rumus(s, ("menit_admin_sebelum", "menit_admin_sesudah"), lambda a, b: (a - b) / 60),
        "jam_admin_per_bulan": rumus(s, ("menit_admin_sebelum", "menit_admin_sesudah", "hari_operasi_per_bulan"), lambda a, b, h: (a - b) / 60 * h),
    } for s in SKENARIO}
    return {"skenario": skenario, "kurang": [a for a in asumsi if not _terisi(a)], "belum_diperiksa": [a for a in asumsi if _terisi(a) and not a["terverifikasi"]]}


def _angka(x: float | None) -> str:
    return "belum bisa dihitung" if x is None else f"{x:,.1f}".removesuffix(".0").translate(str.maketrans(",.", ".,"))


def laporan(asumsi: list[dict]) -> str:
    r = hitung(asumsi)
    baris = ["# Perkiraan dampak ekonomi", "", "Angka ini perkiraan dari asumsi, bukan bukti dampak nyata. Bukti nyata baru ada setelah uji coba di koperasi.", "",
             "| Hasil | Rendah | Sedang | Tinggi |", "|---|---:|---:|---:|",
             *[f"| {nama} | " + " | ".join(_angka(r["skenario"][s][k]) for s in SKENARIO) + " |" for k, nama in HASIL.items()], ""]
    if r["kurang"]:
        baris += ["## Data yang masih dibutuhkan dari Rofi", "", "Isi di `asumsi.json`: tiga angka (rendah, sedang, tinggi) dan sumbernya.", "",
                  "| Data | Satuan | Cara mendapatkannya |", "|---|---|---|", *[f"| {a['keterangan']} | {a['satuan']} | {a['cara_mendapat']} |" for a in r["kurang"]], ""]
    if r["belum_diperiksa"]:
        baris += ["## Sudah diisi, tetapi belum diperiksa", "", *[f"- {a['keterangan']}. Sumber: {a['sumber']}" for a in r["belum_diperiksa"]], ""]
    return "\n".join(baris)


if __name__ == "__main__":
    teks = laporan(baca())
    (FOLDER / "hasil_dampak.md").write_text(teks, encoding="utf-8", newline="\r\n")
    print(teks)
