"""HARVYN — solver penuh UC-2.2 (CP-SAT, model sesuai kontrak):

  max Z = (1-σ)(Σ p_o·x_lo + Σ q_b·s_lb) − (h+k+m)(Σ x + Σ s)
          − Σ C_tr·y_tr − Σ (α·u_o + β·v_o)

Variabel:
  x[l][o]  kg lot l → pesanan o          s[l][b]  kg lot l → cadangan b
  u[o]     kg order o kurang (dalam toleransi, penalti α)
  v[o]     kg order o kurang di luar toleransi (penalti β)
  y[t][r]  truk t dipake di rute r (0/1)

Batasan: stok lot, fulfillment (Σx + u + v = jumlah_kg), kapasitas cadangan,
kapasitas truk, 1 truk 1 rute/hari, kematangan+kondisi cocok, diambil = tanpa truk,
cadangan harus 1 rute dengan pembeli (daripada trip beda).

Demo terkunci (seed): 1 lot 500, 1 pesanan 300, 1 cadangan kap 300, 1 truk
→ Rp645.000. Pesanan 150 → Rp337.500. Angka ini jadi regression test.
"""
from ortools.sat.python import cp_model
from sqlalchemy import text

from db import engine

BIG = 10**9


def ambil_data(tanggal: str) -> dict:
    """Snapshot data buat solver: lot valid + pesanan validated + cadangan + truk + param."""
    with engine.connect() as c:
        lots = [dict(r._mapping) for r in c.execute(text("""
            SELECT p.id, p.qty_sisa_kg, p.berat_kg, p.kematangan_hari, p.kondisi,
                   b.varietas_id, b.rute_id
            FROM panen p JOIN blok b ON b.id = p.blok_id
            WHERE p.status = 'valid' AND (p.qty_sisa_kg IS NULL OR p.qty_sisa_kg > 0)
            ORDER BY p.id
        """)).fetchall()]
        pesanan = [dict(r._mapping) for r in c.execute(text("""
            SELECT p.id, p.jumlah_kg, p.harga_per_kg, p.toleransi_kurang_pct,
                   p.metode, pb.rute_id, pb.kondisi_diterima
            FROM pesanan p JOIN pembeli pb ON pb.id = p.pembeli_id
            WHERE p.status = 'validated' ORDER BY p.id
        """)).fetchall()]
        cadangan = [dict(r._mapping) for r in c.execute(text("""
            SELECT id, nama, harga_acuan_per_kg, kapasitas_harian_kg, rute_id,
                   kondisi_diterima
            FROM pembeli WHERE is_cadangan = 1 ORDER BY id
        """)).fetchall()]
        truk = [dict(r._mapping) for r in c.execute(text("""
            SELECT id, kode, kapasitas_kg, biaya_per_trip FROM truk
            WHERE aktif = 1 ORDER BY id
        """)).fetchall()]
        param = dict(c.execute(text(
            "SELECT * FROM parameter_koperasi WHERE id = 1")).fetchone()._mapping)
        varietas = {r.id: (r.hari_matang_min, r.umur_simpan_hari) for r in
                    c.execute(text("SELECT id, hari_matang_min, umur_simpan_hari FROM varietas"))}
        rute = {r.id: r.jarak_km for r in c.execute(text("SELECT id, jarak_km FROM rute"))}
    return {"tanggal": tanggal, "lots": lots, "pesanan": pesanan,
            "cadangan": cadangan, "truk": truk, "param": param,
            "varietas": varietas, "rute": rute}


def solve(data: dict, alpha: int = 0, beta: int = 5000) -> dict:
    """Solver penuh. alpha/beta = penalti per kg kurang (di dalam / di luar toleransi).

    Returns {status, keuntungan, alokasi, kurang, truk_pakai, truk_kurang}.
    """
    hasil = _solve_sekali(data, alpha, beta, relax_truk=False)
    if hasil["status"] == "infeasible":
        # UC-2.2 armada: infeasible di sini selalu karena truk (kapasitas/jumlah)
        # — constraint lain selalu bisa dipenuhi (u/v bebas, stok boleh 0).
        # Solve lagi tanpa batasan armada → draf tetap ada + kekurangan dicatet.
        hasil = _solve_sekali(data, alpha, beta, relax_truk=True)
        if hasil["status"] == "ok":
            hasil["truk_kurang"] = _truk_kurang(data, hasil)
    else:
        hasil["truk_kurang"] = []
    return hasil


