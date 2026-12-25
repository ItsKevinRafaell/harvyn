"use client";

import { useCallback, useEffect, useState } from "react";
import { api, rupiah } from "@/lib/api";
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

type Detail = {
  id: number;
  panen_id: number | null;
  pesanan_id: number | null;
  pembeli_cadangan_id: number | null;
  jumlah_kg: number;
  alasan: string;
};

type Rekomendasi = {
  id: number;
  tanggal: string;
  status: string;
  proyeksi_untung: number;
  total_kg: number;
  detail: Detail[];
};

export default function RencanaKirimPage() {
  const [rekomendasi, setRekomendasi] = useState<Rekomendasi[]>([]);
  const [tanggal, setTanggal] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    api<Rekomendasi[]>("/rekomendasi")
      .then(setRekomendasi)
      .catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function jalankan(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api(`/rekomendasi?tanggal=${tanggal}`, { method: "POST" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    } finally {
      setLoading(false);
    }
  }

  async function setujui(id: number) {
    setError("");
    try {
      await api(`/rekomendasi/${id}/setujui`, { method: "POST" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Rencana Kirim</h1>
        <p className="text-muted-foreground">
          Solver OR-Tools bagi panen ke pesanan + cadangan. Setujui → surat
          jalan.
        </p>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <Card>
        <CardHeader>
          <CardTitle>Jalankan Optimasi</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={jalankan} className="flex items-end gap-3">
            <div className="space-y-1">
              <Label htmlFor="tgl">Tanggal</Label>
              <Input
                id="tgl"
                type="date"
                value={tanggal}
                onChange={(e) => setTanggal(e.target.value)}
                required
              />
            </div>
            <Button type="submit" disabled={loading}>
              {loading ? "Ngehitung..." : "Jalankan Solver"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {rekomendasi.map((r) => (
        <Card key={r.id}>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>
              #{r.id} — {r.tanggal}
            </CardTitle>
            <div className="flex items-center gap-3">
              <Badge variant="secondary">{r.status}</Badge>
              <span className="text-sm font-medium">
                Untung: {rupiah(r.proyeksi_untung)}
              </span>
              {["draft", "revised", "needs_parameter"].includes(r.status) && (
                <Button size="sm" onClick={() => setujui(r.id)}>
                  Setujui
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Panen</TableHead>
                  <TableHead>Pesanan</TableHead>
                  <TableHead>Cadangan</TableHead>
                  <TableHead>Jumlah</TableHead>
                  <TableHead>Alasan</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {r.detail.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell>{d.panen_id ? `#${d.panen_id}` : "—"}</TableCell>
                    <TableCell>{d.pesanan_id ? `#${d.pesanan_id}` : "—"}</TableCell>
                    <TableCell>
                      {d.pembeli_cadangan_id ? `#${d.pembeli_cadangan_id}` : "—"}
                    </TableCell>
                    <TableCell>{d.jumlah_kg} kg</TableCell>
                    <TableCell className="text-muted-foreground">
                      {d.alasan}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
