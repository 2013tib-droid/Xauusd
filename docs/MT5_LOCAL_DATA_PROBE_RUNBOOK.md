# Probe riwayat XM/MT5 di Windows

> **Retired collection procedure.** The legacy entry point is disabled. For current Windows preflight and approval requirements, see the [Windows owner runbook](../reports/PHASE_02B_HDR2_OWNER_RUNBOOK.md). The historical Pilot remains **NO-GO** pending independent QA and owner desktop verification.

1. Pastikan kebijakan XM mengizinkan ekspor sampel privat untuk akun dan server Anda. Pasang MT5 dari portal XM sesuai entitas akun. Jalankan terminal di Windows dengan akun yang sudah login. Untuk uji awal gunakan demo apabila diizinkan, lalu ulangi untuk server dan jenis akun referensi eksekusi. Matikan Algo Trading dan biarkan opsi **Disable automated trading via external Python API** aktif.
2. Di **Market Watch → Symbols**, cari gold spot terhadap USD. Tampilkan simbol perdagangan yang tepat, termasuk suffix. Cocokkan deskripsi, mata uang dasar dan profit, serta status simbol di **Specification**. Catat server persis seperti yang ditampilkan terminal, tipe produk, dan sesi **Quotes** dan **Trade**. Gunakan hanya label tipe akun, tanpa nomor akun. Untuk M1 cek **Tools → Options → Charts → Max. bars in chart**, catat nilainya dan restart terminal jika diubah. Perubahan limit bisa mengubah extent yang tersedia, dan masih bergantung pada retensi server.
3. Siapkan Python 3.12 64-bit dan direktori lokal privat di luar checkout. Jalankan dari checkout PowerShell biasa. Folder induk harus diwarisi hanya oleh akun lokal dan pihak yang diizinkan oleh lisensi. Jangan gunakan folder tersinkron.

```powershell
py -3.12 -m venv "$env:LOCALAPPDATA\XauusdAltVenv"
$probePython = "$env:LOCALAPPDATA\XauusdAltVenv\Scripts\python.exe"
& $probePython -m pip install MetaTrader5==5.0.6231
$privateDir = "$env:LOCALAPPDATA\XauusdAltPrivate"
New-Item -ItemType Directory -Force $privateDir | Out-Null
icacls $privateDir
$terminal = Read-Host "Path lengkap terminal64.exe XM (tanpa karakter kutip)"
$server = Read-Host "Nama server XM dari terminal"
$symbol = Read-Host "Simbol spot gold yang aktif persis dari Market Watch"
$product = Read-Host "Label tipe akun, misalnya Standard"
& $probePython scripts/probe_mt5_history.py --terminal "$terminal" --server "$server" --symbol "$symbol" --account-type "$product" --output "$privateDir\pilot-01"
```

Kedelapan jendela default meminta tick dan M1 untuk satu jam per tanggal, 14:00–15:00 UTC. Output menyimpan CSV urutan API, SHA-256, metadata spesifikasi saat probe, jumlah menit teramati, extent, dan indikasi spread negatif. Nilai keluar 0 berarti semua permintaan punya baris dalam batas, 1 berarti setidaknya satu jendela kosong atau gagal, 2 berarti kegagalan setup atau identitas. Untuk membedakan kegagalan API, history cache yang dingin dan retensi benar-benar habis, catat kode galat dan ulangi satu kali di direktori baru setelah history terminal siap. Periksa SHA dengan `Get-FileHash -Algorithm SHA256`. Hasil kosong adalah temuan akses atau observasi, dengan denominator coverage tetap kosong.

Untuk sampel 24 jam yang dipilih, tambahkan `--start 2023-03-13T00:00:00Z --end 2023-03-14T00:00:00Z`. Bila sampel berhasil dan hak akses mengizinkan, jalankan partisi harian M1 yang bersebelahan untuk Maret 2023 (batas 1 Maret sampai 1 April UTC). Gunakan direktori baru per hari dan `--kind m1`; kumpulkan total berdasarkan timestamp dan pertahankan checksum per tanggal. Jangan menukar jendela gagal dengan jendela lain.

Bandingkan `time_msc` tick dan `time` M1 terhadap referensi UTC yang benar-benar independen, waktu peristiwa atau catatan sesi bertanggal XM, serta overlap tick dan bar pada server yang sama, sebelum dan sesudah DST. Rekam mode chart, apakah OHLC berbasis Bid atau Last, dan harga bid/ask per tick. Untuk terminal aktif, bandingkan satu perubahan quote aktual dengan jam UTC yang tersinkron. Konfirmasi perilaku historis terpisah. Buat ulang jumlah dan checksum dengan versi terminal/API yang sama dan catat perubahan jika sumber telah direvisi.

Metadata menyertakan server, entitas dari terminal dan spesifikasi simbol. Script membaca koneksi yang sudah aktif dan memverifikasi server serta identitas sesi selama probe. Kirim hanya metadata yang telah diperiksa dan diizinkan, bersama jam sesi yang relevan dan ringkasan spread jika lisensi membolehkan. Simpan password, nomor akun, screenshot penuh, CSV tick/M1 dan cache terminal secara privat.

[MT5 XM](https://www.xm.com/mt5) · [Paket Windows](https://pypi.org/project/MetaTrader5/5.0.6231/) · [Tick range](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksrange_py) · [Rates range](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesrange_py) · [Properti simbol](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants)
