# Layanan WhatsApp

Menghubungkan satu nomor WhatsApp koperasi dengan server HARVYN. **Tidak wajib untuk demo.** Tanpa layanan ini, server memakai simulator.

> `whatsapp-web.js` bukan produk resmi WhatsApp, dan nomornya bisa diblokir. Pakai nomor khusus, jangan nomor pribadi.

## Menjalankan

```bash
cd wa-service
npm ci                                  # sekaligus mengunduh Chrome
npm test                                # tidak butuh nomor WhatsApp
WA_SERVICE_SECRET=<rahasia> npm start   # lalu pindai kode QR dari ponsel
```

Di PowerShell: `$env:WA_SERVICE_SECRET="<rahasia>"; npm start`

Di sisi server HARVYN, isi dua baris ini lalu nyalakan ulang. Simulator mati sendiri begitu `WA_SERVICE_URL` terisi.

```
WA_SERVICE_URL=http://127.0.0.1:3001
WA_SERVICE_SECRET=<rahasia yang sama>
```

| Variabel | Bawaan | Isi |
|---|---|---|
| `WA_SERVICE_SECRET` | wajib | Rahasia bersama. Buat dengan `openssl rand -hex 32` |
| `BACKEND_URL` | `http://127.0.0.1:8000` | Alamat server HARVYN |
| `PORT` | `3001` | Hanya terbuka untuk komputer yang sama |
| `WA_SESI` | `.wwebjs_auth` | Folder sesi login. Siapa pun yang memegang folder ini bisa membuka akun WhatsApp-nya |
| `CHROME_PATH`, `CHROME_ARGS` | kosong | Jika memakai Chrome sendiri, atau butuh `--no-sandbox` |

## Perilaku

- Grup, status, siaran, dan pesan dari nomor sendiri diabaikan.
- Jika server HARVYN mati, pesan masuk dicoba lagi selama kira-kira 4 menit. Server mengabaikan pesan yang sampai dua kali.
- Pesan yang masuk saat layanan ini mati tidak diambil ulang.
- Jika WhatsApp terputus, prosesnya berhenti supaya systemd menyalakannya lagi.
