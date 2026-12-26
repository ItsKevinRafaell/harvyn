"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, Pill, PageHeader, Btn } from "@/components/harvyn";

type Sj = { id: number; nomor: string; tanggal: string; status: string; rekomendasi_id: number };
type SjDetail = {
  id: number; berat_muat_kg: number | null; panen_id: number | null;
  pesanan_id: number | null; pembeli_cadangan_id: number | null;
};
type Pesanan = { id: number; pembeli: string; jumlah_kg: number; metode: string; status: string };
type Pembeli = { id: string; nama: string };
type Truk = { id: number; kode: string };
type Alokasi = {
  id: number; jumlah_kg: number; pesanan_id: number | null;
  pembeli_cadangan_id: number | null; pembeli_cadangan_nama: string | null;
};

const TAB = [
  { k: "semua", l: "Semua" },
  { k: "issued", l: "Siap Muat" },
  { k: "diambil", l: "Menunggu Diambil" },
  { k: "dispatched", l: "Dalam Perjalanan" },
  { k: "done", l: "Selesai" },
];
const statusCocok = (s: string, tab: string) =>
  tab === "semua" ? true : tab === "done" ? ["completed", "delivered", "closed"].includes(s) : s === tab;

export default function PengirimanPage() {
  const [list, setList] = useState<Sj[]>([]);
  const [sel, setSel] = useState<Sj | null>(null);
  const [detail, setDetail] = useState<SjDetail[]>([]);
  const [alokasi, setAlokasi] = useState<Alokasi[]>([]);
  const [pesanan, setPesanan] = useState<Pesanan[]>([]);
  const [pembeli, setPembeli] = useState<Pembeli[]>([]);
  const [truk, setTruk] = useState<Truk[]>([]);
  const [timbang, setTimbang] = useState<Record<number, string>>({});
  const [tab, setTab] = useState("semua");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [wa, setWa] = useState<{ nama: string; isi: string; peran: "petani" | "pembeli" }[]>([]);

  const buka = useCallback(async (id: number) => {
    setErr("");
    try {
      const d = await api<{ surat_jalan: Sj; detail: SjDetail[] }>(`/surat-jalan/${id}`);
      setSel(d.surat_jalan);
      setDetail(d.detail);
      const rek = await api<{ detail: Alokasi[] }>(`/rekomendasi/${d.surat_jalan.rekomendasi_id}`);
      setAlokasi(rek.detail);
      setWa([]);
      setTimbang({});
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }, []);

  const load = useCallback(async () => {
    try {
      const l = await api<Sj[]>("/surat-jalan");
      setList(l);
      if (l.length) await buka(l[0].id);
      else { setSel(null); setDetail([]); }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }, [buka]);

  useEffect(() => {
    load();
    api<Pesanan[]>("/pesanan").then(setPesanan).catch(() => {});
    api<{ pembeli: Pembeli[]; truk: Truk[] }>("/master")
      .then((m) => { setPembeli(m.pembeli); setTruk(m.truk); })
      .catch(() => {});
  }, [load]);

  const diambilSendiri = pesanan.filter((p) => p.metode === "diambil" && (p.status === "validated" || p.status === "allocated"));

  async function tandaiDiambil(id: number) {
    setErr("");
    setBusy(true);
    try {
      await api(`/pesanan/${id}/diambil`, { method: "POST", body: "{}" });
      api<Pesanan[]>("/pesanan").then(setPesanan).catch(() => {});
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (sel?.status === "issued" && wa.length === 0) {
      api<{ pembeli: { nama: string; isi: string }[]; petani: { nama: string; isi: string }[] }>(`/templat/notif/${sel.id}`)
        .then((t) => setWa([...t.petani.map((x) => ({ ...x, peran: "petani" as const })), ...t.pembeli.map((x) => ({ ...x, peran: "pembeli" as const }))]))
        .catch(() => setWa([]));
    }
  }, [sel, wa]);

  const cariAlokasi = (d: SjDetail) =>
    d.pesanan_id != null
      ? alokasi.find((a) => a.pesanan_id === d.pesanan_id)
      : alokasi.find((a) => a.pembeli_cadangan_id === d.pembeli_cadangan_id);

  const namaTujuan = (d: SjDetail) => {
    if (d.pesanan_id) return pesanan.find((p) => p.id === d.pesanan_id)?.pembeli ?? `Pesanan #${d.pesanan_id}`;
    if (d.pembeli_cadangan_id) {
      return cariAlokasi(d)?.pembeli_cadangan_nama
        ?? pembeli.find((p) => Number(p.id) === d.pembeli_cadangan_id)?.nama
        ?? `Cadangan #${d.pembeli_cadangan_id}`;
    }
    return "Tujuan";
  };
  const beratRencana = (d: SjDetail) => cariAlokasi(d)?.jumlah_kg ?? d.berat_muat_kg ?? 0;
  const trukKode = alokasi.map((a) => a.pesanan_id).length ? "Truk 01" : "-";

  async function berangkat() {
    if (!sel) return;
    setErr("");
    setBusy(true);
    try {
      const payload = Object.fromEntries(detail.map((d) => [d.id, Number(timbang[d.id] || beratRencana(d))]));
      await api(`/surat-jalan/${sel.id}/berangkat`, { method: "POST", body: JSON.stringify({ timbang: payload }) });
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  async function selesai() {
    if (!sel) return;
    setErr("");
    setBusy(true);
    try {
      await api(`/b/surat-jalan/${sel.id}/selesai`, { method: "POST" });
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  async function batal() {
    if (!sel || !confirm(`Batalkan surat jalan ${sel.nomor}? Stok bakal dibalikin.`)) return;
    setErr("");
    setBusy(true);
    try {
      await api(`/surat-jalan/${sel.id}/batal`, { method: "POST", body: JSON.stringify({ alasan: "dibatalkan admin" }) });
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  const tampil = list.filter((s) => statusCocok(s.status, tab));

  return (
    <div className="relative min-h-screen bg-white px-6 py-7">
      <PageHeader title="Pengiriman & Surat Jalan" subtitle="Isi berat timbang saat barang dimuat, lalu tandai truk berangkat." />

      {err && <p className="mt-3 rounded-lg bg-[#fee2e2] px-4 py-2 text-[14px] text-[#991b1b]">{err}</p>}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        {TAB.map((t) => (
          <button
            key={t.k}
            onClick={() => setTab(t.k)}
            className={
              "flex h-11 items-center gap-2 rounded-full px-4 text-[16px] font-semibold " +
              (tab === t.k ? "bg-[#367d0c] text-white" : "border border-[#d5e2d3] bg-white")
            }
          >
            {t.l}
            <span className={tab === t.k ? "text-white/80" : "text-[#4b5563]"}>
              ({list.filter((s) => statusCocok(s.status, t.k)).length})
            </span>
          </button>
        ))}
      </div>

      <div className="mt-4 flex items-start gap-6">
        <div className="flex w-[824px] shrink-0 flex-col gap-4">
          {tampil.length === 0 && (
            <Card className="p-8 text-center text-[16px] text-[#4b5563]">
              Belum ada surat jalan di tab ini. Setujui rencana kirim dulu di halaman Rencana Kirim.
            </Card>
          )}

          {tampil.length > 1 && (
            <div className="flex flex-wrap gap-2">
              {tampil.map((s) => (
                <button
                  key={s.id}
                  onClick={() => buka(s.id)}
                  className={
                    "h-10 rounded-full px-3 text-[14px] font-semibold " +
                    (sel?.id === s.id ? "bg-[#111827] text-white" : "border border-[#d5e2d3]")
                  }
                >
                  {s.nomor}
                </button>
              ))}
            </div>
          )}

          {sel && (
            <Card className="flex w-full flex-col overflow-hidden">
              <div className="flex h-[84px] items-center gap-4 px-5">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/figma/cb247877796f3a32.svg" alt="" className="size-12" />
                <p className="flex-1 text-[22px] font-bold leading-[28px]">
                  {sel.nomor} • {trukKode}
                </p>
                <Pill
                  label={sel.status === "issued" ? "Siap Muat" : sel.status === "dispatched" ? "Dalam Perjalanan" : sel.status === "completed" ? "Selesai" : sel.status}
                  tone={sel.status === "issued" ? "warning" : "success"}
                  className="h-11 px-6"
                />
              </div>
              <div className="h-0.5 w-full bg-[#d5e2d3]" />

              <div className="flex flex-col gap-3 px-5 py-4">
                {detail.map((d) => (
                  <div key={d.id} className="flex h-[104px] items-center gap-4">
                    <div className="relative flex h-full w-7 items-center justify-center">
                      <span className="absolute top-1/2 h-1/2 w-0.5 bg-[#b3e59a]" />
                      <span className="relative size-7 rounded-full border-2 border-[#367d0c] bg-white" />
                    </div>
                    <div className="flex flex-1 flex-col">
                      <p className="text-[18px] font-semibold leading-[26px]">{namaTujuan(d)}</p>
                      <p className="text-[14px] leading-[20px] text-[#4b5563]">Rencana {beratRencana(d)} kg</p>
                    </div>
                    <label className="flex flex-col gap-1 text-[14px] text-[#4b5563]">
                      Berat Timbang (kg)
                      <input
                        type="number"
                        min="0"
                        step="0.1"
                        disabled={sel.status !== "issued"}
                        value={timbang[d.id] ?? ""}
                        onChange={(e) => setTimbang((t) => ({ ...t, [d.id]: e.target.value }))}
                        placeholder={String(beratRencana(d))}
                        className="h-12 w-[216px] rounded-[10px] border border-[#7a8879] bg-white px-3 text-[16px] text-[#111827] disabled:bg-[#f5f5f5]"
                      />
                    </label>
                  </div>
                ))}
                {detail.length === 0 && (
                  <p className="py-6 text-[16px] text-[#4b5563]">Surat jalan ini nggak punya detail tujuan.</p>
                )}
              </div>

              <div className="flex h-20 items-center gap-4 px-5">
                {sel.status === "issued" ? (
                  <>
                    <Btn onClick={berangkat} disabled={busy || detail.length === 0} className="h-12 w-[380px] rounded-xl text-[18px]">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src="/figma/b4c0e8b83e44abbb.svg" alt="" className="h-4" />
                      {busy ? "Memproses..." : "Tandai Berangkat"}
                    </Btn>
                    <Btn variant="outline" className="h-12 px-6" onClick={() => window.print()}>
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src="/figma/e43b7d0950d471cc.svg" alt="" className="size-7" />
                      Cetak Surat Jalan
                    </Btn>
                    <button className="ml-auto text-[14px] text-[#991b1b] underline" onClick={batal} disabled={busy}>
                      Batalkan
                    </button>
                  </>
                ) : sel.status === "dispatched" ? (
                  <>
                    <Btn onClick={selesai} disabled={busy} className="h-12 px-6">{busy ? "Memproses..." : "Tandai Selesai"}</Btn>
                    <p className="text-[14px] text-[#4b5563]">Catat dulu hasil pengirimannya di halaman Laporan.</p>
                  </>
                ) : (
              <p className="text-[16px] text-[#4b5563]">
                    Status: <strong>{sel.status}</strong> — surat jalan ini nggak bisa diubah lagi.
                  </p>
                )}
              </div>
            </Card>
          )}
        </div>

        {diambilSendiri.length > 0 && (
          <Card className="flex w-[480px] shrink-0 flex-col gap-3 p-5">
            <p className="text-[18px] font-semibold leading-[26px]">Diambil Sendiri</p>
            {diambilSendiri.map((p) => (
              <div key={p.id} className="flex items-center gap-3 rounded-[12px] border border-[#e2ece0] bg-white p-3">
                <div className="flex flex-1 flex-col">
                  <p className="text-[16px] font-semibold leading-[22px]">{p.pembeli} — Pasar Induk</p>
                  <p className="text-[14px] leading-[20px] text-[#4b5563]">{p.jumlah_kg} kg</p>
                </div>
                <Btn onClick={() => tandaiDiambil(p.id)} disabled={busy} className="h-11 px-4">
                  Tandai Sudah Diambil
                </Btn>
              </div>
            ))}
          </Card>
        )}

        <Card className="flex w-[480px] shrink-0 flex-col overflow-hidden">
          <div className="flex items-center gap-3 bg-[#f3f8f1] px-5 py-4">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/923710a6b2e576a5.svg" alt="WA" className="size-8" />
            <p className="text-[18px] font-semibold leading-[26px]">Pesan WA yang Akan Terkirim</p>
          </div>
          <div className="flex flex-1 flex-col gap-3 p-5">
            {wa.length === 0 && (
              <p className="py-8 text-center text-[16px] text-[#4b5563]">
                Pilih surat jalan berstatus Siap Muat buat lihat pesan WA ke petani &amp; pembeli.
              </p>
            )}
            {wa.map((w) => (
              <div key={w.nama + w.peran} className="flex flex-col gap-2 rounded-[12px] border border-[#e2ece0] bg-white p-3">
                <div className="flex items-center gap-3">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={w.peran === "petani" ? "/figma/b31ddb0d976844fa.png" : "/figma/aa5c0ca96197cbbd.png"}
                    alt=""
                    className="size-12 rounded-full object-cover"
                  />
                  <div className="flex flex-1 flex-col">
                    <p className="text-[16px] font-semibold leading-[22px]">
                      {w.nama}{w.peran === "petani" ? " (Penjemputan)" : ""}
                    </p>
                    <p className="text-[12px] leading-[18px] text-[#4b5563]">
                      {w.peran === "petani" ? "Pesan otomatis untuk konfirmasi penjemputan." : "Pesan notifikasi pengiriman."}
                    </p>
                  </div>
                  <span className="rounded-full bg-[#fef9c3] px-3 py-1 text-[12px] font-semibold leading-[18px] text-[#854d0e]">
                    Menunggu dikirim
                  </span>
                </div>
                <p className="whitespace-pre-wrap rounded-[10px] bg-[#f3f8f1] p-3 text-[15px] leading-[22px] text-[#111827]">
                  {w.isi}
                </p>
              </div>
            ))}
            <p className="text-[13px] leading-[18px] text-[#4b5563]">
              Pesan digenerate dari templat backend (fallback tanpa LLM). Pengiriman otomatis lewat WA service bagian B.
            </p>
          </div>
        </Card>
      </div>
    </div>
  );
}
