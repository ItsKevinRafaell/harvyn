"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import {
  LayoutDashboard,
  Sprout,
  ShoppingCart,
  Truck,
  MessageSquare,
  BarChart3,
  Settings,
  Leaf,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/beranda", label: "Beranda", icon: LayoutDashboard },
  { href: "/panen", label: "Stok & Panen", icon: Sprout },
  { href: "/pesanan", label: "Pesanan", icon: ShoppingCart },
  { href: "/rencana-kirim", label: "Rencana Kirim", icon: Truck },
  { href: "/pengiriman", label: "Pengiriman", icon: MessageSquare },
  { href: "/laporan", label: "Laporan", icon: BarChart3 },
  { href: "/data-koperasi", label: "Data Koperasi", icon: Settings },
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
    <div className="flex min-h-screen">
      <aside className="w-16 border-r border-border bg-card flex flex-col items-center py-4 gap-1 sticky top-0 h-screen">
        <div className="mb-4 flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
          <Leaf className="h-5 w-5" />
        </div>
        {NAV.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            title={label}
            className={cn(
              "flex h-10 w-10 items-center justify-center rounded-lg text-muted-foreground hover:bg-accent hover:text-accent-foreground",
              pathname.startsWith(href) &&
                "bg-secondary text-secondary-foreground"
            )}
          >
            <Icon className="h-5 w-5" />
          </Link>
        ))}
      </aside>
      <main className="flex-1 p-6 max-w-6xl">{children}</main>
    </div>
  );
}
