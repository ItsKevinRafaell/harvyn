"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, rupiah } from "@/lib/api";
import { Card, Pill, WARNING_BG, WARNING_TEXT, AI_GRADIENT, CARD_SHADOW } from "@/components/harvyn";
import { Lonceng } from "@/components/lonceng";

type Panen = { id: number; berat_kg: number; qty_sisa_kg: number; status: string; blok: string; petani: string | null; tanggal_panen: string };
type Pesanan = { id: number; jumlah_kg: number; status: string; pembeli: string; tanggal_kirim: string | null };
type Rekomendasi = { id: number; tanggal: string; status: string; keuntungan_perkiraan: number | null };
type Sj = { id: number; nomor: string; status: string };

/* 7 hari: lima hari lalu sampai besok, karena pesanan biasanya dikirim besok. */
const tujuhHari = () => Array.from({ length: 7 }, (_, i) => {
  const t = new Date();
  t.setDate(t.getDate() - 5 + i);
  return { iso: t.toLocaleDateString("sv-SE"), d: t.toLocaleDateString("id-ID", { weekday: "short" }) };
});
const PLOT_H = 171;

export default function BerandaPage() {
  const [panenAll, setPanenAll] = useState<Panen[]>([]);
  const [pesanan, setPesanan] = useState<Pesanan[]>([]);
  const [rek, setRek] = useState<Rekomendasi[]>([]);
  const [sj, setSj] = useState<Sj[]>([]);
  const [laporanWa, setLaporanWa] = useState<{ petani: string }[]>([]);
  const [cuaca, setCuaca] = useState<"normal" | "hujan">("normal");

  useEffect(() => {
    api<Panen[]>("/panen").then(setPanenAll).catch(() => {});
    api<Pesanan[]>("/pesanan").then(setPesanan).catch(() => {});
    api<Rekomendasi[]>("/rekomendasi").then(setRek).catch(() => {});
    api<Sj[]>("/surat-jalan").then(setSj).catch(() => {});
    api<{ petani: string }[]>("/b/laporan").then(setLaporanWa).catch(() => {});
    // cuaca = satu sumber kebenaran di DB (parameter_koperasi), dibaca balik saat load
    api<{ nilai: string | null }>("/parameter/cuaca_hari_ini")
      .then((r) => r.nilai === "hujan" && setCuaca("hujan"))
      .catch(() => {});
  }, []);

  const ubahCuaca = (v: "normal" | "hujan") => {
    setCuaca(v);
    api("/parameter", { method: "POST", body: JSON.stringify({ nama: "cuaca_hari_ini", nilai_baru: v, alasan: "diubah dari beranda" }) }).catch(() => {});
  };

  const stok = panenAll.filter((p) => p.status === "valid").reduce((s, p) => s + p.qty_sisa_kg, 0);
  const lotDicek = panenAll.filter((p) => p.status === "anomaly" || p.status === "pending");
  const perluDicek = lotDicek.length + laporanWa.length;
  const valid = pesanan.filter((p) => ["validated", "allocated", "dispatched"].includes(p.status));
  // Stok pesanan yang sudah disetujui telah dipotong, jadi yang dibandingkan hanya yang belum.
  const butuh = valid.filter((p) => p.status === "validated").reduce((s, p) => s + p.jumlah_kg, 0);
  const terpenuhi = butuh > 0 ? Math.min(100, Math.floor((stok / butuh) * 100)) : 100;
  const perluInfo = pesanan.filter((p) => p.status === "needs_info");
  const draft = rek.find((r) => r.status === "draft");
  const untung = draft?.keuntungan_perkiraan ?? 0;
  const trukSiap = sj.filter((s) => s.status === "issued").length;
  const capTruk = 1000;
  const minggu = tujuhHari().map((h) => ({
    d: h.d,
    panen: panenAll.filter((p) => p.tanggal_panen === h.iso && !["rejected", "anomaly", "pending"].includes(p.status)).reduce((s, p) => s + p.berat_kg, 0),
    pesanan: pesanan.filter((p) => p.tanggal_kirim === h.iso && p.status !== "cancelled").reduce((s, p) => s + p.jumlah_kg, 0),
  }));
  const maxKg = Math.max(750, Math.ceil(Math.max(...minggu.flatMap((w) => [w.panen, w.pesanan])) / 750) * 750);

  return (
    <div className="relative min-h-screen bg-white">
      {/* Background greenhouse (header area) */}
      <div className="pointer-events-none absolute right-0 top-0 h-[352px] w-[774px] overflow-hidden">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/figma/7b0bd4d522e60a15.png" alt="" className="absolute inset-0 size-full object-cover" />
        <div
          className="absolute inset-y-0 left-0 w-[57.5%]"
          style={{ background: "linear-gradient(90deg,#fff 0%,rgba(255,255,255,.94) 23%,rgba(255,255,255,.34) 57%,rgba(255,255,255,0) 100%)" }}
        />
        <div className="absolute inset-x-0 bottom-0 h-[21.6%] bg-gradient-to-b from-transparent to-white" />
      </div>

      <div className="relative flex flex-col gap-6 px-6 py-7">
        {/* Header */}
        <div className="flex flex-col gap-4">
          <div className="flex h-[70px] items-center gap-4">
            <div className="flex flex-1 flex-col gap-2">
              <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Selamat pagi, Bu Sari</h1>
              <p className="text-[16px] leading-[22px] text-[#4b5563]">{new Date().toLocaleDateString("id-ID", { weekday: "long", day: "numeric", month: "short", year: "numeric" })}</p>
            </div>
            <div className="flex h-11 w-[212px] items-center justify-center gap-1 rounded-full border border-[#d5e2d3] bg-white p-1" style={{ boxShadow: CARD_SHADOW }}>
              <button
                onClick={() => ubahCuaca("normal")}
                className={
                  "flex h-9 w-[99px] items-center justify-center gap-1.5 rounded-full px-1.5 text-[16px] font-semibold " +
                  (cuaca === "normal" ? "border border-[#367d0c] bg-white text-[#111827]" : "text-[#4b5563]")
                }
              >
                <SunIcon /> Normal
              </button>
              <button
                onClick={() => ubahCuaca("hujan")}
                className={
                  "flex h-9 w-[99px] items-center justify-center gap-1.5 rounded-full px-1.5 text-[16px] font-semibold " +
                  (cuaca === "hujan" ? "border border-[#367d0c] bg-white text-[#111827]" : "text-[#4b5563]")
                }
              >
                <RainIcon /> Hujan
              </button>
            </div>
            <Lonceng />
          </div>
          <div className="h-px w-full bg-[#e2ece0]" />
        </div>

        {/* 4 KPI */}
        <div className="flex w-full items-start gap-4">
          <KpiCard
            href="/panen"
            icon={
              // eslint-disable-next-line @next/next/no-img-element
              <img src="/figma/0bfea746b8fec5f2.png" alt="" className="size-[38px] rounded-full object-cover" />
            }
            title="Panen Masuk"
            value={`${stok} kg siap`}
            pill={<Pill label={`${perluDicek} perlu dicek`} tone="danger" />}
            sub={panenAll[0] ? `Blok ${panenAll[0].blok} tercatat` : "Belum ada panen"}
          />
          <KpiCard
            href="/pesanan"
            icon={<ClipboardIcon />}
            title="Pesanan Pembeli"
            value={`${valid.length} terjadwal`}
            pill={<Pill label={`${perluInfo.length} perlu info`} tone="warning" />}
            sub={`${valid.map((p) => p.pembeli).join(" & ") || "-"} siap`}
          />
          <Link
            href="/rencana-kirim"
            className="flex h-[190px] w-[318px] shrink-0 flex-col gap-2 rounded-[20px] px-4 py-4"
            style={{ background: "linear-gradient(121.19deg,#2c6b0b 10.156%,#54760c 88.281%)", boxShadow: CARD_SHADOW }}
          >
            <div className="flex h-10 items-center gap-2">
              <div className="flex size-10 items-center justify-center rounded-full bg-[#2f720b] text-white"><TrendIcon /></div>
              <p className="flex-1 text-[18px] font-semibold leading-[26px] text-white">Rencana Kirim</p>
              <span className="text-white"><ArrowIcon /></span>
            </div>
            <p className="text-[32px] font-bold leading-[40px] tracking-[-0.5px] text-white">{rupiah(untung)}</p>
            <p className="text-[16px] leading-[22px] text-white">Perkiraan keuntungan hari ini</p>
            <div className="flex h-8 w-[184px] items-center justify-center rounded-full bg-white px-3">
              <p className="text-[14px] font-semibold leading-[20px]">{draft ? "Menunggu persetujuan" : "Belum ada draf"}</p>
            </div>
          </Link>
          <KpiCard
            href="/pengiriman"
            icon={<TruckIcon />}
            title="Pengiriman Aktif"
            value={`${trukSiap} truk siap muat`}
            valueClass="text-[26px]"
            pill={
              <div className="h-2 w-[240px] rounded-full bg-[#e7f3e2]">
                <div className="h-2 rounded-full bg-[#49a010]" style={{ width: `${Math.min(100, (stok / capTruk) * 100)}%` }} />
              </div>
            }
            sub={`Truk 01 • ${stok} / ${capTruk.toLocaleString("id-ID")} kg`}
          />
        </div>

        {/* Analisis + asisten */}
        <div className="flex w-full items-start gap-6">
          <div className="flex w-[868px] shrink-0 flex-col gap-6">
            {/* Chart */}
            <Card className="flex w-full flex-col gap-3.5 p-6">
              <div className="flex flex-col gap-2.5">
                <div className="flex items-center gap-3">
                  <BarIcon />
                  <p className="text-[26px] font-bold leading-[34px] tracking-[-0.5px]">Panen vs. Pesanan (7 Hari, sampai Besok) · kg</p>
                </div>
                <div className="flex items-center gap-5">
                  <span className="flex items-center gap-2 text-[16px]"><span className="size-2.5 rounded-full bg-[#49a010]" />Panen Masuk</span>
                  <span className="flex items-center gap-2 text-[16px]"><span className="size-2.5 rounded-full bg-[#1f2937]" />Pesanan Pembeli</span>
                </div>
              </div>
              <div className="relative h-[216px] w-full">
                {[maxKg, (maxKg * 2) / 3, maxKg / 3, 0].map((v, i) => (
                  <div key={v}>
                    <p className="absolute left-0 w-[30px] text-right text-[13px] font-semibold leading-[18px] text-[#4b5563]" style={{ top: i * 57.33 + 5 }}>
                      {v}
                    </p>
                    <div className="absolute left-[42px] right-0 h-px bg-[#e7f3e2]" style={{ top: i * 57.33 + 14 }} />
                  </div>
                ))}
                {minggu.map((w, i) => {
                  const hp = (w.panen / maxKg) * PLOT_H;
                  const hq = (w.pesanan / maxKg) * PLOT_H;
                  return (
                    <div key={w.d} className="absolute" style={{ left: 62 + i * 109.2 }}>
                      <div className="absolute rounded-t-lg bg-[#49a010]" style={{ width: 30, height: hp, top: 186 - hp }} />
                      <p className="absolute text-[13px] font-semibold leading-[18px]" style={{ left: 2, top: 186 - hp - 21 }}>{w.panen}</p>
                      <div className="absolute rounded-t-lg bg-[#1f2937]" style={{ left: 38, width: 30, height: hq, top: 186 - hq }} />
                      <p className="absolute text-[13px] font-semibold leading-[18px]" style={{ left: 39, top: 186 - hq - 21 }}>{w.pesanan}</p>
                      <p className="absolute text-[14px] text-[#4b5563]" style={{ left: 21, top: 194 }}>{w.d}</p>
                    </div>
                  );
                })}
              </div>
            </Card>

            {/* Perlu Tindakan */}
            <Card className="flex w-full flex-col gap-3 px-6 py-5">
              <div className="flex h-12 items-center gap-6 px-2">
                <div className="flex size-11 items-center justify-center rounded-xl bg-[#e7f3e2]"><ClipboardIcon /></div>
                <p className="flex-1 text-[26px] font-bold leading-[34px] tracking-[-0.5px]">Perlu Tindakan Anda</p>
                <Pill label={`${perluDicek + perluInfo.length + (draft ? 1 : 0)} tugas`} tone="danger" />
              </div>
              <div className="h-px w-full bg-[#e7f3e2]" />
              {perluDicek > 0 && (
                <TaskRow
                  tone="danger"
                  title={`${perluDicek} laporan panen perlu dicek`}
                  sub={`Laporan dari ${laporanWa[0]?.petani ?? lotDicek[0]?.petani ?? "petani"} menunggu keputusan Anda.`}
                  action="Periksa Laporan"
                  href="/panen"
                />
              )}
              {perluInfo.length > 0 && (
                <TaskRow
                  tone="warning"
                  title={`${perluInfo.length} pesanan ${perluInfo[0].pembeli} belum ada tanggal kirim`}
                  sub={`${perluInfo[0].jumlah_kg} kg tomat • Perlu konfirmasi jadwal lewat WhatsApp.`}
                  action="Tanya via WA"
                  href="/pesanan"
                />
              )}
              {draft && (
                <TaskRow
                  tone="success"
                  title="Rencana kirim hari ini menunggu persetujuan"
                  sub="Truk 01 • pesanan terjadwal & sisa cadangan."
                  action="Tinjau & Setujui"
                  href="/rencana-kirim"
                  primary
                />
              )}
              {perluDicek === 0 && perluInfo.length === 0 && !draft && (
                <p className="py-6 text-center text-[16px] text-[#4b5563]">Tidak ada yang perlu ditindak sekarang.</p>
              )}
            </Card>
          </div>

          {/* Kolom kanan */}
          <div className="flex w-[428px] shrink-0 flex-col gap-4">
            <Card className="flex w-full flex-col gap-3 p-5">
              <div className="flex flex-col gap-1">
                <p className="text-[22px] font-bold leading-[28px]">Perkiraan Pemenuhan Pesanan</p>
                <p className="text-[14px] leading-[20px] text-[#4b5563]">Berdasarkan stok siap &amp; pesanan terjadwal</p>
              </div>
              <div className="flex h-16 w-full items-center gap-[3px]">
                {Array.from({ length: 40 }).map((_, i) => (
                  <div
                    key={i}
                    className="flex-1 rounded"
                    style={{
                      height: i === 19 ? 64 : 58,
                      background: i === 19 ? "#367d0c" : i >= 14 && i <= 24 ? "#49a010" : "#a0d87d",
                    }}
                  />
                ))}
              </div>
              <div
                className="flex h-[42px] w-full items-center gap-3 rounded-[10px] px-3"
                style={{ background: "linear-gradient(163.36deg,#eef9e5 10.14%,#e6f2de 23.4%,#e3eddd 47.6%,#e6f1de 72.5%,#edf7e4 88.2%)" }}
              >
                <p className="flex-1 text-[16px] font-semibold leading-[22px]">
                  {valid.length > 0 ? `${terpenuhi}% kebutuhan tercukupi` : "Belum ada pesanan terjadwal"}
                </p>
                <div className="flex h-7 w-[104px] items-center justify-center gap-1.5 rounded-lg" style={{ background: AI_GRADIENT }}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src="/figma/63189f6b01b652fc.svg" alt="" className="size-6" />
                  <span className="text-[13px] font-semibold leading-[18px] text-white">Saran AI</span>
                </div>
              </div>
            </Card>

            <Card className="flex w-full flex-col overflow-hidden">
              <div className="flex flex-col gap-4 px-5 pb-4 pt-5">
                <div className="flex h-10 items-center justify-between">
                  <div className="flex h-9 w-[164px] items-center justify-center gap-1 rounded-[10px] px-3" style={{ background: AI_GRADIENT }}>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src="/figma/8a2f628177117539.svg" alt="" className="size-6" />
                    <span className="text-[13px] font-semibold leading-[18px] text-white">Asisten HARVYN</span>
                  </div>
                  <button className="text-[14px] font-semibold leading-[20px]">Perbarui</button>
                </div>
                <div className="flex w-full justify-end">
                  <div className="w-[312px] rounded-[20px] rounded-tr-[4px] bg-[#fdeb70] px-3.5 py-3">
                    <p className="text-[16px] leading-[22px]">
                      Apakah stok hari ini cukup untuk pesanan {valid[0]?.pembeli ?? "pembeli"}?
                    </p>
                  </div>
                </div>
                <div className="flex w-full items-start gap-3">
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-full" style={{ background: AI_GRADIENT }}>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src="/figma/8a2f628177117539.svg" alt="" className="size-6" />
                  </div>
                  <div
                    className="flex flex-1 flex-col gap-2 rounded-[20px] rounded-tl-[4px] p-3"
                    style={{ background: "linear-gradient(122.65deg,#eef9e5 10.14%,#e6f2de 23.4%,#e3eddd 47.6%,#e6f1de 72.5%,#edf7e4 88.2%)" }}
                  >
                    <p className="text-[18px] font-semibold leading-[26px]">Ringkasan stok hari ini</p>
                    <div className="flex h-[60px] w-full gap-2">
                      <div className="flex flex-1 flex-col items-center justify-center gap-0.5 rounded-lg bg-white px-1.5 py-2">
                        <span className="text-[14px] leading-[20px] text-[#4b5563]">Stok siap</span>
                        <span className="text-[16px] font-semibold leading-[22px]">{stok} kg</span>
                      </div>
                      <div className="flex flex-1 flex-col items-center justify-center gap-0.5 rounded-lg bg-white px-1.5 py-2">
                        <span className="text-[14px] leading-[20px] text-[#4b5563]">Pesanan terjadwal</span>
                        <span className="text-[16px] font-semibold leading-[22px]">
                          {valid.reduce((s, p) => s + p.jumlah_kg, 0)} kg
                        </span>
                      </div>
                    </div>
                    <p className="text-[16px] leading-[22px]">
                      {stok >= butuh
                        ? "Stok cukup untuk pesanan yang belum dialokasikan."
                        : "Stok belum cukup untuk semua pesanan yang belum dialokasikan."}
                    </p>
                  </div>
                </div>
              </div>
              <div className="relative flex h-[186px] w-full flex-col px-5 pt-2.5">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/figma/f6a0342f85f677a3.png" alt="" className="absolute inset-x-0 bottom-0 h-[156px] w-full object-cover" />
                <div className="relative flex flex-col gap-3">
                  <div className="flex h-11 w-full items-center gap-3 rounded-[10px] border border-[#e2ece0] bg-white px-3 py-2">
                    <SunIcon />
                    <span className="flex-1 text-[14px] leading-[20px] text-[#4b5563]">
                      {cuaca === "normal" ? "Cuaca normal. Ubah pilihan jika hujan." : "Cuaca hujan. Susut & ongkos kirim naik."}
                    </span>
                  </div>
                  <Link
                    href="/rencana-kirim"
                    className="flex h-11 w-full items-center justify-center rounded-xl border border-[#b3e59a] px-4 text-[16px] font-semibold leading-[22px] text-white"
                    style={{ background: AI_GRADIENT, boxShadow: "0px 5px 8px #11182721" }}
                  >
                    Lihat Rencana Kirim
                  </Link>
                </div>
              </div>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}

function KpiCard({
  href, icon, title, value, valueClass, pill, sub,
}: {
  href: string; icon: React.ReactNode; title: string; value: string;
  valueClass?: string; pill: React.ReactNode; sub: string;
}) {
  return (
    <Link
      href={href}
      className="flex h-[190px] w-[318px] shrink-0 flex-col gap-2 rounded-[20px] border border-[#d5e2d3] bg-white px-4 py-4"
      style={{ boxShadow: CARD_SHADOW }}
    >
      <div className="flex h-10 items-center gap-2">
        <div className="flex size-10 items-center justify-center rounded-full bg-[#e7f3e2]">{icon}</div>
        <p className="flex-1 text-[18px] font-semibold leading-[26px]">{title}</p>
        <ArrowIcon />
      </div>
      <p className={`${valueClass ?? "text-[32px]"} font-bold leading-[40px] tracking-[-0.5px] whitespace-nowrap`}>{value}</p>
      <div className="flex h-8 items-center">{pill}</div>
      <p className="truncate text-[14px] leading-[20px] text-[#4b5563]">{sub}</p>
    </Link>
  );
}

function TaskRow({
  tone, title, sub, action, href, primary,
}: {
  tone: "danger" | "warning" | "success"; title: string; sub: string; action: string; href: string; primary?: boolean;
}) {
  const bg = tone === "danger" ? "#fee2e2" : tone === "warning" ? WARNING_BG : "#e7f3e2";
  const fg = tone === "danger" ? "#991b1b" : tone === "warning" ? WARNING_TEXT : "#164121";
  return (
    <div className="flex w-full items-center gap-4 rounded-2xl border border-[#d5e2d3] bg-white p-4" style={{ boxShadow: "0px 1px 2.5px #1118270d" }}>
      <div className="flex size-12 shrink-0 items-center justify-center rounded-full" style={{ background: bg, color: fg }}>
        {tone === "danger" ? <AlertIcon /> : tone === "warning" ? <MessageIcon /> : <CheckCircleIcon />}
      </div>
      <div className="flex flex-1 flex-col gap-1">
        <p className="text-[18px] font-semibold leading-[26px]">{title}</p>
        <p className="text-[16px] leading-[22px] text-[#4b5563]">{sub}</p>
      </div>
      <Link
        href={href}
        className={
          primary
            ? "flex h-11 w-44 shrink-0 items-center justify-center rounded-xl bg-[#367d0c] px-4 text-[16px] font-semibold leading-[22px] text-white"
            : "flex h-11 w-44 shrink-0 items-center justify-center rounded-xl border border-[#367d0c] bg-white px-4 text-[16px] font-semibold leading-[22px]"
        }
      >
        {action}
      </Link>
    </div>
  );
}


/* Ikon: asset asli Figma untuk KPI solid; lucide inline untuk UI kecil. */
const Img = ({ src, size = 24, className = "" }: { src: string; size?: number; className?: string }) => (
  // eslint-disable-next-line @next/next/no-img-element
  <img src={`/figma/${src}`} alt="" width={size} height={size} className={className} />
);
const L = ({ children, size = 24, className = "" }: { children: React.ReactNode; size?: number; className?: string }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    {children}
  </svg>
);
const SunIcon = () => <L><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></L>;
const RainIcon = () => <L><path d="M4 14.9A7 7 0 1 1 15.7 8h1.8a4.5 4.5 0 0 1 2.5 8.2" /><path d="M16 14v6M8 14v6M12 16v6" /></L>;
const ClipboardIcon = () => <Img src="7bf85a59412fd3de.svg" size={32} />;
const TruckIcon = () => <Img src="2461f7bdeaad0b50.svg" size={32} />;
const TrendIcon = () => <Img src="7d5cbfa8a48d4733.svg" size={32} />;
const BarIcon = () => <L><path d="M3 3v18h18" /><path d="M7 14v3M12 9v8M17 5v12" /></L>;
const AlertIcon = () => <L><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" /><path d="M12 9v4M12 17h.01" /></L>;
const MessageIcon = () => <L><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z" /></L>;
const CheckCircleIcon = () => <L><path d="M22 11.1V12a10 10 0 1 1-5.9-9.1" /><path d="M22 4 12 14l-3-3" /></L>;
const ArrowIcon = () => <L size={20}><path d="M5 12h14M12 5l7 7-7 7" /></L>;
