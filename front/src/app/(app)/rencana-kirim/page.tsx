"use client";

import { useCallback, useEffect, useState } from "react";
import { api, rupiah } from "@/lib/api";
import { Card, PageHeader, Btn, Pill, AI_GRADIENT } from "@/components/harvyn";

type Rek = { id: number; tanggal: string; status: string; keuntungan_perkiraan: number | null; versi_data: number; rute_id: number | null };
type Detail = {
  id: number; panen_id: number; pesanan_id: number | null; pembeli_cadangan_id: number | null;
  truk_id: number | null; jumlah_kg: number; alasan: string; pembeli_cadangan_nama: string | null;
};
type Kurang = { pesanan_id: number; kurang_kg: number; lewati_toleransi_kg: number; jumlah_diminta: number };
type Pesanan = { id: number; jumlah_kg: number; pembeli: string; status: string; tanggal_kirim: string | null };
type Truk = { id: number; kode: string; kapasitas_kg: number };
type Rute = { id: number; nama: string };
type Panen = { id: number; blok: string; petani: string };

const PALETTE = ["#367d0c", "#fde047", "#a0d87d", "#1f2937", "#d97706"];

export default function RencanaKirimPage() {
  const [list, setList] = useState<Rek[]>([]);
  const [sel, setSel] = useState<Rek | null>(null);
  const [detail, setDetail] = useState<Detail[]>([]);
  const [kurang, setKurang] = useState<Kurang[]>([]);
  const [pesanan, setPesanan] = useState<Pesanan[]>([]);
  const [truk, setTruk] = useState<Truk[]>([]);
  const [rute, setRute] = useState<Rute[]>([]);
  const [panen, setPanen] = useState<Panen[]>([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<"semua" | "utama" | "cadangan">("semua");

  const muatDetail = useCallback(async (id: number) => {
    const d = await api<{ rekomendasi: Rek; detail: Detail[]; kurang: Kurang[] }>(`/rekomendasi/${id}`);
    setSel(d.rekomendasi);
    setDetail(d.detail);
    setKurang(d.kurang);
  }, []);

  const load = useCallback(async () => {
    try {
      const r = await api<Rek[]>("/rekomendasi");
      setList(r);
      const aktif = r.find((x) => x.status === "draft") ?? r[0];
      if (aktif) await muatDetail(aktif.id);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }, [muatDetail]);

  useEffect(() => {
    load();
    api<Pesanan[]>("/pesanan").then(setPesanan).catch(() => {});
    api<{ truk: Truk[]; rute: Rute[] }>("/master")
      .then((m) => { setTruk(m.truk); setRute(m.rute ?? []); })
      .catch(() => {});
    api<Panen[]>("/panen").then(setPanen).catch(() => {});
  }, [load]);

  async function hitungUlang() {
    setErr("");
    setBusy(true);
    try {
      await api("/rekomendasi", { method: "POST" });
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  async function setujui() {
    if (!sel) return;
    setErr("");
    setBusy(true);
    try {
      await api(`/rekomendasi/${sel.id}/setujui`, { method: "POST" });
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  const namaPembeli = (d: Detail) =>
    d.pesanan_id
      ? pesanan.find((p) => p.id === d.pesanan_id)?.pembeli ?? `Pesanan #${d.pesanan_id}`
      : d.pembeli_cadangan_nama ?? `Cadangan #${d.pembeli_cadangan_id}`;

  const asal = (d: Detail) => panen.find((p) => p.id === d.panen_id);
  const trukKode = (id: number | null) => truk.find((t) => t.id === id)?.kode ?? "-";

  const totalKg = detail.reduce((s, d) => s + d.jumlah_kg, 0);
  const untung = sel?.keuntungan_perkiraan ?? 0;
  const trukIds = [...new Set(detail.map((d) => d.truk_id).filter(Boolean))];
  const trukNama = trukIds.map((t) => truk.find((x) => x.id === t)?.kode ?? `Truk ${t}`).join(", ") || "-";
  const trukUtama = truk.find((t) => t.id === trukIds[0]);
  const muatan = trukUtama ? Math.round((totalKg / trukUtama.kapasitas_kg) * 100) : 0;
  const ruteNama = rute.find((r) => r.id === sel?.rute_id)?.nama ?? "Rute Utama";
  const bisaSetujui = sel?.status === "draft" && kurang.length === 0 && totalKg > 0;
  const bisaRevisi = sel?.status === "draft" || sel?.status === "needs_parameter";

  /* UC-3.3 — revisi alokasi: form kg baru per baris + alasan. */
  const [revisi, setRevisi] = useState(false);
  const [formRevisi, setFormRevisi] = useState<Record<number, string>>({});
  const [alasanRevisi, setAlasanRevisi] = useState("");

  function bukaRevisi() {
    setFormRevisi(Object.fromEntries(detail.map((d) => [d.id, String(d.jumlah_kg)])));
    setAlasanRevisi("");
    setRevisi(true);
  }

  async function simpanRevisi(e: React.FormEvent) {
    e.preventDefault();
    if (!sel) return;
    setErr("");
    setBusy(true);
    try {
      const alokasi_baru = detail.map((d) => ({
        panen_id: d.panen_id,
        pesanan_id: d.pesanan_id,
        pembeli_cadangan_id: d.pembeli_cadangan_id,
        jumlah_kg: Number(formRevisi[d.id] ?? d.jumlah_kg),
      }));
      await api(`/rekomendasi/${sel.id}/revisi`, { method: "POST", body: JSON.stringify({ alokasi_baru, alasan: alasanRevisi }) });
      setRevisi(false);
      await muatDetail(sel.id);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  /* UC-2.2 — sewa truk tambahan → master truk + hitung ulang. */
  const [sewa, setSewa] = useState(false);
  const [formSewa, setFormSewa] = useState({ kode: "", kapasitas: "", biaya: "" });

  async function simpanSewa(e: React.FormEvent) {
    e.preventDefault();
    if (!sel) return;
    setErr("");
    setBusy(true);
    try {
      await api(`/rekomendasi/${sel.id}/sewa-truk`, {
        method: "POST",
        body: JSON.stringify({ kode: formSewa.kode, kapasitas_kg: Number(formSewa.kapasitas), biaya_per_trip: Number(formSewa.biaya) }),
      });
      setSewa(false);
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  /* UC-3.4 — batal draf rekomendasi (belum setuju). */
  async function batalDraf() {
    if (!sel) return;
    if (!confirm(`Batalkan draf rekomendasi #${sel.id}?`)) return;
    setErr("");
    setBusy(true);
    try {
      await api(`/rekomendasi/${sel.id}/batal`, { method: "POST", body: JSON.stringify({ alasan: "dibatalkan admin" }) });
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  const tampilDetail = detail.filter((d) => {
    if (tab === "utama") return d.pesanan_id != null;
    if (tab === "cadangan") return d.pembeli_cadangan_id != null;
    return true;
  });

  return (
    <div className="relative min-h-screen bg-white px-6 py-7">
      <PageHeader
        title="Rencana Kirim Hari Ini"
        subtitle="Periksa pembagian barang dan jadwal truk sebelum surat jalan dibuat."
        right={
          <div className="flex items-center gap-3">
            <div className="flex h-[44px] items-center gap-2 rounded-full border border-[#e2ece0] bg-white px-3 text-[16px] font-semibold">
              {sel ? new Date(sel.tanggal).toLocaleDateString("id-ID", { weekday: "short", day: "numeric", month: "short", year: "numeric" }) : "-"}
            </div>
            <div className="flex h-[44px] items-center gap-1 rounded-full border border-[#e2ece0] bg-white px-3 text-[14px]">
              <span className="flex items-center gap-1 font-semibold text-[#367d0c]"> Normal</span>
              <span className="text-[#e2ece0]">|</span>
              <span className="text-[#4b5563]">Hujan</span>
            </div>
            <Btn variant="outline" onClick={hitungUlang} disabled={busy}>{busy ? "Menghitung..." : "Hitung Ulang"}</Btn>
          </div>
        }
      />

      {err && <p className="mt-3 rounded-lg bg-[#fee2e2] px-4 py-2 text-[14px] text-[#991b1b]">{err}</p>}

      {list.length > 1 && (
        <div className="mt-4 flex items-center gap-2 text-[14px]">
          <span className="text-[#4b5563]">Rekomendasi:</span>
          {list.slice(0, 6).map((r) => (
            <button
              key={r.id}
              onClick={() => muatDetail(r.id)}
              className={
                "h-9 rounded-full px-3 font-semibold " +
                (sel?.id === r.id ? "bg-[#367d0c] text-white" : "border border-[#d5e2d3] text-[#111827]")
              }
            >
              #{r.id} · {r.status}
            </button>
          ))}
        </div>
      )}

      {/* KPI + Saran Asisten */}
      <div className="mt-4 flex items-start gap-4">
        <div className="flex h-[166px] w-[328px] flex-col justify-between rounded-[16px] border-[1.5px] border-[#367d0c] bg-[#367d0c] p-4 shadow-[0_1px_1px_#1118270a,0_3px_4.5px_#11182714]">
          <div className="flex items-center gap-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/7d5cbfa8a48d4733.svg" alt="" className="size-8" />
            <p className="flex-1 text-[16px] font-semibold text-white">Perkiraan Keuntungan</p>
          </div>
          <p className="text-[36px] font-bold leading-[44px] tracking-[-0.5px] text-white">{rupiah(untung)}</p>
          <p className="text-[14px] leading-[20px] text-white">Bersih setelah biaya &amp; susut</p>
        </div>
        <div className="flex h-[166px] w-[300px] flex-col justify-between rounded-[16px] border-[1.5px] border-[#d5e2d3] bg-white p-4 shadow-[0_1px_1px_#1118270a,0_3px_4.5px_#11182714]">
          <div className="flex items-center gap-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/7bf85a59412fd3de.svg" alt="" className="size-8" />
            <p className="flex-1 text-[16px] font-semibold">Total Barang Siap Kirim</p>
          </div>
          <p className="text-[36px] font-bold leading-[44px] tracking-[-0.5px]">{totalKg} kg</p>
          <p className="text-[14px] leading-[20px] text-[#4b5563]">{detail.length} alokasi</p>
        </div>
        <div className="flex h-[166px] w-[296px] flex-col justify-between rounded-[16px] border-[1.5px] border-[#d5e2d3] bg-white p-4 shadow-[0_1px_1px_#1118270a,0_3px_4.5px_#11182714]">
          <div className="flex items-center gap-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/2461f7bdeaad0b50.svg" alt="" className="size-8" />
            <p className="flex-1 text-[16px] font-semibold">Truk Dipakai</p>
          </div>
          <p className="text-[36px] font-bold leading-[44px] tracking-[-0.5px]">{trukIds.length} Truk</p>
          <p className="text-[14px] leading-[20px] text-[#4b5563]">{trukNama} • {ruteNama}</p>
        </div>

        {/* Saran Asisten */}
        <div className="flex h-[166px] w-[348px] flex-col gap-[10px] rounded-[16px] border-[1.5px] border-[#d5e2d3] bg-white p-4 shadow-[0_1px_1px_#1118270a,0_3px_4.5px_#11182714]">
          <div className="flex items-center justify-between">
            <div className="flex h-8 items-center gap-1 rounded-[12px] px-3" style={{ backgroundImage: AI_GRADIENT }}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/8a2f628177117539.svg" alt="" className="size-6" />
              <span className="text-[13px] font-semibold text-white">Asisten HARVYN</span>
            </div>
            <span className="text-[14px] text-[#164121]">Lihat alasan</span>
          </div>
          <div className="flex-1 rounded-[12px] rounded-tl-[4px] px-3 py-[10px]" style={{ backgroundImage: "linear-gradient(142deg,#eef9e5 10%,#e6f2de 23%,#e3eddd 48%,#e6f1de 73%,#edf7e4 88%)" }}>
            <p className="text-[15px] leading-[21px]">
              {detail.length
                ? `${detail[0].jumlah_kg} kg ke ${namaPembeli(detail[0])} karena ${detail[0].alasan}`
                : "Belum ada alokasi untuk diperiksa."}
            </p>
          </div>
        </div>
      </div>

      {kurang.length > 0 && (
        <div className="mt-4 flex w-full items-center gap-4 rounded-[12px] border-[1.5px] border-[#fde047] bg-[#fef9c3] p-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/figma/01b5f91ec4a41c3f.svg" alt="" className="size-8" />
          <div className="flex-1">
            <p className="text-[16px] font-semibold text-[#854d0e]">
              Rencana belum siap dikirim — {kurang.length} pesanan kekurangan barang.
            </p>
            <p className="text-[14px] text-[#854d0e]">
              {kurang.map((k) => `#${k.pesanan_id} kurang ${k.kurang_kg} kg`).join(", ")}. Barang tetap tercatat dalam stok koperasi.
            </p>
          </div>
          <button onClick={hitungUlang} disabled={busy} className="h-[44px] w-[158px] shrink-0 rounded-[12px] border border-[#dc2626] bg-white text-[16px] font-semibold text-[#991b1b]">
            Hitung Ulang
          </button>
        </div>
      )}

      {/* Pembagian stok + kapasitas truk */}
      <div className="mt-4 flex items-start gap-4">
        <Card className="flex h-[128px] w-[716px] flex-col gap-[10px] p-4">
          <p className="text-[22px] font-bold leading-[28px]">Pembagian {totalKg} kg Stok</p>
          <div className="flex h-[44px] w-full overflow-hidden rounded-[16px] bg-[#e7f3e2]">
            {detail.map((d) => (
              <div
                key={d.id}
                className="flex h-[44px] items-center justify-center rounded-[12px]"
                style={{
                  width: `${totalKg ? (d.jumlah_kg / totalKg) * 100 : 0}%`,
                  background: d.pembeli_cadangan_id ? "#fde047" : "#367d0c",
                  color: d.pembeli_cadangan_id ? "#854d0e" : "white",
                }}
              >
                <span className="whitespace-nowrap text-[13px] font-semibold">
                  {namaPembeli(d)} • {d.jumlah_kg} kg ({totalKg ? Math.round((d.jumlah_kg / totalKg) * 100) : 0}%)
                </span>
              </div>
            ))}
          </div>
        </Card>

        <Card className="flex h-[128px] w-[588px] flex-col gap-2 p-4">
          <p className="text-[22px] font-bold leading-[28px]">Kapasitas Muatan {trukUtama?.kode ?? "-"}</p>
          <div className="flex items-center justify-between">
            <div className="flex h-[22px] w-[336px] overflow-hidden rounded-full bg-[#e7f3e2]">
              <div className="h-[22px] rounded-full bg-[#367d0c]" style={{ width: `${Math.min(muatan, 100)}%` }} />
            </div>
            <p className="w-[190px] text-right text-[16px] font-semibold">
              {totalKg} / {trukUtama ? trukUtama.kapasitas_kg.toLocaleString("id-ID") : "-"} kg ({muatan}%)
            </p>
          </div>
          <p className="text-[14px] leading-[20px] text-[#4b5563]">
            Sisa ruang truk: {trukUtama ? Math.max(trukUtama.kapasitas_kg - totalKg, 0) : "-"} kg
          </p>
        </Card>
      </div>

      <div className="mt-4 flex items-start gap-4">
        {/* Kiri: tabel */}
        <Card className="w-[922px] shrink-0 overflow-hidden p-3">
          <div className="flex items-center justify-between px-2 pb-2">
            <div className="flex items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/c89e3762a2cc7f2f.svg" alt="" className="size-[26px]" />
              <p className="text-[22px] font-bold leading-[28px]">Pembagian Stok &amp; Rute</p>
            </div>
            <div className="flex gap-2">
              {([["semua", "Semua"], ["utama", "Pembeli Utama"], ["cadangan", "Pembeli Cadangan"]] as const).map(([t, l]) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={
                    "h-10 rounded-full px-4 text-[14px] font-semibold " +
                    (tab === t ? "bg-[#367d0c] text-white" : "border border-[#7a8879] bg-white text-[#111827]")
                  }
                >
                  {l}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-hidden rounded-[12px] border border-[#e2ece0]">
            <table className="w-full table-fixed text-left">
              <thead>
                <tr className="bg-[#e7f3e2] text-[16px] leading-[22px] text-[#111827]">
                  <th className="h-16 w-[210px] border-r border-[#e2ece0] px-3 font-semibold">Blok &amp; Petani</th>
                  <th className="h-16 w-[124px] border-r border-[#e2ece0] px-3 font-semibold">Pembeli</th>
                  <th className="h-16 w-[94px] border-r border-[#e2ece0] px-3 text-center font-semibold">Jumlah</th>
                  <th className="h-16 w-[146px] border-r border-[#e2ece0] px-3 text-center font-semibold">Truk &amp; Rute</th>
                  <th className="h-16 w-[162px] border-r border-[#e2ece0] px-3 font-semibold">Keterangan</th>
                  <th className="h-16 w-[160px] px-3 text-center font-semibold">Status</th>
                </tr>
              </thead>
              <tbody>
                {tampilDetail.map((d) => {
                  const a = asal(d);
                  return (
                    <tr key={d.id} className="border-t border-[#e2ece0] text-[16px] leading-[22px]">
                      <td className="h-[84px] border-r border-[#e2ece0] px-3 py-2">
                        <div className="flex items-center gap-2">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src="/figma/7b0bd4d522e60a15.png" alt="" className="size-14 rounded-[8px] object-cover" />
                          <p className="font-semibold leading-[22px]">
                            {a?.blok ?? "-"} •<br />{a?.petani ?? "-"}
                          </p>
                        </div>
                      </td>
                      <td className="h-[84px] border-r border-[#e2ece0] px-3 py-2">{namaPembeli(d)}</td>
                      <td className="h-[84px] border-r border-[#e2ece0] px-3 py-2 text-center font-semibold">{d.jumlah_kg} kg</td>
                      <td className="h-[84px] border-r border-[#e2ece0] px-3 py-2 text-center">{trukKode(d.truk_id)} • {ruteNama.replace("Rute ", "")}</td>
                      <td className="h-[84px] border-r border-[#e2ece0] px-3 py-2 text-[15px]">{d.alasan}</td>
                      <td className="h-[84px] px-3 py-2 text-center">
                        <Pill label={d.pembeli_cadangan_id ? "Pembeli Cadangan" : "Pesanan Utama"} tone={d.pembeli_cadangan_id ? "warning" : "success"} />
                      </td>
                    </tr>
                  );
                })}
                {tampilDetail.length === 0 && (
                  <tr><td colSpan={6} className="py-8 text-center text-[#4b5563]">Nggak ada alokasi di tab ini.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>

        {/* Kanan: pemeriksaan + keputusan */}
        <div className="flex w-[382px] flex-col gap-3">
          <div className="flex flex-col gap-[6px] rounded-[16px] border-[1.5px] border-[#d5e2d3] bg-[#e7f3e2] p-3">
            <div className="flex items-center gap-[10px]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/f0b605afffd6aa2c.svg" alt="" className="size-7" />
              <p className="text-[18px] font-semibold leading-[26px]">Ringkasan Pemeriksaan</p>
            </div>
            {[
              `Panen siap pakai terhitung (${totalKg} kg)`,
              "Pesanan & pembeli cadangan dalam 1 rute",
              kurang.length === 0 ? "Tidak ada pesanan yang kekurangan pasokan" : `${kurang.length} pesanan kekurangan pasokan`,
            ].map((t) => (
              <div key={t} className="flex items-center gap-2">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/figma/9f425f9292be4ef5.svg" alt="" className="size-6" />
                <p className="text-[14px] leading-[20px]">{t}</p>
              </div>
            ))}
            <button onClick={hitungUlang} disabled={busy} className="flex h-[44px] items-center justify-center gap-2 rounded-[12px] border border-[#367d0c] bg-[#f3f8f1]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/0d7739b1766450d0.svg" alt="" className="size-6" />
              <span className="text-[16px] font-semibold text-[#164121]">Hitung Ulang Saran</span>
            </button>
          </div>

          <div className="flex flex-col gap-2 rounded-[16px] border-[1.5px] border-[#d5e2d3] bg-white p-3 shadow-[0_1px_1px_#1118270a,0_3px_4.5px_#11182714]">
            <p className="text-[18px] font-semibold leading-[26px]">Keputusan Anda</p>
            <Btn
              onClick={setujui}
              disabled={!bisaSetujui || busy}
              variant={!bisaSetujui || busy ? "disabled" : "primary"}
              className="w-full"
            >
              {busy ? "Memproses..." : "Setujui & Buat Surat Jalan"}
            </Btn>
            <Btn variant="outline" onClick={bukaRevisi} disabled={!bisaRevisi || busy} className="w-full">
              Revisi Alokasi Manual
            </Btn>
            <Btn variant="outline" onClick={() => setSewa(true)} disabled={!bisaRevisi || busy} className="w-full">
              Sewa Truk Tambahan
            </Btn>
            <Btn variant="outline" onClick={batalDraf} disabled={!bisaRevisi || busy} className="w-full">
              Batalkan Draf
            </Btn>
            <p className="text-[13px] leading-[18px] text-[#4b5563]">
              Setelah disetujui, surat jalan dibuat dan bisa diproses di halaman Pengiriman.
            </p>
          </div>
        </div>
      </div>

      {/* Modal revisi alokasi (UC-3.3) */}
      {revisi && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/40" onClick={() => setRevisi(false)}>
          <Card className="flex max-h-[85vh] w-[560px] flex-col gap-4 overflow-auto p-5" onClick={(e) => e.stopPropagation()}>
            <p className="text-[20px] font-bold leading-[28px]">Revisi Alokasi Manual</p>
            <form onSubmit={simpanRevisi} className="flex flex-col gap-3">
              {detail.map((d) => (
                <label key={d.id} className="flex items-center gap-3 text-[14px]">
                  <span className="flex-1">{namaPembeli(d)} · {asal(d)?.blok ?? "-"}</span>
                  <input
                    type="number"
                    min="0"
                    step="0.1"
                    required
                    value={formRevisi[d.id] ?? ""}
                    onChange={(e) => setFormRevisi({ ...formRevisi, [d.id]: e.target.value })}
                    className="h-11 w-[120px] rounded-xl border border-[#7a8879] px-3 text-[16px]"
                  />
                  <span className="w-[24px]">kg</span>
                </label>
              ))}
              <label className="flex flex-col gap-1 text-[14px]">
                Alasan revisi
                <input value={alasanRevisi} onChange={(e) => setAlasanRevisi(e.target.value)} required className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <p className="text-[13px] leading-[18px] text-[#4b5563]">Total alokasi tidak boleh melebihi stok lot yang tersedia.</p>
              <div className="flex justify-end gap-2">
                <Btn variant="outline" onClick={() => setRevisi(false)}>Batal</Btn>
                <Btn type="submit" disabled={busy}>{busy ? "Menyimpan..." : "Simpan Revisi"}</Btn>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* Modal sewa truk (UC-2.2) */}
      {sewa && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/40" onClick={() => setSewa(false)}>
          <Card className="flex w-[520px] flex-col gap-4 p-5" onClick={(e) => e.stopPropagation()}>
            <p className="text-[20px] font-bold leading-[28px]">Sewa Truk Tambahan</p>
            <form onSubmit={simpanSewa} className="flex flex-col gap-3">
              <label className="flex flex-col gap-1 text-[14px]">
                Kode truk sewa
                <input value={formSewa.kode} onChange={(e) => setFormSewa({ ...formSewa, kode: e.target.value })} required placeholder="SEWA-1" className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <label className="flex flex-col gap-1 text-[14px]">
                Kapasitas (kg)
                <input type="number" min="1" step="0.1" required value={formSewa.kapasitas} onChange={(e) => setFormSewa({ ...formSewa, kapasitas: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <label className="flex flex-col gap-1 text-[14px]">
                Biaya per trip (Rp)
                <input type="number" min="0" step="0.01" required value={formSewa.biaya} onChange={(e) => setFormSewa({ ...formSewa, biaya: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <p className="text-[13px] leading-[18px] text-[#4b5563]">Truk sewa masuk daftar truk dan rencana kirim dihitung ulang otomatis.</p>
              <div className="flex justify-end gap-2">
                <Btn variant="outline" onClick={() => setSewa(false)}>Batal</Btn>
                <Btn type="submit" disabled={busy}>{busy ? "Memproses..." : "Sewa & Hitung Ulang"}</Btn>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
