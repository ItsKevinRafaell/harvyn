"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";

type SjDetail = {
  id: number;
  berat_muat_kg: number | null;
  panen_id: number | null;
  pesanan_id: number | null;
  pembeli_cadangan_id: number | null;
};

type Sj = {
  id: number;
  nomor: string;
  tanggal: string;
  status: string;
  rekomendasi_id: number;
  detail?: SjDetail[];
};

export default function PengirimanPage() {
  const [sjList, setSjList] = useState<Sj[]>([]);
  const [terbuka, setTerbuka] = useState<number | null>(null);
  const [timbang, setTimbang] = useState<Record<number, string>>({});
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api<Sj[]>("/surat-jalan")
      .then(setSjList)
      .catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function buka(id: number) {
    setError("");
    try {
      const d = api<Sj>(`/surat-jalan/${id}`);
      setTerbuka(id);
      const full = await d;
      setSjList((xs) => xs.map((x) => (x.id === id ? { ...x, ...full } : x)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    }
  }

  async function berangkat(id: number) {
    setError("");
    try {
      const payload = Object.fromEntries(
        Object.entries(timbang)
          .filter(([, v]) => v !== "")
          .map(([k, v]) => [Number(k), Number(v)])
      );
      await api(`/surat-jalan/${id}/berangkat`, {
        method: "POST",
        body: JSON.stringify({ timbang: payload }),
      });
      setTerbuka(null);
      setTimbang({});
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Pengiriman & Surat Jalan</h1>
        <p className="text-muted-foreground">
          Input berat timbang, tandai berangkat → status <em>dispatched</em>.
        </p>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <Card>
        <CardHeader>
          <CardTitle>Daftar Surat Jalan</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Nomor</TableHead>
                <TableHead>Tanggal</TableHead>
                <TableHead>Rekomendasi</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Aksi</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sjList.map((s) => (
                <>
                  <TableRow key={s.id}>
                    <TableCell>{s.nomor}</TableCell>
                    <TableCell>{s.tanggal}</TableCell>
                    <TableCell>#{s.rekomendasi_id}</TableCell>
                    <TableCell>
                      <Badge variant="secondary">{s.status}</Badge>
                    </TableCell>
                    <TableCell>
                      {s.status === "issued" && (
                        <Button size="sm" variant="outline" onClick={() => buka(s.id)}>
                          Timbang & Berangkat
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                  {terbuka === s.id && s.detail && (
                    <TableRow key={`${s.id}-detail`}>
                      <TableCell colSpan={5}>
                        <div className="space-y-3 py-2">
                          {s.detail.map((d) => (
                            <div key={d.id} className="flex items-center gap-3">
                              <span className="text-sm w-64">
                                Detail #{d.id} — panen {d.panen_id ?? "-"}, pesan{" "}
                                {d.pesanan_id ?? d.pembeli_cadangan_id ?? "-"}
                              </span>
                              <Input
                                type="number"
                                placeholder="berat timbang (kg)"
                                value={timbang[d.id] ?? ""}
                                onChange={(e) =>
                                  setTimbang((t) => ({
                                    ...t,
                                    [d.id]: e.target.value,
                                  }))
                                }
                                className="w-40"
                              />
                            </div>
                          ))}
                          <Button size="sm" onClick={() => berangkat(s.id)}>
                            Tandai Berangkat
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  )}
                </>
              ))}
              {sjList.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5} className="text-center text-muted-foreground">
                    Belum ada surat jalan.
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
