# Pre-VPS Sprint Paket A · Historical Data Readiness · 16 Desember 2026

Branch `sprint/pre-vps-a-data` dari `origin/main` `69041868083d07ba46e237ccd8ad33a49ebe77fa`, sama
dengan baseline koordinasi. Bahan yang dibaca: Master Log v1.81 §2,
[kesiapan progres 9](native_delivery_20261215/KESIAPAN_PROGRES_9_DATA.md) (HIST-EXP-01) dan
[laporan D #117](https://github.com/2013tib-droid/Xauusd/blob/679b8535b7e76a90b9b9475fa6a6787478959a15/reports/DELIVERY_D_RESEARCH_20261216.md)
pada head `679b853`.

Master Log, `web/progres.html` dan matriks blocker **tidak diubah**. Keduanya menjadi tanggung jawab Paket D.

Selama sprint, holdout tidak diakses, data nyata tidak diunduh, dan backtest historis tidak
dijalankan. Ambang dan gate juga tidak berubah. Semua pengujian memakai data sintetis.

## 1. Yang sudah selesai dan tidak dibangun ulang

| Komponen | Lokasi | Status |
|---|---|---|
| Integritas M1, agregasi M1→M5/M15 berstatus LENGKAP/PARSIAL/TERPOTONG, konversi zona tanpa tebakan | `xauusd/kualifikasi/bar.py`, `waktu.py` (main, v1.60) | Dipakai ulang tanpa perubahan |
| Pemisahan fisik development/validasi, penolakan holdout | `xauusd/kualifikasi/pisah.py` (main) | Dipakai ulang (`PARTISI`, `_git_sha`) |
| Akuisisi MT5 tahap Dev `[2020-01-01, 2023-01-01)`, mandat dan provenance, validasi batch sebelum CSV, resume dan checkpoint, `acquisition_summary.json` | `scripts/mt5_history_export.py` di **PR #117** (masih open, berbasis `963f084`) | Tidak disentuh. Enam berkas jalur akuisisi dipatok blob di CI low-storage |
| `normalisasi_dev` in-memory beserta pembandingan M15 | `xauusd/riset/normalisasi.py` di **PR #117** | Tidak diduplikasi. Fungsi ini memeriksa satu jendela di memori tanpa I/O berkas |
| Pipeline provider (`xauusd/data_pipeline`) | main (#55) | Tidak dipakai di sini. Adaptor MT5-nya membaca format CSV lain dan tidak mengunci partisi development |

## 2. Celah yang ditutup

Sebelum sprint ini belum ada jalur berkas yang mengubah M1 development, baik dari ekspor terminal
maupun akuisisi Dev #117, menjadi **berkas M5/M15**. Jalur itu juga harus punya manifest, resume
dan batas holdout di kode. Langkah 4 prosedur kualifikasi (kesiapan 9 §6) dan item `M5` di
`configs/historical_readiness.json` bergantung pada jalur ini.

Berkas baru:

- `xauusd/kualifikasi/ekspor_dev.py`. Ada dua adaptor, yaitu `mt5-tab` untuk ekspor terminal TAB
  UTF-8/UTF-16 dan `mt5-sdk` untuk direktori akuisisi Dev #117.
- Subperintah `ekspor-dev` dan `verifikasi-dev` di `python -m xauusd.kualifikasi`.
- `tests/test_kualifikasi_ekspor_dev.py` (49 tes, satu di-skip sampai #117 di-merge).
- [Runbook owner](PREVPS_A_RUNBOOK_EKSPOR_DEV_M5M15.md) berisi perintah PowerShell native.

### Pemetaan permintaan sprint

| # | Permintaan | Implementasi |
|---|---|---|
| 3 | Pemisahan holdout | Jendela dikunci ke `PARTISI["development"]`. Pemindaian stempel penuh dilakukan **sebelum** direktori keluaran dibuat. Satu stempel < 2020 atau ≥ 2023 menolak berkas, dan harga di luar jendela tidak di-parse. Nama `XAUUSD_M15.csv`, holdout, sealed, mixed dan validation ditolak sebelum dibuka. Untuk SDK, jendela plan, setiap chunk dan setiap baris diperiksa |
| 3 | Manifest SHA-256 | SHA per CSV bulanan, `identitas.json` (SHA alat, masukan, zona, provenance dan penutupan), `MANIFEST.json` yang ditulis terakhir, serta `SHA256SUMS`. `verifikasi-dev` menghitung ulang semuanya |
| 3 | Provenance | `mandat_id`, `hak_simpan_ref` dan `bukti_zona` wajib diisi tanpa placeholder. Pengikatan opsional `--sha256-masukan` ke SHA keputusan D-TZ. Untuk SDK, plan SHA, provenance plan dan summary harus identik, dan outcome serta status chunk dicatat. `qualified` selalu false |
| 3 | Timezone | `--zona` tanpa nilai bawaan. Jam DST ambigu atau tidak ada dibuang dan dihitung. Untuk SDK, offset diambil dari `clock_for` bukti plan per chunk, dan chunk tanpa bukti ditolak |
| 3 | Coverage | Per bulan dan total: menit diharapkan, menit hilang, rasio, jumlah status M5/M15, dan bar di luar sesi |
| 3 | Deduplikasi | Duplikat identik dibuang dan dihitung. Duplikat bertentangan dan urutan mundur menolak berkas. Jumlah bar terproses dicocokkan dengan hasil pemindaian |
| 3 | Validasi gap | `periksa_m1` per bulan memberi daftar gap (awal dan menit). Gap tidak diisi dan bucket kosong tidak diterbitkan. `--penutupan` hanya menerima penutupan yang punya bukti |
| 4 | Resume | Satu checkpoint atomik per bulan. `--lanjut` mensyaratkan `identitas_sha256` yang sama dan memverifikasi ulang SHA bulan yang sudah selesai. Berkas `.part` sisa dibersihkan. Masukan di-hash ulang di akhir, dan jika berubah manifest tidak terbit |
| 4 | Storage rendah | Tidak ada salinan M1 dan hanya satu bulan berada di memori. Admisi ruang (35% masukan + cadangan) dilakukan sebelum menulis |
| 5 | Perintah native | [Runbook](PREVPS_A_RUNBOOK_EKSPOR_DEV_M5M15.md) jalur A (M1 a5d935ee…, Athens, SHA terikat), jalur B (SDK), resume, verifikasi `Get-FileHash`, dan exit 0/2/3 |

## 3. Hasil pengujian (sintetis)

| Suite | Hasil |
|---|---|
| `tests/test_kualifikasi_ekspor_dev.py` di branch ini | **48 lulus, 1 skip**. Tes integrasi #117 aktif otomatis setelah merge |
| Modul + tes ini di atas head #117 `679b853` (worktree sementara, tidak di-commit), bersama `tests/test_delivery_d.py` | **60 lulus**. Tes integrasi menjalankan `acquire()` Dev asli dengan runner sintetis lalu menurunkan 6 chunk → 360 M1 → 24 M15 LENGKAP. Offset +120 menit terpetakan ke UTC |
| `tests/test_kualifikasi_*.py` (bar, pisah, kesiapan, ekspor_dev) | 91 lulus |
| `python3 -m pytest -q tests/` penuh | 2507 lulus, 4 gagal karena lingkungan (sama di baseline), lihat §3a |
| Kinerja sintetis 3 tahun (1.080.480 M1, 132 MB UTF-16) | 24,5 detik, RSS 133 MiB, keluaran 19 MB, `SELESAI_TANPA_TEMUAN` |

Skenario yang dikunci tes:

- Satu baris di 2019, 2023, 2025 atau 2026-11-30 menolak berkas tanpa artefak, termasuk di M15 referensi dan chunk SDK.
- Lima pola nama tersegel ditolak.
- Jendela di luar development, jendela tidak sejajar bulan, dan offset non-UTC ditolak.
- Placeholder provenance ditolak.
- Duplikat identik dihitung, sedangkan duplikat bertentangan atau urutan mundur ditolak.
- OHLC rusak ditolak.
- Gap 7 menit dilaporkan dan tidak diisi, dengan exit 3.
- Athens dan DST ambigu dihitung.
- Admisi storage diuji.
- Crash di bulan kedua lalu `--lanjut` menghasilkan bulan yang identik dengan run bersih. Mandat berubah dan berkas checkpoint yang diubah ditolak.
- Masukan berubah saat ekspor membuat manifest tidak terbit.
- Pembandingan M15 menemukan satu selisih.
- Masukan ASCII dan UTF-16 menghasilkan keluaran identik.
- Pengikatan SHA D-TZ diuji.
- SDK menolak SHA raw, outcome gagal, `CLOCK_UNVERIFIED`, bukti jam yang hilang, jendela melewati 2023, stage Full dan plan yang diubah.

### 3a. Suite penuh

Linux, Python 3.13.18, revisi kerja sama dengan commit `d758fc3` minus penyesuaian laporan:
`python3 -m pytest -q tests/` → **2507 lulus, 4 gagal, 9 skip, 4 xfail** (15 menit 20 detik).

Keempat kegagalan juga terjadi pada baseline `6904186` tanpa perubahan sprint ini:
`tests/realtime/test_phase_05c_market_data.py::test_dashboard_api_opt_in_and_execution_isolation`
[SYNTHETIC, DEMO LIVE, LIVE] dan
`tests/realtime/test_phase_05c_r_independent_qa.py::test_batch_db_cannot_feed_dashboard_or_execution_api`.
Penyebabnya lingkungan: `web/quantlab/dist` tidak di-build di container (`RuntimeError: Directory ...
does not exist`). Workflow CI membangun direktori itu lebih dulu. Tidak ada perubahan di `xauusd/realtime`
atau `web/`.

## 4. Temuan

**PVA-01 (MEDIUM, owner + kustodian).** Di #117, akuisisi Dev baru `COMPLETE` jika
`evidence.coverage` memuat row_count dan SHA independen per chunk. Bukti seperti itu belum
dihasilkan siapa pun, jadi akuisisi Dev nyata akan berakhir `EVIDENCE_REQUIRED`
(`STABLE_COVERAGE_UNKNOWN`). Pipeline ini tetap menurunkannya untuk diagnosis, dengan
`cakupan_akuisisi_terverifikasi=false` dan status yang **tidak pernah** "tanpa temuan".
Status chunk lain di luar daftar terima tetap ditolak. Owner dan kustodian perlu menentukan sumber
bukti cakupan sebelum data SDK dapat diajukan untuk kualifikasi.

**PVA-02 (INFO).** Data riil hampir pasti menghasilkan exit 3 karena libur pasar belum ada di
daftar penutupan berbukti (B3 NOT_QUALIFIED). Ini bukan kegagalan alat.

## 5. Blocker yang tersisa (tidak berubah oleh sprint ini)

1. Review independen PR ini dan PR #117. Adaptor `mt5-sdk` memakai format #117 yang belum di-merge.
2. Mandat tertulis owner untuk menjalankan `ekspor-dev` pada `XAUUSD_M1_2020_2022.csv`
   (kesiapan 9 §7 butir 5).
3. D-TZ M15 `335d2db9…` (B18-M15 PENDING). Pembandingan M15 menunggu keputusan ini.
4. Keputusan M5: turunan M1 (alat ini) atau ekspor langsung.
5. B18-M1 masih REPORTED (reproduksi independen bukti FOMC/NFP), sehingga keluaran M5/M15 tetap
   NOT_QUALIFIED. B2, B3, PROV, XSRC, L5 dan B5 tidak berubah.
6. Data 0/16 VERIFIED, matriks 0/11 READY, NO-GO.

## 6. Untuk Paket D (pencatatan)

Usulan baris log: "Pre-VPS A: pipeline `ekspor-dev` M1→M5/M15 development-only (manifest SHA-256,
resume, admisi storage, batas holdout di kode), 48+1 skip sintetis, integrasi #117 60 lulus di
worktree. Temuan PVA-01. Status gate tidak berubah."
