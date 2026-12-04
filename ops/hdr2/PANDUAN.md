# Panduan pemilik Windows

QA independen HDR2 masih tertunda. Gunakan akun demo XM untuk percobaan awal dan pastikan izin menyimpan data. **NO QUALIFIED PROVIDER** dan **Phase 04 UNAUTHORIZED** tetap berlaku.

1. Siapkan Windows x64, ruang kosong minimal 2 GiB pada disk lokal NTFS, Git for Windows, Python 3.12 x64, dan MT5 resmi dari XM. Buka MT5, masuk langsung di aplikasi, matikan **Algo Trading**, lalu tampilkan simbol spot emas terhadap USD di **Market Watch**. Catat nama server dan simbol persis seperti yang ditampilkan.
2. Buka **Windows PowerShell** atau **PowerShell 7** versi x64. Jalankan perintah berikut di lokasi lokal di luar folder sinkronisasi.

   ```powershell
   git clone --single-branch --branch codex/phase-02b-hdr2-ops https://github.com/2013tib-droid/Xauusd.git Xauusd-HDR2-Ops
   Set-Location Xauusd-HDR2-Ops
   git rev-parse HEAD
   .\ops\hdr2\Start-Hdr2.ps1
   ```

   Cocokkan SHA dengan laporan verifikasi. Jika kebijakan komputer memblokir skrip, hubungi administrator komputer untuk menggunakan prosedur yang disetujui.
3. Pilih **8** dan ketik **PASANG** jika setuju mengunduh MetaTrader5 dan NumPy dari PyPI. Paket dipasang di lingkungan Python privat.
4. Pilih **1**. Pilih instalasi XM yang ditemukan atau masukkan lokasi lengkap `terminal64.exe`. Isi server dan simbol. Launcher menyimpan konfigurasi ini di memori selama sesi. Kata sandi hanya dimasukkan di MT5.
5. Pilih **2**, lalu **3**, lalu **4**. Pilot mencakup 30 November 2026, pukul 14.00 sampai sebelum 15.00 UTC, atau 21.00 sampai sebelum 22.00 WIB. Ketik **LANJUT** saat diminta setelah memeriksa akun, izin, dan tombol Algo Trading.
6. Pilih **5** untuk sampel Januari 2020, Maret 2020, Maret 2023, Maret 2025, dan November 2026. Pilih **6** untuk melihat hasil. `OBSERVED` berarti data ditemukan di jendela sampel. `EMPTY_UNCLASSIFIED` berarti jawaban kosong dengan penyebab yang belum diketahui. `DIAGNOSTIC_ONLY` berarti validasi teknis pilot selesai. Cakupan historis, jam broker, dan kualifikasi masih perlu pemeriksaan independen.
7. Pilih **7** jika perlu menyiapkan bukti. Di File Explorer buka `%LOCALAPPDATA%\XauusdHdr2Ops` dan tinjau `evidence-review.json` dengan Notepad. Bagikan file itu saja melalui kanal QA privat jika semua isinya diizinkan. Simpan CSV, checkpoint, metadata terminal, dan hasil diagnostik lain di folder privat.

Jika terputus, sambungkan kembali MT5 ke akun yang sama, isi ulang pilihan **1** jika launcher ditutup, lalu ulangi **3** atau **5**. Checkpoint yang lolos pemeriksaan dipakai kembali. Jalankan ulang **4** setelah mengulang pilot. Jika muncul masalah fingerprint atau identitas, biarkan folder asli utuh dan minta bantuan reviewer. Hindari menjalankan alat HDR2 lain pada folder privat launcher ketika launcher masih bekerja.
