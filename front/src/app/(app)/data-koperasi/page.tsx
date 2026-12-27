"use client";

import { useCallback, useEffect, useState } from "react";
import { api, rupiah } from "@/lib/api";
import { Card, Pill, PageHeader, Btn } from "@/components/harvyn";

type Petani = { id: number; nama: string; no_wa: string; aktif: number };
type Blok = {
  id: number; kode: string; kapasitas_kg: number; tanggal_tanam: string | null;
  status: string; petani: string | null; varietas: string | null; rute: string | null;
};
type Pembeli = { id: number; nama: string; kanal: string; harga_acuan_per_kg: number; is_cadangan: number; kapasitas_harian_kg: number | null; rute: string | null };
type Truk = { id: number; kode: string; kapasitas_kg: number; kepemilikan: string; biaya_per_trip: number; aktif: number };
type Rute = { id: number; nama: string; jarak_km: number };
type Param = { id: number; harga_beli_per_kg: number; biaya_packing_per_kg: number; susut_normal_pct: number; susut_hujan_pct: number; cuaca_hari_ini: string };
type Master = { blok: Blok[]; petani: Petani[]; pembeli: Pembeli[]; truk: Truk[]; rute: Rute[]; parameter: Param[]; varietas: { id: number; nama: string }[] };

const STATUS_BLOK = ["baru_tanam", "produksi", "panen", "istirahat"];

