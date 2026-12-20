# QuantLab Demo MVP · Windows Server Helipod

Target 22 Desember 2026. Viewer privat khusus snapshot sintetis. Produksi, collector dan pilot tetap NO-GO. S02/S03 dan seluruh gate tetap berlaku. Tidak perlu MT5, akun, data privat, koneksi keluar atau izin administrator.

## Persiapan satu kali

Gunakan sesi desktop Windows owner yang sudah diizinkan, Python 3.12 dan Edge. Salin hanya `owner.py`, `fixture.json` dan `viewer.html` dari revisi PR yang sama ke folder baru `C:\QuantLabDemo`. Batasi izin folder ke owner dan administrator tepercaya. Jangan jalankan pada host bersama pengguna tak tepercaya. Semua proses lokal dapat mengakses loopback dan meminta stop. Jangan buka firewall, reverse proxy, port forwarding atau tunnel.

Untuk UAT ini gunakan SHA `e120a91f73011d4dcba9078798b8dc88ac9197a1` (#189). Operator cocokkan `git rev-parse HEAD` dan `git status --porcelain` kosong di sumber. Bandingkan hasil `Get-FileHash owner.py,fixture.json,viewer.html -Algorithm SHA256` dari direktori sumber dan salinan. Bila berbeda atau port 8765 sudah dipakai, berhenti. Pilih Windows privat terpisah atau slot Helipod berizin di luar B22/L8. Tidak perlu menunggu pilot.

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

### Hasil yang harus terlihat pada #189

| Tombol | Arah | Jurnal UTC | Entry | SL | TP |
|---|---|---|---:|---:|---:|
| M5 | BUY | 2026-03-29 07:10 | 2047.47 | 2045.45 | 2051.50 |
| M15 | SELL | 2026-03-29 07:30 | 1984.15 | 1986.17 | 1980.12 |

Owner catat UTC awal/akhir, SHA40, versi Windows/Python/Edge, kecocokan tiga hash, hasil kedua baris dan grafik, serta keluaran binding dan CLI. Harapkan start/status aktif exit 0, setelah Emergency stop dan setelah stop CLI tidak ada listener dan status STOPPED exit 1. Sesudah restart muat ulang, ulangi pemeriksaan tampilan dan binding. Simpan bukti privat. Owner catat PASS hanya jika seluruh langkah cocok, FAIL dengan langkah dan hasil aktual jika menyimpang, PENDING bila belum lengkap. Ringkas keputusan tersanitasi di Master Log. Smoke Linux tidak menggantikan UAT Windows.

## Reproduksi pengembang

Dari root repo dengan dependensi requirements.txt dan requirements-realtime.txt, jalankan `python -m web.quantlab.private.build_fixture` lalu periksa `git diff -- web/quantlab/private/fixture.json`. Generator mengambil 80 penutupan bid terakhir tiap fixture dari mesin v2. Di folder ini, dengan Playwright dan Chromium terpasang, jalankan `python smoke.py` saat port kosong. Kedua skrip pengembang tidak diperlukan di Helipod.
