"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, Pill, Btn } from "@/components/harvyn";
import { Lonceng } from "@/components/lonceng";

type Panen = {
  id: number; tanggal_panen: string; berat_kg: number; qty_sisa_kg: number;
  kematangan_hari: number | null; kondisi: string | null; status: string;
  alasan_anomali: string | null; blok: string; kapasitas_kg: number; petani: string | null;
  wa?: boolean; // laporan WhatsApp yang belum menjadi lot, diputuskan lewat /b/laporan
};
type LaporanWa = {
  id: number; tanggal_panen: string; berat_kg: number | null; kematangan_hari: number | null; kondisi: string | null;
  alasan: string | null; blok_kode: string | null; petani: string;
};
type Blok = { id: number; kode: string; kapasitas_kg: number; petani: string | null };

const L = ({ children, size = 24 }: { children: React.ReactNode; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);
const SearchIcon = () => <L><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></L>;
const PlusIcon = () => <L><path d="M12 5v14M5 12h14" /></L>;

export default function PanenPage() {
  const [rows, setRows] = useState<Panen[]>([]);
  const [blok, setBlok] = useState<Blok[]>([]);
  const [q, setQ] = useState("");
  const [tab, setTab] = useState("semua");
  const [err, setErr] = useState("");
  const [pilih, setPilih] = useState<Panen | null>(null);
  const [beratBenar, setBeratBenar] = useState("");
  const [kondisi, setKondisi] = useState("");
  const [alasan, setAlasan] = useState("");
  const [form, setForm] = useState({ blok_id: "1", berat: "", kematangan: "" });
  const [manual, setManual] = useState(false);

  const load = useCallback(() => {
    Promise.all([api<Panen[]>("/panen"), api<LaporanWa[]>("/b/laporan")])
      .then(([lot, wa]) => setRows([
        ...wa.map((l) => ({ ...l, wa: true, berat_kg: l.berat_kg ?? 0, qty_sisa_kg: l.berat_kg ?? 0, status: "anomaly", alasan_anomali: l.alasan, blok: l.blok_kode ?? "?", kapasitas_kg: 0 })),
        ...lot,
      ]))
      .catch((e) => setErr(e.message));
    api<{ blok: Blok[] }>("/master").then((m) => setBlok(m.blok)).catch(() => {});
  }, []);
  useEffect(load, [load]);

  const hitung = (s: string) => rows.filter((p) => p.status === s).length;
  const tampil = rows.filter((p) => {
    const cocok = (p.blok + " " + (p.petani ?? "")).toLowerCase().includes(q.toLowerCase());
    if (tab === "semua") return cocok;
    if (tab === "siap") return cocok && p.status === "valid" && p.qty_sisa_kg > 0;
    if (tab === "cek") return cocok && (p.status === "anomaly" || p.status === "pending");
    if (tab === "habis") return cocok && p.qty_sisa_kg <= 0;
    if (tab === "lewat") return cocok && (p.kematangan_hari ?? 0) > 30;
    return cocok;
  });
  const siap = rows.filter((p) => p.status === "valid" && p.qty_sisa_kg > 0).length;

  async function catat(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      await api("/panen", {
        method: "POST",
        body: JSON.stringify({
          blok_id: Number(form.blok_id),
          berat_kg: Number(form.berat),
          kematangan_hari: form.kematangan ? Number(form.kematangan) : null,
        }),
      });
      setForm({ ...form, berat: "", kematangan: "" });
      setManual(false);
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  async function periksa(p: Panen, keputusan: "terima" | "tolak") {
    setErr("");
    try {
      const berat = beratBenar ? Number(beratBenar) : undefined;
      if (p.wa) await api(`/b/laporan/${p.id}/${keputusan === "terima" ? "loloskan" : "tolak"}`, {
        method: "POST",
        body: JSON.stringify(keputusan === "terima"
          ? { alasan: alasan || "diperiksa admin", koreksi: { berat_kg: berat, kondisi: kondisi || undefined } }
          : { alasan: alasan || "laporan tidak sesuai" }),
      });
      else await api(`/panen/${p.id}/periksa`, {
        method: "POST",
        body: JSON.stringify({
          keputusan,
          berat_benar: beratBenar ? Number(beratBenar) : undefined,
          kondisi: kondisi || undefined,
          alasan: alasan || (keputusan === "tolak" ? "laporan tidak sesuai" : ""),
        }),
      });
      setPilih(null);
      setBeratBenar("");
      setAlasan("");
      setKondisi("");
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  async function balasWa(p: Panen) {
    setErr("");
    if (!p.wa) return setErr("Laporan ini tidak dikirim lewat WhatsApp, jadi tidak bisa dibalas dari sini.");
    const teks = window.prompt(`Pesan untuk ${p.petani ?? "petani"}:`)?.trim();
    if (!teks) return;
    try {
      await api(`/b/laporan/${p.id}/balas`, { method: "POST", body: JSON.stringify({ teks }) });
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  return (
    <div className="relative min-h-screen bg-white px-6 py-7">
      {/* Background daun di kanan atas */}
      <div className="pointer-events-none absolute right-0 top-0 h-[300px] w-[774px] overflow-hidden opacity-88">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/figma/7b0bd4d522e60a15.png" alt="" className="absolute inset-0 size-full object-cover" />
        <div className="absolute inset-y-0 left-0 w-[57.5%]" style={{ background: "linear-gradient(90deg,#fff 0%,rgba(255,255,255,.94) 23%,rgba(255,255,255,.34) 57%,rgba(255,255,255,0) 100%)" }} />
        <div className="absolute inset-x-0 bottom-0 h-[21.6%] bg-gradient-to-b from-transparent to-white" />
      </div>

      <div className="relative">
        {/* Header */}
        <div className="flex h-[70px] items-center gap-4">
          <div className="flex flex-1 flex-col gap-1">
            <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Stok &amp; Panen</h1>
            <p className="text-[16px] leading-[22px] text-[#4b5563]">Pantau laporan panen dari WhatsApp petani dan periksa laporan yang kurang wajar.</p>
          </div>
          <div className="flex h-11 w-[292px] items-center gap-2 rounded-full border border-[#d5e2d3] bg-white px-4">
            <SearchIcon />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Cari blok atau petani..."
              className="flex-1 bg-transparent text-[16px] outline-none placeholder:text-[#4b5563]"
            />
          </div>
          <button onClick={() => setManual((v) => !v)} className="flex h-11 items-center gap-2 rounded-xl bg-[#367d0c] px-4 text-[16px] font-semibold text-white">
            <PlusIcon /> Catat Panen Manual
          </button>
          <Lonceng />
        </div>
        <div className="mt-4 h-px w-full bg-[#e2ece0]" />

        {err && <p className="mt-3 rounded-lg bg-[#fee2e2] px-4 py-2 text-[14px] text-[#991b1b]">{err}</p>}

        {manual && (
          <Card className="mt-4 p-4">
            <form onSubmit={catat} className="flex items-end gap-3">
              <label className="flex flex-col gap-1 text-[14px]">
                Blok
                <select value={form.blok_id} onChange={(e) => setForm({ ...form, blok_id: e.target.value })} className="h-11 w-44 rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                  {blok.map((b) => <option key={b.id} value={b.id}>{b.kode} — {b.petani}</option>)}
                </select>
              </label>
              <label className="flex flex-col gap-1 text-[14px]">
                Berat (kg)
                <input type="number" min="1" step="0.1" required value={form.berat} onChange={(e) => setForm({ ...form, berat: e.target.value })} className="h-11 w-32 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <label className="flex flex-col gap-1 text-[14px]">
                Kematangan (hari)
                <input type="number" min="0" value={form.kematangan} onChange={(e) => setForm({ ...form, kematangan: e.target.value })} className="h-11 w-32 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <Btn type="submit">Simpan</Btn>
              <Btn variant="outline" onClick={() => setManual(false)}>Batal</Btn>
            </form>
          </Card>
        )}

        {/* Chips */}
        <div className="mt-6 flex flex-wrap items-center gap-2">
          {([
            ["semua", `Semua (${rows.length})`],
            ["siap", `Siap Pakai (${siap})`],
            ["cek", `Perlu Dicek (${hitung("anomaly") + hitung("pending")})`],
            ["habis", `Habis (${rows.filter((p) => p.qty_sisa_kg <= 0).length})`],
            ["lewat", `Lewat Masa Simpan (${rows.filter((p) => (p.kematangan_hari ?? 0) > 30).length})`],
          ] as const).map(([k, l]) => (
            <button
              key={k}
              onClick={() => setTab(k)}
              className={
                "h-11 rounded-full px-4 text-[16px] font-semibold leading-[22px] " +
                (tab === k ? "bg-[#367d0c] text-white" : "border border-[#7a8879] bg-white text-[#111827]")
              }
            >
              {l}
            </button>
          ))}
        </div>

        <div className="mt-6 flex items-start gap-6">
          {/* Tabel laporan panen */}
          <Card className="w-[844px] shrink-0 overflow-hidden">
            <div className="flex h-[60px] items-center gap-2 px-4">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/5adc9f37334ad1a8.svg" alt="" className="size-6" />
              <p className="text-[22px] font-bold leading-[28px]">Daftar Laporan Panen</p>
            </div>
            <table className="w-full table-fixed text-left">
              <thead>
                <tr className="bg-[#e7f3e2] text-[14px] leading-[20px] text-[#111827]">
                  <th className="h-12 w-[218px] px-3 font-semibold">Kebun &amp; Petani</th>
                  <th className="h-12 w-[200px] px-3 font-semibold">Sisa Stok (Bar)</th>
                  <th className="h-12 w-[178px] px-3 font-semibold">Umur &amp;<br />Warna Matang</th>
                  <th className="h-12 w-[100px] text-center font-semibold">Kondisi</th>
                  <th className="h-12 w-[142px] text-center font-semibold">Status</th>
                </tr>
              </thead>
              <tbody>
                {tampil.map((p) => {
                  const pct = p.kapasitas_kg ? Math.min(100, (p.qty_sisa_kg / p.kapasitas_kg) * 100) : 0;
                  return (
                    <tr key={`${p.wa ? "wa" : "lot"}-${p.id}`} className="border-t border-[#e2ece0]">
                      <td className="h-[94px] px-3">
                        <div className="flex items-center gap-3">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src="/figma/7b0bd4d522e60a15.png" alt="" className="size-14 shrink-0 rounded-[8px] object-cover" />
                          <p className="text-[16px] font-semibold leading-[22px]">
                            Blok {p.blok} •<br />{p.petani ?? "-"}
                          </p>
                        </div>
                      </td>
                      <td className="h-[94px] px-3">
                        <p className="text-[16px] font-semibold leading-[22px]">{p.wa ? `${p.berat_kg} kg` : `${p.qty_sisa_kg} / ${p.kapasitas_kg} kg`}</p>
                        <div className="mt-2 h-2 w-[176px] overflow-hidden rounded-full bg-[#d1d5db]">
                          <div className="h-2 rounded-full bg-[#49a010]" style={{ width: `${pct}%` }} />
                        </div>
                      </td>
                      <td className="h-[94px] px-3">
                        <div className="flex items-center gap-2">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={(p.kematangan_hari ?? 0) >= 26 ? "/figma/0a57bd12ec0a4ed3.svg" : "/figma/4f0b5e81265005c6.svg"}
                            alt=""
                            className="size-[10px] shrink-0"
                          />
                          <p className="text-[16px] leading-[22px]">
                            {p.kematangan_hari != null ? `Hari ke-${p.kematangan_hari}` : "-"}
                          </p>
                        </div>
                      </td>
                      <td className="h-[94px] px-3 text-center text-[16px]">{p.kondisi ?? "-"}</td>
                      <td className="h-[94px] px-3 text-center">
                        {p.status === "valid" && p.qty_sisa_kg > 0 && <Pill label="Siap Pakai" tone="success" />}
                        {p.status === "valid" && p.qty_sisa_kg <= 0 && <Pill label="Habis" tone="warning" />}
                        {(p.status === "anomaly" || p.status === "pending") && (
                          <button onClick={() => { setPilih(p); setBeratBenar(String(p.berat_kg)); }}>
                            <Pill label="Perlu Dicek" tone="danger" />
                          </button>
                        )}
                        {p.status === "rejected" && <Pill label="Ditolak" tone="danger" />}
                      </td>
                    </tr>
                  );
                })}
                {tampil.length === 0 && (
                  <tr><td colSpan={5} className="py-8 text-center text-[16px] text-[#4b5563]">Nggak ada laporan panen.</td></tr>
                )}
              </tbody>
            </table>
          </Card>

          {/* Panel hasil pemeriksaan */}
          <div className="flex w-[460px] shrink-0 flex-col gap-4 rounded-[16px] border border-[#d5e2d3] bg-white p-5 shadow-[0_1px_3px_#1118270a,0_4px_14px_#1118271a]">
            <div className="flex items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/9f425f9292be4ef5.svg" alt="" className="size-6" />
              <p className="text-[22px] font-bold leading-[28px]">Hasil Pemeriksaan</p>
            </div>

            {pilih ? (
              <>
                <div className="flex flex-col gap-1">
                  <p className="text-[18px] font-semibold leading-[26px]">
                    {pilih.status === "anomaly" || pilih.status === "pending" ? "Perlu dicek" : "Laporan siap pakai"}
                  </p>
                  <p className="text-[14px] leading-[20px] text-[#4b5563]">
                    Blok {pilih.blok} • {pilih.petani ?? "-"}. {pilih.alasan_anomali ?? "Berat melebihi kapasitas kebun."}
                  </p>
                </div>
                <div className="flex gap-2">
                  <input
                    value={beratBenar}
                    onChange={(e) => setBeratBenar(e.target.value)}
                    type="number"
                    placeholder="Berat Perbaikan (kg)"
                    className="h-11 w-[205px] rounded-xl border border-[#7a8879] bg-white px-3 text-[16px] font-semibold"
                  />
                  <select
                    value={kondisi}
                    onChange={(e) => setKondisi(e.target.value)}
                    className="h-11 w-[205px] rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]"
                  >
                    <option value="">Kondisi tetap</option>
                    <option value="normal">Normal</option>
                    <option value="memar">Memar</option>
                    <option value="kecil">Kecil</option>
                  </select>
                </div>
                <textarea
                  value={alasan}
                  onChange={(e) => setAlasan(e.target.value)}
                  placeholder="Contoh: Panen terlalu banyak, agar sesuai kapasitas..."
                  className="h-[94px] w-full rounded-xl border border-[#7a8879] bg-white p-3 text-[16px]"
                />
                <Btn onClick={() => periksa(pilih, "terima")} className="h-11 w-full">
                  Perbaiki &amp; Simpan
                </Btn>
                <div className="flex gap-2">
                  <Btn variant="outline" className="h-11 flex-1" onClick={() => balasWa(pilih)}>
                    Balas Petani via WA
                  </Btn>
                  <button
                    onClick={() => periksa(pilih, "tolak")}
                    className="h-11 flex-1 rounded-xl border border-[#dc2626] bg-white text-[16px] font-semibold text-[#dc2626]"
                  >
                    Tolak Laporan
                  </button>
                </div>
              </>
            ) : (
              <>
                <div className="flex flex-col gap-1">
                  <p className="text-[18px] font-semibold leading-[26px]">Laporan siap pakai</p>
                  <p className="text-[14px] leading-[20px] text-[#4b5563]">
                    Semua laporan sudah lolos pemeriksaan. Klik status <strong>Perlu Dicek</strong> di tabel buat periksa laporan yang aneh.
                  </p>
                </div>
                <Btn className="h-11 w-full" onClick={() => setTab("cek")}>Lihat yang Perlu Dicek</Btn>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
