"use client";

import { useCallback, useEffect, useState } from "react";
import { api, rupiah } from "@/lib/api";
import { Card, Pill, PageHeader, Btn, AI_GRADIENT } from "@/components/harvyn";

type Rekap = { tanggal: string; cuaca: string | null; keuntungan_rencana: number | null; keuntungan_aktual: number | null; diagnosis: string | null; status?: string };
type Selisih = { komponen: string; rencana: number; aktual: number; dampak_rupiah: number; pesanan_id: number };
type Saran = { id: number; nama_parameter: string; nilai_lama: number; nilai_baru: number; alasan: string; status: string };
type Pesanan = { id: number; pembeli: string; jumlah_kg: number; harga_per_kg: number; status: string };

/* Skala grafik mengikuti angkanya, termasuk saat rugi. Bidang gambarnya 144px, dari y=12 sampai y=156. */
function buatSkala(...nilai: number[]) {
  const atas = Math.max(0, ...nilai);
  const bawah = Math.min(0, ...nilai);
  const kasar = Math.max((atas - bawah) * 1.15, 200000) / 4;
  const pangkat = 10 ** Math.floor(Math.log10(kasar));
  const langkah = [1, 2, 2.5, 5, 10].map((k) => k * pangkat).find((x) => x >= kasar) ?? kasar;
  const min = Math.floor(bawah / langkah) * langkah;
  const max = Math.max(Math.ceil((atas * 1.15) / langkah) * langkah, langkah);
  const y = (v: number) => 12 + ((max - v) / (max - min)) * 144;
  const garis = Array.from({ length: Math.round((max - min) / langkah) + 1 }, (_, i) => max - i * langkah);
  return { y, garis };
}
const labelSumbu = (v: number) => {
  const angka = (x: number) => x.toLocaleString("id-ID", { maximumFractionDigits: 2 });
  return v === 0 ? "0" : Math.abs(v) >= 1e6 ? `${angka(v / 1e6)} jt` : `${angka(v / 1e3)} rb`;
};

type Belum = { pesanan_id: number; kg_dikirim: number; harga_per_kg: number; biaya_transport: number };

const HARI = new Date().toLocaleDateString("sv-SE");  // tanggal di laptop, bukan UTC
const KOSONG = { pesanan_id: "", kg_dikirim: "", kg_diterima: "", harga: "", transport: "" };

