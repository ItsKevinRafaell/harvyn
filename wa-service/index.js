"use strict";
const { Client, LocalAuth } = require("whatsapp-web.js");
const qr = require("qrcode-terminal");
const { teruskan, ubahPesan, buatServer } = require("./inti");

const { WA_SERVICE_SECRET: rahasia, BACKEND_URL: backend = "http://127.0.0.1:8000", PORT = "3001", WA_SESI, CHROME_PATH, CHROME_ARGS } = process.env;
if (!rahasia) {
  console.error("WA_SERVICE_SECRET wajib diisi, sama persis dengan yang dipakai server.");
  process.exit(1);
}

let siap = false;
const wa = new Client({
  authStrategy: new LocalAuth({ dataPath: WA_SESI || ".wwebjs_auth" }),
  puppeteer: { executablePath: CHROME_PATH || undefined, args: CHROME_ARGS ? CHROME_ARGS.split(" ") : [] },
});

wa.on("qr", kode => { console.log("Pindai dari WhatsApp > Perangkat tertaut:"); qr.generate(kode, { small: true }); });
wa.on("ready", () => { siap = true; console.log(`WhatsApp tersambung sebagai ${wa.info.wid.user}`); });
// Keluar supaya systemd menyalakan ulang dengan browser yang bersih.
const berhenti = sebab => { console.error("WhatsApp terputus:", sebab); process.exit(1); };
wa.on("auth_failure", berhenti);
wa.on("disconnected", berhenti);

const cariNomor = async lid => (await wa.getContactLidAndPhone([lid]))[0]?.pn;
wa.on("message", async m => {
  try {
    const p = await ubahPesan(m, cariNomor);
    if (p) await teruskan(p, { backend, rahasia });
  } catch (e) { console.error("Pesan masuk gagal diproses:", e.message); }
});

async function kirim(no, isi) {
  const id = await wa.getNumberId(no);
  if (!id) return false;
  await wa.sendMessage(id._serialized, isi, { linkPreview: false });
  return true;
}

// Hanya untuk komputer ini. Jangan dibuka ke internet.
buatServer({ rahasia, siap: () => siap, kirim }).listen(Number(PORT), "127.0.0.1", () => console.log(`Menunggu perintah kirim di 127.0.0.1:${PORT}`));
wa.initialize().catch(e => berhenti(e.message));
