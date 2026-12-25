"use client";

import { useEffect, useState } from "react";
import { api, rupiah, kg } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Sprout, ShoppingCart, Wallet, TrendingUp } from "lucide-react";

type Panen = { id: number; berat_kg: number; status: string };
type Pesanan = { id: number; jumlah_kg: number; status: string; harga_per_kg: number };
type Rekomendasi = { id: number; proyeksi_untung: number; status: string };

export default function BerandaPage() {
  const [panen, setPanen] = useState<Panen[]>([]);
  const [pesanan, setPesanan] = useState<Pesanan[]>([]);
  const [rekomendasi, setRekomendasi] = useState<Rekomendasi[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api<{ panen: Panen[] }>("/master"),
      api<Pesanan[]>("/pesanan"),
      api<Rekomendasi[]>("/rekomendasi"),
    ])
      .then(([m, p, r]) => {
        setPanen(m.panen);
        setPesanan(p);
        setRekomendasi(r);
      })
      .catch((e) => setError(e.message));
  }, []);

  const stok = panen
    .filter((p) => p.status === "valid")
    .reduce((s, p) => s + p.berat_kg, 0);
  const pesananAktif = pesanan.filter((p) =>
    ["validated", "allocated", "dispatched"].includes(p.status)
  ).length;
  const untungTerakhir = rekomendasi[0]?.proyeksi_untung ?? 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Beranda</h1>
        <p className="text-muted-foreground">Ringkasan hari ini, Bu Sari.</p>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Stok Valid</CardTitle>
            <Sprout className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{kg(stok)}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Pesanan Aktif</CardTitle>
            <ShoppingCart className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{pesananAktif}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Proyeksi Untung</CardTitle>
            <Wallet className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{rupiah(untungTerakhir)}</div>
            <p className="text-xs text-muted-foreground">rekomendasi terakhir</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Rekomendasi</CardTitle>
            <TrendingUp className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{rekomendasi.length}</div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Pesanan Terbaru</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>ID</TableHead>
                <TableHead>Jumlah</TableHead>
                <TableHead>Harga/kg</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {pesanan.slice(0, 5).map((p) => (
                <TableRow key={p.id}>
                  <TableCell>#{p.id}</TableCell>
                  <TableCell>{kg(p.jumlah_kg)}</TableCell>
                  <TableCell>{rupiah(p.harga_per_kg)}</TableCell>
                  <TableCell>
                    <Badge variant="secondary">{p.status}</Badge>
                  </TableCell>
                </TableRow>
              ))}
              {pesanan.length === 0 && (
                <TableRow>
                  <TableCell colSpan={4} className="text-center text-muted-foreground">
                    Belum ada pesanan.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Button asChild>
        <a href="/rencana-kirim">Buat Rencana Kirim</a>
      </Button>
    </div>
  );
}
