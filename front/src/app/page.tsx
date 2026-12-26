"use client";

import Link from "next/link";
import { SIMULATOR } from "@/lib/api";

/* Slicing Landing Page (Figma 174:2919): Hero, Perbandingan, Cara Kerja,
   Untuk Siapa, Harga, Ajakan akhir, Footer. */

const NAV = ["Cara Kerja", "Perbandingan", "Untuk Siapa", "Harga"];

const BANDING = [
  {
    kerja: "Catat laporan panen",
    lama: "Buka form & ketik ulang dari chat petani tiap hari",
    harvyn: "Petani kirim pesan suara WA, langsung dirangkum",
  },
  {
    kerja: "Catat pesanan pembeli",
    lama: "Baca chat lalu salin manual, rawan lupa jadwal",
    harvyn: "Pesan dirapikan; jika kurang, otomatis ditanya balik",
  },
  {
    kerja: "Bagi stok & rute truk",
    lama: "Hitung manual pakai kalkulator & tebak rute",
    harvyn: "Langsung ada saran pembagian & alasannya",
  },
  {
    kerja: "Cari penyebab untung turun",
    lama: "Menebak-nebak dari nota di akhir hari",
    harvyn: "Ringkasan jelas selisih ongkos kirim & susut",
  },
];

const LANGKAH = [
  {
    no: "01",
    judul: "Laporan Masuk via WA",
    isi: "Petani kirim pesan suara panen, pembeli kirim chat pesanan seperti biasa.",
    icon: "ev",
  },
  {
    no: "02",
    judul: "Otomatis Dirapikan",
    isi: "Data diperiksa kelengkapannya. Kalau ada yang kurang atau kurang wajar, ditanya balik dengan sopan.",
    icon: "cl",
  },
  {
    no: "03",
    judul: "Tinggal Setujui",
    isi: "Admin koperasi melihat saran pembagian stok dan rute truk beserta alasannya, lalu klik Setujui.",
    icon: "cc",
  },
  {
    no: "04",
    judul: "Rekap & Saran",
    isi: "Di akhir hari, catat hasil pengiriman sebenarnya untuk melihat ringkasan untung dan saran berikutnya.",
    icon: "pk",
  },
];

const PERAN = [
  {
    judul: "Untuk Petani",
    isi: "Cukup kirim pesan suara lewat WhatsApp seperti biasa. Tidak perlu bingung belajar aplikasi baru.",
    foto: "/figma/180ba76b57d8716b.png",
  },
  {
    judul: "Untuk Admin Koperasi",
    isi: "Semua laporan panen, pesanan, dan jadwal truk terkumpul rapi di satu layar. Keputusan akhir tetap 100% di tangan Anda.",
    foto: "/figma/592e699fbbdf62c7.png",
  },
  {
    judul: "Untuk Pembeli & Distributor",
    isi: "Pesan barang lewat chat WA tanpa perlu login, dan langsung dapat pemberitahuan berat serta perkiraan jam sampai.",
    foto: "/figma/429755c9f95b442a.png",
  },
];

const PAKET = [
  {
    nama: "Gratis",
    judul: "Mulai Coba Gratis Tanpa Risiko",
    isi: "Coba dulu gratis selama 14 hari tanpa perlu bayar di awal.",
    harga: "Rp 0",
    satuan: "/ 14 hari pertama",
    cta: "Coba Gratis",
    manfaat: [
      "1 koperasi & hingga 5 kebun/blok",
      "Catat panen lewat pesan suara WA",
      "Rencana kirim & surat jalan otomatis",
    ],
  },
  {
    nama: "Paket Koperasi",
    judul: "Paket Koperasi",
    isi: "Lengkap untuk operasional koperasi harian",
    harga: "Rp 299.000",
    satuan: "/ per bulan • ditagih tahunan Rp 2.990.000",
    cta: "Pilih Paket Koperasi",
    manfaat: [
      "Kebun, petani & pembeli tanpa batas",
      "Asisten WhatsApp untuk petani & pembeli",
      "Pembagian stok, rute truk & surat jalan",
    ],
  },
  {
    nama: "Paket Besar",
    judul: "Paket Besar",
    isi: "Untuk distributor besar atau multi-cabang",
    harga: "Hubungi Kami",
    satuan: "",
    cta: "Hubungi Kami",
    manfaat: [
      "Banyak gudang & banyak komoditas",
      "Pelatihan langsung untuk admin & petani",
      "Penyesuaian alur sesuai kebutuhan",
    ],
  },
];

