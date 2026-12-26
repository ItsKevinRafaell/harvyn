"""Membandingkan solver (solver.py milik Developer A, tidak diubah) dengan cara manual, untuk proposal.

  python -m bagian_b.riset.benchmark_milp

Datanya acak tetapi bisa diulang, karena benihnya dicatat. Tidak memakai database.
Hasilnya hasil_milp.csv dan hasil_milp.md.
"""
import os
import sys
import tempfile

if __name__ == "__main__":  # solver.py memuat db.py, jadi arahkan ke berkas sementara
    os.environ["HARVYN_DB"] = os.path.join(tempfile.gettempdir(), "benchmark-milp-tidak-dipakai.db")

import csv
import platform
import random
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

import ortools
from solver import solve

FOLDER = Path(__file__).parent
BETA = 5000  # penalti per kg di luar toleransi, nilai bawaan solve()
CONTOH = 10
UKURAN = {  # lot, pesanan, pembeli cadangan, rute, truk
    "kecil": (3, 4, 1, 2, 2),
    "sedang": (6, 8, 2, 2, 3),
    "besar": (10, 20, 3, 3, 4),
}
PARAM = {"harga_beli_per_kg": 4000, "biaya_panen_per_kg": 0, "biaya_packing_per_kg": 300, "biaya_transport_per_km": 0, "susut_normal_pct": 0.05}


def buat_data(ukuran: str, benih: int) -> dict:
    a, (lot, pesanan, cadangan, rute, truk) = random.Random(f"{ukuran}-{benih}"), UKURAN[ukuran]
    kondisi = lambda: a.choices(["normal", "memar", "kecil"], [75, 15, 10])[0]  # noqa: E731
    lots = []
    for i in range(1, lot + 1):
        kg = a.randrange(200, 1201, 50)
        lots.append({"id": i, "qty_sisa_kg": kg, "berat_kg": kg, "kematangan_hari": a.randint(23, 32), "kondisi": kondisi(), "varietas_id": 1, "rute_id": 1})
    return {
        "tanggal": "2027-01-10", "lots": lots,
        "pesanan": [{"id": i, "jumlah_kg": a.randrange(100, 701, 50), "harga_per_kg": a.randrange(5500, 9001, 100), "toleransi_kurang_pct": a.choice([0, 5, 10]),
                     "metode": a.choices(["dikirim", "diambil"], [85, 15])[0], "rute_id": a.randint(1, rute), "kondisi_diterima": a.choice([None, "normal", "normal", kondisi()])}
                    for i in range(1, pesanan + 1)],
        "cadangan": [{"id": 100 + i, "nama": f"Cadangan {i}", "harga_acuan_per_kg": a.randrange(4600, 5601, 100), "kapasitas_harian_kg": a.randrange(200, 801, 100),
                      "rute_id": a.randint(1, rute), "kondisi_diterima": a.choice([None, "normal"])} for i in range(1, cadangan + 1)],
        "truk": [{"id": i, "kode": f"T{i}", "kapasitas_kg": a.choice([800, 1000, 1500, 2000]), "biaya_per_trip": a.randrange(100_000, 250_001, 25_000)} for i in range(1, truk + 1)],
        "param": PARAM, "varietas": {1: (25, 7)}, "rute": {i: a.randint(5, 40) for i in range(1, rute + 1)},
    }


def _cocok(data: dict, lot: dict, tujuan: dict) -> bool:
    matang = lot["kematangan_hari"] is None or lot["kematangan_hari"] >= data["varietas"][lot["varietas_id"]][0]
    return matang and tujuan["kondisi_diterima"] in (None, lot["kondisi"])


def _laba_per_kg(data: dict, harga: float) -> int:
    p = data["param"]
    return int((1 - p["susut_normal_pct"]) * harga) - int(p["harga_beli_per_kg"] + p["biaya_panen_per_kg"] + p["biaya_packing_per_kg"])


