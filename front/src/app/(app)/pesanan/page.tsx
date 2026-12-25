"use client";

import { useCallback, useEffect, useState } from "react";
import { api, rupiah, kg } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";

type Pesanan = {
  id: number;
  pembeli_id: number;
  jenis: string | null;
  jumlah_kg: number;
  harga_per_kg: number;
  tanggal_kirim: string | null;
  metode: string;
  status: string;
};

export default function PesananPage() {
  const [pesanan, setPesanan] = useState<Pesanan[]>([]);
  const [pembeliId, setPembeliId] = useState("1");
  const [jumlah, setJumlah] = useState("");
  const [harga, setHarga] = useState("7000");
  const [tanggal, setTanggal] = useState("");
  const [metode, setMetode] = useState("dikirim");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    api<Pesanan[]>("/pesanan").then(setPesanan).catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api("/pesanan", {
        method: "POST",
        body: JSON.stringify({
          pembeli_id: Number(pembeliId),
          jenis: "tomat",
          jumlah_kg: Number(jumlah),
          harga_per_kg: Number(harga),
          tanggal_kirim: tanggal || undefined,
          metode,
        }),
      });
      setJumlah("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    } finally {
      setLoading(false);
    }
  }

  async function diambil(id: number) {
    setError("");
    try {
      await api(`/pesanan/${id}/diambil`, { method: "POST", body: "{}" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Pesanan Pembeli</h1>
        <p className="text-muted-foreground">
          Pesanan masuk (manual / WA agent). Metode <em>diambil</em> bisa
          ditandai langsung.
        </p>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <Card>
        <CardHeader>
          <CardTitle>Pesanan Baru</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
            <div className="space-y-1">
              <Label htmlFor="pembeli">Pembeli</Label>
              <Input
                id="pembeli"
                type="number"
                min="1"
                value={pembeliId}
                onChange={(e) => setPembeliId(e.target.value)}
                className="w-24"
                required
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="jumlah">Jumlah (kg)</Label>
              <Input
                id="jumlah"
                type="number"
                min="1"
                step="0.1"
                value={jumlah}
                onChange={(e) => setJumlah(e.target.value)}
                className="w-32"
                required
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="harga">Harga /kg</Label>
              <Input
                id="harga"
                type="number"
                min="1"
                value={harga}
                onChange={(e) => setHarga(e.target.value)}
                className="w-32"
                required
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="tgl">Tanggal Kirim</Label>
              <Input
                id="tgl"
                type="date"
                value={tanggal}
                onChange={(e) => setTanggal(e.target.value)}
                className="w-40"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="metode">Metode</Label>
              <select
                id="metode"
                value={metode}
                onChange={(e) => setMetode(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="dikirim">Dikirim</option>
                <option value="diambil">Diambil Sendiri</option>
              </select>
            </div>
            <Button type="submit" disabled={loading}>
              {loading ? "Nyimpan..." : "Tambah"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Daftar Pesanan</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>ID</TableHead>
                <TableHead>Pembeli</TableHead>
                <TableHead>Jumlah</TableHead>
                <TableHead>Harga/kg</TableHead>
                <TableHead>Tanggal</TableHead>
                <TableHead>Metode</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Aksi</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {pesanan.map((p) => (
                <TableRow key={p.id}>
                  <TableCell>#{p.id}</TableCell>
                  <TableCell>{p.pembeli_id}</TableCell>
                  <TableCell>{kg(p.jumlah_kg)}</TableCell>
                  <TableCell>{rupiah(p.harga_per_kg)}</TableCell>
                  <TableCell>{p.tanggal_kirim || "—"}</TableCell>
                  <TableCell>{p.metode}</TableCell>
                  <TableCell>
                    <Badge variant="secondary">{p.status}</Badge>
                  </TableCell>
                  <TableCell>
                    {p.metode === "diambil" &&
                      ["validated", "allocated"].includes(p.status) && (
                        <Button size="sm" onClick={() => diambil(p.id)}>
                          Tandai Diambil
                        </Button>
                      )}
                  </TableCell>
                </TableRow>
              ))}
              {pesanan.length === 0 && (
                <TableRow>
                  <TableCell colSpan={8} className="text-center text-muted-foreground">
                    Belum ada pesanan.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