export default function DataKoperasiPage() {
  const [m, setM] = useState<Master | null>(null);
  const [q, setQ] = useState("");
  const [tab, setTab] = useState("blok");
  const [err, setErr] = useState("");
  const [toast, setToast] = useState("");
  const [modal, setModal] = useState<null | { tabel: string; row?: Record<string, unknown> }>(null);
  const [f, setF] = useState<Record<string, string>>({});

  const load = useCallback(() => {
    api<Master>("/master").then(setM).catch((e) => setErr(e.message));
  }, []);
  useEffect(load, [load]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 2500);
    return () => clearTimeout(t);
  }, [toast]);

  if (!m) return <div className="p-8 text-[16px] text-[#4b5563]">{err || "Memuat data koperasi..."}</div>;

  const cocok = (s: string) => s.toLowerCase().includes(q.toLowerCase());
  const blokTampil = m.blok.filter((b) => cocok(`${b.kode} ${b.petani ?? ""} ${b.rute ?? ""} ${b.varietas ?? ""}`));
  const pembeliTampil = m.pembeli.filter((b) => cocok(`${b.nama} ${b.kanal} ${b.rute ?? ""}`));
  const trukTampil = m.truk.filter((t) => cocok(t.kode));
  const petaniTampil = m.petani.filter((p) => cocok(`${p.nama} ${p.no_wa}`));

  function buka(tabel: string, row?: Record<string, unknown>) {
    setModal({ tabel, row });
    setF(row ? Object.fromEntries(Object.entries(row).map(([k, v]) => [k, v == null ? "" : String(v)])) : {});
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault();
    if (!modal) return;
    setErr("");
    try {
      const id = modal.row?.id;
      if (modal.tabel === "parameter") {
        // parameter bukan master: satu nama = satu POST /parameter
        const angka: [string, string][] = [["harga_beli_per_kg", "harga_beli_per_kg"], ["biaya_packing_per_kg", "biaya_packing_per_kg"], ["susut_normal_pct", "susut_normal_pct"], ["susut_hujan_pct", "susut_hujan_pct"]];
        for (const [k] of angka) {
          if (f[k] !== "" && f[k] != null) {
            await api("/parameter", { method: "POST", body: JSON.stringify({ nama: k, nilai_baru: Number(f[k]), alasan: "diubah admin" }) });
          }
        }
      } else {
        const body: Record<string, string | number> = Object.fromEntries(
          Object.entries(f).filter(([k, v]) => !["id", "petani", "varietas", "rute", "nama_petani"].includes(k) && v !== "")
        );
        // cast angka
        for (const k of ["kapasitas_kg", "kapasitas_harian_kg", "harga_acuan_per_kg", "biaya_per_trip", "jarak_km", "petani_id", "varietas_id", "rute_id", "is_cadangan", "aktif"]) {
          if (k in body) body[k] = Number(body[k]);
        }
        if (id) {
          await api(`/master/${modal.tabel}/${id}`, { method: "PATCH", body: JSON.stringify({ data: body }) });
        } else {
          await api(`/master/${modal.tabel}`, { method: "POST", body: JSON.stringify({ data: body }) });
        }
      }
      setModal(null);
      setToast("Data tersimpan");
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  async function setCuaca(v: string) {
    setErr("");
    try {
      await api("/parameter", {
        method: "POST",
        body: JSON.stringify({ nama: "cuaca_hari_ini", nilai_baru: v, alasan: "diubah admin" }),
      });
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  return (
    <div className="relative min-h-screen bg-white px-6 py-7">
      <PageHeader
        title="Data Koperasi & Pengaturan"
        subtitle="Isi daftar kebun, petani, truk, rute, dan patokan biaya cukup sekali di awal."
        right={
          <div className="flex items-center gap-3">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Cari kebun, petani, atau rute..."
              className="h-11 w-[292px] rounded-full border border-[#d5e2d3] px-4 text-[16px]"
            />
            <select className="h-11 w-[228px] rounded-xl border border-[#d5e2d3] bg-white px-3 text-[16px]">
              <option>Koperasi Tani Makmur</option>
            </select>
          </div>
        }
      />

      {err && <p className="mt-3 rounded-lg bg-[#fee2e2] px-4 py-2 text-[14px] text-[#991b1b]">{err}</p>}

      <div className="mt-4 flex gap-2">
        {[["blok", "Kebun & Petani"], ["pembeli", "Pembeli & Cadangan"], ["truk", "Truk & Rute"], ["parameter", "Biaya, Harga & Susut"], ["petani", "Umur Panen"]].map(([k, l]) => (
          <button
            key={k}
            onClick={() => setTab(k)}
            className={
              "h-11 rounded-full px-4 text-[16px] font-semibold " +
              (tab === k ? "bg-[#367d0c] text-white" : "border border-[#d5e2d3] bg-white")
            }
          >
            {l}
          </button>
        ))}
      </div>

      {tab === "blok" && (
        <Card className="mt-4 overflow-hidden">
          <div className="flex h-[72px] items-center gap-3 px-5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/2461f7bdeaad0b50.svg" alt="" className="size-9" />
            <p className="flex-1 text-[26px] font-bold leading-[34px] tracking-[-0.5px]">Daftar Kebun &amp; Petani Terdaftar</p>
            <Btn variant="outline" onClick={() => buka("blok")}>Tambah Kebun</Btn>
            <Btn onClick={() => buka("petani")}>
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M12 5v14M5 12h14" /></svg>
              Daftarkan Petani
            </Btn>
          </div>
          <table className="w-full text-left">
            <thead>
              <tr className="bg-[#e7f3e2] text-[14px] leading-[20px] text-[#164121]">
                <th className="h-14 px-4 font-semibold">Kode Kebun</th>
                <th className="h-14 px-4 font-semibold">Varietas</th>
                <th className="h-14 px-4 font-semibold">Kapasitas</th>
                <th className="h-14 px-4 font-semibold">Tanggal Tanam</th>
                <th className="h-14 px-4 font-semibold">Rute Jemput</th>
                <th className="h-14 px-4 font-semibold">Petani (No. WhatsApp)</th>
                <th className="h-14 px-4 font-semibold">Status</th>
                <th className="h-14 px-4 font-semibold">Aksi</th>
              </tr>
            </thead>
            <tbody>
              {blokTampil.map((b) => (
                <tr key={b.id} className="border-t border-[#e2ece0] text-[16px] leading-[22px]">
                  <td className="h-20 px-4 font-semibold">{b.kode}</td>
                  <td className="h-20 px-4">{b.varietas ?? "-"}</td>
                  <td className="h-20 px-4">{b.kapasitas_kg} kg</td>
                  <td className="h-20 px-4">{b.tanggal_tanam ?? "-"}</td>
                  <td className="h-20 px-4">{b.rute ?? "-"}</td>
                  <td className="h-20 px-4">
                    <p className="font-semibold">{b.petani ?? "-"}</p>
                    <p className="text-[14px] text-[#4b5563]">
                      {m.petani.find((p) => p.nama === b.petani)?.no_wa ?? ""}
                    </p>
                  </td>
                  <td className="h-20 px-4">
                    <Pill label={b.status === "panen" ? "Aktif" : b.status} tone="success" />
                  </td>
                  <td className="h-20 px-4">
                    <Btn variant="outline" className="h-10 w-[112px] px-0" onClick={() => buka("blok", b as unknown as Record<string, unknown>)}>
                      Ubah
                    </Btn>
                  </td>
                </tr>
              ))}
              {blokTampil.length === 0 && (
                <tr><td colSpan={8} className="py-8 text-center text-[#4b5563]">Nggak ada kebun yang cocok.</td></tr>
              )}
            </tbody>
          </table>
        </Card>
      )}

      {tab === "pembeli" && (
        <Card className="mt-4 overflow-hidden">
          <div className="flex h-[72px] items-center px-5">
            <p className="flex-1 text-[26px] font-bold leading-[34px]">Daftar Pembeli</p>
            <Btn onClick={() => buka("pembeli")}>+ Tambah Pembeli</Btn>
          </div>
          <table className="w-full text-left">
            <thead>
              <tr className="bg-[#e7f3e2] text-[14px] text-[#164121]">
                <th className="h-14 px-4 font-semibold">Nama</th>
                <th className="h-14 px-4 font-semibold">Kanal</th>
                <th className="h-14 px-4 font-semibold">Harga Acuan</th>
                <th className="h-14 px-4 font-semibold">Cadangan</th>
                <th className="h-14 px-4 font-semibold">Kapasitas Harian</th>
                <th className="h-14 px-4 font-semibold">Rute</th>
                <th className="h-14 px-4 font-semibold">Aksi</th>
              </tr>
            </thead>
            <tbody>
              {pembeliTampil.map((p) => (
                <tr key={p.id} className="border-t border-[#e2ece0] text-[16px]">
                  <td className="h-20 px-4 font-semibold">{p.nama}</td>
                  <td className="h-20 px-4">{p.kanal}</td>
                  <td className="h-20 px-4">{rupiah(p.harga_acuan_per_kg)}</td>
                  <td className="h-20 px-4">{p.is_cadangan ? "Ya" : "Tidak"}</td>
                  <td className="h-20 px-4">{p.kapasitas_harian_kg ?? "-"}</td>
                  <td className="h-20 px-4">{p.rute ?? "-"}</td>
                  <td className="h-20 px-4">
                    <Btn variant="outline" className="h-10 w-[112px] px-0" onClick={() => buka("pembeli", p as unknown as Record<string, unknown>)}>Ubah</Btn>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {tab === "truk" && (
        <div className="mt-4 flex flex-col gap-4">
          <Card className="overflow-hidden">
            <div className="flex h-[72px] items-center px-5">
              <p className="flex-1 text-[26px] font-bold leading-[34px]">Daftar Truk</p>
              <Btn onClick={() => buka("truk")}>+ Tambah Truk</Btn>
            </div>
            <table className="w-full text-left">
              <thead>
                <tr className="bg-[#e7f3e2] text-[14px] text-[#164121]">
                  <th className="h-14 px-4 font-semibold">Kode</th>
                  <th className="h-14 px-4 font-semibold">Kapasitas</th>
                  <th className="h-14 px-4 font-semibold">Kepemilikan</th>
                  <th className="h-14 px-4 font-semibold">Biaya /trip</th>
                  <th className="h-14 px-4 font-semibold">Aktif</th>
                  <th className="h-14 px-4 font-semibold">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {trukTampil.map((t) => (
                  <tr key={t.id} className="border-t border-[#e2ece0] text-[16px]">
                    <td className="h-[72px] px-4 font-semibold">{t.kode}</td>
                    <td className="h-[72px] px-4">{t.kapasitas_kg} kg</td>
                    <td className="h-[72px] px-4">{t.kepemilikan}</td>
                    <td className="h-[72px] px-4">{rupiah(t.biaya_per_trip)}</td>
                    <td className="h-[72px] px-4">{t.aktif ? "Ya" : "Tidak"}</td>
                    <td className="h-[72px] px-4">
                      <Btn variant="outline" className="h-10 w-[112px] px-0" onClick={() => buka("truk", t as unknown as Record<string, unknown>)}>Ubah</Btn>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card className="overflow-hidden">
            <div className="flex h-[72px] items-center px-5">
              <p className="flex-1 text-[26px] font-bold leading-[34px]">Daftar Rute</p>
              <Btn onClick={() => buka("rute")}>+ Tambah Rute</Btn>
            </div>
            <table className="w-full text-left">
              <thead>
                <tr className="bg-[#e7f3e2] text-[14px] text-[#164121]">
                  <th className="h-14 px-4 font-semibold">Nama Rute</th>
                  <th className="h-14 px-4 font-semibold">Jarak</th>
                  <th className="h-14 px-4 font-semibold">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {m.rute.map((r) => (
                  <tr key={r.id} className="border-t border-[#e2ece0] text-[16px]">
                    <td className="h-[72px] px-4 font-semibold">{r.nama}</td>
                    <td className="h-[72px] px-4">{r.jarak_km} km</td>
                    <td className="h-[72px] px-4">
                      <Btn variant="outline" className="h-10 w-[112px] px-0" onClick={() => buka("rute", r as unknown as Record<string, unknown>)}>Ubah</Btn>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}

      {tab === "petani" && (
        <Card className="mt-4 overflow-hidden">
          <div className="flex h-[72px] items-center px-5">
            <p className="flex-1 text-[26px] font-bold leading-[34px]">Umur Panen per Kebun</p>
            <Btn onClick={() => buka("petani")}>
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M12 5v14M5 12h14" /></svg>
              Daftarkan Petani
            </Btn>
          </div>
          <table className="w-full text-left">
            <thead>
              <tr className="bg-[#e7f3e2] text-[14px] text-[#164121]">
                <th className="h-14 px-4 font-semibold">Kode Kebun</th>
                <th className="h-14 px-4 font-semibold">Petani</th>
                <th className="h-14 px-4 font-semibold">Tanggal Tanam</th>
                <th className="h-14 px-4 font-semibold">Umur (hari)</th>
              </tr>
            </thead>
            <tbody>
              {blokTampil.map((b) => {
                const umur = b.tanggal_tanam ? Math.floor((Date.now() - new Date(b.tanggal_tanam + "T00:00:00").getTime()) / 86400000) : null;
                return (
                  <tr key={b.id} className="border-t border-[#e2ece0] text-[16px]">
                    <td className="h-[72px] px-4 font-semibold">{b.kode}</td>
                    <td className="h-[72px] px-4">{b.petani ?? "-"}</td>
                    <td className="h-[72px] px-4">{b.tanggal_tanam ?? "-"}</td>
                    <td className="h-[72px] px-4">{umur != null ? `${umur} hari` : "-"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}

      {tab === "parameter" && m.parameter[0] && (
        <Card className="mt-4 flex flex-col gap-4 p-5">
          <div className="flex items-center">
            <p className="flex-1 text-[26px] font-bold leading-[34px]">Parameter Koperasi</p>
            <Btn variant="outline" onClick={() => buka("parameter", m.parameter[0] as unknown as Record<string, unknown>)}>Ubah Parameter</Btn>
          </div>
          <div className="grid grid-cols-3 gap-4 text-[16px]">
            <Info label="Harga beli /kg" value={rupiah(m.parameter[0].harga_beli_per_kg)} />
            <Info label="Biaya packing /kg" value={rupiah(m.parameter[0].biaya_packing_per_kg)} />
            <Info label="Susut normal" value={`${(m.parameter[0].susut_normal_pct * 100).toFixed(0)}%`} />
            <Info label="Susut hujan" value={`${(m.parameter[0].susut_hujan_pct * 100).toFixed(0)}%`} />
          </div>
          <div className="flex items-center gap-3">
            <p className="text-[16px] font-semibold">Cuaca hari ini:</p>
            <button
              onClick={() => setCuaca("normal")}
              className={"h-10 rounded-full px-4 text-[14px] font-semibold " + (m.parameter[0].cuaca_hari_ini === "normal" ? "bg-[#367d0c] text-white" : "border border-[#d5e2d3]")}
            >
              Normal
            </button>
            <button
              onClick={() => setCuaca("hujan")}
              className={"h-10 rounded-full px-4 text-[14px] font-semibold " + (m.parameter[0].cuaca_hari_ini === "hujan" ? "bg-[#367d0c] text-white" : "border border-[#d5e2d3]")}
            >
              Hujan
            </button>
          </div>
        </Card>
      )}

      {/* Modal tambah/ubah */}
      {modal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/40" onClick={() => setModal(null)}>
          <Card className="flex max-h-[85vh] w-[520px] flex-col gap-4 overflow-auto p-5" onClick={(e) => e.stopPropagation()}>
            <p className="text-[20px] font-bold leading-[28px]">
              {modal.row ? `Ubah ${modal.tabel}` : `Tambah ${modal.tabel}`}
            </p>
            <form onSubmit={simpan} className="flex flex-col gap-3">
              {modalFieldList(modal.tabel).map(([k, label, type]) => (
                <label key={k} className="flex flex-col gap-1 text-[14px]">
                  {label}
                  {type === "select" && k === "status" ? (
                    <select value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                      {STATUS_BLOK.map((s) => <option key={s} value={s}>{s}</option>)}
                    </select>
                  ) : type === "select" && k === "petani_id" ? (
                    <select value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                      <option value="">— pilih petani —</option>
                      {m.petani.map((p) => <option key={p.id} value={p.id}>{p.nama} ({p.no_wa})</option>)}
                    </select>
                  ) : type === "select" && k === "varietas_id" ? (
                    <select value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                      <option value="">— pilih varietas —</option>
                      {m.varietas.map((v) => <option key={v.id} value={v.id}>{v.nama}</option>)}
                    </select>
                  ) : type === "select" && k === "rute_id" ? (
                    <select value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                      <option value="">— pilih rute —</option>
                      {m.rute.map((r) => <option key={r.id} value={r.id}>{r.nama}</option>)}
                    </select>
                  ) : (
                    <input
                      type={type === "number" ? "number" : type === "date" ? "date" : "text"}
                      step={type === "number" ? "any" : undefined}
                      value={f[k] ?? ""}
                      onChange={(e) => setF({ ...f, [k]: e.target.value })}
                      className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]"
                    />
                  )}
                </label>
              ))}
              <div className="flex justify-end gap-2">
                <Btn variant="outline" onClick={() => setModal(null)}>Batal</Btn>
                <Btn type="submit">Simpan</Btn>
              </div>
            </form>
          </Card>
        </div>
      )}

      {toast && (
        <div className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-xl bg-[#111827] px-5 py-3 text-[16px] text-white shadow-lg">
          {toast}
        </div>
      )}
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-xl bg-[#e7f3e2] p-4">
      <span className="text-[14px] text-[#4b5563]">{label}</span>
      <span className="text-[18px] font-semibold">{value}</span>
    </div>
  );
}

/* Field per tabel: [nama kolom, label, tipe] */
function modalFieldList(tabel: string): [string, string, string][] {
  if (tabel === "petani") return [["nama", "Nama", "text"], ["no_wa", "No. WhatsApp", "text"], ["aktif", "Aktif (1/0)", "number"]];
  if (tabel === "blok") return [
    ["kode", "Kode kebun", "text"], ["varietas_id", "Varietas", "select"], ["petani_id", "Petani", "select"],
    ["rute_id", "Rute jemput", "select"], ["kapasitas_kg", "Kapasitas (kg)", "number"],
    ["tanggal_tanam", "Tanggal tanam", "date"], ["status", "Status", "select"],
  ];
  if (tabel === "pembeli") return [
    ["nama", "Nama", "text"], ["kanal", "Kanal", "text"], ["no_wa", "No. WA", "text"],
    ["harga_acuan_per_kg", "Harga acuan /kg", "number"], ["is_cadangan", "Pembeli cadangan (1/0)", "number"],
    ["kapasitas_harian_kg", "Kapasitas harian (kg)", "number"], ["rute_id", "Rute", "select"],
  ];
  if (tabel === "truk") return [
    ["kode", "Kode", "text"], ["kapasitas_kg", "Kapasitas (kg)", "number"],
    ["kepemilikan", "Kepemilikan", "text"], ["biaya_per_trip", "Biaya /trip", "number"], ["aktif", "Aktif (1/0)", "number"],
  ];
  if (tabel === "rute") return [["nama", "Nama rute", "text"], ["jarak_km", "Jarak (km)", "number"]];
  if (tabel === "parameter") return [
    ["harga_beli_per_kg", "Harga beli /kg", "number"], ["biaya_packing_per_kg", "Biaya packing /kg", "number"],
    ["susut_normal_pct", "Susut normal (0.05 = 5%)", "number"], ["susut_hujan_pct", "Susut hujan (0.08 = 8%)", "number"],
  ];
  return [];
}
