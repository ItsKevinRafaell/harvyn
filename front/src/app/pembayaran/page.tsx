"use client";

import { useState } from "react";
import Link from "next/link";

/* Slicing Pembayaran (Figma 174:3338 QRIS & 174:3394 VA): 1 halaman, toggle metode. */

const STEK = ["1. Pilih Paket", "2. Daftar", "3. Pembayaran"];

const RINGKASAN = [
  "Kebun, petani & pembeli tanpa batas",
  "Rencana kirim & surat jalan",
  "Laporan selisih keuntungan & susut harian",
  "Bantuan tim HARVYN via WhatsApp",
];

export default function PembayaranPage() {
  const [metode, setMetode] = useState<"qris" | "va">("qris");

  return (
    <div className="min-h-screen w-full bg-white text-[#111827]">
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

      <main className="mx-auto flex max-w-[1440px] flex-col gap-8 px-10 py-14">
        <div className="flex flex-col gap-4">
          <Link href="/" className="text-[16px] font-semibold leading-[22px] text-[#4b5563] hover:text-[#367d0c]">
            Kembali ke Beranda
          </Link>
          <div className="flex items-center gap-4">
            <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Selesaikan Pembayaran</h1>
            <span className="rounded-full border border-[#d5e2d3] px-3 py-[3px] text-[13px] font-semibold leading-[18px] text-[#4b5563]">
              3. Pembayaran
            </span>
          </div>
          <p className="text-[16px] leading-[22px] text-[#4b5563]">
            Pilih cara pembayaran yang paling mudah untuk koperasi Anda.
          </p>
        </div>

        {/* Stepper */}
        <div className="flex h-12 items-center gap-3 rounded-full border border-[#d5e2d3] px-2">
          {STEK.map((s, i) => (
            <span
              key={s}
              className={
                i === 2
                  ? "flex h-10 items-center rounded-full bg-[#367d0c] px-4 text-[14px] font-semibold text-white"
                  : "flex h-10 items-center rounded-full px-4 text-[14px] font-semibold text-[#4b5563]"
              }
            >
              {s}
            </span>
          ))}
        </div>

        <div className="flex flex-col gap-8 lg:flex-row">
          {/* Metode pembayaran & ringkasan */}
          <div className="flex w-full flex-col gap-4 lg:w-[704px]">
            <div className="flex flex-col gap-4 rounded-[20px] border border-[#d5e2d3] bg-white p-6">
              <p className="text-[22px] font-bold leading-[28px]">Metode Pembayaran</p>
              <div className="flex flex-col gap-3 sm:flex-row">
                <button
                  onClick={() => setMetode("qris")}
                  className={
                    metode === "qris"
                      ? "flex flex-1 flex-col gap-1 rounded-2xl border-2 border-[#367d0c] bg-[#e7f3e2] p-4 text-left"
                      : "flex flex-1 flex-col gap-1 rounded-2xl border border-[#d5e2d3] bg-white p-4 text-left"
                  }
                >
                  <span className="text-[18px] font-bold leading-[26px]">QRIS</span>
                  <span className="text-[14px] leading-[20px] text-[#4b5563]">Bayar dari aplikasi pembayaran</span>
                </button>
                <button
                  onClick={() => setMetode("va")}
                  className={
                    metode === "va"
                      ? "flex flex-1 flex-col gap-1 rounded-2xl border-2 border-[#367d0c] bg-[#e7f3e2] p-4 text-left"
                      : "flex flex-1 flex-col gap-1 rounded-2xl border border-[#d5e2d3] bg-white p-4 text-left"
                  }
                >
                  <span className="text-[18px] font-bold leading-[26px]">Transfer Bank (VA)</span>
                  <span className="text-[14px] leading-[20px] text-[#4b5563]">Bayar dengan Virtual Account</span>
                </button>
              </div>

              <div className="flex flex-col gap-2">
                <p className="text-[22px] font-bold leading-[28px]">
                  {metode === "qris" ? "Pembayaran QRIS" : "Pembayaran Virtual Account"}
                </p>
                <p className="text-[18px] leading-[26px] text-[#4b5563]">
                  {metode === "qris"
                    ? "Kode QR akan muncul setelah pembayaran dibuat. Buka aplikasi pembayaran dan pindai kode untuk menyelesaikan transaksi."
                    : "Nomor Virtual Account akan muncul setelah pembayaran dibuat. Salin nomor lalu transfer dari aplikasi bank Anda."}
                </p>
                <div className="flex h-16 items-center gap-3 rounded-xl border border-[#d5e2d3] bg-white p-3">
                  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#367d0c" strokeWidth="2" className="shrink-0">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M8 12l3 3 5-6" />
                  </svg>
                  <p className="text-[16px] leading-[22px]">
                    Tampilan demo — belum menghasilkan kode QR atau nomor Virtual Account.
                  </p>
                </div>
              </div>
            </div>

            <button
              onClick={() => {
                /* demo: belum ada backend pembayaran */
              }}
              className="flex h-[52px] items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white"
            >
              Buat Pembayaran
            </button>

            <Link href="/pilih-paket" className="text-[16px] font-semibold leading-[22px] text-[#4b5563] hover:text-[#367d0c]">
              Kembali ke pilihan paket
            </Link>
          </div>

          {/* Ringkasan paket */}
          <div className="flex w-full flex-col gap-3 rounded-[20px] border border-[#d5e2d3] bg-white p-6 lg:w-[453px]">
            <p className="text-[22px] font-bold leading-[28px]">Paket Koperasi</p>
            <p className="text-[32px] font-bold leading-[40px]">Rp 299.000</p>
            <p className="text-[14px] leading-[20px] text-[#4b5563]">
              Per bulan • ditagih tahunan Rp 2.990.000
            </p>
            <ul className="mt-2 flex flex-col gap-2">
              {RINGKASAN.map((m) => (
                <li key={m} className="flex items-start gap-2 text-[16px] leading-[22px]">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#367d0c" strokeWidth="2" className="mt-[2px] shrink-0">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M8 12l3 3 5-6" />
                  </svg>
                  {m}
                </li>
              ))}
            </ul>
            <div className="mt-3 h-px w-full bg-[#e2ece0]" />
            <p className="text-[16px] font-semibold leading-[22px]">Total tagihan tahunan: Rp 2.990.000</p>
          </div>
        </div>
      </main>
    </div>
  );
}
