# PAKET-6-20261214 · Claude Laptop / Paket 5

Siap sekarang pada host yang diizinkan: sinkronisasi, hash, preflight, inventaris bukti yang sah dan pemeriksaan demo read-only. Jalankan satu beban berat setiap kali. Tutup proses uji sendiri sebelum berpindah lane. Jangan mengganggu sesi lain. Langkah yang menunggu bukti dapat dilewati dengan status BLOCKED untuk melanjutkan pekerjaan independen.

1. **Sinkronisasi.** Di PowerShell pada repo yang benar jalankan `git status --short`, `git remote get-url origin`, `git fetch origin main` dan `git rev-parse origin/main`. Hentikan jika fetch gagal. Pertahankan checkout lain. Gunakan worktree baru terlepas sesuai [L8 §1](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) dari commit yang sudah di-fetch.
2. **SHA.** Basis laporan 5644a43e89d02da526f4baac828788460df2dca2. Isi $sha dengan kandidat 40 hex yang benar-benar ditugaskan dan $wt sesuai §1. Cocokkan `git rev-parse HEAD` persis dengan $sha dan pastikan tree bersih, catat versi Python dan pip check. Jika kandidat berubah, pisahkan hasil per SHA. Jangan mengganti kandidat diam-diam dengan main.
3. **Preflight.** Charger aktif, jaringan non-kantor, UDP 123 tersedia. Owner sinkronkan hari itu. Simpan `w32tm /query /status` dan seri offset. Tutup MT5 dan aplikasi berat. Windows x64 Python 3.12.10, RAM bebas ≥2 GiB, C bebas ≥40 GiB, CPU ≤25%, offset absolut ≤2 detik untuk preflight. Jalankan dari worktree.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\preflight_native.ps1 -Venv "$wt\.venv" -Sha $sha
   if ($LASTEXITCODE -ne 0) { throw "Preflight gagal" }
   ```

4. **W-NAT/L8.** Tunggu Paket 1 EDR-01..04 dan keputusan jam owner untuk acceptance. Sebelumnya hanya diagnosis. Ikuti L8 §3–4 termasuk fixture PowerShell, lifecycle, restart, 30 run tenang, stres bertahap dan suite penuh sesuai kondisi. Simpan semua kegagalan tanpa mengulang demi hijau.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\uji_l8_native.ps1 -Sha $sha -Venv "$wt\.venv"
   if ($LASTEXITCODE -ne 0) { throw "Simpan bukti L8 dan eskalasi" }
   ```

5. **OAuth.** Periksa tanggal Testing sekitar 17 Des dan scope drive.file sesuai [panduan](XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md). Jangan menampilkan token. Tanpa izin tertulis sesi untuk ketiga lane berhenti sebelum authorize/provision. Jangan gunakan state asli.
6. **Drive sintetis.** Ikuti [OA §1–10](XAUUSD_OA_NAT_03_NATIVE_ACCEPTANCE_RUNBOOK.md) persis pada head #84 928cc34b76e59178ddc864828d1355baeafc81b7 jika ditugaskan. Catat hash dua modul, tanpa proxy, folder privat baru per lane. A trace versi, B crash dan respons hilang, C koneksi terputus. Restore ke lokasi baru dan cocokkan SHA. VersionChanged tetap menolak tanpa retry otomatis. Tunggu Paket 3 untuk disposisi dan kandidat baru. Dilarang transfer data owner.
7. **MT5.** Sesudah beban lain selesai buka terminal demo, pastikan tersambung, mode DEMO, Algo Trading OFF, tradeapi_disabled benar. Catat freshness tick GOLD dan status koneksi tersanitasi. Jika offline catat status jaringan, jangan menyimpulkan kegagalan akun. Tanpa collector, order atau pilot.
8. **Spec.** Ikuti [sprint L9](XAUUSD_ACCELERATION_SPRINT_20261213.md) hanya bagian ekspor sah. Simpan simbol persis, tipe akun, contract, min/step, margin, leverage, stop-out dan swap. Tandai biaya tak tersedia UNKNOWN. Paket 4 menguji kecocokan, Paket 1 memeriksa Q22/Q24. Jangan substitusi GOLDmicro.
9. **Historis.** Hanya manifest yang telah diizinkan. Cocokkan hash dan zona dengan [Cloud 4](XAUUSD_CLOUD4_DATA_20261212.md). Tunggu Paket 2 dan mandat sebelum normalisasi atau pemisahan. Jangan buka, hash ulang atau pindai file campuran/holdout. Tanpa L5, backtest atau akuisisi.
10. **Catatan.** Satu baris per langkah berisi UTC awal/akhir, ID, SHA, host tersamar, versi, perintah tersanitasi, exit, hitungan lulus/gagal/skip, lokasi privat, SHA-256 artefak, verdict dan batasan. Hanya ringkasan tersanitasi ke repo. Pertahankan log gagal dan jurnal.
11. **Stop.** SHA meleset, sumber daya turun, drift, worker yatim, akun salah, scope kabur, rahasia terlihat atau hash berbeda menghentikan lane terkait. Isolasi artefak tanpa hapus. Eskalasi mandat dan host ke owner, timing ke 1, data ke 2, Drive ke 3, spec ke 4. Laporkan bukti ke 6 untuk rekonsiliasi berikutnya.
