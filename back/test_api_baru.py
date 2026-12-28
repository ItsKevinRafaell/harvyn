"""HARVYN — test endpoint baru via API: panen, berangkat, diambil.

Self-contained: DB sementara + app in-process (TestClient), jadi nggak butuh
server hidup dan nggak pernah nyentuh harvyn.db asli.
"""
import os
import tempfile


def main():
    os.environ["HARVYN_DB"] = os.path.join(tempfile.mkdtemp(), "uji.db")
    os.environ["HARVYN_ADMIN_PASSWORD"] = "admin123"

    from db import init_db

    init_db()

    from fastapi.testclient import TestClient

    from main import app

    client = TestClient(app)

    def rq(method, path, body=None):
        r = client.request(method, f"/api{path}", json=body, headers=H)
        try:
            return r.json()
        except ValueError:
            return {"raw": r.text, "http": r.status_code}

    r = client.post("/api/login", json={"password": "admin123"})
    H = {"Authorization": "Bearer " + r.json()["token"]}

    # 1. panen valid
    r = rq("POST", "/panen", {"blok_id": 1, "berat_kg": 500})
    assert r["status"] == "valid", r
    # 2. anomaly
    r = rq("POST", "/panen", {"blok_id": 1, "berat_kg": 9000})
    assert r["status"] == "anomaly" and "melebihi" in r["alasan_anomali"], r
    aid = r["id"]
    # 3. periksa terima + koreksi
    r = rq("POST", f"/panen/{aid}/periksa",
           {"keputusan": "terima", "berat_benar": 5000, "alasan": "x"})
    assert r["status"] == "valid", r
    # 4. dobel periksa
    r = rq("POST", f"/panen/{aid}/periksa", {"keputusan": "terima"})
    assert "bukan" in r.get("detail", ""), r
    # 5. tolak tanpa alasan
    r = rq("POST", "/panen", {"blok_id": 1, "berat_kg": 9000})
    aid2 = r["id"]
    r = rq("POST", f"/panen/{aid2}/periksa", {"keputusan": "tolak"})
    assert "alasan" in r.get("detail", ""), r

    # 6. pesanan diambil → validasi → solver → setujui → berangkat
    r = rq("POST", "/pesanan",
           {"pembeli_id": 1, "jenis": "tomat", "jumlah_kg": 200,
            "harga_per_kg": 7000, "tanggal_kirim": "2027-01-10",
            "metode": "diambil"})
    assert r["status"] == "validated", r
    r = rq("POST", "/rekomendasi?tanggal=2027-01-10")
    assert r.get("status") == "ok", r
    rek_id = r["rekomendasi_id"]  # POST /pesanan udah bikin draf tgl hari ini
    r = rq("POST", f"/rekomendasi/{rek_id}/setujui")
    assert r.get("status") == "issued", r
    sj_id = r["id"] if "id" in r else rq("GET", "/surat-jalan")[-1]["id"]
    sj = rq("GET", f"/surat-jalan/{sj_id}")
    det = {d["id"]: d["berat_muat_kg"] for d in sj["detail"]}
    # 7. berangkat + timbang
    r = rq("POST", f"/surat-jalan/{sj_id}/berangkat", {"timbang": det})
    assert r["status"] == "dispatched", r
    # 8. dobel berangkat
    r = rq("POST", f"/surat-jalan/{sj_id}/berangkat", {"timbang": det})
    assert "bukan issued" in r.get("detail", ""), r
    # 9. dobel diambil
    r = rq("POST", "/pesanan/1/diambil", {})
    assert "ga bisa" in r.get("detail", ""), r
    # 10. diambil untuk pesanan dikirim
    r = rq("POST", "/pesanan", {"pembeli_id": 1, "jenis": "tomat",
                                "jumlah_kg": 100, "harga_per_kg": 7000,
                                "tanggal_kirim": "2027-01-11"})
    r = rq("POST", "/pesanan/2/diambil", {})
    assert "bukan diambil" in r.get("detail", ""), r

    # 11. cuaca: nilai salah → 422/409, 'hujan' → ok, balik 'normal'
    r = rq("POST", "/parameter", {"nama": "cuaca_hari_ini", "nilai_baru": "gera", "alasan": "x"})
    assert "cuaca" in r.get("detail", "").lower(), r
    r = rq("POST", "/parameter", {"nama": "cuaca_hari_ini", "nilai_baru": "hujan", "alasan": "x"})
    assert r.get("nilai_baru") == "hujan", r
    r = rq("GET", "/parameter/cuaca_hari_ini")
    assert r["nilai"] == "hujan", r
    r = rq("POST", "/parameter", {"nama": "cuaca_hari_ini", "nilai_baru": "normal", "alasan": "x"})
    assert r.get("nilai_baru") == "normal", r

    # 12. solver sadar cuaca: hujan → keuntungan turun, normal → balik
    r = rq("POST", "/rekomendasi?tanggal=2027-01-10")
    rek_normal = r["keuntungan"]
    rq("POST", "/parameter", {"nama": "cuaca_hari_ini", "nilai_baru": "hujan", "alasan": "x"})
    r = rq("POST", "/rekomendasi?tanggal=2027-01-10")
    assert r["keuntungan"] < rek_normal, (rek_normal, r["keuntungan"])
    rq("POST", "/parameter", {"nama": "cuaca_hari_ini", "nilai_baru": "normal", "alasan": "x"})

    # 13. ubah + batal pesanan
    r = rq("PATCH", "/pesanan/2", {"jumlah_kg": 150})
    assert r.get("status") == "validated", r
    r = rq("POST", "/pesanan/2/batal", {"alasan": "uji"})
    assert r.get("status") == "cancelled", r
    r = rq("POST", "/pesanan/2/batal", {"alasan": "uji"})
    assert "ga bisa" in r.get("detail", ""), r

    # 14. revisi + batal draf rekomendasi. Semua pesanan udah dibatal → solver
    # ga_cukup_data (409), jadi bikin pesanan baru dulu supaya ada draf.
    r = rq("POST", "/pesanan", {"pembeli_id": 1, "jenis": "tomat",
                                "jumlah_kg": 120, "harga_per_kg": 7000,
                                "tanggal_kirim": "2027-01-11", "metode": "diambil"})
    assert r.get("status") == "validated", r
    daftar = [x for x in rq("GET", "/rekomendasi") if x["status"] == "draft"]
    assert daftar, "ga ada draf setelah pesanan baru"
    rek_id = daftar[0]["id"]
    r = rq("GET", f"/rekomendasi/{rek_id}")
    alokasi = [{"panen_id": d["panen_id"], "pesanan_id": d["pesanan_id"],
                "pembeli_cadangan_id": d["pembeli_cadangan_id"],
                "jumlah_kg": d["jumlah_kg"]} for d in r["detail"]]
    r = rq("POST", f"/rekomendasi/{rek_id}/revisi",
           {"alokasi_baru": alokasi, "alasan": "uji revisi"})
    assert r.get("status") == "revised", r
    r = rq("POST", f"/rekomendasi/{rek_id}/batal", {"alasan": "uji batal"})
    assert r.get("status") == "cancelled", r
    r = rq("POST", f"/rekomendasi/{rek_id}/batal", {"alasan": "uji dobel"})
    assert "bisa dibatalin" in r.get("detail", ""), r

    # 15. sewa truk → master + rekomendasi baru
    r = rq("POST", f"/rekomendasi/{rek_id}/sewa-truk",
           {"kode": "SEWA-1", "kapasitas_kg": 800, "biaya_per_trip": 200000})
    assert "truk_id" in r and r["rekomendasi"]["status"] == "ok", r

    # 16. tutup hari + guard: dobel tutup & ubah setelah ditutup ditolak
    r = rq("POST", "/rekap/2027-01-10/tutup")
    assert r.get("status") == "ditutup", r
    r = rq("POST", "/rekap/2027-01-10/tutup")
    assert "sudah ditutup" in r.get("detail", ""), r
    r = rq("POST", "/rekap/2027-01-10/bandingkan")
    assert "sudah ditutup" in r.get("detail", ""), r
    r = rq("POST", "/realisasi", {"pesanan_id": 1, "kg_dikirim": 100,
                                  "kg_diterima": 90, "harga_final_per_kg": 7000})
    assert "sudah ditutup" in r.get("detail", ""), r
    r = rq("GET", "/rekap/2027-01-10")
    assert r["rekap"]["status"] == "ditutup", r

    # 17. audit log terisi
    r = rq("GET", "/audit?limit=50")
    aksi = {a["aksi"] for a in r}
    assert {"ubah_parameter", "batal_pesanan", "revisi_rekomendasi",
            "batal_rekomendasi", "sewa_truk"} <= aksi, aksi

    print("test_api_baru OK: panen + berangkat + diambil + cuaca(422/ok/baca) + "
          "solver-cuaca + ubah/batal pesanan + revisi/batal draf + sewa-truk + "
          "tutup-hari + audit")


if __name__ == "__main__":
    main()
