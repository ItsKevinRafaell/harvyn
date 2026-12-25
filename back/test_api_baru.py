"""HARVYN — test endpoint baru via API: panen, berangkat, diambil.

Jalanin dgn server hidup di :8000. Bikin DB fresh sendiri (seed standard).
"""
import json
import os
import subprocess
import sys

BASE = "http://localhost:8000/api"


def req(method: str, path: str, body=None, token=None):
    cmd = ["curl", "-s", "-X", method, f"{BASE}{path}", "--max-time", "10"]
    if token:
        cmd += ["-H", "Authorization: Bearer " + token]
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"raw": out, "err": "empty/invalid response"}


def main():
    # fresh DB + server (kill dulu biar ga dobel)
    os.system("pgrep -f 'uvicorn main:app' | xargs -r kill -9")
    import time
    time.sleep(1)
    for f in ("harvyn.db", "harvyn.db-wal", "harvyn.db-shm"):
        if os.path.exists(f):
            os.remove(f)
    from db import init_db
    init_db()
    print("DB fresh. (Jalanin manual: restart server dulu, lalu test ini)")
    tok = req("POST", "/login", {"password": "admin123"})["token"]

    # 1. panen valid
    r = req("POST", "/panen", {"blok_id": 1, "berat_kg": 500}, tok)
    assert r["status"] == "valid", r
    # 2. anomaly
    r = req("POST", "/panen", {"blok_id": 1, "berat_kg": 9000}, tok)
    assert r["status"] == "anomaly" and "melebihi" in r["alasan_anomali"], r
    aid = r["id"]
    # 3. periksa terima + koreksi
    r = req("POST", f"/panen/{aid}/periksa",
            {"keputusan": "terima", "berat_benar": 5000, "alasan": "x"}, tok)
    assert r["status"] == "valid", r
    # 4. dobel periksa
    r = req("POST", f"/panen/{aid}/periksa", {"keputusan": "terima"}, tok)
    assert "bukan" in r.get("detail", ""), r
    # 5. tolak tanpa alasan
    r = req("POST", "/panen", {"blok_id": 1, "berat_kg": 9000}, tok)
    aid2 = r["id"]
    r = req("POST", f"/panen/{aid2}/periksa", {"keputusan": "tolak"}, tok)
    assert "alasan" in r.get("detail", ""), r

    # 6. pesanan diambil → validasi → solver → setujui → berangkat
    r = req("POST", "/pesanan",
            {"pembeli_id": 1, "jenis": "tomat", "jumlah_kg": 200,
             "harga_per_kg": 7000, "tanggal_kirim": "2027-01-10",
             "metode": "diambil"}, tok)
    assert r["status"] == "validated", r
    r = req("POST", "/rekomendasi?tanggal=2027-01-10", None, tok)
    assert r.get("status") in ("ok", "draft", "ga_cukup_data"), r
    r = req("POST", "/rekomendasi/1/setujui", None, tok)
    assert r.get("status") == "issued", r
    sj = req("GET", "/surat-jalan/1", None, tok)
    det = {d["id"]: d["berat_muat_kg"] for d in sj["detail"]}
    # 7. berangkat + timbang
    r = req("POST", "/surat-jalan/1/berangkat", {"timbang": det}, tok)
    assert r["status"] == "dispatched", r
    # 8. dobel berangkat
    r = req("POST", "/surat-jalan/1/berangkat", {"timbang": det}, tok)
    assert "bukan issued" in r.get("detail", ""), r
    # 9. dobel diambil
    r = req("POST", "/pesanan/1/diambil", {}, tok)
    assert "ga bisa" in r.get("detail", ""), r
    # 10. diambil untuk pesanan dikirim
    r = req("POST", "/pesanan", {"pembeli_id": 1, "jenis": "tomat",
                                 "jumlah_kg": 100, "harga_per_kg": 7000,
                                 "tanggal_kirim": "2027-01-11"}, tok)
    r = req("POST", "/pesanan/2/diambil", {}, tok)
    assert "bukan diambil" in r.get("detail", ""), r

    print("test_api_baru OK: panen(valid/anomaly/periksa/dobel) + "
          "berangkat(timbang/dispatched) + diambil(guard metode & status)")


if __name__ == "__main__":
    main()
