# Bukti native owner — 11 Desember 2026

Bukti mentah untuk [laporan eksekusi 11 Des](../XAUUSD_OWNER_EXECUTION_20261211.md). Semua diambil
di laptop owner (Windows 11 x64, NTFS lokal) dalam sesi Claude Code lokal. Kelas bukti:
*diamati di sesi ini pada laptop owner*. Bukan CI hosted, bukan review independen.

Sudah disanitasi sebelum commit: tidak ada token, client secret, email, client ID, ID berkas atau
folder Drive, URL sesi upload, maupun nomor akun MT5 lengkap (hanya "berakhiran …619").
`.gitattributes` di folder ini mematikan konversi baris agar `SHA256SUMS.txt` tetap cocok.

| Folder | Isi |
|---|---|
| `drive/` | Kode keluaran `drive_diagnostic` (OAuth, provision, upload gagal OA-NAT-02) dan nama kunci query URL sesi tanpa nilainya |
| `jam/` | `w32tm` status dan `stripchart` sebelum/sesudah resync dan pengukuran ulang drift |
| `mt5/` | Spec `GOLD` (ekspor baca-saja), kelayakan USD 100, status terminal sebelum dan sesudah opsi *Disable automatic trading via external Python API* |
| `sumber_daya/` | RAM, disk, ukuran cache MT5 (nama folder dan ukuran saja) |
| `wnat/` | Salinan utuh tiga folder `%USERPROFILE%\xauusd_evidence\wnat_20261211-*` (run 1 penuh 21:28, run 2 `05c` 22:12, run 3 `05c` bersih 22:28; JUnit, log, pip, environment, `SHA256SUMS.txt` asli), ulangan tes yang gagal (`ulang_terisolasi_*.txt`) dan `diagnostik/` (latensi spawn worker) |
| `pilot/` | Pemeriksaan prasyarat pilot tanpa menjalankan collector: clone khusus, venv, `--help`, sizing, provider UTC, pencarian nama journal |

Tidak ada data pasar, tick, bar, atau journal collector di folder ini.