def cara_manual(data: dict) -> dict:
    """Pesanan berharga tertinggi dulu, dari lot paling matang. Truk terbesar yang masih kosong dipakai saat sebuah rute pertama kali
    dibutuhkan. Sisa stok dijual ke cadangan yang untung, dan truk baru hanya jalan jika biayanya tertutup."""
    sisa = {x["id"]: x["qty_sisa_kg"] for x in data["lots"]}
    lots = sorted(data["lots"], key=lambda x: -x["kematangan_hari"])
    bebas, ruang, pakai, alokasi = sorted(data["truk"], key=lambda t: -t["kapasitas_kg"]), {}, [], []

    def buka(rute: int) -> None:
        t = bebas.pop(0)
        ruang[rute] = t["kapasitas_kg"]
        pakai.append({"truk_id": t["id"], "rute_id": rute, "biaya": t["biaya_per_trip"]})

    def ambil(tujuan: dict, kunci: str, butuh: float, rute: int | None) -> None:
        for x in lots:
            kg = min(sisa[x["id"]], butuh, ruang[rute] if rute else butuh) if _cocok(data, x, tujuan) else 0
            if kg > 0:
                alokasi.append({"panen_id": x["id"], kunci: tujuan["id"], "jumlah_kg": kg})
                sisa[x["id"]] -= kg
                butuh -= kg
                if rute:
                    ruang[rute] -= kg

    tersedia = lambda tujuan: sum(sisa[x["id"]] for x in lots if _cocok(data, x, tujuan))  # noqa: E731
    for o in sorted(data["pesanan"], key=lambda o: -o["harga_per_kg"]):
        rute = o["rute_id"] if o["metode"] == "dikirim" else None
        if not tersedia(o):
            continue
        if rute and rute not in ruang:
            if not bebas:
                continue
            buka(rute)
        ambil(o, "pesanan_id", o["jumlah_kg"], rute)
    for b in sorted(data["cadangan"], key=lambda b: -b["harga_acuan_per_kg"]):
        laba, muat = _laba_per_kg(data, b["harga_acuan_per_kg"]), min(tersedia(b), b["kapasitas_harian_kg"])
        if laba <= 0 or not muat:
            continue
        if b["rute_id"] not in ruang:
            if not bebas or laba * min(muat, bebas[0]["kapasitas_kg"]) <= bebas[0]["biaya_per_trip"]:
                continue
            buka(b["rute_id"])
        ambil(b, "pembeli_cadangan_id", muat, b["rute_id"])
    return {"alokasi": alokasi, "truk_pakai": pakai}


def periksa(data: dict, hasil: dict) -> dict:
    """Pemeriksa independen. Menghitung ulang semuanya dari alokasi, tanpa memakai angka dari solver."""
    lot, pesanan = {x["id"]: x for x in data["lots"]}, {x["id"]: x for x in data["pesanan"]}
    cadangan, truk = {x["id"]: x for x in data["cadangan"]}, {x["id"]: x for x in data["truk"]}
    keluar, terima, muat, salah, laba = defaultdict(int), defaultdict(int), defaultdict(int), [], 0
    for a in hasil["alokasi"]:
        o, kg = pesanan.get(a.get("pesanan_id")), a["jumlah_kg"]
        tujuan = o or cadangan[a["pembeli_cadangan_id"]]
        if not _cocok(data, lot[a["panen_id"]], tujuan):
            salah.append(f"lot {a['panen_id']} tidak cocok untuk tujuan {tujuan['id']}")
        keluar[a["panen_id"]] += kg
        terima[tujuan["id"]] += kg
        laba += kg * _laba_per_kg(data, o["harga_per_kg"] if o else tujuan["harga_acuan_per_kg"])
        if not o or o["metode"] == "dikirim":
            muat[tujuan["rute_id"]] += kg
    salah += [f"lot {i} melebihi stok" for i, kg in keluar.items() if kg > lot[i]["qty_sisa_kg"]]
    salah += [f"pesanan {i} melebihi permintaan" for i, o in pesanan.items() if terima[i] > o["jumlah_kg"]]
    salah += [f"cadangan {i} melebihi kapasitas" for i, b in cadangan.items() if terima[i] > b["kapasitas_harian_kg"]]
    dipakai = [t["truk_id"] for t in hasil["truk_pakai"]]
    if len(dipakai) != len(set(dipakai)):
        salah.append("satu truk dipakai di lebih dari satu rute")
    for r, kg in muat.items():
        ruang = [truk[t["truk_id"]]["kapasitas_kg"] for t in hasil["truk_pakai"] if t["rute_id"] == r]
        if not ruang or kg > max(ruang):
            salah.append(f"rute {r} melebihi kapasitas truk")
    laba -= sum(truk[i]["biaya_per_trip"] for i in dipakai)
    kurang = sum(max(0, o["jumlah_kg"] - terima[i] - int(o["jumlah_kg"] * o["toleransi_kurang_pct"] / 100)) for i, o in pesanan.items())
    return {"keuntungan": laba, "kurang_kg": kurang, "nilai_tujuan": laba - BETA * kurang, "dipesan_kg": sum(o["jumlah_kg"] for o in pesanan.values()),
            "terkirim_kg": sum(terima[i] for i in pesanan), "truk": len(dipakai), "truk_kosong": sum(not muat[t["rute_id"]] for t in hasil["truk_pakai"]), "pelanggaran": "; ".join(salah)}


CARA = {"solver": solve, "manual": cara_manual, "solver_tanpa_penalti": lambda data: solve(data, beta=0)}


