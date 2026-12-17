# Final Laptop Delivery Sprint · 17 Desember 2026 (log v1.91)

Laptop owner (Windows 11, Python 3.12.10 dan 3.13.2, Node 22.23.4, Windows PowerShell 5.1). Basis main
`44bd443` (#136). Branch `claude/final-laptop-delivery-20261217`, ditumpuk di atas PR terbuka #137 dan #138.

Lingkup sesuai arahan: lima butir delivery. Tidak ada audit baru, tidak mengulang pekerjaan yang sudah selesai,
tidak membuka holdout, tidak ada historical backtest, L8, pilot, Drive, MT5 atau trading.

## 0. Rekonsiliasi #137–#138

Kedua PR terbuka ke main dan sama-sama memakai **v1.89**, sehingga bentrok di Master Log, matriks blocker dan
`web/progres.html`.

- #137 (Progres 7C, dibuat 07:04Z) tetap **v1.89**. Baris tabel versi 1.89 yang belum ada ditambahkan.
- #138 (Progres 7 final, dibuat 07:21Z) dinomori ulang menjadi **v1.90** di log, matriks, `progres.html` dan
  judul laporannya. Isi tidak diubah.
- Catatan #138 bahwa "#136 belum di main" sudah usang: #136 di-merge 07:22Z (`44bd443`). Hitungan kandidat
  14/17 dan 15/22 dari #136 kini ada di main.
- Branch ini memuat kedua head (`6e33e47`, `4ab601f`) lewat merge commit. Bila PR ini di-merge, #137 dan #138
  ikut masuk. Keduanya dapat ditutup sesudahnya, atau di-merge lebih dulu (dengan urutan #137 → #138) tanpa
  konflik baru terhadap branch ini.

## 1. Ringkasan

| # | Butir | Hasil |
|---|---|---|
| 1 | A9-WIN-01 + regresi Windows | **Diperbaiki.** Penyebab: di CPython 3.12 Windows, `lstat()` mengisi `st_ctime` dengan waktu pembuatan, `fstat()` dengan waktu perubahan. Sidik jari kini memakai `st_birthtime_ns` di Windows. Tes helper 6 passed / 1 skipped (symlink) pada 3.12.10 dan 3.13.2; kode lama gagal 3 tes. Regresi Windows: §2 |
| 2 | Validasi L8-ANL-01 (log UTF-16 15 Des, tanpa L8) | **PASS.** Hitungan independen PS 5.1 = keluaran analisis: 44/44 log UTF-16 LE, run 34/5/5, recovery n 2555/284/356, 17 `SDK_TIMEOUT` dengan fase dan urutan sama; 6/6 DC-IQA-01 = ADMISSION. Analisis ulang identik dengan bukti #138 |
| 3 | Handoff VPS | **Disiapkan** dari inventaris Pre-VPS E: [HANDOFF_VPS](final_laptop_20261217/HANDOFF_VPS.md). Manifest 280/280 + 1/1 masih utuh (read-only). 29 berkas baru siang ini belum diklasifikasi. Tanpa transfer |
| 4 | Gladi sintetis integrasi Paket F–J di Windows | **PASS 4/4** (`tests/realtime/test_gladi_integrasi_fj.py`). Temuan **FJ-INT-01** (INFO): G hanya menerima provider `MOCK_V1`, sedangkan fixture writer 05A memakai `TEST_FIXTURE` |
| 5 | Dashboard riset Paket J dengan fixture sintetis | **PASS 11/11** (Node). Laporan Paket C asli: 432 baris, 10 kandidat sama dengan Paket F. Alur UI diuji lewat DOM tiruan; 4/4 mutasi viewer tertangkap. Temuan **FJ-J-01** (LOW): tes J tidak dijalankan di CI |

Tidak ada blocker gate yang tertutup. B22 FAIL, L8 belum dijalankan, B8/B13 PIA, B7 NOT ESTABLISHED,
**NO-GO**. Hitungan kandidat tetap 14/17 (Fase 6) dan 15/22 (Progres 7).

## 2. A9-WIN-01

Reproduksi pada worktree ini (3.12.10): `2 failed, 2 passed, 1 skipped`, sama dengan bukti #138. Probe
`lstat` vs `fstat` menunjukkan bahwa hanya `st_ctime_ns` yang berbeda. Sesudah berkas ditulis ulang, `lstat`
tetap melaporkan waktu pembuatan, sedangkan `fstat` melaporkan waktu perubahan. `st_birthtime_ns`,
`st_ino` dan `st_dev` konsisten di kedua jalur.

Perbaikan di `tools/owner/collect_drive_a9_evidence.py`: elemen ketiga sidik jari menjadi `st_birthtime_ns`
di Windows dan tetap `st_ctime_ns` di POSIX. Penjaga perubahan tetap memakai `st_dev`, `st_ino`, `st_size`
dan `st_mtime_ns`. Dua tes baru:

- `test_overwritten_fixture_still_matches`: menulis ulang isi yang sama tidak lagi memicu `FILE_CHANGED`.
  Pada kode lama tes ini gagal.
- `test_change_between_plan_and_hash_refused`: penulisan sesudah perencanaan tetap ditolak `FILE_CHANGED`.
  Ini membuktikan perbaikan tidak melemahkan penjaga.

| Interpreter | Kode lama | Sesudah perbaikan |
|---|---|---|
| CPython 3.12.10 | 3 failed, 3 passed, 1 skipped | **6 passed, 1 skipped** |
| CPython 3.13.2 | — | **6 passed, 1 skipped** |

Skip = `test_refuse_before_hash[link]`, karena host tidak mengizinkan symlink tanpa Developer Mode. Helper
**tidak** dijalankan pada bukti A9 asli dan tidak diperlukan (A9 diterima di v1.88). Perubahan ini perlu review
independen.

**Regresi Windows** (`tests/` + `tools/owner/tests`, venv 3.12.10 `wnat-060ab84`, `--continue-on-collection-errors`):
**2415 passed, 5 failed, 16 skipped, 3 xfailed, 8 error koleksi** (61 menit).

- 8 error koleksi: `ModuleNotFoundError: fcntl`. Modul khusus POSIX, bukan target Windows.
- 5 failed, semuanya **sudah ada sebelumnya**. Kelima tes yang sama gagal identik pada worktree bersih main
  `44bd443` (5 failed, 7 passed). Empat di antaranya karena `web/quantlab/dist` tidak ada (keluaran build yang
  di-`.gitignore`). Satu karena `PermissionError` saat membuka direktori `tzdata/zoneinfo/America` sebagai
  berkas, perilaku Windows di `test_iqa_adapters.py::test_receipt_validation[kwargs6]`.
- Tidak ada regresi dari perubahan PR ini. Bukti: [regresi_windows_ringkas.txt](final_laptop_20261217/regresi_windows_ringkas.txt).

## 3. L8-ANL-01

Tidak ada run L8. Sumber: 44 log `*> $log` 15 Des di `%USERPROFILE%\xauusd_evidence\l8_20261215-215548-883ebb`.
Integritas folder: `SHA256SUMS.txt` 92/92 cocok.

| Pemeriksaan | Metode A: PowerShell 5.1 (independen) | Metode B: `analisis_l8_log.py` (#138) |
|---|---|---|
| Encoding | BOM `FF FE` 44/44 | dideteksi `read_log()` |
| Run idle / L1 / L2 | 34 / 5 / 5 | 34 / 5 / 5 |
| Recovery OK (`sdk_latency recovery=True`) | 2555 / 284 / 356 | n = 2555 / 284 / 356 |
| `SDK_TIMEOUT` recovery | 17, fase berurutan sama | 17 |

Analisis ulang dengan kode #138 identik baris demi baris dengan `reports/progres7_final_20261217/l8_analisis_15des.txt`
(kecuali baris path). `tests/test_analisis_l8_log.py` 5 passed di Windows. Kesimpulan diagnostik tidak berubah:
6/6 timeout DC-IQA-01 = ADMISSION menghabiskan slack. Ini data diagnostik, bukan bukti perbaikan #120.
Bukti: [l8anl_validasi_silang.txt](final_laptop_20261217/l8anl_validasi_silang.txt).

## 4. Gladi integrasi Paket F–J (Windows)

Tes unit F–J (#125–#129) sudah ada dan ikut regresi §2. Gladi ini menguji **sambungan** antarpaket yang
belum pernah diuji di Windows:

| Tes | Sambungan | Hasil |
|---|---|---|
| `test_g_receives_real_mock_api_v2_row_once_and_never_orders` | API v2 asli (journal SQLite + writer timing, adapter `WatermarkedMockAdapter` `MOCK_V1`) → G `envelope_from_latest` → `MockReceiptConsumer`: RECEIVED_MOCK, DUPLICATE, EXPIRED, IDENTITY_MISMATCH; baris yang sama dengan provider `TEST_FIXTURE` ditolak; sesudah 5 s baris EXPIRED ditolak; `order_created` selalu False | PASS |
| `test_i_ladder_matches_r3_cells_and_is_deterministic` | tangga modal I = sel R3 Paket C/J; laporan smoke deterministik, BLOCKED, tanpa pemilihan modal | PASS |
| `test_f_inventory_matches_paket_c_candidates_seen_by_j` | 10 kandidat taksonomi F = `candidate_ids` R2 Paket C yang dibaca J | PASS |
| `test_r3_cells_in_paket_c_follow_i_ladder_and_stay_blocked` | sel R3 urut sesuai tangga I, 11/11 sel BLOCKED | PASS |

H (checkpoint/resume) sudah diuji ujung-ke-ujung oleh `tests/test_synthetic_checkpoint_registry.py`, jadi
tidak diduplikasi di gladi.

Tes yang membutuhkan laporan Paket C membaca `PAKET_C_JSON` dan dilewati bila variabel itu kosong (CI).
Laporan dibuat di worktree ini dengan `python -m xauusd.riset.paket_c` (705.904 byte, SHA-256
`ee9e97a40ad0f14d6e827c83a0884d3916db1c9fcf149d0eee3e4b2805fd176`, ±2,5 menit). Berkasnya tidak di-commit.

**FJ-INT-01 (INFO).** Percobaan pertama memakai fixture writer 05A apa adanya dan G menolak baris ELIGIBLE.
Penyebabnya, fixture 05A sengaja mengganti provider menjadi `TEST_FIXTURE`, sedangkan G hanya menerima
`MOCK_V1`. Ini penjaga yang bekerja, bukan cacat. Konsekuensinya, uji unit G (baris buatan tangan) belum pernah
membuktikan sambungan ke API v2. Gladi ini menutup celah itu dengan adapter mock asli. Fixture gladi lambat di
laptop (pemanasan writer ±5 menit; satu fixture saja agar CI tidak bertambah dua kali lipat).

## 5. Dashboard Paket J

`tests/research-readiness-ui.test.mjs` (baru) + `tests/research-readiness.test.mjs` (lama): **11/11 pass**.

- Laporan Paket C asli: `parseReport` 432 baris, kandidat sama dengan Paket F, statistik tersensor/tidak
  terevaluasi bernilai null.
- Alur UI lewat DOM tiruan: 12 baris per pilihan (6 risiko × fixed/adaptive), filter modal → profil → biaya,
  "—" untuk tersensor, penolakan klaim READY/label historis/JSON rusak/>4 MiB dengan hasil lama dibersihkan,
  dan pemilihan dua berkas cepat (hanya yang terakhir tampil).
- Uji mutasi (dipulihkan): batas 4→8 MiB, hapus penjaga revisi, hapus label CENSORED, "—"→"0". **4/4
  tertangkap.**

DOM tiruan bukan peramban. CSP dan tata letak tidak diuji.

**FJ-J-01 (LOW).** Tidak ada workflow CI yang menjalankan `tests/research-readiness*.test.mjs`. Usul: tambah
`node --test tests/research-readiness*.test.mjs` ke job web yang ada. Tidak diubah di PR ini.

## 6. Bukti

Folder [`final_laptop_20261217/`](final_laptop_20261217/) (`.gitattributes` `* -text`, `SHA256SUMS.txt`):
`HANDOFF_VPS.md`, `handoff_manifest_ringkas.txt`, `l8anl_validasi_silang.txt`, `dashboard_j_node.txt`,
`gladi_fj_pytest.txt`, `a9_windows_pytest.txt`, `regresi_windows_ringkas.txt`.

## 7. Langkah berikutnya

1. Review independen: perbaikan A9-WIN-01, L8-ANL-01 (#138), validasi V1b (#137), gladi F–J dan tes UI J.
2. Merge #137 → #138 → PR ini (atau PR ini saja), lalu patok SHA kandidat VPS.
3. Keputusan owner di [HANDOFF_VPS §4](final_laptop_20261217/HANDOFF_VPS.md#4-keputusan-owner-yang-masih-dibutuhkan-tidak-berubah-dari-131-8),
   lalu provisioning VPS, B22 V1b, review #120, dan L8 resmi berizin.

## 8. Yang tidak dilakukan

L8, A/B DC-IQA, Drive/OAuth, MT5, collector, transfer atau upload, perubahan jam, historical backtest, holdout,
ekspor data, pilot, sinyal actionable, trading, perubahan gate atau ambang, dan audit baru.
