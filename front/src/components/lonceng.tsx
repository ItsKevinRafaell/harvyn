"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

type Tugas = { teks: string; href: string };

/* Lonceng di header: daftar yang sama dengan "Perlu Tindakan Anda" di Beranda. */
export function Lonceng() {
  const [tugas, setTugas] = useState<Tugas[]>([]);
  const [buka, setBuka] = useState(false);
  const kotak = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let aktif = true;
    const muat = async () => {
      const ambil = <T,>(p: string) => api<T[]>(p).catch(() => [] as T[]);
      const [panen, laporan, pesanan, rek] = await Promise.all([
        ambil<{ status: string }>("/panen"),
        ambil<unknown>("/b/laporan"),
        ambil<{ status: string }>("/pesanan"),
        ambil<{ status: string }>("/rekomendasi"),
      ]);
      if (!aktif) return;
      const cek = laporan.length + panen.filter((p) => p.status === "anomaly" || p.status === "pending").length;
      const info = pesanan.filter((p) => p.status === "needs_info").length;
      setTugas([
        ...(cek ? [{ teks: `${cek} laporan panen perlu dicek`, href: "/panen" }] : []),
        ...(info ? [{ teks: `${info} pesanan belum lengkap`, href: "/pesanan" }] : []),
        ...(rek.some((r) => r.status === "draft") ? [{ teks: "Rencana kirim menunggu persetujuan", href: "/rencana-kirim" }] : []),
      ]);
    };
    muat();
    const t = setInterval(muat, 15000);
    return () => { aktif = false; clearInterval(t); };
  }, []);

  useEffect(() => {
    if (!buka) return;
    const klik = (e: MouseEvent) => { if (!kotak.current?.contains(e.target as Node)) setBuka(false); };
    const tombol = (e: KeyboardEvent) => { if (e.key === "Escape") setBuka(false); };
    document.addEventListener("mousedown", klik);
    document.addEventListener("keydown", tombol);
    return () => { document.removeEventListener("mousedown", klik); document.removeEventListener("keydown", tombol); };
  }, [buka]);

  return (
    <div ref={kotak} className="relative">
      <button
        onClick={() => setBuka((v) => !v)}
        aria-expanded={buka}
        aria-label={tugas.length ? `Notifikasi, ${tugas.length} perlu tindakan` : "Notifikasi"}
        title="Notifikasi"
        className="relative flex size-11 items-center justify-center rounded-full border border-[#d5e2d3] bg-white text-[#111827]"
      >
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.9 1.9 0 0 0 3.4 0" />
        </svg>
        {tugas.length > 0 && <span className="absolute left-[30px] top-[2px] size-2.5 rounded-full bg-[#dc2626]" />}
      </button>
      {buka && (
        <div className="absolute right-0 top-[52px] z-50 w-[320px] rounded-[16px] border border-[#d5e2d3] bg-white p-2 shadow-lg">
          <p className="px-3 py-2 text-[16px] font-semibold leading-[22px]">Perlu tindakan</p>
          {tugas.map((t) => (
            <Link key={t.href} href={t.href} onClick={() => setBuka(false)} className="block rounded-[12px] px-3 py-3 text-[16px] leading-[22px] hover:bg-[#e7f3e2]">
              {t.teks}
            </Link>
          ))}
          {tugas.length === 0 && <p className="px-3 py-3 text-[16px] leading-[22px] text-[#4b5563]">Tidak ada yang perlu ditindak sekarang.</p>}
        </div>
      )}
    </div>
  );
}
