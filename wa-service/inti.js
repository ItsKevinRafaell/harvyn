"use strict";
// Bagian yang tidak bergantung pada whatsapp-web.js, supaya bisa diuji tanpa nomor sungguhan.
const crypto = require("node:crypto");
const http = require("node:http");

const tidur = ms => new Promise(ok => setTimeout(ok, ms));
const SUARA = new Set(["ptt", "audio"]);
const BERISI = new Set(["chat", "image", "video", "document", "sticker", "location", "vcard", "multi_vcard", ...SUARA]);

function sama(a, b) {
  const x = Buffer.from(String(a ?? "")), y = Buffer.from(b);
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

/** Mengirim satu pesan masuk ke server. Aman diulang, karena server mengabaikan id yang sudah pernah diterima. */
async function teruskan(pesan, { backend, rahasia, jeda = [1000, 5000, 15000, 60000, 180000] }) {
  const badan = JSON.stringify(pesan);
  const tanda = crypto.createHmac("sha256", rahasia).update(badan).digest("hex");
  for (let i = 0; ; i++) {
    let sebab;
    try {
      const r = await fetch(`${backend}/api/b/wa/masuk`, {
        method: "POST", body: badan, signal: AbortSignal.timeout(15000),
        headers: { "Content-Type": "application/json", "X-Tanda-Tangan": tanda },
      });
      if (r.ok) return true;
      sebab = `HTTP ${r.status}`;
      if (r.status < 500) i = jeda.length; // isian atau rahasia salah, mengulang tidak menolong
    } catch (e) { sebab = e.message; }
    if (i >= jeda.length) { console.error(`Pesan ${pesan.id} tidak sampai ke server: ${sebab}`); return false; }
    await tidur(jeda[i]);
  }
}

/** Mengubah pesan whatsapp-web.js ke bentuk kontrak, atau null jika tidak perlu diteruskan. */
async function ubahPesan(m, cariNomor) {
  if (m.fromMe || m.isStatus || m.broadcast || !BERISI.has(m.type) || !/@(c\.us|lid)$/.test(m.from)) return null;
  // WhatsApp kadang menyembunyikan nomor pengirim di balik "lid".
  const asal = m.from.endsWith("@lid") ? (await cariNomor(m.from)) || m.from : m.from;
  const hasil = { id: m.id._serialized, no_wa: asal.split("@")[0].split(":")[0] };
  if (!SUARA.has(m.type)) return { ...hasil, teks: m.type === "chat" ? m.body : `(${m.type}) ${m.body || ""}`.trim() };
  const media = await m.downloadMedia().catch(() => null);
  return media ? { ...hasil, audio: media.data, mime: media.mimetype } : { ...hasil, teks: "(pesan suara tidak bisa diunduh)" };
}

/** `kirim(no_wa, isi)` mengembalikan false jika nomornya tidak terdaftar di WhatsApp. */
function buatServer({ rahasia, siap, kirim }) {
  return http.createServer(async (req, res) => {
    const jawab = (kode, detail) => res.writeHead(kode, { "Content-Type": "application/json" }).end(JSON.stringify({ detail }));
    if (req.method !== "POST" || req.url !== "/kirim") return jawab(404, "Alamat tidak ada");
    if (!sama(req.headers["x-rahasia"], rahasia)) return jawab(401, "Rahasia salah");
    let badan = "", p;
    for await (const x of req) if ((badan += x).length > 20000) return jawab(413, "Pesan terlalu panjang");
    try { p = JSON.parse(badan); } catch { /* ditolak di bawah */ }
    if (!/^\d{6,16}$/.test(p?.no_wa) || typeof p.isi !== "string" || !p.isi.trim()) return jawab(422, "Isian tidak sesuai");
    if (!siap()) return jawab(503, "WhatsApp belum tersambung");
    try {
      return (await kirim(p.no_wa, p.isi)) ? jawab(200, "terkirim") : jawab(404, "Nomor tidak terdaftar di WhatsApp");
    } catch (e) {
      console.error("Gagal mengirim:", e.message);
      return jawab(502, "WhatsApp gagal mengirim");
    }
  });
}

module.exports = { teruskan, ubahPesan, buatServer };
