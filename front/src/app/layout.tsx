import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "HARVYN — Koperasi Tomat",
  description:
    "Sistem koordinasi & optimasi distribusi harian koperasi tomat. GDGoC IPB Tech League.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="id" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
