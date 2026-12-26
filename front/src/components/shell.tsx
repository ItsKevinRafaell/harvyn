"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import {
  LayoutDashboard,
  Sprout,
  ClipboardList,
  Truck,
  Mail,
  BarChart3,
  Settings,
  User,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/beranda", label: "Beranda", icon: LayoutDashboard },
  { href: "/panen", label: "Stok & Panen", icon: Sprout },
  { href: "/pesanan", label: "Pesanan", icon: ClipboardList },
  { href: "/rencana-kirim", label: "Rencana Kirim", icon: Truck },
  { href: "/pengiriman", label: "Pengiriman", icon: Mail },
  { href: "/laporan", label: "Laporan", icon: BarChart3 },
];

export default function Shell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ok, setOk] = useState(false);

  useEffect(() => {
    if (!localStorage.getItem("harvyn_token")) {
      router.replace("/login");
      return;
    }
    setOk(true);
  }, [router]);

  if (!ok) return null;

  return (
    <div className="flex min-h-screen bg-canvas">
      <aside className="sticky top-0 flex h-screen w-[72px] shrink-0 flex-col items-center gap-2 border-r border-hairline bg-surface py-3">
        <Link href="/beranda" className="mb-2 flex h-12 w-12 items-center justify-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/figma/fb6c20829dfa631a.png" alt="HARVYN" className="h-10 w-10 rounded-xl" />
        </Link>
        <nav className="flex flex-col items-center gap-2 p-3">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                title={label}
                className={cn(
                  "flex h-14 w-14 items-center justify-center rounded-xl",
                  active
                    ? "bg-[#111827] text-white"
                    : "text-[#4b5563] hover:bg-soft hover:text-[#164121]"
                )}
              >
                <Icon className="h-6 w-6" />
              </Link>
            );
          })}
        </nav>
        <div className="flex-1" />
        <Link
          href="/data-koperasi"
          title="Data Koperasi"
          className={cn(
            "flex h-14 w-14 items-center justify-center rounded-xl",
            pathname.startsWith("/data-koperasi")
              ? "bg-[#111827] text-white"
              : "text-[#4b5563] hover:bg-soft hover:text-[#164121]"
          )}
        >
          <Settings className="h-6 w-6" />
        </Link>
        <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-soft text-[#164121]">
          <User className="h-6 w-6" />
        </div>
      </aside>
      <main className="min-w-0 flex-1">{children}</main>
    </div>
  );
}
