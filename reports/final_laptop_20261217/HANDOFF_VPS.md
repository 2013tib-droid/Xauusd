# Serah terima laptop → Windows VPS · 17 Desember 2026

Disusun dari inventaris migrasi yang sudah ada (Pre-VPS E #131, `reports/pre_vps_e_migration_20261217/`)
ditambah status sesudahnya (7A #134, 7B #135/#136, 7C #137, Progres 7 final #138). **Tidak ada transfer,
upload, provisioning, grant OAuth, MT5, L8, pilot atau trading.** Satu-satunya pemeriksaan baru adalah
verifikasi manifest read-only (§2) agar serah terima tidak bersandar pada manifest yang sudah usang.

Dokumen ini tidak menggantikan runbook. Urutan kerja tetap mengikuti
[CHECKLIST_PEMINDAHAN](../pre_vps_e_migration_20261217/CHECKLIST_PEMINDAHAN.md),
[PROSEDUR_MIGRASI](../pre_vps_e_migration_20261217/PROSEDUR_MIGRASI.md),
[OAUTH_GRANT_VPS](../pre_vps_e_migration_20261217/OAUTH_GRANT_VPS.md),
[INSTALL_RUNBOOK](../../deployment/vps/docs/INSTALL_RUNBOOK.md) dan
[ACCEPTANCE_CHECKLIST](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md).

## 1. Prinsip: bangun ulang, bukan salin

| Kelas | Isi | Di VPS |
|---|---|---|
| **M** pindah ber-manifest | 280 bukti mentah `xauusd_evidence` + 1 berkas jam `evidence-native-20261215` (9,1 MiB) | hanya dengan mandat transfer tertulis; bukan V6/B7 |
| **B** bangun ulang | Python 3.12.10, venv dari lock ber-hash, worktree dari SHA terpatok, MT5 portable baru, `vps.config.psd1` dari template, tugas terjadwal, store OAuth baru | runbook §1–7 |
| **J** jangan dipindah | `client.oauth.json`, `state.dpapi` (4 store), `installation.locked/guard`, penunjuk objek Drive, `accounts.dat`, `common.ini`, `servers.dat`, `terminal.ini`, `trades\<akun>`, login MT5 | tidak pernah |
| **K** keputusan owner | 25 berkas data akun/broker/pasar | default tidak dipindah |
| **T** tetap di laptop | lane Drive A/B/C, `restore-*`, basetemp, worktree lama, instalasi MT5 laptop | tidak dipindah, tidak dihapus |

Data pasar dan `bases` MT5 **tidak disalin**: rentangnya mencakup tanggal holdout. Akuisisi di VPS hanya lewat
pipeline `ekspor-dev` (#122) dengan mandat terpisah.

## 2. Manifest: masih utuh (diverifikasi ulang 17 Des, read-only)

Lokasi: `%LOCALAPPDATA%\QuantLab\migrasi-pre-vps-e-20261217\` (di luar repo; jangan dihapus).

| Manifest | SHA-256 berkas manifest | Hasil `Test-QuantLabManifest.ps1` |
|---|---|---|
| `xauusd_evidence.SHA256SUMS` | `9ad2f9d4f57115d913edf9eb7a575bcc820b23f219557e675764f52509a05fab` | `RESTORE_MANIFEST_VERIFIED files=280 extra=560`, exit 0 (`-AllowExtra`) |
| `evidence-native-20261215.SHA256SUMS` | `c4bfbfc806c6a023e347d7bfbc2d84f0ab95f0d3e3a50c9b4b688f8220950edb` | `RESTORE_MANIFEST_VERIFIED files=1 extra=0`, exit 0 |

Hash kedua manifest sama dengan yang dicatat Pre-VPS E pagi ini, dan 280/280 + 1/1 berkas masih cocok byte demi
byte. `extra` naik dari 531 ke 560: **29 berkas baru** dari sesi Progres 7 final siang ini
(`clk_20261217-141100-f605d3` 10, `l8run_20261217-140855-aab847` 3, `p7final_20261217` 16). Ke-29 berkas itu
**belum diklasifikasi** dan tidak termasuk manifest. Bila owner ingin ikut memindahkannya, buat manifest
tambahan dengan allow-list yang sama (MIG-E-05); jangan menyunting manifest yang sudah di-hash.
Bukti: [`handoff_manifest_ringkas.txt`](handoff_manifest_ringkas.txt).

## 3. Status yang berubah sejak inventaris

| Butir | Saat inventaris (Pre-VPS E, pagi) | Sekarang |
|---|---|---|
| MIG-E-01 lock Python VPS | OPEN: tanpa `requirements-low-storage-backup.txt` | Lock 44 paket diregenerasi (7A #134, di main); CI hosted `VPS Python lock (Windows)` **success** di `feb92ec` dan `6e33e47`. Review independen masih menunggu, S13 tetap ditahan sampai itu |
| Validasi jam V1b | ambang 0,1 s | 7C (#137, belum merged): seri jam fail-closed (urutan, sumber NTP, ≥24 jam, gap >600 s ke IQA) |
| B22 jam laptop | FAIL | FAIL tunak +0,129…+0,141 s (#138); stop-rule, diselesaikan di VPS |
| L8 / DC-IQA-01 | FAIL 15 Des | belum dijalankan; analisis log 15 Des tervalidasi silang (L8-ANL-01, laporan ini) |
| OAuth laptop | aktif | grant asli diperkirakan berakhir **17 Des ±22:08 WIB**. VPS tetap memakai grant baru, tidak menyalin token |
| A9 helper | tes gagal di Windows (A9-WIN-01) | diperbaiki di PR ini; tetap tidak dijalankan pada bukti asli |

## 4. Keputusan owner yang masih dibutuhkan (tidak berubah dari #131 §8)

1. Sewa/provision VPS (#118 §12). Belum ada izin pembelian.
2. SHA kandidat yang akan dipasang (`Candidate.Sha`). Harus memuat 7A; disarankan sesudah #137, #138 dan PR ini
   di-merge, lalu dipatok.
3. Sumber klien OAuth untuk VPS: (a), (b) atau (c) di OAUTH_GRANT_VPS §1.
4. Mandat transfer kelas M (dan apakah 29 berkas baru ikut), serta status 25 berkas kelas K.
5. Nasib instalasi MT5/EA lama di laptop (tetap T kecuali diputuskan lain).

## 5. Urutan di VPS (ringkas; izin per langkah)

1. Provision (runbook §1–5); `core.autocrlf=false`. Bandingkan hash lock dengan **hash blob LF** (CLD-E-01).
2. Python dari NuGet PSF terpatok; `pip install --require-hashes --no-deps` dari lock. Tidak ada `pip install` manual.
3. MT5 portable baru, login manual oleh owner; collector `Enabled=$false`.
4. Grant OAuth baru di VPS (V0c). Tidak ada `state.dpapi` atau `client.oauth.json` dari laptop.
5. Jam V1/V1b: seri ≥24 jam dengan reboot, offset <0,1 s (B22). Gagal → berhenti.
6. Sesudah B22 lolos dan #120 direview independen: preflight, lalu L8/DC-IQA-01 resmi dengan izin tertulis
   (0/30, deadline 150 ms tetap).
7. Transfer kelas M (opsional, mandat): verifikasi di tujuan dengan `-ExpectedManifestSha256` **tanpa** `-AllowExtra`.

## 6. Yang tidak dilakukan

Transfer, upload, salin rahasia, provisioning, pembelian, grant OAuth, perintah Drive, MT5, collector, L8,
perubahan jam, historical backtest, holdout, pilot, sinyal atau trading.