def contoh_resmi(jumlah_kg: int) -> dict:
    """Contoh dari naskah demo. Angkanya sama dengan seed.sql."""
    return {
        "tanggal": "2027-01-10", "lots": [{"id": 1, "qty_sisa_kg": 500, "berat_kg": 500, "kematangan_hari": 28, "kondisi": "normal", "varietas_id": 1, "rute_id": 1}],
        "pesanan": [{"id": 1, "jumlah_kg": jumlah_kg, "harga_per_kg": 7000, "toleransi_kurang_pct": 0, "metode": "dikirim", "rute_id": 1, "kondisi_diterima": "normal"}],
        "cadangan": [{"id": 101, "nama": "Cadangan Toko A", "harga_acuan_per_kg": 5000, "kapasitas_harian_kg": 300, "rute_id": 1, "kondisi_diterima": "normal"}],
        "truk": [{"id": 1, "kode": "T1", "kapasitas_kg": 1000, "biaya_per_trip": 150_000}],
        "param": PARAM, "varietas": {1: (25, 7)}, "rute": {1: 12},
    }


def satu_contoh(tugas: tuple[str, int]) -> list[dict]:
    data, baris = buat_data(*tugas), []
    for cara, f in CARA.items():
        mulai = time.perf_counter()
        h = f(data)
        detik = time.perf_counter() - mulai
        baris.append({"ukuran": tugas[0], "benih": tugas[1], "cara": cara, **periksa(data, h), "detik": round(detik, 4), "batas_10_detik": detik >= 9.9,
                      "z_solver": h.get("keuntungan")})
    return baris


def _rp(n: float) -> str:
    return ("-" if n < 0 else "") + f"Rp{abs(round(n)):,}".replace(",", ".")


def _kg(n: float) -> str:
    return f"{round(n):,} kg".replace(",", ".")


def rangkum(baris: list[dict]) -> dict:
    """Semua angka di laporan dihitung dari sini, supaya kesimpulannya mengikuti data."""
    def satu(pilih: list[dict]) -> dict:
        per = {c: [b for b in pilih if b["cara"] == c] for c in CARA}
        s, m, n = per["solver"], per["manual"], len(per["solver"])
        unggul = lambda k, a, b, arah: sum(arah * (x[k] - y[k]) > 0 for x, y in zip(a, b))  # noqa: E731
        return {
            "n": n, "rata": {c: {k: mean(b[k] for b in x) for k in ("keuntungan", "kurang_kg", "nilai_tujuan", "terkirim_kg")} for c, x in per.items()},
            "tujuan": (unggul("nilai_tujuan", s, m, 1), unggul("nilai_tujuan", m, s, 1)),
            "kurang": (unggul("kurang_kg", s, m, -1), unggul("kurang_kg", m, s, -1)),
            "untung": (unggul("keuntungan", s, m, 1), unggul("keuntungan", m, s, 1)),
            "untung_tanpa_penalti": (unggul("keuntungan", per["solver_tanpa_penalti"], m, 1), unggul("keuntungan", m, per["solver_tanpa_penalti"], 1)),
            "detik": (median(b["detik"] for b in s), max(b["detik"] for b in s)), "batas": sum(b["batas_10_detik"] for b in s),
            "truk_kosong": sum(b["truk_kosong"] > 0 for b in s), "pelanggaran": sum(bool(b["pelanggaran"]) for b in pilih),
        }
    return {u: satu([b for b in baris if b["ukuran"] == u]) for u in UKURAN} | {"semua": satu(baris)}


def kesimpulan(r: dict) -> str:
    a = r["semua"]
    s, m, n = a["rata"]["solver"], a["rata"]["manual"], a["n"]
    seri = lambda p: f"menang {p[0]}, kalah {p[1]}, sama {n - sum(p)}"  # noqa: E731
    beda = s["keuntungan"] - m["keuntungan"]
    return (f"Pada {n} contoh acak, kekurangan pesanan di luar toleransi rata-rata {_kg(s['kurang_kg'])} dengan solver dan {_kg(m['kurang_kg'])} dengan cara manual "
            f"(solver {seri(a['kurang'])}). Keuntungan rupiah solver rata-rata {_rp(abs(beda))} lebih {'tinggi' if beda >= 0 else 'rendah'} (solver {seri(a['untung'])}). "
            f"Jadi klaim yang didukung data adalah "
            + ("lebih banyak pesanan terpenuhi, bukan selalu lebih untung" if s["kurang_kg"] < m["kurang_kg"] and a["untung"][1] else
               "lebih banyak pesanan terpenuhi dan keuntungan tidak pernah lebih rendah" if s["kurang_kg"] < m["kurang_kg"] else "belum ada keunggulan pemenuhan pesanan")
            + f". Tanpa penalti, keuntungan solver dibanding cara manual: {seri(a['untung_tanpa_penalti'])}. "
              f"Datanya buatan, jadi ini bukan bukti keuntungan koperasi sungguhan.")