def _solve_sekali(data: dict, alpha: int, beta: int, relax_truk: bool) -> dict:
    """1x solve CP-SAT. relax_truk=True → kapasitas truk diabaikan (UC-2.2)."""
    lots, pesanan, cadangan = data["lots"], data["pesanan"], data["cadangan"]
    truk, param = data["truk"], data["param"]
    varietas, rute = data["varietas"], data["rute"]

    h = param["harga_beli_per_kg"]
    k = param["biaya_panen_per_kg"]
    m = param["biaya_packing_per_kg"]
    hujan = param.get("cuaca_hari_ini", "normal") == "hujan"
    sigma = param["susut_hujan_pct"] if hujan else param["susut_normal_pct"]
    t_per_km = param["biaya_transport_per_km"]
    # hujan: cadangan biaya tambahan per kg diantar (schema: tambahan_transport_hujan)
    biaya_hujan_kg = float(param.get("tambahan_transport_hujan") or 0) if hujan else 0.0

    model = cp_model.CpModel()
    x, s = {}, {}
    for l in lots:
        kap_l = int(l["qty_sisa_kg"] or l["berat_kg"])
        matang = l["kematangan_hari"] is None or (
            varietas.get(l["varietas_id"], (25, 7))[0] <= l["kematangan_hari"])
        for o in pesanan:
            # kematangan + kondisi cocok → variabelnya boleh ada
            if matang and (not o["kondisi_diterima"] or o["kondisi_diterima"] == l["kondisi"]):
                x[l["id"], o["id"]] = model.NewIntVar(0, kap_l, f"x{l}_{o['id']}")
        for b in cadangan:
            if matang and (not b["kondisi_diterima"] or b["kondisi_diterima"] == l["kondisi"]):
                s[l["id"], b["id"]] = model.NewIntVar(0, kap_l, f"s{l}_{b['id']}")

    u = {o["id"]: model.NewIntVar(0, int(o["jumlah_kg"]), f"u{o['id']}") for o in pesanan}
    v = {o["id"]: model.NewIntVar(0, int(o["jumlah_kg"]), f"v{o['id']}") for o in pesanan}

    # truk × rute yang kepake (0/1) — cuma rute yang relevan
    rute_aktif = sorted({o["rute_id"] for o in pesanan} |
                        {b["rute_id"] for b in cadangan})
    y = {(t["id"], r): model.NewBoolVar(f"y{t['id']}_{r}")
         for t in truk for r in rute_aktif}

    # --- fulfillment: yang dikirim + kurang dalam toleransi + di luar = jumlah pesanan
    # (kurang ≤ toleransi = boleh, di atas itu kena penalti β)
    for o in pesanan:
        oid = o["id"]
        kirim = [x[l["id"], oid] for l in lots if (l["id"], oid) in x]
        model.Add(sum(kirim) + u[oid] + v[oid] == int(o["jumlah_kg"]))
        model.Add(u[oid] <= int(o["jumlah_kg"] * (o["toleransi_kurang_pct"] or 0) / 100))

    # --- stok lot: total yang keluar ≤ sisa
    for l in lots:
        keluar = [x[l["id"], o["id"]] for o in pesanan if (l["id"], o["id"]) in x]
        keluar += [s[l["id"], b["id"]] for b in cadangan if (l["id"], b["id"]) in s]
        model.Add(sum(keluar) <= int(l["qty_sisa_kg"] or l["berat_kg"]))

    # --- kapasitas harian cadangan
    for b in cadangan:
        masuk = [s[l["id"], b["id"]] for l in lots if (l["id"], b["id"]) in s]
        if masuk and b["kapasitas_harian_kg"]:
            model.Add(sum(masuk) <= int(b["kapasitas_harian_kg"]))
        elif masuk:
            for var in masuk:      # kap 0 → cadangan ga dipake
                model.Add(var == 0)

    # --- truk: kapasitas + 1 truk 1 rute/hari. Order diambil = ga butuh truk.
    for r in rute_aktif:
        muat = []
        for l in lots:
            for o in pesanan:
                if o["metode"] == "dikirim" and o["rute_id"] == r and (l["id"], o["id"]) in x:
                    muat.append(x[l["id"], o["id"]])
            for b in cadangan:
                if b["rute_id"] == r and (l["id"], b["id"]) in s:
                    muat.append(s[l["id"], b["id"]])
        if not muat or relax_truk:
            continue          # ponytail: UC-2.2 — relax = armada diabaikan semua
        # Rute yang isinya cuma ambil sendiri / cadangan boleh tanpa truk: muatannya 0.
        # Rute dengan pesanan diantar tetap wajib ≥1 truk (dipakai UC-2.2 mendeteksi kurang truk).
        wajib = any(o["metode"] == "dikirim" and o["rute_id"] == r for o in pesanan)
        if not wajib:
            model.Add(sum(muat) <= BIG * sum(y[t["id"], r] for t in truk))
        for t in truk:
            model.Add(sum(muat) <= int(t["kapasitas_kg"]) + BIG * (1 - y[t["id"], r]))
        if wajib:
            model.Add(sum(y[t["id"], r] for t in truk) >= 1)   # minimal 1 truk per rute
    for t in truk:                                          # 1 truk 1 rute/hari
        model.Add(sum(y[t["id"], r] for r in rute_aktif) <= 1)

    # --- kalau semua rute udah kecover 1 truk, ga perlu nge-force y=1 ---
    # (y=0 di rute yang ga ada muatan boleh; constraint muat cuma nempel ke y yang aktif)

    # --- Z (rupiah, integer) ---
    pendapatan, biaya_var, biaya_trip = [], [], []
    for (lid, oid), var in x.items():
        o = next(o for o in pesanan if o["id"] == oid)
        pendapatan.append(int((1 - sigma) * o["harga_per_kg"]) * var)
        biaya_var.append(int(h + k + m + biaya_hujan_kg) * var)
        if o["metode"] == "dikirim":                       # diambil sendiri = ga pake truk
            biaya_trip.append(int(t_per_km * rute.get(o["rute_id"], 0)) * var)
    for (lid, bid), var in s.items():
        b = next(b for b in cadangan if b["id"] == bid)
        pendapatan.append(int((1 - sigma) * b["harga_acuan_per_kg"]) * var)
        biaya_var.append(int(h + k + m + biaya_hujan_kg) * var)
        biaya_trip.append(int(t_per_km * rute.get(b["rute_id"], 0)) * var)
    for o in pesanan:
        biaya_var.append(alpha * u[o["id"]])
        biaya_var.append(beta * v[o["id"]])
        # biaya variabel masukin penalti: u itu "kurang boleh", v "kurang ga boleh".
        # v dihukum β (5000/kg, di atas margin per kg) biar solver milih kurang
        # dalam toleransi dulu sebelum ngorbanin fulfillment.
    for (tid, r), var in y.items():
        t = next(t for t in truk if t["id"] == tid)
        biaya_trip.append(int(t["biaya_per_trip"]) * var)

    z = model.NewIntVar(-BIG, BIG, "z")
    model.Add(z == sum(pendapatan) - sum(biaya_var) - sum(biaya_trip))
    model.Maximize(z)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"status": "infeasible", "keuntungan": 0, "alokasi": [],
                "kurang": [], "truk_pakai": []}

    # --- baca hasil ---
    alokasi, kurang, truk_pakai = [], [], []
    for (lid, oid), var in x.items():
        kg = solver.Value(var)
        if kg > 0:
            o = next(o for o in pesanan if o["id"] == oid)
            alokasi.append({"panen_id": lid, "pesanan_id": oid, "jumlah_kg": kg,
                            "alasan": f"Lot {lid} {kg} kg ke pesanan #{oid} "
                                      f"(harga Rp{o['harga_per_kg']:,}/kg, rute {o['rute_id']})."})
    for (lid, bid), var in s.items():
        kg = solver.Value(var)
        if kg > 0:
            b = next(b for b in cadangan if b["id"] == bid)
            alokasi.append({"panen_id": lid, "pembeli_cadangan_id": bid, "jumlah_kg": kg,
                            "alasan": f"Sisa {kg} kg ke cadangan {b['nama']} "
                                      f"(kapasitas {b['kapasitas_harian_kg']}, "
                                      f"harga Rp{b['harga_acuan_per_kg']:,}) daripada expired."})
    for o in pesanan:
        oid = o["id"]
        kg_kurang = solver.Value(u[oid]) + solver.Value(v[oid])
        if kg_kurang > 0:
            kurang.append({"pesanan_id": oid, "kurang_kg": kg_kurang,
                           "lewati_toleransi_kg": solver.Value(v[oid])})
    for (tid, r), var in y.items():
        if solver.Value(var):
            t = next(t for t in truk if t["id"] == tid)
            truk_pakai.append({"truk_id": tid, "rute_id": r, "biaya": t["biaya_per_trip"]})

    # penalti cuma alat bantu solver, bukan uang: dikeluarin dari keuntungan yang dilaporin
    penalti = sum(alpha * solver.Value(u[o["id"]]) + beta * solver.Value(v[o["id"]])
                  for o in pesanan)
    return {"status": "ok", "keuntungan": solver.Value(z) + penalti, "alokasi": alokasi,
            "kurang": kurang, "truk_pakai": truk_pakai}


