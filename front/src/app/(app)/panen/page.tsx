"use client";

import { useCallback, useEffect, useState } from "react";
import { api, kg } from "@/lib/api";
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

type Panen = {
  id: number;
  tanggal_panen: string;
  berat_kg: number;
  qty_sisa_kg: number;
  kematangan_hari: number | null;
  kondisi: string;
  status: string;
  alasan_anomali: string | null;
  blok: string;
  kapasitas_kg: number;
  petani: string | null;
};

export default function PanenPage() {
  const [panen, setPanen] = useState<Panen[]>([]);
  const [blokId, setBlokId] = useState("1");
  const [berat, setBerat] = useState("");
  const [kematangan, setKematangan] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    api<Panen[]>("/panen").then(setPanen).catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api("/panen", {
        method: "POST",
        body: JSON.stringify({
          blok_id: Number(blokId),
          berat_kg: Number(berat),
          kematangan_hari: kematangan ? Number(kematangan) : null,
        }),
      });
      setBerat("");
      setKematangan("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    } finally {
      setLoading(false);
  }
  }

  async function periksa(id: number, keputusan: string) {
    setError("");
    try {
      await api(`/panen/${id}/periksa`, {
        method: "POST",
        body: JSON.stringify({
          keputusan,
          alasan: keputusan === "tolak" ? "laporan tidak sesuai" : "",
        }),
      });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Stok & Panen</h1>
        <p className="text-muted-foreground">
          Laporan panen masuk sini. Yang statusnya <em>valid</em> dipakai solver.
        </p>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <Card>
        <CardHeader>
          <CardTitle>Catat Panen Baru</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
            <div className="space-y-1">
              <Label htmlFor="blok">Blok</Label>
              <Input
                id="blok"
                type="number"
                min="1"
                value={blokId}
                onChange={(e) => setBlokId(e.target.value)}
                className="w-24"
                required
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="berat">Berat (kg)</Label>
              <Input
                id="berat"
                type="number"
                min="1"
                step="0.1"
                value={berat}
                onChange={(e) => setBerat(e.target.value)}
                className="w-32"
                required
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="matang">Kematangan (hari)</Label>
              <Input
                id="matang"
                type="number"
                min="1"
                value={kematangan}
                onChange={(e) => setKematangan(e.target.value)}
                className="w-32"
              />
            </div>
            <Button type="submit" disabled={loading}>
              {loading ? "Nyimpan..." : "Catat"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Laporan Panen</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Tanggal</TableHead>
                <TableHead>Blok</TableHead>
                <TableHead>Berat</TableHead>
                <TableHead>Sisa</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Aksi</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {panen.map((p) => (
                <TableRow key={p.id}>
                  <TableCell>{p.tanggal_panen}</TableCell>
                  <TableCell>
                    {p.blok}
                    {p.petani ? ` — ${p.petani}` : ""}
                  </TableCell>
                  <TableCell>{kg(p.berat_kg)}</TableCell>
                  <TableCell>{kg(p.qty_sisa_kg)}</TableCell>
                  <TableCell>
                    <Badge
                      variant={
                        p.status === "valid"
                          ? "secondary"
                          : p.status === "anomaly"
                            ? "destructive"
                            : "outline"
                      }
                    >
                      {p.status}
                    </Badge>
                    {p.alasan_anomali && (
                      <p className="text-xs text-muted-foreground mt-1">
                        {p.alasan_anomali}
                      </p>
                    )}
                  </TableCell>
                  <TableCell>
                    {p.status === "anomaly" && (
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => periksa(p.id, "terima")}
                        >
                          Terima
                        </Button>
                        <Button
                          size="sm"
                          variant="destructive"
                          onClick={() => periksa(p.id, "tolak")}
                        >
                          Tolak
                        </Button>
                      </div>
                    )}
                  </TableCell>
                </TableRow>
              ))}
              {panen.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="text-center text-muted-foreground">
                    Belum ada laporan.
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
