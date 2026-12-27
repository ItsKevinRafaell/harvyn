"use client";

import { useCallback, useEffect, useState } from "react";
import { api, rupiah } from "@/lib/api";
import { Card, Pill, Btn } from "@/components/harvyn";
import { Lonceng } from "@/components/lonceng";

type Pesanan = {
  id: number; jumlah_kg: number; harga_per_kg: number; tanggal_kirim: string | null;
  status: string; pembeli: string; pembeli_wa: string; metode: string;
};
type Pembeli = { id: string; nama: string; harga_acuan_per_kg: number; kanal: string; is_cadangan: number };

const FOTO: [string, string][] = [
  ["rina", "/figma/1f7148dd47430f3d.png"],
  ["resto", "/figma/91917109366bfd80.png"],
  ["pasar", "/figma/e18974e12727daf1.png"],
];
const fotoPembeli = (nama: string) =>
  FOTO.find(([k]) => nama.toLowerCase().includes(k))?.[1] ?? "/figma/7b0bd4d522e60a15.png";

const TGL_LABEL = (s: string | null) => {
  if (!s) return ["Belum diisi", ""] as const;
  const d = new Date(s + "T00:00:00");
  return [`${d.getDate()} ${d.toLocaleString("id-ID", { month: "short" })}`, "Sore"] as const;
};
const STATUS = (s: string, metode?: string): { label: string; tone: "success" | "warning" | "danger" | "info" } =>
  s === "validated" ? (metode === "diambil" ? { label: "Diambil Sendiri", tone: "info" } : { label: "Diantar", tone: "info" })
  : s === "needs_info" ? { label: "Perlu Info", tone: "warning" }
  : s === "delivered" ? { label: "Selesai", tone: "success" }
  : s === "cancelled" ? { label: "Batal", tone: "danger" }
  : { label: s, tone: "success" };