export default function LaporanPage() {
  const [tanggal, setTanggal] = useState(HARI);
  const [rekap, setRekap] = useState<Rekap | null>(null);
  const [selisih, setSelisih] = useState<Selisih[]>([]);
  const [saran, setSaran] = useState<Saran[]>([]);
  const [pesanan, setPesanan] = useState<Pesanan[]>([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [tambah, setTambah] = useState(false);
  const [tinjau, setTinjau] = useState<Saran | null>(null);
  const [form, setForm] = useState(KOSONG);
  const [belum, setBelum] = useState<Belum[]>([]);
  const [ubah, setUbah] = useState(false);
  const [toast, setToast] = useState("");

  const load = useCallback(async (t: string) => {
    setErr("");
    try {
      const r = await api<{ rekap: Rekap; selisih: Selisih[]; saran: Saran[] }>(`/rekap/${t}`);
      setRekap(r.rekap);
      setSelisih(r.selisih);
      setSaran(r.saran);
    } catch (e) {
      setRekap(null);
      setSelisih([]);
      setSaran([]);
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }, []);

  const muatPesanan = useCallback(() => {
    api<Pesanan[]>("/pesanan").then(setPesanan).catch(() => {});
    api<{ belum: Belum[] }>("/b/evaluasi").then((r) => setBelum(r.belum)).catch(() => {});
  }, []);

  useEffect(() => {
    load(tanggal);
    muatPesanan();
  }, [load, muatPesanan, tanggal]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 3000);
    return () => clearTimeout(t);
  }, [toast]);

  async function bandingkan() {
    setErr("");
    setBusy(true);
    try {
      await api(`/rekap/${tanggal}/bandingkan`, { method: "POST" });
      await load(tanggal);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  function bukaTambah() {
    setUbah(false);
    setForm(KOSONG);
    setErr("");
    setTambah(true);
  }

  /* Isian awal dari rencana, jadi admin tinggal membetulkan yang berbeda. */
  function pilihPesanan(id: string) {
    const b = belum.find((x) => x.pesanan_id === Number(id));
    setForm(b ? { pesanan_id: id, kg_dikirim: String(b.kg_dikirim), kg_diterima: "", harga: String(b.harga_per_kg), transport: String(b.biaya_transport) } : { ...KOSONG, pesanan_id: id });
  }

  function bukaUbah(id: number) {
    const nilai = (k: string) => selisih.find((s) => s.pesanan_id === id && s.komponen === k)?.aktual ?? 0;
    const dikirim = nilai("volume");
    setUbah(true);
    setErr("");
    setForm({
      pesanan_id: String(id),
      kg_dikirim: String(dikirim),
      kg_diterima: String(Math.round(dikirim * (1 - nilai("susut")) * 10) / 10),
      harga: String(nilai("harga")),
      transport: String(nilai("transport")),
    });
    setTambah(true);
  }

  async function kirimRealisasi(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      await api("/realisasi", {
        method: "POST",
        body: JSON.stringify({
          pesanan_id: Number(form.pesanan_id),
          kg_dikirim: Number(form.kg_dikirim),
          kg_diterima: Number(form.kg_diterima),
          harga_final_per_kg: Number(form.harga),
          biaya_transport: Number(form.transport),
          hasil: Number(form.kg_diterima) === 0 ? "ditolak" : "penuh",
        }),
      });
      setTambah(false);
      setForm(KOSONG);
      setToast("Realisasi tersimpan");
      muatPesanan();
      await bandingkan();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  async function putuskanSaran(id: number, aksi: "terima" | "tolak") {
    setErr("");
    try {
      await api(`/saran/${id}/${aksi}`, { method: "POST", body: aksi === "tolak" ? JSON.stringify({ alasan: "biarkan saja" }) : "{}" });
      setSaran((xs) => xs.map((x) => (x.id === id ? { ...x, status: aksi === "terima" ? "diterima" : "ditolak" } : x)));
      setToast(aksi === "terima" ? "Saran parameter diterima" : "Saran diabaikan");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    }
  }

  /* UC-4.5 — tutup hari: kunci rekap, nggak bisa diubah lagi. */
  async function tutupHari() {
    if (!rekap) return;
    if (!confirm(`Tutup hari ${tanggal}? Rekap terkunci dan tidak bisa diubah lagi.`)) return;
    setErr("");
    setBusy(true);
    try {
      await api(`/rekap/${tanggal}/tutup`, { method: "POST" });
      setToast(`Rekap ${tanggal} sudah ditutup`);
      await load(tanggal);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Gagal");
    } finally {
      setBusy(false);
    }
  }

  type Audit = { id: number; waktu: string; pelaku: string; aksi: string; nama_tabel: string; baris_id: string | null; alasan: string | null };
  const [audit, setAudit] = useState<Audit[]>([]);
  useEffect(() => {
    api<Audit[]>("/audit").then(setAudit).catch(() => {});
  }, [tanggal]);

  const rencana = rekap?.keuntungan_rencana ?? 0;
  const aktual = rekap?.keuntungan_aktual ?? 0;
  const delta = aktual - rencana;
  const deltaPct = rencana ? Math.round((delta / rencana) * 100) : 0;
  const terkunci = rekap?.status === "ditutup";
  const susut = selisih.find((s) => s.komponen === "susut");
  const susutTarget = susut ? susut.rencana * 100 : 5;
  const ongkos = selisih.filter((s) => s.komponen === "transport");
  const transport = ongkos.length
    ? ongkos.reduce((a, s) => ({ rencana: a.rencana + s.rencana, aktual: a.aktual + s.aktual, dampak_rupiah: a.dampak_rupiah + s.dampak_rupiah }), { rencana: 0, aktual: 0, dampak_rupiah: 0 })
    : null;
  const saranMenunggu = saran.filter((s) => s.status === "menunggu");
  const namaPesanan = (id: number) => pesanan.find((p) => p.id === id)?.pembeli ?? `Pesanan #${id}`;
  const totalKirim = selisih.filter((s) => s.komponen === "volume").reduce((a, s) => a + s.aktual, 0);
  const totalTerima = selisih.filter((s) => s.komponen === "susut").reduce((a, s) => a + (1 - s.aktual) * (selisih.find((v) => v.pesanan_id === s.pesanan_id && v.komponen === "volume")?.aktual ?? 0), 0);
  const susutPct = totalKirim ? Math.round((1 - totalTerima / totalKirim) * 1000) / 10 : 0;
  const skala = buatSkala(rencana, aktual);
  const dipilih = pesanan.find((p) => p.id === Number(form.pesanan_id));
  const hargaJanggal = !!dipilih && Number(form.harga) > 0 && (Number(form.harga) > dipilih.harga_per_kg * 1.5 || Number(form.harga) < dipilih.harga_per_kg * 0.5);
  const pilihan = ubah ? pesanan.filter((p) => p.id === Number(form.pesanan_id)) : pesanan.filter((p) => belum.some((b) => b.pesanan_id === p.id));

  return (
    <div className="relative min-h-screen bg-white px-6 py-7">
      <PageHeader
        title="Laporan & Evaluasi"
        subtitle="Bandingkan rencana vs kenyataan pengiriman, lihat penyebab selisih, dan putuskan saran parameter."
        right={
          <div className="flex items-center gap-3">
            {terkunci && <Pill label="Terkunci" tone="warning" />}
            <input
              type="date"
              value={tanggal}
              onChange={(e) => setTanggal(e.target.value)}
              className="h-11 rounded-full border border-[#e2ece0] bg-white px-4 text-[16px] font-semibold"
            />
            <Btn onClick={bukaTambah} disabled={terkunci} variant="outline">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/61f751e18b9fb169.svg" alt="" className="size-5" />
              Tambah Data
            </Btn>
            <Btn onClick={bandingkan} disabled={busy || terkunci} className="w-[252px]">{busy ? "Menghitung..." : "Simpan Laporan"}</Btn>
            <Btn onClick={tutupHari} disabled={busy || !rekap || terkunci} variant="outline">Tutup Hari</Btn>
          </div>
        }
      />

      {err && <p className="mt-3 rounded-lg bg-[#fee2e2] px-4 py-2 text-[14px] text-[#991b1b]">{err}</p>}

      {/* 4 KPI */}
      <div className="mt-4 flex items-start gap-6">
        <Card className="flex h-[168px] w-[320px] items-center gap-4 p-5">
          <div className="flex size-[72px] shrink-0 items-center justify-center rounded-full bg-[#e7f3e2]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/cb247877796f3a32.svg" alt="" className="size-10" />
          </div>
          <div>
            <p className="text-[14px] leading-[20px] text-[#4b5563]">Keuntungan Rencana</p>
            <p className="text-[32px] font-bold leading-[40px] tracking-[-0.5px]">{rupiah(rencana)}</p>
          </div>
        </Card>
        <Card className="flex h-[168px] w-[336px] items-center gap-4 border-[#d5e2d3] bg-[#367d0c] p-5" style={{ background: AI_GRADIENT }}>
          <div className="flex size-12 shrink-0 items-center justify-center rounded-full bg-white/20">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/e305c422f8605b49.svg" alt="" className="size-11" />
          </div>
          <div>
            <p className="text-[14px] leading-[20px] text-white">Keuntungan Sebenarnya</p>
            <p className="text-[32px] font-bold leading-[40px] tracking-[-0.5px] text-white">
              {rekap?.keuntungan_aktual == null ? "—" : rupiah(aktual)}
            </p>
            {rekap?.keuntungan_aktual == null && (
              <p className="text-[12px] leading-[18px] text-white/80">Menunggu realisasi</p>
            )}
          </div>
        </Card>
        <Card className="flex h-[168px] w-[332px] items-center gap-4 p-5">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/figma/9cf3b950ca644913.svg" alt="" className="size-24 shrink-0" />
          <div>
            <p className="text-[14px] leading-[20px] text-[#4b5563]">Susut Sebenarnya</p>
            <p className="text-[32px] font-bold leading-[40px] tracking-[-0.5px]">{susut ? `${susutPct.toFixed(1).replace(".", ",")}%` : "-"}</p>
            <p className="text-[12px] leading-[18px] text-[#4b5563]">Batas normal: {susutTarget.toFixed(1).replace(".", ",")}%</p>
          </div>
        </Card>
        <Card className="flex h-[168px] w-[320px] flex-col justify-center gap-1 p-5">
          <p className="text-[14px] leading-[20px] text-[#4b5563]">Berat diterima</p>
          <p className="text-[32px] font-bold leading-[40px] tracking-[-0.5px]">{totalKirim ? `${Math.round(totalTerima)} kg` : "-"}</p>
          <p className="text-[12px] leading-[18px] text-[#4b5563]">dari {totalKirim ? `${totalKirim} kg` : "-"} dikirim</p>
        </Card>
      </div>

      {/* Chart rencana vs sebenarnya */}
      <Card className="mt-6 flex w-full flex-col gap-4 p-6">
        <div className="flex items-center justify-between">
          <p className="text-[22px] font-bold leading-[28px]">Perbandingan Keuntungan (Rencana vs. Sebenarnya)</p>
          <div className="flex items-center gap-4 text-[16px]">
            <span className="flex items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/f8b6fc3a4d1277bf.svg" alt="" className="size-3" />
              Rencana ({rupiah(rencana)})
            </span>
            <span className="flex items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/6c0496b9353b7332.svg" alt="" className="size-3" />
              Sebenarnya ({rupiah(aktual)})
            </span>
          </div>
        </div>

        <div className="flex items-center gap-6">
          <div className="relative h-[188px] w-[968px] shrink-0">
            {skala.garis.map((v) => (
              <div key={v}>
                <p className="absolute left-0 w-[56px] text-right text-[14px] leading-[20px] text-[#4b5563]" style={{ top: skala.y(v) - 10 }}>
                  {labelSumbu(v)}
                </p>
                <div className={"absolute left-16 right-0 h-px " + (v === 0 ? "bg-[#7a8879]" : "bg-[#e2ece0]")} style={{ top: skala.y(v) }} />
              </div>
            ))}
            {([
              ["Rencana", rencana, 156, "border border-[#49a010] bg-[#e7f3e2]"],
              ["Sebenarnya", aktual, 606, aktual < 0 ? "bg-[#dc2626]" : "bg-[#49a010]"],
            ] as const).map(([nama, nilai, left, warna]) => (
              <div key={nama}>
                <div
                  className={`absolute ${nilai < 0 ? "rounded-b-[8px]" : "rounded-t-[8px]"} ${warna}`}
                  style={{ left, width: 264, top: skala.y(Math.max(nilai, 0)), height: Math.abs(skala.y(nilai) - skala.y(0)) }}
                />
                <p className="absolute w-[264px] text-center text-[16px] font-semibold leading-[22px]" style={{ left, top: skala.y(Math.max(nilai, 0)) - 26 }}>
                  {rupiah(nilai)}
                </p>
                <p className="absolute w-[264px] text-center text-[16px] leading-[22px]" style={{ left, top: 164 }}>{nama}</p>
              </div>
            ))}
          </div>

          {/* Dampak ongkos */}
          <div className="flex h-[136px] w-[280px] shrink-0 items-center gap-3 rounded-[12px] border border-[#d5e2d3] bg-[#e7f3e2] p-5 shadow-[0_1px_5px_#1118270d]">
            <div className="flex size-14 shrink-0 items-center justify-center rounded-full bg-white">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/7cf7a7959d10337a.svg" alt="" className="size-8" />
            </div>
            <div className="min-w-0">
              <p className="text-[22px] font-bold leading-[28px] tracking-[-0.5px]">
                {transport ? rupiah(transport.dampak_rupiah) : "-"}
              </p>
              <p className="text-[14px] leading-[20px] text-[#4b5563]">Ongkos kirim saat hujan</p>
            </div>
          </div>
        </div>
      </Card>

      <div className="mt-6 flex items-start gap-6">
        <div className="flex w-[712px] shrink-0 flex-col gap-4">
          {/* Insight */}
          <div className="flex flex-col gap-[6px]">
            <p className="text-[16px] font-semibold leading-[22px]">
              {delta === 0 ? "Keuntungan sesuai rencana" : delta < 0 ? "Keuntungan di bawah rencana" : "Keuntungan di atas rencana"}
            </p>
            <div className="flex items-center justify-between">
              <p className="text-[26px] font-bold leading-[34px] tracking-[-0.5px]" style={{ color: delta < 0 ? "#991b1b" : "#164121" }}>
                {delta < 0 ? "−" : delta > 0 ? "+" : ""}{rupiah(Math.abs(delta))}
              </p>
              <Pill label={`${deltaPct > 0 ? "+" : ""}${deltaPct}%`} tone={delta < 0 ? "warning" : "success"} />
            </div>
            <div className="flex gap-3">
              <div className="flex w-[242px] flex-col gap-[2px] rounded-[12px] border border-[#e2ece0] bg-white p-[10px]">
                <p className="text-[14px] leading-[20px] text-[#4b5563]">Ongkos kirim saat hujan</p>
                <p className="text-[18px] font-semibold leading-[26px] text-[#854d0e]">
                  {transport && transport.rencana ? `${(transport.aktual / transport.rencana).toLocaleString("id-ID", { maximumFractionDigits: 1 })}× perkiraan` : "-"}
                </p>
              </div>
              <div className="flex w-[242px] flex-col gap-[2px] rounded-[12px] border border-[#e2ece0] bg-white p-[10px]">
                <p className="text-[14px] leading-[20px] text-[#4b5563]">Susut · batas {susutTarget.toFixed(1).replace(".", ",")}%</p>
                <p className="text-[18px] font-semibold leading-[26px]" style={{ color: susutPct > susutTarget ? "#854d0e" : "#164121" }}>
                  {susut ? `${susutPct.toFixed(1).replace(".", ",")}%` : "-"}
                </p>
              </div>
            </div>
            {rekap?.diagnosis && <p className="text-[14px] leading-[20px] text-[#4b5563]">{rekap.diagnosis}</p>}
          </div>

          {/* Tabel realisasi */}
          <div className="flex flex-col gap-3">
            <p className="text-[18px] font-semibold leading-[26px]">Catat Hasil Pengiriman</p>
            <div className="overflow-hidden rounded-[12px] border border-[#e2ece0]">
              <table className="w-full table-fixed text-left">
                <thead>
                  <tr className="bg-[#e7f3e2] text-[14px] leading-[20px] text-[#111827]">
                    <th className="h-12 w-[166px] px-3 font-semibold">Pembeli</th>
                    <th className="h-12 w-[146px] px-3 font-semibold">Dikirim</th>
                    <th className="h-12 w-[160px] px-3 font-semibold">Diterima</th>
                    <th className="h-12 w-[172px] px-3 font-semibold">Dampak</th>
                    <th className="h-12 w-[68px] px-3 font-semibold">Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {selisih.filter((s) => s.komponen === "volume").map((v, i) => {
                    const s = selisih.find((x) => x.pesanan_id === v.pesanan_id && x.komponen === "susut");
                    const dampak = selisih.filter((x) => x.pesanan_id === v.pesanan_id).reduce((a, x) => a + x.dampak_rupiah, 0);
                    return (
                      <tr key={`${v.pesanan_id}-${i}`} className="border-t border-[#e2ece0] text-[16px] leading-[22px]">
                        <td className="h-[72px] px-3 font-semibold">{namaPesanan(v.pesanan_id)}</td>
                        <td className="h-[72px] px-3">{v.aktual} kg</td>
                        <td className="h-[72px] px-3">{s ? `${Math.round((1 - s.aktual) * v.aktual)} kg` : "-"}</td>
                        <td className="h-[72px] px-3" style={{ color: dampak < 0 ? "#991b1b" : "#164121" }}>
                          {rupiah(dampak)}
                        </td>
                        <td className="h-[72px] px-3">
                          <button onClick={() => bukaUbah(v.pesanan_id)} className="h-9 w-[60px] rounded-[8px] border border-[#367d0c] bg-white text-[14px] font-semibold">
                            Ubah
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                  {selisih.length === 0 && (
                    <tr><td colSpan={5} className="py-8 text-center text-[16px] text-[#4b5563]">
                      Belum ada data realisasi buat tanggal {tanggal}. Klik <strong>Tambah Data</strong> dulu.
                    </td></tr>
                  )}
                </tbody>
              </table>
            </div>
            <p className="text-[14px] leading-[20px] text-[#4b5563]">Persentase susut dan keuntungan dihitung otomatis.</p>
          </div>

          {/* Panel AI */}
          <Card className="flex flex-col gap-3 p-5">
            <div className="flex items-center gap-3">
              <div className="flex size-10 items-center justify-center rounded-full" style={{ background: AI_GRADIENT }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/figma/8a2f628177117539.svg" alt="" className="size-6" />
              </div>
              <div>
                <p className="text-[18px] font-semibold leading-[26px]">Asisten HARVYN</p>
                <p className="text-[14px] leading-[20px] text-[#4b5563]">Evaluasi pengiriman hari ini</p>
              </div>
            </div>
            <p className="text-[15px] leading-[21px]">
              {rekap?.diagnosis || (selisih.length ? "Selisih sudah dihitung. Cek rincian di bawah." : "Belum ada realisasi buat tanggal ini. Tambah data dulu supaya bisa dibandingkan.")}
            </p>
          </Card>
        </div>

        {/* Panel usulan parameter */}
        <Card className="flex w-[496px] shrink-0 flex-col gap-3 p-5">
          <p className="text-[18px] font-semibold leading-[26px]">Usulan Penyesuaian</p>
          {saranMenunggu.length === 0 && (
            <p className="text-[15px] leading-[22px] text-[#4b5563]">Nggak ada usulan parameter yang menunggu keputusan.</p>
          )}
          {saranMenunggu.slice(0, 3).map((s) => (
            <div key={s.id} className="flex flex-col gap-2 rounded-[12px] border border-[#e2ece0] bg-white p-3">
              <p className="text-[16px] font-semibold leading-[22px]">
                {s.nama_parameter === "tambahan_transport_hujan" ? "Cadangan biaya hujan" : s.nama_parameter}: {s.nilai_lama} → {s.nilai_baru}
              </p>
              <p className="text-[14px] leading-[20px] text-[#4b5563]">{s.alasan}</p>
              <div className="flex gap-2">
                <Btn className="h-9 px-3 text-[14px]" onClick={() => setTinjau(s)}>Tinjau usulan</Btn>
                <Btn variant="outline" className="h-9 px-3 text-[14px]" onClick={() => putuskanSaran(s.id, "tolak")}>Biarkan saja</Btn>
              </div>
            </div>
          ))}
          {saran.filter((s) => s.status !== "menunggu").length > 0 && (
            <div className="flex flex-col gap-2">
              <p className="text-[14px] font-semibold text-[#4b5563]">Sudah diputuskan</p>
              {saran.filter((s) => s.status !== "menunggu").map((s) => (
                <div
                  key={s.id}
                  className={
                    "flex flex-col gap-1 rounded-[12px] border p-4 " +
                    (s.status === "diterima"
                      ? "border-[#e2ece0] bg-[#e7f3e2]"
                      : "border-[#e2ece0] bg-[#f5f5f5]")
                  }
                >
                  <p className={"text-[18px] font-semibold leading-[26px] " + (s.status === "diterima" ? "text-[#164121]" : "text-[#4b5563]")}>
                    {s.status === "diterima" ? "Usulan diterima" : "Usulan tidak diterapkan"}
                  </p>
                  {s.status === "diterima" ? (
                    <p className="text-[26px] font-bold leading-[34px] tracking-[-0.5px] text-[#164121]">
                      {rupiah(s.nilai_baru - s.nilai_lama)}
                    </p>
                  ) : (
                    <p className="text-[16px] font-semibold leading-[22px]">Cadangan biaya tetap</p>
                  )}
                  <p className="text-[14px] leading-[20px] text-[#4b5563]">
                    {s.status === "diterima"
                      ? "Cadangan biaya hujan berlaku untuk rencana kirim berikutnya. Laporan hari ini tidak berubah."
                      : "Data Koperasi tidak berubah. Laporan hari ini tetap tersimpan."}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Audit log: jejak semua aksi admin (UC-4.5) */}
      <Card className="mt-6 flex w-full flex-col gap-3 p-5">
        <p className="text-[18px] font-semibold leading-[26px]">Riwayat Aksi (Audit Log)</p>
        <div className="overflow-hidden rounded-[12px] border border-[#e2ece0]">
          <table className="w-full table-fixed text-left">
            <thead>
              <tr className="bg-[#e7f3e2] text-[14px] leading-[20px] text-[#111827]">
                <th className="h-11 w-[170px] px-3 font-semibold">Waktu</th>
                <th className="h-11 w-[110px] px-3 font-semibold">Pelaku</th>
                <th className="h-11 w-[220px] px-3 font-semibold">Aksi</th>
                <th className="h-11 w-[160px] px-3 font-semibold">Objek</th>
                <th className="h-11 px-3 font-semibold">Alasan</th>
              </tr>
            </thead>
            <tbody>
              {audit.slice(0, 20).map((a) => (
                <tr key={a.id} className="border-t border-[#e2ece0] text-[14px] leading-[20px]">
                  <td className="px-3 py-2">{new Date(a.waktu + "Z").toLocaleString("id-ID", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}</td>
                  <td className="px-3 py-2">{a.pelaku}</td>
                  <td className="px-3 py-2 font-semibold">{a.aksi}</td>
                  <td className="px-3 py-2">{a.nama_tabel}{a.baris_id != null ? ` #${a.baris_id}` : ""}</td>
                  <td className="truncate px-3 py-2 text-[#4b5563]">{a.alasan ?? "-"}</td>
                </tr>
              ))}
              {audit.length === 0 && (
                <tr><td colSpan={5} className="py-6 text-center text-[15px] text-[#4b5563]">Belum ada aksi tercatat.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {tambah && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/40" onClick={() => setTambah(false)}>
          <Card className="flex w-[480px] flex-col gap-4 p-5" onClick={(e) => e.stopPropagation()}>
            <p className="text-[20px] font-bold leading-[28px]">{ubah ? "Ubah Data Realisasi" : "Tambah Data Realisasi"}</p>
            {!ubah && pilihan.length === 0 && (
              <p className="text-[14px] leading-[20px] text-[#4b5563]">Belum ada pesanan yang sudah berangkat dan menunggu dicatat. Untuk membetulkan yang lama, tekan Ubah di tabel.</p>
            )}
            {err && <p className="rounded-lg bg-[#fee2e2] px-4 py-2 text-[14px] text-[#991b1b]">{err}</p>}
            <form onSubmit={kirimRealisasi} className="flex flex-col gap-3">
              <label className="flex flex-col gap-1 text-[14px]">
                Pesanan
                <select required disabled={ubah} value={form.pesanan_id} onChange={(e) => pilihPesanan(e.target.value)} className="h-11 rounded-xl border border-[#7a8879] bg-white px-3 text-[16px]">
                  <option value="">Pilih pesanan…</option>
                  {pilihan.map((p) => (
                    <option key={p.id} value={p.id}>#{p.id} {p.pembeli}, {p.jumlah_kg} kg</option>
                  ))}
                </select>
              </label>
              <label className="flex flex-col gap-1 text-[14px]">
                Berat dikirim (kg)
                <input required type="number" step="0.1" min="0.1" value={form.kg_dikirim} onChange={(e) => setForm({ ...form, kg_dikirim: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <label className="flex flex-col gap-1 text-[14px]">
                Berat diterima (kg)
                <input required type="number" step="0.1" min="0" max={form.kg_dikirim || undefined} value={form.kg_diterima} onChange={(e) => setForm({ ...form, kg_diterima: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <label className="flex flex-col gap-1 text-[14px]">
                Harga akhir per kg (Rp), bukan harga total
                <input required type="number" min="1" value={form.harga} onChange={(e) => setForm({ ...form, harga: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              {hargaJanggal && dipilih && (
                <p role="alert" className="rounded-lg bg-[#fef9c3] px-4 py-2 text-[14px] text-[#854d0e]">
                  Harga pesanan ini {rupiah(dipilih.harga_per_kg)} per kg. Pastikan yang diisi harga satu kilo, bukan harga total.
                </p>
              )}
              <label className="flex flex-col gap-1 text-[14px]">
                Ongkos kirim untuk pesanan ini (Rp)
                <input required type="number" min="0" value={form.transport} onChange={(e) => setForm({ ...form, transport: e.target.value })} className="h-11 rounded-xl border border-[#7a8879] px-3 text-[16px]" />
              </label>
              <div className="flex justify-end gap-2">
                <Btn variant="outline" onClick={() => setTambah(false)}>Batal</Btn>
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

      {tinjau && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111827]/48" onClick={() => setTinjau(null)}>
          <div
            className="flex w-[560px] flex-col overflow-hidden rounded-[16px] border border-[#e2ece0] bg-white shadow-[0px_1px_3px_#1118270a,0px_4px_14px_#1118271a]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex h-[80px] items-center gap-3 px-5 py-4" style={{ background: AI_GRADIENT }}>
              <div className="flex size-[44px] items-center justify-center rounded-full border border-white" style={{ background: AI_GRADIENT }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/figma/8a2f628177117539.svg" alt="" className="size-6" />
              </div>
              <div className="flex flex-col gap-[2px] text-white">
                <p className="text-[22px] font-bold leading-[28px]">Tinjau usulan biaya hujan</p>
                <p className="text-[14px] leading-[20px]">Rekomendasi Asisten HARVYN</p>
              </div>
            </div>
            <div className="flex flex-col gap-4 p-6">
              <div className="flex h-[66px] items-center gap-3 rounded-[12px] bg-[#e7f3e2] p-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/figma/0aa11b27f3043122.svg" alt="" className="size-8" />
                <div className="flex flex-col gap-[2px]">
                  <p className="text-[16px] font-semibold leading-[22px] text-[#164121]">
                    {tinjau.nama_parameter === "tambahan_transport_hujan" ? "Ongkos kirim saat hujan meningkat" : tinjau.nama_parameter}
                  </p>
                  <p className="text-[14px] leading-[20px] text-[#4b5563]">3× dari perkiraan; susut aktual 5,2%.</p>
                </div>
              </div>
              <div className="flex h-[84px] items-center justify-between rounded-[12px] border border-[#e2ece0] bg-white px-4">
                <div className="flex flex-col gap-[2px]">
                  <p className="text-[16px] font-semibold leading-[22px]">Tambahan cadangan</p>
                  <p className="text-[14px] leading-[20px] text-[#4b5563]">Untuk kondisi hujan</p>
                </div>
                <p className="text-[26px] font-bold leading-[34px] tracking-[-0.5px] text-[#164121]">
                  {rupiah(tinjau.nilai_baru - tinjau.nilai_lama)}
                </p>
              </div>
              <div className="flex flex-col gap-1 rounded-[12px] bg-[#e7f3e2] p-3">
                <p className="text-[16px] font-semibold leading-[22px] text-[#164121]">Apa yang akan berubah?</p>
                <p className="text-[14px] leading-[20px] text-[#4b5563]">
                  Cadangan biaya di Data Koperasi diperbarui untuk rencana berikutnya. Laporan hari ini tetap sama.
                </p>
              </div>
              <div className="flex h-[44px] gap-3">
                <Btn variant="outline" className="h-11 flex-1" onClick={() => setTinjau(null)}>Kembali</Btn>
                <Btn className="h-11 flex-1" onClick={() => { putuskanSaran(tinjau.id, "terima"); setTinjau(null); }}>Terima usulan</Btn>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
