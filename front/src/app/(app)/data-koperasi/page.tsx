"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

type Master = {
  petani: { id: number; nama: string; nomor_wa: string }[];
  blok: { id: number; kode: string; kapasitas_kg: number; status: string }[];
  pembeli: { id: number; nama: string; harga_per_kg: number }[];
  truk: { id: number; kode: string; kapasitas_kg: number; kepemilikan: string }[];
  varietas: { id: number; nama: string; hari_matang_min: number; umur_simpan_hari: number }[];
  rute: { id: number; nama: string; jarak_km: number }[];
  parameter: { nama_parameter: string; nilai: string }[];
};

export default function DataKoperasiPage() {
  const [m, setM] = useState<Master | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Master>("/master").then(setM).catch((e) => setError(e.message));
  }, []);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!m) return <p className="text-muted-foreground">Memuat...</p>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Data Koperasi</h1>
        <p className="text-muted-foreground">
          Master data: petani, kebun, pembeli, truk, rute, parameter.
        </p>
      </div>

      <Tabs defaultValue="petani">
        <TabsList>
          <TabsTrigger value="petani">Kebun & Petani</TabsTrigger>
          <TabsTrigger value="pembeli">Pembeli</TabsTrigger>
          <TabsTrigger value="truk">Truk & Rute</TabsTrigger>
          <TabsTrigger value="parameter">Parameter</TabsTrigger>
        </TabsList>

        <TabsContent value="petani">
          <Card>
            <CardHeader>
              <CardTitle>Petani</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Nama</TableHead>
                    <TableHead>Nomor WA</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {m.petani.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell>{p.nama}</TableCell>
                      <TableCell>{p.nomor_wa}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
          <Card className="mt-4">
            <CardHeader>
              <CardTitle>Blok</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Kode</TableHead>
                    <TableHead>Kapasitas</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {m.blok.map((b) => (
                    <TableRow key={b.id}>
                      <TableCell>{b.kode}</TableCell>
                      <TableCell>{b.kapasitas_kg} kg</TableCell>
                      <TableCell>{b.status}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="pembeli">
          <Card>
            <CardHeader>
              <CardTitle>Pembeli</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Nama</TableHead>
                    <TableHead>Harga /kg</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {m.pembeli.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell>{p.nama}</TableCell>
                      <TableCell>{p.harga_per_kg}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="truk">
          <Card>
            <CardHeader>
              <CardTitle>Truk</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Kode</TableHead>
                    <TableHead>Kapasitas</TableHead>
                    <TableHead>Kepemilikan</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {m.truk.map((t) => (
                    <TableRow key={t.id}>
                      <TableCell>{t.kode}</TableCell>
                      <TableCell>{t.kapasitas_kg} kg</TableCell>
                      <TableCell>{t.kepemilikan}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
          <Card className="mt-4">
            <CardHeader>
              <CardTitle>Rute</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Nama</TableHead>
                    <TableHead>Jarak</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {m.rute.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell>{r.nama}</TableCell>
                      <TableCell>{r.jarak_km} km</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="parameter">
          <Card>
            <CardHeader>
              <CardTitle>Parameter Koperasi</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Nama</TableHead>
                    <TableHead>Nilai</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {m.parameter.map((p) => (
                    <TableRow key={p.nama_parameter}>
                      <TableCell>{p.nama_parameter}</TableCell>
                      <TableCell>{p.nilai}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
