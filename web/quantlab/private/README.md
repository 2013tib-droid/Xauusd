# QuantLab Demo MVP · Windows Server Helipod

Target 22 Desember 2026. Viewer privat khusus snapshot sintetis. Produksi, collector dan pilot tetap NO-GO. S02/S03 dan seluruh gate tetap berlaku. Tidak perlu MT5, akun, data privat, koneksi keluar atau izin administrator.

## Persiapan satu kali

Gunakan sesi desktop Windows owner yang sudah diizinkan, Python 3.12 dan Edge. Salin hanya `owner.py`, `fixture.json` dan `viewer.html` dari revisi PR yang sama ke folder baru `C:\QuantLabDemo`. Batasi izin folder ke owner dan administrator tepercaya. Jangan jalankan pada host bersama pengguna tak tepercaya. Semua proses lokal dapat mengakses loopback dan meminta stop. Jangan buka firewall, reverse proxy, port forwarding atau tunnel.

## Operasi PowerShell

Di setiap sesi masuk ke folder demo. Jalankan satu perintah sesuai kebutuhan.

```powershell
Set-Location C:\QuantLabDemo
py -3.12 -I owner.py start
py -3.12 -I owner.py status
```

Harapkan `QUANTLAB-SYNTHETIC-V1 http://127.0.0.1:8765`. Buka alamat itu di Edge **di dalam server**. Status mengukur server viewer saja. Tidak ada layanan auto-start. Setelah reboot jalankan start lagi.

Untuk memuat ulang snapshot setelah pembaruan ketiga file, gunakan

```powershell
py -3.12 -I owner.py restart
```

Muat ulang tab. Untuk shutdown gunakan

```powershell
py -3.12 -I owner.py stop
py -3.12 -I owner.py status
```

Harapkan STOPPED. Status keluar dengan kode 1 saat mati. Menutup tab saja membiarkan server berjalan.

## Uji penerimaan owner

1. Pastikan ONLINE · SNAPSHOT. Klik M5 untuk BUY lalu M15 untuk SELL. Periksa grafik, entry, SL, TP serta dua baris jurnal UTC. Keduanya skenario S01 independen dari fixture latency v2, tanpa posisi terbuka atau hasil finansial. Target rata-rata 2 R adalah rasio rencana.
2. Periksa binding dengan `Get-NetTCPConnection -LocalPort 8765 -State Listen`. Hanya 127.0.0.1 boleh muncul.
3. Klik Emergency stop. Pastikan STOPPED, status CLI mati dan alamat gagal dimuat ulang. Jalankan start, restart, periksa lagi lalu stop sebelum logout. Catat hasil, SHA revisi dan waktu UTC di Master Log setelah pengujian Windows.
4. Jika gagal, hentikan demo. Untuk diagnosis jalankan `py -3.12 -I owner.py serve` di foreground dan hentikan dengan Ctrl+C. Jika port dipakai aplikasi lain jangan matikan aplikasi tersebut. Jika file rusak, pulihkan ketiga file dari satu revisi tepercaya. Rollback dengan stop dan pindahkan folder demo dari lokasi operasi.

## Reproduksi pengembang

Dari root repo dengan dependensi requirements.txt dan requirements-realtime.txt, jalankan `python -m web.quantlab.private.build_fixture` lalu periksa `git diff -- web/quantlab/private/fixture.json`. Generator mengambil 80 penutupan bid terakhir tiap fixture dari mesin v2. Di folder ini, dengan Playwright dan Chromium terpasang, jalankan `python smoke.py` saat port kosong. Kedua skrip pengembang tidak diperlukan di Helipod.