const I = ({ d }: { d: string }) => (
  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

export default function PesananPage() {
  const [rows, setRows] = useState<Pesanan[]>([]);
  const [pembeli, setPembeli] = useState<Pembeli[]>([]);
  const [q, setQ] = useState("");
  const [err, setErr] = useState("");
  const [toast, setToast] = useState("");
  const [panel, setPanel] = useState<Pesanan | null>(null);
  const [templat, setTemplat] = useState("");
  const [catat, setCatat] = useState(false);
  const [form, setForm] = useState({ pembeli_id: "1", jumlah: "", harga: "", tanggal: "", metode: "dikirim" });

  const load = useCallback(() => {
    api<Pesanan[]>("/pesanan").then(setRows).catch((e) => setErr(e.message));
    api<{ pembeli: Pembeli[] }>("/master").then((m) => setPembeli(m.pembeli)).catch(() => {});
  }, []);
  useEffect(load, [load]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 3000);
    return () => clearTimeout(t);
  }, [toast]);

  const belumLengkap = rows.filter((r) => !r.tanggal_kirim && r.status === "needs_info");
  const tampil = rows.filter((r) => r.pembeli.toLowerCase().includes(q.toLowerCase()));

  async function tambah(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      await api("/pesanan", {
        method: "POST",
        body: JSON.stringify({
          pembeli_id: Number(form.pembeli_id),
          jumlah_kg: Number(form.jumlah),
          harga_per_kg: Number(form.harga),
          tanggal_kirim: form.tanggal || undefined,
          metode: form.metode,
        }),
      });
      setForm({ ...form, jumlah: "", tanggal: "" });
      setCatat(false);
      setToast("Pesanan baru dicatat");
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  async function bukaPanel(p: Pesanan) {
    setPanel(p);
    setErr("");
    try {
      const t = await api<{ isi: string }>(`/templat/permintaan/${p.id}`);
      setTemplat(t.isi);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  async function kirimWa() {
    if (!panel) return;
    setErr("");
    try {
      await api(`/b/pesanan/${panel.id}/minta-kelengkapan`, { method: "POST", body: JSON.stringify({ teks: templat }) });
      setToast(`Pesan ke ${panel.pembeli} terkirim`);
      setPanel(null);
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  async function lengkapi(p: Pesanan) {
    const tgl = prompt("Tanggal kirim (YYYY-MM-DD):", new Date().toISOString().slice(0, 10));
    if (!tgl) return;
    setErr("");
    try {
      await api(`/pesanan/${p.id}/lengkapi`, {
        method: "POST",
        body: JSON.stringify({ tanggal_kirim: tgl, toleransi_kurang_pct: 0 }),
      });
      setToast(`Pesanan ${p.pembeli} diperbarui`);
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  /* UC-1.7 — ubah jumlah/harga/tanggal/metode pesanan yang belum dikirim. */
  const [ubah, setUbah] = useState<Pesanan | null>(null);
  const [formUbah, setFormUbah] = useState({ jumlah: "", harga: "", tanggal: "", metode: "dikirim" });

  function bukaUbah(p: Pesanan) {
    setUbah(p);
    setFormUbah({ jumlah: String(p.jumlah_kg), harga: String(p.harga_per_kg), tanggal: p.tanggal_kirim ?? "", metode: p.metode });
  }

  async function simpanUbah(e: React.FormEvent) {
    e.preventDefault();
    if (!ubah) return;
    setErr("");
    try {
      const body: Record<string, unknown> = {};
      if (Number(formUbah.jumlah) !== ubah.jumlah_kg) body.jumlah_kg = Number(formUbah.jumlah);
      if (Number(formUbah.harga) !== ubah.harga_per_kg) body.harga_per_kg = Number(formUbah.harga);
      if (formUbah.tanggal !== (ubah.tanggal_kirim ?? "")) body.tanggal_kirim = formUbah.tanggal || null;
      if (formUbah.metode !== ubah.metode) body.metode = formUbah.metode;
      if (Object.keys(body).length === 0) {
        setUbah(null);
        return;
      }
      await api(`/pesanan/${ubah.id}`, { method: "PATCH", body: JSON.stringify(body) });
      setToast(`Pesanan ${ubah.pembeli} diperbarui`);
      setUbah(null);
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  /* UC-1.5 — batalkan pesanan yang belum dialokasikan. */
  async function batal(p: Pesanan) {
    if (!confirm(`Batalkan pesanan ${p.pembeli} (${p.jumlah_kg} kg)?`)) return;
    setErr("");
    try {
      await api(`/pesanan/${p.id}/batal`, { method: "POST", body: JSON.stringify({ alasan: "dibatalkan admin dari UI" }) });
      setToast(`Pesanan ${p.pembeli} dibatalkan`);
      load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  return (
    <div className="relative min-h-screen overflow-hidden bg-white px-6 py-7">
      {/* Latar greenhouse */}
      <div className="pointer-events-none absolute left-[180px] top-0 h-[320px] w-[1160px]">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/figma/7b0bd4d522e60a15.png" alt="" className="absolute inset-0 size-full object-cover opacity-40" />
        <div className="absolute inset-0" style={{ background: "linear-gradient(90deg,#fff 0%,rgba(255,255,255,.86) 30%,rgba(255,255,255,.2) 70%,#fff 100%)" }} />
        <div className="absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-b from-transparent to-white" />
      </div>

      <div className="relative">
        {/* Header */}
        <div className="flex h-[70px] items-center gap-4">
          <div className="flex flex-1 flex-col gap-1">
            <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Pesanan Pembeli</h1>
            <p className="text-[16px] leading-[22px] text-[#4b5563]">
              Pantau pesanan pembeli dan lengkapi jadwal pengiriman yang belum terisi.
            </p>
          </div>
          <div className="flex h-11 w-[292px] items-center gap-2 rounded-full border border-[#d5e2d3] bg-white px-4">
            <I d="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-4.3-4.3" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Cari nama pembeli..."
              className="flex-1 bg-transparent text-[16px] outline-none placeholder:text-[#4b5563]"
            />
          </div>
          <button onClick={() => setCatat(true)} className="flex h-11 items-center gap-2 rounded-xl bg-[#367d0c] px-4 text-[16px] font-semibold text-white">
            <I d="M12 5v14M5 12h14" /> Catat Pesanan
          </button>
          <Lonceng />
        </div>
        <div className="mt-4 h-px w-full bg-[#e2ece0]" />

        {err && <p className="mt-3 rounded-lg bg-[#fee2e2] px-4 py-2 text-[14px] text-[#991b1b]">{err}</p>}

        {/* Banner peringatan */}
        {belumLengkap.length > 0 && (
          <div className="mt-4 flex w-full items-center gap-3 rounded-xl border px-4 py-3" style={{ backgroundColor: "#fef9c3", borderColor: "#f1df91" }}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/6693fe70bcd5a3f1.svg" alt="" className="size-6 shrink-0" />
            <p className="flex-1 text-[16px] leading-[22px]" style={{ color: "#854d0e" }}>
              Ada {belumLengkap.length} pesanan belum lengkap (tanggal kirim kosong). Kirim pesan ke pembeli untuk konfirmasi.{" "}
              <button className="font-semibold underline" onClick={() => bukaPanel(belumLengkap[0])}>
                Tanya Kelengkapan
              </button>
            </p>
          </div>
        )}

        <div className="mt-6 flex items-start gap-6">
          {/* Tabel pesanan */}
          <Card className="w-[880px] shrink-0 overflow-hidden">
            <div className="flex h-[60px] items-center gap-2 px-4">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/b221f3484c97bd49.svg" alt="" className="size-6" />
              <p className="text-[22px] font-bold leading-[28px]">Daftar Pesanan Pembeli</p>
            </div>
            <table className="w-full table-fixed text-left">
              <thead>
                <tr className="h-[72px] bg-[#e7f3e2] text-[14px] leading-[20px] text-[#111827]">
                  <th className="w-[227px] px-3 font-semibold">Nama Pembeli</th>
                  <th className="w-[104px] px-3 font-semibold">Jumlah</th>
                  <th className="w-[129px] px-3 font-semibold">Harga / kg</th>
                  <th className="w-[138px] px-3 font-semibold">Tanggal Kirim</th>
                  <th className="w-[140px] px-3 text-center font-semibold">Status</th>
                  <th className="w-[121px] px-3 text-center font-semibold">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {tampil.map((p) => {
                  const st = STATUS(p.status, p.metode) as { label: string; tone: "success" | "warning" | "danger" };
                  const kurang = !p.tanggal_kirim && p.status === "needs_info";
                  const [tgl1, tgl2] = TGL_LABEL(p.tanggal_kirim);
                  return (
                    <tr key={p.id} className={"h-[94px] border-t border-[#e2ece0] text-[16px] leading-[22px] " + (kurang ? "bg-[#fef9c3]" : "")}>
                      <td className="px-3">
                        <div className="flex items-center gap-3">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={fotoPembeli(p.pembeli)} alt="" className="size-14 shrink-0 rounded-[8px] object-cover" />
                          <p className="font-semibold">{p.pembeli}</p>
                        </div>
                      </td>
                      <td className="px-3">{p.jumlah_kg} kg</td>
                      <td className="px-3">{rupiah(p.harga_per_kg)}</td>
                      <td className="px-3">
                        <p>{tgl1}</p>
                        {tgl2 && <p>{tgl2}</p>}
                      </td>
                      <td className="px-3 text-center">
                        <Pill label={st.label} tone={st.tone} />
                      </td>
                      <td className="px-3 text-center">
                        {kurang ? (
                          <div className="flex flex-col items-center gap-1 py-2">
                            <button onClick={() => bukaPanel(p)} className="h-11 w-[88px] rounded-[10px] border border-[#7a8879] bg-white text-[14px] font-semibold">
                              Detail
                            </button>
                            <button onClick={() => lengkapi(p)} className="h-11 w-[88px] rounded-[10px] border border-[#7a8879] bg-white text-[14px] font-semibold">
                              Isi tanggal
                            </button>
                          </div>
                        ) : !["dispatched", "delivered", "cancelled", "allocated"].includes(p.status) ? (
                          <div className="flex flex-col items-center gap-1 py-2">
                            <button onClick={() => bukaUbah(p)} className="h-11 w-[88px] rounded-[10px] border border-[#7a8879] bg-white text-[14px] font-semibold">
                              Ubah
                            </button>
                            <button onClick={() => batal(p)} className="h-11 w-[88px] rounded-[10px] border border-[#7a8879] bg-white text-[14px] font-semibold text-[#991b1b]">
                              Batal
                            </button>
                          </div>
                        ) : (
                          <span className="text-[14px] text-[#4b5563]">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
                {tampil.length === 0 && (
                  <tr><td colSpan={6} className="py-8 text-center text-[16px] text-[#4b5563]">Belum ada pesanan.</td></tr>
                )}
              </tbody>
            </table>
          </Card>

          {/* Panel pesan WA */}
          <div className="flex w-[460px] shrink-0 flex-col gap-4 rounded-[16px] border border-[#d5e2d3] bg-white p-5 shadow-[0_1px_3px_#1118270a,0_4px_14px_#1118271a]">
            <div className="flex items-center gap-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/923710a6b2e576a5.svg" alt="" className="size-10" />
              <p className="text-[22px] font-bold leading-[28px]">Tanya Kelengkapan ke Pembeli</p>
            </div>

            {panel ? (
              <>
                <p className="text-[14px] leading-[20px] text-[#4b5563]">
                  Pesan untuk <strong>{panel.pembeli}</strong> ({panel.jumlah_kg} kg). Terkunci 30 menit setelah dikirim agar pesan tidak dobel.
                </p>
                <textarea
                  value={templat}
                  onChange={(e) => setTemplat(e.target.value)}
                  rows={6}
                  className="w-full rounded-xl border border-[#7a8879] p-3 text-[16px] leading-[22px]"
                />
                <p className="text-right text-[13px] leading-[20px] text-[#4b5563]">{templat.length}/200</p>
                <Btn onClick={kirimWa} disabled={templat.length === 0 || templat.length > 200} className="w-full">
                  Kirim Pesan via WA
                </Btn>
                <Btn variant="outline" onClick={() => setPanel(null)} className="w-full">Tutup</Btn>
              </>
            ) : (
              <>
                <p className="text-[16px] leading-[22px] text-[#4b5563]">
                  Pilih pesanan yang belum lengkap di tabel, lalu klik <strong>Detail</strong> untuk menyiapkan pesan konfirmasi.
                </p>
                <p className="text-[14px] leading-[20px] text-[#4b5563]">
                  Terkunci 30 menit setelah dikirim agar pesan tidak dobel.
                </p>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Modal catat pesanan */}
      {catat && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/40" onClick={() => setCatat(false)}>
          <Card className="flex w-[520px] flex-col gap-4 p-5" onClick={(e) => e.stopPropagation()}>
            <p className="text-[20px] font-bold leading-[28px]">Catat Pesanan</p>
            <form onSubmit={tambah} className="flex flex-col gap-3">
              <label className="flex flex-col gap-1 text-[14px]">
                Pembeli
                <select value={form.pembeli_id} onChange={(e) => setForm({ ...form, pembeli_id: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                  {pembeli.map((p) => (
                    <option key={p.id} value={p.id}>{p.nama} — {rupiah(p.harga_acuan_per_kg)}/kg</option>
                  ))}
                </select>
              </label>
              <div className="flex gap-3">
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Jumlah (kg)
                  <input type="number" min="1" step="0.1" required value={form.jumlah} onChange={(e) => setForm({ ...form, jumlah: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] px-3 text-[16px]" />
                </label>
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Harga /kg
                  <input type="number" min="1" required value={form.harga} onChange={(e) => setForm({ ...form, harga: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] px-3 text-[16px]" placeholder="7000" />
                </label>
              </div>
              <div className="flex gap-3">
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Tanggal kirim
                  <input type="date" value={form.tanggal} onChange={(e) => setForm({ ...form, tanggal: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] px-3 text-[16px]" />
                </label>
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Metode
                  <select value={form.metode} onChange={(e) => setForm({ ...form, metode: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                    <option value="dikirim">Dikirim</option>
                    <option value="diambil">Diambil sendiri</option>
                  </select>
                </label>
              </div>
              <div className="flex justify-end gap-2">
                <Btn variant="outline" onClick={() => setCatat(false)}>Batal</Btn>
                <Btn type="submit">Simpan</Btn>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* Modal ubah pesanan (UC-1.7) */}
      {ubah && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/40" onClick={() => setUbah(null)}>
          <Card className="flex w-[520px] flex-col gap-4 p-5" onClick={(e) => e.stopPropagation()}>
            <p className="text-[20px] font-bold leading-[28px]">Ubah Pesanan — {ubah.pembeli}</p>
            <form onSubmit={simpanUbah} className="flex flex-col gap-3">
              <div className="flex gap-3">
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Jumlah (kg)
                  <input type="number" min="1" step="0.1" required value={formUbah.jumlah} onChange={(e) => setFormUbah({ ...formUbah, jumlah: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] px-3 text-[16px]" />
                </label>
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Harga /kg
                  <input type="number" min="1" required value={formUbah.harga} onChange={(e) => setFormUbah({ ...formUbah, harga: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] px-3 text-[16px]" />
                </label>
              </div>
              <div className="flex gap-3">
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Tanggal kirim
                  <input type="date" value={formUbah.tanggal} onChange={(e) => setFormUbah({ ...formUbah, tanggal: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] px-3 text-[16px]" />
                </label>
                <label className="flex flex-1 flex-col gap-1 text-[14px]">
                  Metode
                  <select value={formUbah.metode} onChange={(e) => setFormUbah({ ...formUbah, metode: e.target.value })} className="h-11 w-full rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                    <option value="dikirim">Dikirim</option>
                    <option value="diambil">Diambil sendiri</option>
                  </select>
                </label>
              </div>
              <p className="text-[13px] leading-[18px] text-[#4b5563]">Perubahan mengembalikan pesanan ke status Diantar dan menghitung ulang rencana kirim.</p>
              <div className="flex justify-end gap-2">
                <Btn variant="outline" onClick={() => setUbah(null)}>Batal</Btn>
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