def tulis(baris: list[dict]) -> str:
    r = rangkum(baris)
    with open(FOLDER / "hasil_milp.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(baris[0]))
        w.writeheader()
        w.writerows(baris)
    isi = ["# Hasil benchmark solver", "",
           f"{CONTOH} contoh acak per ukuran, benih 1 sampai {CONTOH}. Mesin: {platform.system()} {platform.release()}, {platform.processor()}, "
           f"{os.cpu_count()} CPU logis, Python {platform.python_version()}, OR-Tools {ortools.__version__}.", "",
           "Contoh dijalankan bergantian, karena satu kali solve sudah memakai semua CPU. Jika dijalankan bersamaan, waktunya menjadi bias.", "",
           "**Kesimpulan.** " + kesimpulan(r), "",
           "## Rata-rata per contoh", "", "| Ukuran | Cara | Keuntungan | Kurang di luar toleransi | Nilai tujuan |", "|---|---|---:|---:|---:|"]
    nama = {"solver": "Solver", "manual": "Manual", "solver_tanpa_penalti": "Solver, penalti 0"}
    isi += [f"| {u} | {nama[c]} | {_rp(x['keuntungan'])} | {_kg(x['kurang_kg'])} | {_rp(x['nilai_tujuan'])} |" for u, d in r.items() for c, x in d["rata"].items()]
    isi += ["", "Nilai tujuan adalah keuntungan dikurangi penalti Rp5.000 per kg yang kurang di luar toleransi. Inilah yang dimaksimalkan solver.", "",
            "## Solver dibanding manual (menang / kalah)", "", "| Ukuran | Contoh | Nilai tujuan | Pesanan kurang | Keuntungan | Waktu solver, median | Waktu terlama | Kena batas 10 detik |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    isi += [f"| {u} | {d['n']} | {d['tujuan'][0]} / {d['tujuan'][1]} | {d['kurang'][0]} / {d['kurang'][1]} | {d['untung'][0]} / {d['untung'][1]} | {d['detik'][0]:.2f} detik | {d['detik'][1]:.2f} detik | {d['batas']} |".replace(".", ",") for u, d in r.items()]
    a = r["semua"]
    per = {(b["ukuran"], b["benih"], b["cara"]): b for b in baris}
    kalah = [b for (u, i, c), b in per.items() if c == "solver" and b["nilai_tujuan"] < per[u, i, "manual"]["nilai_tujuan"]]
    if kalah:
        isi += ["", f"Cara manual menang nilai tujuan di {len(kalah)} contoh. Solver memakai truk kosong di {sum(b['truk_kosong'] > 0 for b in kalah)} contoh di antaranya, lihat bagian Batasan."]
    isi += ["", "## Pemeriksa independen", "",
            f"Setiap hasil dihitung ulang dari alokasinya: stok, permintaan, kapasitas cadangan, kecocokan tomat, kapasitas truk, dan satu truk satu rute. Pelanggaran: {a['pelanggaran']}.", "",
            "## Cara manual pembanding", "", " ".join(cara_manual.__doc__.split()), "",
            "## Batasan", "",
            "- Data acak buatan, bukan data koperasi. Rentang stok, harga, dan biaya adalah asumsi.",
            f"- Solver mewajibkan minimal satu truk di setiap rute yang punya pesanan diantar, walau muatannya kosong. Ini terjadi di {a['truk_kosong']} dari {a['n']} contoh dan mengurangi keuntungannya.",
            "- Jumlah truk selalu cukup untuk semua rute. Jika kurang, solver mengabaikan batas truk, dan keadaan itu tidak diuji di sini.", ""]
    (FOLDER / "hasil_milp.md").write_text("\n".join(isi), encoding="utf-8", newline="\r\n")
    return kesimpulan(r)


if __name__ == "__main__":
    for kg, harap in ((300, 645_000), (150, 337_500)):
        dapat = periksa(contoh_resmi(kg), solve(contoh_resmi(kg)))
        print(f"Contoh resmi {kg} kg: {_rp(dapat['keuntungan'])} (seharusnya {_rp(harap)})")
        if dapat["keuntungan"] != harap or dapat["pelanggaran"]:
            sys.exit("Contoh resmi tidak cocok, jadi benchmark dihentikan.")
    semua = [b for u in UKURAN for i in range(1, CONTOH + 1) for b in satu_contoh((u, i))]
    print(tulis(semua))
    tidak_cocok = [b for b in semua if b["cara"] == "solver" and b["z_solver"] != b["keuntungan"]]
    print(f"Pelanggaran: {sum(bool(b['pelanggaran']) for b in semua)}. Hitungan pemeriksa berbeda dari solver: {len(tidak_cocok)}.")
    sys.exit(bool(tidak_cocok) or any(b["pelanggaran"] for b in semua))
