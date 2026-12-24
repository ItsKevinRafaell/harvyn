"""HARVYN — solver MILP (OR-Tools CP-SAT), UC-2.1.

Model sesuai use case final:
  max Z = (1-σ)(Σ p·x + Σ q·s) − (h+k+m)(Σ x + Σ s) − Σ C_tr·y_tr − Σ (α·u + β·v)

Angka demo terkunci: pesanan 300 kg → Rp645.000, pesanan 150 kg → Rp337.500.
"""
from ortools.sat.python import cp_model

from hitung_margin import InputMargin, hitung_margin


def solve_demo(pesanan_kg: int, lot_kg: int = 500, cadangan_kapasitas: int = 300,
               biaya_trip: int = 150_000) -> dict:
    """Solver versi demo: 1 lot, 1 pembeli, 1 cadangan, 1 truk, 1 rute.

    Angka parameter dari seed.sql. Returns dict alokasi + keuntungan.
    """
    p, q = 7000, 5000            # harga jual, harga cadangan
    h, k, m = 4000, 0, 300       # beli petani, panen, packing
    sigma = 0.05                 # susut

    model = cp_model.CpModel()
    x = model.NewIntVar(0, lot_kg, "x")   # kg lot → pesanan
    s = model.NewIntVar(0, lot_kg, "s")   # kg lot → cadangan
    u = model.NewIntVar(0, pesanan_kg, "u")  # kg pesanan tak terpenuhi

    model.Add(x + s <= lot_kg)
    model.Add(x + u == pesanan_kg)
    model.Add(s <= cadangan_kapasitas)
    # 1 truk dipakai kalau ada kg berangkat (x+s > 0)
    y = model.NewBoolVar("y")
    model.Add(x + s > 0).OnlyEnforceIf(y)
    model.Add(x + s == 0).OnlyEnforceIf(y.Not())

    # Z dalam rupiah (integer). Penalti α=β=0 di demo (ga ada shortfall).
    biaya_trip = int(biaya_trip)
    z = model.NewIntVar(-10**9, 10**9, "z")
    pendapatan = int((1 - sigma) * p) * x + int((1 - sigma) * q) * s
    biaya_variabel = (h + k + m) * (x + s)
    model.Add(z == pendapatan - biaya_variabel - biaya_trip * y)
    model.Maximize(z)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10
    status = solver.Solve(model)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), "solver ga ketemu solusi"

    return {
        "ke_pesanan": solver.Value(x),
        "ke_cadangan": solver.Value(s),
        "sisa": lot_kg - solver.Value(x) - solver.Value(s),
        "keuntungan": solver.Value(z),
        "pakai_truk": solver.Value(y) == 1,
    }


def verifikasi_dengan_hitung_margin() -> None:
    """Rumus hitung_margin harus cocok sama solver buat kasus 300 kg."""
    hasil = solve_demo(300)
    assert hasil["ke_pesanan"] == 300, f"ke pesanan = {hasil['ke_pesanan']}, harus 300"
    assert hasil["ke_cadangan"] == 200, f"ke cadangan = {hasil['ke_cadangan']}, harus 200"
    assert hasil["sisa"] == 0
    # cross-check pake hitung_margin (1 rumus, 2 pemakaian).
    # Model: pendapatan dihitung dari kg setelah susut, biaya (beli+panen+packing)
    # dihitung dari kg sebelum susut (petani dibayar penuh). hitung_margin ngitung
    # biaya per kg_jual, jadi biaya per kg-nya dibagi (1−σ) biar totalnya sama.
    sigma = 0.05
    m1 = hitung_margin(InputMargin(kg_jual=300 * (1 - sigma), harga_jual_per_kg=7000,
                                   harga_beli_per_kg=4000 / (1 - sigma),
                                   biaya_panen_per_kg=0,
                                   biaya_packing_per_kg=300 / (1 - sigma),
                                   biaya_transport=150_000))
    m2 = hitung_margin(InputMargin(kg_jual=200 * (1 - sigma), harga_jual_per_kg=5000,
                                   harga_beli_per_kg=4000 / (1 - sigma),
                                   biaya_panen_per_kg=0,
                                   biaya_packing_per_kg=300 / (1 - sigma),
                                   biaya_transport=0))
    assert m1 + m2 == hasil["keuntungan"] == 645_000, f"{m1}+{m2} != 645000"

    hasil2 = solve_demo(150)
    assert hasil2["keuntungan"] == 337_500, f"150kg → {hasil2['keuntungan']}, harus 337500"
    print(f"solver OK: 300kg → Rp{hasil['keuntungan']:,} | 150kg → Rp{hasil2['keuntungan']:,}")


if __name__ == "__main__":
    verifikasi_dengan_hitung_margin()
