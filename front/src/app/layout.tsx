import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "600", "700"],
  variable: "--font-jakarta",
});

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
    <html lang="id" className={`h-full antialiased ${jakarta.variable}`}>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
