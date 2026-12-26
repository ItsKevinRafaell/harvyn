"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { SIMULATOR } from "@/lib/api";

/* Slicing Login Admin (Figma 174:3204): split screen — form kiri, preview panel kanan. */

export default function LoginPage() {
  const router = useRouter();
  const [akun, setAkun] = useState("");
  const [sandi, setSandi] = useState("");
  const [ingat, setIngat] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"}/login`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ password: sandi }),
        }
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Login gagal");
      localStorage.setItem("harvyn_token", data.token);
      router.replace("/beranda");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login gagal");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen w-full bg-white text-[#111827]">
      {/* Kiri: form login */}
      <div className="flex w-full flex-col items-center justify-center px-10 py-12 lg:w-1/2">
        <div className="flex w-full max-w-[568px] flex-col gap-6">
          <div className="flex flex-col gap-4">
            <Link href="/" className="flex items-center gap-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/figma/fb6c20829dfa631a.png" alt="HARVYN" className="h-10 w-10 rounded-xl" />
              <span className="text-[22px] font-bold leading-[28px]">Harvyn</span>
            </Link>
            <p className="text-[16px] font-semibold leading-[22px] text-[#4b5563]">Portal Admin Koperasi</p>
            <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px]">Selamat Datang Kembali</h1>
            <p className="text-[16px] leading-[22px] text-[#4b5563]">
              Masuk untuk melihat laporan panen, pesanan, dan rencana kirim hari ini.
            </p>
            <p className="text-[14px] leading-[20px] text-[#4b5563]">
              Koperasi baru?{" "}
              <Link href="/daftar" className="font-semibold text-[#164121]">
                Daftar &amp; Coba Gratis 14 Hari
              </Link>
            </p>
          </div>

          <form onSubmit={submit} className="flex flex-col gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor="akun" className="text-[14px] font-semibold leading-[20px]">
                Email atau Nomor WhatsApp
              </label>
              <input
                id="akun"
                type="text"
                value={akun}
                onChange={(e) => setAkun(e.target.value)}
                placeholder="bu.sari@koperasi.id atau 0812..."
                className="h-[52px] rounded-xl border border-[#d5e2d3] bg-white px-3 text-[16px] leading-[22px] outline-none focus:border-[#367d0c]"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="sandi" className="text-[14px] font-semibold leading-[20px]">
                Kata Sandi
              </label>
              <input
                id="sandi"
                type="password"
                value={sandi}
                onChange={(e) => setSandi(e.target.value)}
                placeholder="Masukkan kata sandi"
                required
                className="h-[52px] rounded-xl border border-[#d5e2d3] bg-white px-3 text-[16px] leading-[22px] outline-none focus:border-[#367d0c]"
              />
            </div>

            <div className="flex h-10 items-center gap-2">
              <button
                type="button"
                onClick={() => setIngat((v) => !v)}
                className={
                  ingat
                    ? "flex h-5 w-5 items-center justify-center rounded border border-[#367d0c] bg-[#367d0c] text-white"
                    : "h-5 w-5 rounded border border-[#367d0c] bg-white"
                }
                aria-label="Ingat saya"
              >
                {ingat && (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                    <path d="M5 12l4 4L19 6" />
                  </svg>
                )}
              </button>
              <span className="flex-1 text-[16px] leading-[22px]">Ingat saya di perangkat ini</span>
              <span className="cursor-pointer text-[16px] font-semibold leading-[22px] text-[#164121]">
                Lupa kata sandi?
              </span>
            </div>

            {error && <p className="text-[14px] leading-[20px] text-[#991b1b]">{error}</p>}

            <button
              type="submit"
              disabled={loading}
              className="flex h-[52px] items-center justify-center rounded-xl bg-[#367d0c] text-[16px] font-semibold text-white disabled:cursor-not-allowed disabled:bg-[#d1d5db]"
            >
              {loading ? "Memproses..." : "Masuk ke Dashboard"}
            </button>
            <Link
              href={SIMULATOR}
              className="flex h-[52px] items-center justify-center rounded-xl border border-[#367d0c] bg-white text-[16px] font-semibold"
            >
              Coba Simulasi WA Dulu
            </Link>
            <p className="text-center text-[14px] leading-[20px] text-[#4b5563]">
              © 2026 HARVYN • Butuh bantuan masuk? Hubungi tim via WhatsApp
            </p>
          </form>
        </div>
      </div>

      {/* Kanan: preview panel */}
      <div className="relative hidden overflow-hidden lg:block lg:w-1/2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/figma/7b0bd4d522e60a15.png" alt="" className="absolute inset-0 h-full w-full object-cover" />
        <div
          className="absolute inset-0"
          style={{ background: "linear-gradient(90deg, #fff 0%, rgba(255,255,255,.94) 23%, rgba(255,255,255,.34) 57%, rgba(255,255,255,0) 100%)" }}
        />
        <div className="relative flex h-full flex-col justify-center gap-5 p-12">
          <p className="max-w-[560px] text-[22px] font-bold leading-[28px]">
            Semua catatan panen dan jadwal truk tersusun rapi sebelum pagi dimulai.
          </p>
          <div className="flex w-[590px] flex-col gap-3 rounded-[20px] border border-[#d5e2d3] bg-white p-5">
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
          <div className="flex w-[590px] items-center gap-3 rounded-[20px] border border-[#d5e2d3] bg-white p-5">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#367d0c] text-white">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5v14l11-7z" />
              </svg>
            </span>
            <p className="text-[16px] leading-[22px]">Pak Sarno baru saja melapor panen 500 kg via WhatsApp.</p>
          </div>
          <p className="text-[16px] leading-[22px] text-[#4b5563]">
            Tanpa repot ketik ulang chat • Keputusan tetap di tangan Anda
          </p>
        </div>
      </div>
    </div>
  );
}
