"use strict";
const test = require("node:test");
const assert = require("node:assert");
const http = require("node:http");
const crypto = require("node:crypto");
const { teruskan, ubahPesan, buatServer } = require("./inti");

const RAHASIA = "rahasia-uji";
const nyala = s => new Promise(ok => s.listen(0, "127.0.0.1", () => ok(`http://127.0.0.1:${s.address().port}`)));

async function backendTiruan(...status) {
  const terima = [];
  const s = http.createServer(async (req, res) => {
    let badan = "";
    for await (const x of req) badan += x;
    terima.push({ url: req.url, tanda: req.headers["x-tanda-tangan"], badan });
    res.writeHead(status.length > 1 ? status.shift() : status[0]).end("{}");
  });
  return { alamat: await nyala(s), terima, tutup: () => s.close() };
}
const pesan = (x = {}) => ({ id: { _serialized: "id-1" }, from: "628111001@c.us", type: "chat", body: "B 500 28 normal", ...x });

test("pesan teks diteruskan dengan tanda tangan yang sah", async () => {
  const b = await backendTiruan(200);
  assert.equal(await teruskan({ id: "1", no_wa: "628111001", teks: "halo" }, { backend: b.alamat, rahasia: RAHASIA }), true);
  b.tutup();
  assert.equal(b.terima[0].url, "/api/b/wa/masuk");
  assert.equal(b.terima[0].tanda, crypto.createHmac("sha256", RAHASIA).update(b.terima[0].badan).digest("hex"));
});

test("server yang sedang mati dicoba lagi, isian yang ditolak tidak", async () => {
  const b = await backendTiruan(503, 503, 200);
  assert.equal(await teruskan({ id: "1", no_wa: "628111001", teks: "x" }, { backend: b.alamat, rahasia: RAHASIA, jeda: [1, 1, 1] }), true);
  b.tutup();
  assert.equal(b.terima.length, 3);
  const c = await backendTiruan(401);
  assert.equal(await teruskan({ id: "1", no_wa: "628111001", teks: "x" }, { backend: c.alamat, rahasia: RAHASIA, jeda: [1, 1] }), false);
  c.tutup();
  assert.equal(c.terima.length, 1);
});

test("pesan WhatsApp diubah ke bentuk kontrak", async () => {
  assert.deepEqual(await ubahPesan(pesan(), null), { id: "id-1", no_wa: "628111001", teks: "B 500 28 normal" });
  const suara = pesan({ type: "ptt", body: "", downloadMedia: async () => ({ data: "AAAA", mimetype: "audio/ogg; codecs=opus" }) });
  assert.deepEqual(await ubahPesan(suara, null), { id: "id-1", no_wa: "628111001", audio: "AAAA", mime: "audio/ogg; codecs=opus" });
  assert.equal((await ubahPesan(pesan({ type: "image", body: "tomat saya" }), null)).teks, "(image) tomat saya");
});

test("suara yang gagal diunduh tetap sampai sebagai teks", async () => {
  const suara = pesan({ type: "ptt", body: "", downloadMedia: async () => { throw new Error("kedaluwarsa"); } });
  assert.equal((await ubahPesan(suara, null)).teks, "(pesan suara tidak bisa diunduh)");
});

test("nomor tersembunyi (lid) dicari nomor aslinya", async () => {
  assert.equal((await ubahPesan(pesan({ from: "99887766@lid" }), async () => "628111001@c.us")).no_wa, "628111001");
});

test("grup, status, siaran, dan pesan sendiri diabaikan", async () => {
  for (const x of [{ from: "1-2@g.us" }, { isStatus: true }, { broadcast: true }, { fromMe: true }, { from: "1@newsletter" }, { type: "e2e_notification" }])
    assert.equal(await ubahPesan(pesan(x), null), null, JSON.stringify(x));
});

test("alamat /kirim", async () => {
  const terkirim = [];
  let siap = true;
  const s = buatServer({ rahasia: RAHASIA, siap: () => siap, kirim: async (no, isi) => {
    if (no === "628000000") return false;
    if (no === "628999999") throw new Error("putus");
    terkirim.push([no, isi]); return true;
  } });
  const alamat = await nyala(s);
  const kirim = async (isi, rahasia = RAHASIA) => (await fetch(`${alamat}/kirim`, { method: "POST", headers: { "X-Rahasia": rahasia }, body: isi })).status;
  const j = JSON.stringify;
  assert.equal(await kirim(j({ no_wa: "628111001", isi: "halo" })), 200);
  assert.deepEqual(terkirim, [["628111001", "halo"]]);
  assert.equal(await kirim(j({ no_wa: "628111001", isi: "halo" }), "salah"), 401);
  assert.equal(await kirim("bukan json"), 422);
  assert.equal(await kirim(j({ no_wa: "abc", isi: "x" })), 422);
  assert.equal(await kirim(j({ no_wa: "628000000", isi: "x" })), 404);
  assert.equal(await kirim(j({ no_wa: "628999999", isi: "x" })), 502);
  siap = false;
  assert.equal(await kirim(j({ no_wa: "628111001", isi: "x" })), 503);
  assert.equal((await fetch(`${alamat}/lain`)).status, 404);
  s.close();
  assert.equal(terkirim.length, 1);
});
