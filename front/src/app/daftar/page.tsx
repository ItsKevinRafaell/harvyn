"use client";

import { useState } from "react";
import Link from "next/link";

/* Slicing Daftar Koperasi (Figma 174:3288): stepper 3 langkah + form 5 field + ringkasan paket. */

const STEK = ["1. Pilih Paket", "2. Daftar", "3. Pembayaran"];

export default function DaftarKoperasiPage() {
  const [form, setForm] = useState({
    koperasi: "",
    admin: "",
    wa: "",
    email: "",
    sandi: "",
  });

  function set(k: keyof typeof form, v: string) {
    setForm((f) => ({ ...f, [k]: v }));
  }

  const fields: { k: keyof typeof form; label: string; placeholder: string; type?: string }[] = [
    { k: "koperasi", label: "Nama Koperasi", placeholder: "Koperasi Tani Makmur" },
    { k: "admin", label: "Nama Admin", placeholder: "Bu Sari" },
    { k: "wa", label: "Nomor WhatsApp", placeholder: "0812..." },
    { k: "email", label: "Email Admin", placeholder: "bu.sari@koperasi.id", type: "email" },
    { k: "sandi", label: "Kata Sandi", placeholder: "Buat kata sandi", type: "password" },
  ];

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
            <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Daftar Koperasi Anda</h1>
            <span className="rounded-full border border-[#d5e2d3] px-3 py-[3px] text-[13px] font-semibold leading-[18px] text-[#4b5563]">
              2. Daftar
            </span>
          </div>
          <p className="text-[16px] leading-[22px] text-[#4b5563]">
            Lengkapi data koperasi dan akun admin untuk mulai menggunakan HARVYN.
          </p>
          <Link href="/login" className="text-[16px] font-semibold leading-[22px] text-[#164121]">
            Sudah punya akun? Masuk ke Dashboard
          </Link>
        </div>

        {/* Stepper */}
        <div className="flex h-12 items-center gap-3 rounded-full border border-[#d5e2d3] px-2">
          {STEK.map((s, i) => (
            <span
              key={s}
              className={
                i === 1
                  ? "flex h-10 items-center rounded-full bg-[#367d0c] px-4 text-[14px] font-semibold text-white"
                  : "flex h-10 items-center rounded-full px-4 text-[14px] font-semibold text-[#4b5563]"
              }
            >
              {s}
            </span>
          ))}
        </div>

        <div className="flex flex-col gap-8 lg:flex-row">
          {/* Form */}
          <form className="flex w-full flex-col gap-4 lg:w-[664px]" onSubmit={(e) => e.preventDefault()}>
            {fields.map((f) => (
              <div key={f.k} className="flex flex-col gap-1">
                <label htmlFor={f.k} className="text-[14px] font-semibold leading-[20px]">
                  {f.label}
                </label>
                <input
                  id={f.k}
                  type={f.type ?? "text"}
                  value={form[f.k]}
                  onChange={(e) => set(f.k, e.target.value)}
                  placeholder={f.placeholder}
                  className="h-[52px] rounded-xl border border-[#d5e2d3] bg-white px-3 text-[16px] leading-[22px] outline-none focus:border-[#367d0c]"
                />
              </div>
            ))}
            <Link
              href="/pembayaran"
              className="mt-2 flex h-[52px] items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white"
            >
              Lanjut ke Pembayaran
            </Link>
          </form>

          {/* Ringkasan paket */}
          <div className="flex w-full flex-col gap-3 rounded-[20px] border border-[#d5e2d3] bg-white p-6 lg:w-[453px]">
            <p className="text-[22px] font-bold leading-[28px]">Paket Koperasi</p>
            <p className="text-[32px] font-bold leading-[40px]">Rp 299.000</p>
            <p className="text-[14px] leading-[20px] text-[#4b5563]">
              Per bulan • ditagih tahunan Rp 2.990.000
            </p>
            <ul className="mt-2 flex flex-col gap-2">
              {[
                "Kebun, petani & pembeli tanpa batas",
                "Rencana kirim & surat jalan",
                "Laporan selisih keuntungan & susut harian",
                "Bantuan tim HARVYN via WhatsApp",
              ].map((m) => (
                <li key={m} className="flex items-start gap-2 text-[16px] leading-[22px]">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#367d0c" strokeWidth="2" className="mt-[2px] shrink-0">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M8 12l3 3 5-6" />
                  </svg>
                  {m}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </main>
    </div>
  );
}
