"use client";

import { useState } from "react";
import Link from "next/link";

/* Slicing Pilih Paket (Figma 174:3116): toggle periode + 3 kartu paket. */

const PAKET = [
  {
    nama: "Coba Gratis",
    isi: "Untuk mencoba alur HARVYN bersama tim",
    harga: "Rp 0",
    satuan: "/ 14 hari pertama",
    manfaat: [
      "1 koperasi & hingga 5 kebun/blok",
      "Catat panen lewat pesan suara WA",
      "Rencana kirim & surat jalan otomatis",
      "Tanpa perlu kartu kredit",
    ],
    cta: "Mulai Coba Gratis",
    populer: false,
  },
  {
    nama: "Paket Koperasi",
    isi: "Lengkap untuk operasional koperasi harian",
    harga: "Rp 299.000",
    satuan: "/ per bulan • ditagih tahunan Rp 2.990.000",
    manfaat: [
      "Kebun, petani & pembeli tanpa batas",
      "Asisten WhatsApp untuk petani & pembeli",
      "Pembagian stok, rute truk & surat jalan",
      "Laporan selisih keuntungan & susut harian",
      "Bantuan tim HARVYN via WhatsApp",
    ],
    cta: "Pilih Paket Koperasi",
    populer: true,
  },
  {
    nama: "Paket Besar",
    isi: "Untuk distributor besar atau multi-cabang",
    harga: "Hubungi Kami",
    satuan: "",
    manfaat: [
      "Banyak gudang & banyak komoditas",
      "Pelatihan langsung untuk admin & petani",
      "Penyesuaian alur sesuai kebutuhan",
      "Pendampingan khusus setiap hari",
    ],
    cta: "Hubungi Tim HARVYN",
    populer: false,
  },
];

export default function PilihPaketPage() {
  const [periode, setPeriode] = useState<"bulanan" | "tahunan">("tahunan");

  return (
    <div className="min-h-screen w-full bg-white text-[#111827]">
      {/* Navigasi */}
      <header className="border-b border-[#e2ece0]">
        <div className="mx-auto flex h-[80px] max-w-[1440px] items-center px-10">
          <Link href="/" className="flex items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/figma/fb6c20829dfa631a.png" alt="HARVYN" className="h-10 w-10 rounded-xl" />
            <span className="text-[22px] font-bold leading-[28px]">Harvyn</span>
          </Link>
          <div className="flex-1" />
          <Link href="/login" className="text-[16px] font-semibold leading-[22px] hover:text-[#367d0c]">
            Masuk
          </Link>
        </div>
      </header>

      <main className="mx-auto flex max-w-[1440px] flex-col items-center gap-8 px-10 py-14">
        <Link href="/" className="text-[16px] font-semibold leading-[22px] text-[#4b5563] hover:text-[#367d0c]">
          Kembali ke Beranda
        </Link>
        <div className="flex flex-col items-center gap-3 text-center">
          <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Pilih Paket yang Pas untuk Koperasi Anda</h1>
          <p className="text-[18px] leading-[26px] text-[#4b5563]">
            Coba dulu gratis selama 14 hari tanpa perlu bayar di awal. Bisa berhenti atau ganti paket kapan saja.
          </p>
        </div>

        {/* Pilihan periode */}
        <div className="flex h-12 w-[552px] items-center gap-[10px] rounded-full border border-[#d5e2d3] bg-white p-2">
          <button
            onClick={() => setPeriode("bulanan")}
            className={
              periode === "bulanan"
                ? "h-11 w-[200px] rounded-full border border-[#7a8879] bg-white text-[16px] font-semibold"
                : "h-11 w-[200px] rounded-full text-[16px] font-semibold text-[#4b5563]"
            }
          >
            Bayar Bulanan
          </button>
          <button
            onClick={() => setPeriode("tahunan")}
            className={
              periode === "tahunan"
                ? "h-11 w-[200px] rounded-full bg-[#367d0c] text-[16px] font-semibold text-white"
                : "h-11 w-[200px] rounded-full text-[16px] font-semibold text-[#4b5563]"
            }
          >
            Bayar Tahunan
          </button>
          <span className="rounded-full bg-[#e7f3e2] px-3 py-[3px] text-[13px] font-semibold leading-[18px] text-[#164121]">
            Hemat 2 Bulan
          </span>
        </div>

        {/* Pilihan paket */}
        <div className="flex w-full flex-col items-stretch gap-4 lg:flex-row lg:justify-center">
          {PAKET.map((p) => (
            <div
              key={p.nama}
              className="flex w-full flex-col gap-2 rounded-[20px] border border-[#d5e2d3] bg-white p-6 lg:w-[453px]"
            >
              <div className="flex h-6 items-center justify-between">
                {p.populer ? (
                  <span className="rounded-full bg-[#fef9c3] px-3 py-[3px] text-[13px] font-semibold leading-[18px] text-[#854d0e]">
                    Paling Populer
                  </span>
                ) : (
                  <span />
                )}
              </div>
              <p className="text-[26px] font-bold leading-[34px] tracking-[-0.5px]">{p.nama}</p>
              <p className="text-[16px] leading-[22px] text-[#4b5563]">{p.isi}</p>
              <p className="text-[32px] font-bold leading-[40px]">{p.harga}</p>
              <p className="text-[14px] leading-[20px] text-[#4b5563]">
                {p.nama === "Paket Koperasi"
                  ? periode === "tahunan"
                    ? "/ per bulan • ditagih tahunan Rp 2.990.000"
                    : "/ per bulan • ditagih bulanan"
                  : p.satuan}
              </p>
              <ul className="mt-3 flex flex-col gap-2">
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
                href={p.nama === "Paket Koperasi" ? "/daftar" : "/"}
                className="mt-auto flex h-[52px] items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white"
              >
                {p.cta}
              </Link>
            </div>
          ))}
        </div>

        <p className="text-[16px] leading-[22px] text-[#4b5563]">
          Pembayaran mudah lewat QRIS &amp; Transfer Bank (Virtual Account) • Data koperasi tersimpan aman
        </p>
      </main>
    </div>
  );
}