function Ikon({ k }: { k: string }) {
  return (
    <span className="flex h-[40px] w-[40px] items-center justify-center rounded-xl bg-[#e7f3e2] text-[#164121]">
      {k === "ev" && (
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M21 11.5a8.4 8.4 0 01-8.5 8.5 8.4 8.4 0 01-3.8-.9L3 21l1.9-5.7A8.4 8.4 0 013 11.5 8.5 8.5 0 0111.5 3a8.5 8.5 0 019.5 8.5z" />
        </svg>
      )}
      {k === "cl" && (
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="8" y="2" width="8" height="4" rx="1" />
          <path d="M16 4h2a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h2" />
        </svg>
      )}
      {k === "cc" && (
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="12" cy="12" r="9" />
          <path d="M8 12l3 3 5-6" />
        </svg>
      )}
      {k === "pk" && (
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M21 8l-9-5-9 5v8l9 5 9-5V8z" />
          <path d="M3 8l9 5 9-5M12 13v8" />
        </svg>
      )}
    </span>
  );
}

export default function LandingPage() {
  return (
    <div className="w-full bg-white text-[#111827]">
      {/* Navigasi */}
      <header className="sticky top-0 z-30 border-b border-[#e2ece0] bg-white">
        <div className="mx-auto flex h-[80px] max-w-[1440px] items-center gap-5 px-10">
          <Link href="/" className="flex w-[200px] items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/fb6c20829dfa631a.png" alt="HARVYN" className="h-10 w-10 rounded-xl" />
            <span className="text-[22px] font-bold leading-[28px]">Harvyn</span>
          </Link>
          <div className="flex-1" />
          {NAV.map((n) => (
            <a
              key={n}
              href={`#${n.toLowerCase().replace(" ", "-")}`}
              className="hidden text-[16px] font-semibold leading-[22px] hover:text-[#367d0c] lg:block"
            >
              {n}
            </a>
          ))}
          <Link
            href="/login"
            className="flex h-11 w-[186px] items-center justify-center rounded-xl border border-[#367d0c] bg-white text-[16px] font-semibold"
          >
            Masuk ke Dashboard
          </Link>
          <Link
            href={SIMULATOR}
            className="flex h-11 w-[172px] items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white"
          >
            Coba Simulasi WA
          </Link>
        </div>
      </header>

      {/* Hero */}
      <section id="hero" className="relative overflow-hidden">
        <div className="pointer-events-none absolute right-0 top-0 h-[400px] w-[540px] opacity-40">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/figma/7b0bd4d522e60a15.png" alt="" className="h-full w-full object-cover" />
        </div>
        <div className="relative mx-auto flex max-w-[1440px] flex-col gap-6 px-12 py-12 lg:flex-row lg:items-center">
          <div className="flex w-full flex-col gap-6 lg:w-[648px]">
            <span className="w-fit rounded-full bg-[#e7f3e2] px-3 py-[3px] text-[13px] font-semibold leading-[18px] text-[#164121]">
              Asisten Harian Koperasi &amp; Distributor Sayur
            </span>
            <h1 className="text-[48px] font-extrabold leading-[56px] tracking-[-0.5px]">
              Urus Panen &amp; Pengiriman Koperasi Jadi Lebih Rapi, Tanpa Repot Ketik Ulang.
            </h1>
            <p className="text-[18px] leading-[26px] text-[#4b5563]">
              Petani cukup kirim pesan suara di WhatsApp, pembeli cukup chat seperti biasa. HARVYN membantu
              merangkum, membagi stok, dan menyiapkan jadwal truk — Anda tinggal setujui.
            </p>
            <div className="flex h-14 items-center gap-4">
              <Link
                href={SIMULATOR}
                className="flex h-[52px] w-[222px] items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white"
              >
                Coba Simulasi WA
              </Link>
              <Link
                href="/login"
                className="flex h-[52px] w-[224px] items-center justify-center rounded-xl border border-[#367d0c] bg-white text-[16px] font-semibold"
              >
                Masuk ke Dashboard
              </Link>
            </div>
            <div className="flex h-[76px] w-full max-w-[624px] items-center gap-3 rounded-xl border border-[#d5e2d3] bg-white p-3">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#367d0c" strokeWidth="2">
                <circle cx="12" cy="12" r="9" />
                <path d="M8 12l3 3 5-6" />
              </svg>
              <p className="text-[16px] leading-[22px]">
                Tanpa install aplikasi untuk petani &amp; pembeli • Cukup 1 klik untuk menyetujui pengiriman
              </p>
            </div>
          </div>

          {/* Pratinjau HARVYN */}
          <div className="relative flex h-[700px] w-full flex-col gap-5 overflow-hidden rounded-2xl border border-[#d5e2d3] bg-white p-6 lg:w-[664px]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/7b0bd4d522e60a15.png" alt="" className="absolute inset-0 h-full w-full rounded-2xl object-cover" />
            <div
              className="pointer-events-none absolute inset-0 rounded-2xl"
              style={{ background: "linear-gradient(90deg, #fff 0%, rgba(255,255,255,.94) 23%, rgba(255,255,255,.34) 57%, rgba(255,255,255,0) 100%)" }}
            />
            <div className="relative flex w-[590px] flex-col gap-3 rounded-[20px] border border-[#d5e2d3] bg-white p-5">
              <div className="flex h-12 items-center gap-3">
                <p className="flex-1 text-[26px] font-bold leading-[34px] tracking-[-0.5px]">Rencana Kirim Hari Ini</p>
                <span className="rounded-full bg-[#e7f3e2] px-3 py-[3px] text-[13px] font-semibold leading-[18px] text-[#164121]">
                  Siap Disetujui
                </span>
              </div>
              <div className="flex h-[132px] flex-col gap-[6px] rounded-2xl bg-[#367d0c] p-5 text-white">
                <p className="text-[16px] leading-[22px]">Perkiraan Keuntungan:</p>
                <p className="text-[22px] font-bold leading-[28px]">Rp 645.000</p>
              </div>
              <div className="flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <span className="text-[16px] leading-[22px]">Blok B • Ibu Rina</span>
                  <span className="text-[16px] font-semibold leading-[22px]">300 kg</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[16px] leading-[22px]">Toko Tani (Cadangan)</span>
                  <span className="text-[16px] font-semibold leading-[22px]">200 kg</span>
                </div>
              </div>
            </div>

            <div className="relative mt-auto flex w-[590px] flex-col gap-3 rounded-[20px] border border-[#d5e2d3] bg-white p-5">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-[#367d0c] text-white">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M8 5v14l11-7z" />
                  </svg>
                </span>
                <div className="flex flex-col">
                  <p className="text-[16px] font-semibold leading-[22px]">Pak Sarno (Petani)</p>
                  <p className="text-[14px] leading-[20px] text-[#4b5563]">0:08</p>
                </div>
                <span className="ml-auto rounded-full bg-[#e7f3e2] px-3 py-[3px] text-[13px] font-semibold leading-[18px] text-[#164121]">
                  Tercatat
                </span>
              </div>
              <p className="text-[16px] leading-[22px]">Panen Blok B 500 kg, hari ke-28, normal</p>
            </div>
          </div>
        </div>
      </section>

      {/* Perbandingan */}
      <section id="perbandingan" className="mx-auto max-w-[1440px] px-12 py-16">
        <div className="flex flex-col gap-3">
          <h2 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">
            Tidak Perlu Lagi Ketik Ulang Chat Satu per Satu
          </h2>
          <p className="text-[18px] leading-[26px] text-[#4b5563]">
            Lihat bagaimana pekerjaan harian koperasi berubah dari 6 langkah manual menjadi 1 klik.
          </p>
        </div>
        <div className="mt-8 overflow-hidden rounded-2xl border border-[#d5e2d3] bg-white">
          <div className="flex h-[64px] items-center border-b border-[#d5e2d3] bg-[#f6faf5] text-[14px] font-semibold leading-[20px]">
            <span className="w-[330px] px-3">Pekerjaan Harian</span>
            <span className="w-[500px] px-3">Cara Lama (Manual)</span>
            <span className="w-[514px] px-3">Dengan HARVYN</span>
          </div>
          {BANDING.map((b) => (
            <div key={b.kerja} className="flex min-h-[88px] items-center border-b border-[#d5e2d3] last:border-b-0">
              <span className="w-[330px] px-3 text-[16px] font-semibold leading-[22px]">{b.kerja}</span>
              <span className="w-[500px] px-3 text-[16px] leading-[22px] text-[#4b5563]">{b.lama}</span>
              <span className="w-[514px] px-3 text-[16px] leading-[22px]">{b.harvyn}</span>
            </div>
          ))}
        </div>
      </section>

      {/* Cara Kerja */}
      <section id="cara-kerja" className="mx-auto max-w-[1440px] px-12 py-16">
        <div className="flex flex-col gap-3">
          <h2 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Cara Kerja dalam 4 Langkah Sederhana</h2>
          <p className="text-[18px] leading-[26px] text-[#4b5563]">
            Dari kebun sampai tiba di tangan pembeli, semuanya tercatat rapi setiap hari.
          </p>
        </div>
        <div className="mt-8 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-4">
          {LANGKAH.map((l) => (
            <div key={l.no} className="flex flex-col gap-4 rounded-2xl border border-[#d5e2d3] bg-white p-5">
              <div className="flex items-center justify-between">
                <Ikon k={l.icon} />
                <span className="text-[14px] font-semibold leading-[20px] text-[#4b5563]">{l.no}</span>
              </div>
              <p className="text-[18px] font-bold leading-[26px]">{l.judul}</p>
              <p className="text-[16px] leading-[22px] text-[#4b5563]">{l.isi}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Untuk Siapa */}
      <section id="untuk-siapa" className="mx-auto max-w-[1440px] px-12 py-16">
        <h2 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Dirancang Nyaman untuk Semua Pihak</h2>
        <div className="mt-8 grid grid-cols-1 gap-5 lg:grid-cols-3">
          {PERAN.map((p) => (
            <div key={p.judul} className="flex flex-col gap-4 rounded-2xl border border-[#d5e2d3] bg-white p-5">
              <div className="flex items-center gap-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={p.foto} alt="" className="h-14 w-14 rounded-xl object-cover" />
                <p className="text-[18px] font-bold leading-[26px]">{p.judul}</p>
              </div>
              <p className="text-[16px] leading-[22px] text-[#4b5563]">{p.isi}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Harga */}
      <section id="harga" className="mx-auto max-w-[1440px] px-12 py-16">
        <h2 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Pilih Paket yang Pas untuk Koperasi Anda</h2>
        <div className="mt-8 grid grid-cols-1 gap-5 lg:grid-cols-3">
          {PAKET.map((p) => (
            <div key={p.nama} className="flex flex-col gap-4 rounded-2xl border border-[#d5e2d3] bg-white p-6">
              <p className="text-[18px] font-bold leading-[26px]">{p.judul}</p>
              <p className="text-[16px] leading-[22px] text-[#4b5563]">{p.isi}</p>
              <p className="text-[32px] font-bold leading-[40px]">{p.harga}</p>
              <p className="text-[14px] leading-[20px] text-[#4b5563]">{p.satuan}</p>
              <ul className="flex flex-col gap-2">
                {p.manfaat.map((m) => (
                  <li key={m} className="flex items-start gap-2 text-[16px] leading-[22px]">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#367d0c" strokeWidth="2" className="mt-[2px] shrink-0">
                      <circle cx="12" cy="12" r="9" />
                      <path d="M8 12l3 3 5-6" />
                    </svg>
                    {m}
                  </li>
                ))}
              </ul>
              <Link
                href={p.nama === "Paket Besar" ? "/login" : "/pilih-paket"}
                className="mt-auto flex h-11 items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white"
              >
                {p.cta}
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* Ajakan akhir */}
      <section className="mx-auto max-w-[1440px] px-12 py-16">
        <div className="flex flex-col items-center gap-5 rounded-3xl border border-[#d5e2d3] bg-[#e7f3e2] px-8 py-14 text-center">
          <h2 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Siap Rapikan Operasional Koperasi Anda?</h2>
          <p className="max-w-[640px] text-[18px] leading-[26px] text-[#4b5563]">
            Coba langsung alur dari pesan suara petani hingga surat jalan terbit dalam 3 menit.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-4">
            <Link
              href="/login"
              className="flex h-[52px] w-[240px] items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white"
            >
              Mulai Simulasi Demo
            </Link>
            <Link
              href="/login"
              className="flex h-[52px] w-[240px] items-center justify-center rounded-xl border border-[#367d0c] bg-white text-[16px] font-semibold"
            >
              Masuk ke Dashboard
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#e2ece0] px-12 py-10">
        <div className="mx-auto flex max-w-[1440px] flex-col gap-4">
          <div className="flex items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/fb6c20829dfa631a.png" alt="HARVYN" className="h-8 w-8 rounded-lg" />
            <span className="text-[18px] font-bold leading-[26px]">Harvyn</span>
          </div>
          <p className="text-[16px] leading-[22px] text-[#4b5563]">Asisten Harian Koperasi Sayur Indonesia.</p>
          <div className="flex flex-wrap gap-4 text-[14px] leading-[20px] text-[#4b5563]">
            <a href="#cara-kerja">Cara Kerja</a>
            <a href="#perbandingan">Perbandingan</a>
            <a href="#untuk-siapa">Untuk Siapa</a>
            <a href="#harga">Harga</a>
            <span>© 2026 HARVYN</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
