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

type Rekap = {
  tanggal: string;
  target_untung: number;
  aktual_untung: number;
  delta: number;
  status: string;
};

export default function LaporanPage() {
  const [rekap, setRekap] = useState<Rekap[]>([]);
  const [tanggal, setTanggal] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(() => {
    fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"}/rekap`)
      .then((r) => r.json())
      .then(setRekap)
      .catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function realisasi(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    // minimal: panggil bandingkan untuk tanggal
    try {
      await api(`/rekap/${tanggal}/bandingkan`, { method: "POST" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Laporan & Evaluasi</h1>
        <p className="text-muted-foreground">
          Rekap harian: target vs aktual, delta, dan saran parameter.
        </p>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <Card>
        <CardHeader>
          <CardTitle>Bandingkan Realisasi</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={realisasi} className="flex items-end gap-3">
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
            <Button type="submit">Bandingkan</Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Rekap Harian</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Tanggal</TableHead>
                <TableHead>Target</TableHead>
                <TableHead>Aktual</TableHead>
                <TableHead>Delta</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rekap.map((r) => (
                <TableRow key={r.tanggal}>
                  <TableCell>{r.tanggal}</TableCell>
                  <TableCell>{rupiah(r.target_untung)}</TableCell>
                  <TableCell>{rupiah(r.aktual_untung)}</TableCell>
                  <TableCell
                    className={r.delta < 0 ? "text-destructive" : "text-primary"}
                  >
                    {rupiah(r.delta)}
                  </TableCell>
                  <TableCell>
                    <Badge variant="secondary">{r.status}</Badge>
                  </TableCell>
                </TableRow>
              ))}
              {rekap.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5} className="text-center text-muted-foreground">
                    Belum ada rekap.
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