def _truk_kurang(data: dict, hasil: dict) -> list[dict]:
    """UC-2.2: per rute, muat yang mau dikirim vs kapasitas truk yang ada.

    Kapasitas per rute = 1 truk (1 truk 1 rute/hari), dipilih truk kapasitas
    terbesar yang belum dipakai rute lain (greedy). Rute tanpa truk = kap 0.
    """
    pesanan = {o["id"]: o for o in data["pesanan"]}
    cadangan = {b["id"]: b for b in data["cadangan"]}
    muat_per_rute: dict[int, float] = {}
    for a in hasil["alokasi"]:
        o = pesanan.get(a.get("pesanan_id"))
        if o and o["metode"] == "dikirim":
            muat_per_rute[o["rute_id"]] = muat_per_rute.get(o["rute_id"], 0) + a["jumlah_kg"]
        b = cadangan.get(a.get("pembeli_cadangan_id"))
        if b:
            muat_per_rute[b["rute_id"]] = muat_per_rute.get(b["rute_id"], 0) + a["jumlah_kg"]
    # truk terbesar dulu, dialokasiin ke rute dengan muat terbesar (greedy)
    truk_urut = sorted(data["truk"], key=lambda t: -t["kapasitas_kg"])
    rute_urut = sorted(muat_per_rute.items(), key=lambda kv: -kv[1])
    kap_per_rute: dict[int, float] = {}
    for r, _kg in rute_urut:
        if truk_urut:
            kap_per_rute[r] = truk_urut.pop(0)["kapasitas_kg"]
        else:
            kap_per_rute[r] = 0          # truk abis → rute ini ga keangkat
    out = []
    for r, kg in rute_urut:
        kap = kap_per_rute.get(r, 0)
        if kg > kap:
            out.append({"rute_id": r, "muat_kg": kg, "kapasitas_tersedia_kg": kap,
                        "kurang_kg": kg - kap})
    return out


def solve_dari_db(tanggal: str, alpha: int = 0, beta: int = 5000) -> dict:
    return solve(ambil_data(tanggal), alpha=alpha, beta=beta)
