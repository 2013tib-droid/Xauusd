# Engineering v1.26 — simulator Standard/Micro, persiapan backtest historis, penjaga kredensial, persiapan pilot

**Tanggal:** 9 Desember 2026. **Sesi:** Claude engineering (`016CYgn2eqLuQyMPWopGSegE`). **Cabang:**
`claude/xauusd-quantlab-engineering-2fbhe6`, basis `main` `d439f64` (PR #44).

Laporan ini dari sesi engineering. Pengujian Claude atas pekerjaan Claude sendiri **bukan** QA independen. Semua
angka simulator dan backtest di sini **sintetis**. Tidak ada eksekusi historis atas data owner, tidak ada optimasi,
pilot, sinyal, order, atau akses ke akun Google/broker owner.

## 1. Kondisi repository saat mulai (dicek lewat GitHub API)

| Item | Status |
|---|---|
| `main` | `d439f64` (merge PR #44, 09:28 UTC). Run `Situs & Uji` [48271088762](https://github.com/2013tib-droid/Xauusd/actions/runs/48271088762) **success**. |
| PR #41 (perbaikan F0 B1) | **Merged** 07:29 UTC (`ff38fa3`). |
| PR #42 (remediasi v1.25, perbaikan B16) | **Merged** 06:18 UTC (`43fdfc5`). |
| PR #43 (keputusan owner XM, agenda 9 Des) | **Merged** 09:28 UTC (`68d9377`). Spesifikasi GOLD.i# Ultra Low dilaporkan owner. |
| PR #44 (F1/F2 B1 diterima sebagai keterbatasan) | **Merged** 09:28 UTC. |
| PR #45 (B1 CLOSED WITH LIMITATIONS lewat D1) | **Open**, mergeable clean, CI hijau. Dokumentasi saja. |
| PR #46 (review independen F0 + review ulang B16) | **Open**. Verdict: F0 DITERIMA; B16 `02d3dc6` **DITERIMA**; sisa D-B16-1..3 (keputusan spesifikasi, bukan cacat kode). |
| PR #47 (lembar keputusan owner + D-SCOPE) | **Open**, CI hijau. Dokumentasi saja. |
| Ruleset *Protect main* | Aktif (PR wajib, `uji` wajib). Tidak diubah. |

Sesi ini **tidak** me-merge PR apa pun dan tidak mengubah isi PR #45–#47. Status B16 sebaiknya dibaca bersama PR #46:
sesudah PR #46 di-merge, B16 bisa dicatat DITERIMA dengan keputusan owner yang tersisa.

## 2. Simulator modal USD 100 — rekonsiliasi dan finalisasi

### 2.1 Temuan QA sebelumnya (tidak diulang)

| Sumber | Temuan | Status di `main` | Bukti |
|---|---|---|---|
| QA lintas-agen (19 probe gagal) | HIGH-1, MED-1..MED-5 | Diperbaiki (8 Des) | [Penyelesaian](XAUUSD_SMALLCAP_SIMULATOR_QA_RESOLUTION.md) |
| Review B16 | MED-A, MED-B, LOW-A/B/C, LOW-1b, LOW-2 | Diperbaiki `02d3dc6` (PR #42) | [Penyelesaian B16](XAUUSD_B16_FIX_COMPLETION.md), PR #46 |
| Review B16 | LOW-3 (financing di risiko rencana) | **OPEN**, keputusan tafsiran | — |
| Review B16 | D-B16-1 (agregasi lintas fold), D-B16-2 (pemetaan alasan 03C), D-B16-3 (urutan skip) | **Menunggu owner** | Lembar keputusan PR #47 |

Uji ulang di sesi ini (Python 3.13.18, NumPy 2.5.3, pandas 3.0.5; **bukan** pin CI 3.12): `scripts/b16_review` +
`scripts/smallcap_qa` + tes simulator = **323 passed, 3 failed**. Ketiganya probe yang sudah dinyatakan usang
(P4, karakterisasi MED-5, fuzz P1 sesudah LOW-2), sama dengan baseline v1.25. Tidak ada HIGH/MED simulator yang
terbuka. NaN/inf, margin (dinilai ulang di mark), stop-out, lot minimum, lot step, kontrak, spread, komisi dua sisi,
dan slippage sudah dikunci tes sebelumnya; tidak diubah.

Run sintetis `python -m xauusd.smallcap.run --synthetic --paths 2000`: 12 arm (0,5/1/2/3/5/7% × fixed/adaptive),
skip MIN_LOT 300/300/299/299/258/258/42/48/0/1/0/0 dari 300 peluang, sama dengan dokumen. Keluaran memuat
compounding, MaxDD MTM, losing streak, P(≤ 50%), P(ruin), P(> modal awal) dengan batas censoring, bootstrap blok
(Monte Carlo) dan 6 skenario stress. Angka probabilitas **tidak** dikutip: inputnya sintetis (win rate 60%, RR 1,5
dari generator), bukan pasar. Risiko 5–7% tetap skenario riset.

### 2.2 Yang baru (commit `17381e5`)

**Akun Standard dan Micro, termasuk GOLD dan GOLDmicro.** Simulator memang tidak mengenal jenis akun; keduanya
hanyalah `BrokerSpec`. Celah yang ditemukan ada di jalur bukti spec:

| # | Temuan | Dampak | Perbaikan |
|---|---|---|---|
| S-01 | Exporter hanya mencoba nama tetap (`GOLD`, `XAUUSD`, …). Owner melaporkan simbolnya `GOLD.i#`; Micro diperkirakan `GOLDmicro`. | Exporter gagal `SYMBOL_NOT_FOUND` di akun owner, atau mengekspor simbol yang salah. | Pencarian `symbols_get("*GOLD*"/"*XAU*")`, `--symbol` berulang, `--all` (satu berkas per simbol). |
| S-02 | Mata uang akun tidak diperiksa. | Akun cent (USC) akan dibaca sebagai USD: komisi/swap terminal 100× terlalu besar. | Kode cek `ACCOUNT_CURRENCY_NOT_USD:USC`, `PROFIT_CURRENCY_NOT_USD`. |
| S-03 | Model margin simulator (`lot × kontrak × harga ÷ leverage`) tidak pernah dicocokkan dengan terminal. | Bila XM memakai margin rate lain, stop-out/skip MARGIN salah diam-diam. | `MARGIN_MODEL_MISMATCH` (> 1%) dari `order_calc_margin`; `TICK_VALUE_MISMATCH`; data hilang = `*_UNCHECKED`, bukan lolos. |
| S-04 | Tidak ada tempat mencatat spec yang *dilaporkan* tanpa memalsukan status. | Angka owner (step 0,001, leverage 1:1000) bisa terlanjur dipakai seolah terverifikasi. | `configs/smallcap_profiles/`: profil "reported" (biaya `null`) dan template Micro (semua `null`). Keduanya ditolak `BrokerSpec.load`. |
| S-05 | Lot step 0,001 < lot minimum 0,01 belum diuji. | — | Tes tangan: 7% → 0,021 lot (step 0,01 → 0,02); 0,5% → skip MIN_LOT. |

**Kelayakan modal** `python -m xauusd.smallcap.kelayakan` (aritmetika spec, bukan backtest): profil Ultra Low yang
dilaporkan owner mereproduksi tabel amandemen 01 (SL 12 → USD 1.230 di 1%, SL 21 → USD 2.130; 7% → 175,71 /
304,29). **Di USD 100 tidak ada arm 0,5–7% yang memuat 0,01 lot GOLD.i# untuk SL 12–21 (TRADING_PLAN §3.2).**
Step 0,001 tidak menolong di bawah lot minimum. Profil Micro: TIDAK DAPAT DIHITUNG sampai ada export.

## 3. Persiapan backtest historis

| # | Temuan | Dampak | Perbaikan |
|---|---|---|---|
| H-01 | Tidak ada zona untuk konvensi broker "NY close" (jam NY + 7). `Europe/Athens` berganti DST di tanggal Eropa; `cekdata` sendiri mencatat ±4 minggu/tahun bergeser 1 jam. | Sekitar 8% bar 2020–2022 bergeser 1 jam: filter sesi WIB dan batas H4/H1 salah di minggu itu. | Zona semu `NY+7` di `load_csv`, kandidat `cekdata`, dan tampilan jam server. Di data tiruan MT5, `NY+7` = 0 minggu meleset, Athens = 4. Pilihan tetap milik owner (D-TZ). |
| H-02 | Baris yang dibuang loader (jam DST ambigu/tidak ada, stempel rusak, duplikat, OHLC non-angka) tidak tercatat. | Provenance tidak lengkap. | `load_csv(stats=…)`. |
| H-03 | Prosedur diagnostik hanya tiga perintah manual; hasil tidak bisa dibuktikan sama saat diulang. | Reproduksi bergantung pada catatan tangan. | `python -m xauusd.diagnostik` (lihat di bawah). |

`xauusd.diagnostik`:
- gate `cekdata`: verdict JANGAN LANJUT → status `DITOLAK_CEKDATA`, exit 1, tanpa hasil;
- **holdout protection keras**: `--until` sesudah 2023-01-01 ditolak (tidak ada flag bypass); data tanpa bar
  sebelum 2023 → `TIDAK ADA DATA DI JENDELA DEVELOPMENT`;
- satu run per strategi dengan parameter bawaan, skenario biaya `base` (= default `xauusd.run`) dan `biaya_stress`
  (spread ×1,5, komisi ×1,5, slippage 0,10 USD/oz). Biaya ikut gerbang RR §5, jadi stress bisa mengurangi jumlah
  trade, bukan hanya memperkecil P&L;
- ringkasan per tahun kalender: stabilitas deskriptif, **bukan** walk-forward optimasi;
- `manifest.json`: SHA-256 data, statistik loader, commit kode dan status lokal, versi Python/NumPy/pandas, verdict
  `cekdata`, jendela, asumsi (blackout berita **tidak** diterapkan, spread konstan), hasil, dan digest hasil;
- `--verify`: menjalankan ulang dan membandingkan digest; data yang diubah satu harga pun ditolak.

Walk-forward, OOS, holdout, embargo, dan registry beku untuk Phase 04 formal sudah ada di stack 03C
(`xauusd/research/`, protokol v2, [re-freeze](XAUUSD_PHASE04_PROTOCOL_REFREEZE.md)) dan tidak diubah. Tidak ada
lookahead baru: `tests/test_no_lookahead.py` dan `web/tests/no_lookahead.mjs` (4.308 pemeriksaan) lolos; paritas
web 9 kasus / 420 trade / 30.000 bar cocok, fixture tidak berubah (loader tidak dipakai fixture).

**Status kesiapan historis:** perangkat untuk backtest **diagnostik** atas export M15 2020–2022 siap di sisi kode.
Yang masih kurang sebelum menjalankannya: L1–L3 owner (revisi `cekdata`, zona, candle 29 Jan 2026). Phase 04 formal
tetap **BLOCKED**: H1 (tick berkualifikasi), H3 (kalender), H4/H9 (spec dan biaya qualified), H11 (izin tertulis).
Data 2020–2022 "tersedia" menurut owner, **belum qualified**.

## 4. Google Drive dan penyimpanan

| # | Temuan | Perbaikan |
|---|---|---|
| G-01 | Pemindai rahasia (`scan_drive_secrets.py`) hanya dijalankan workflow yang dipicu push ke cabang `codex/phase-02b-google-drive-oauth`. Check wajib `uji` tidak memindai kredensial sama sekali. | `scripts/check_secrets_tracked.py`: seluruh pohon yang dilacak, pola token Google dari pemindai lama (satu sumber) + kunci privat PEM + nama berkas kredensial umum. Isi tidak pernah dicetak. Dipasang di `uji`. Repo saat ini bersih. |
| G-02 | `.gitignore` belum mencakup worktree agen dan berkas kunci umum. | Ditambah `.claude/worktrees/`, `*.pem`, `*.p12`, `*.pfx`, `credentials*.json`, `service_account*.json`. |

Implementasi OAuth (`81fde6f`, PASS WITH LIMITATIONS; OA-IQA-02 diimplementasikan, OA-IQA-03 didokumentasikan) tidak
diubah. Tidak ada blocker engineering OAuth lain yang bisa diselesaikan dari cloud: sisanya native (DPAPI di laptop
owner, login Google, transfer uji). Prosedur verifikasi lokal Windows tetap [runbook OAuth](XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md),
diringkas sebagai L6 di [lembar tugas laptop](XAUUSD_OWNER_LAPTOP_TASKS_V126.md). Akun Google owner tidak diakses.
Izin penggunaan data dari broker (C3) tetap **NOT VERIFIED**.

## 5. Realtime collector (05C)

Dikerjakan paralel oleh sub-agen engineering di worktree terpisah (sesi yang sama, jadi **bukan** independen),
lalu di-cherry-pick sebagai commit `64fd905`. Laporan lengkap: [R5.3](PHASE_05C_R5_3_DENSITY_PILOT_PREP.md).

**Temuan rekonsiliasi (diverifikasi ulang di sesi ini): perbaikan R51-IQA-01/02/03 tidak ada di `main`.**
[QA konsolidasi](XAUUSD_CONSOLIDATED_RELEASE_READINESS_IQA.md) dan log menyebut ketiganya CLOSED. Penutupan itu
berlaku untuk cabang `origin/codex/coordinated-collector` (perbaikan `82f5177`, `9023a40`), yang bercabang dari
R5.1 `5acf8ec`, sejajar dengan R5.2, dan **bukan leluhur `main`** (`git merge-base --is-ancestor` gagal). Di `main`
tidak ada `CaptureAckFailed`, `pending_config`, atau `recover(..., deadline_ns)`. R51-IQA-01 direproduksi ulang
oleh tes xfail *strict* (`database is locked`, karantina tertinggal, tanpa FAULT). Status di log dikoreksi menjadi
**CLOSED di cabang codex, OPEN di `main`**. Penggabungan perbaikan itu ke atas R5.2 adalah pekerjaan engineering
berikutnya; sementara, runbook pilot menegakkan aturan satu writer dan satu checkout terpatok.

| Residual | Status di `main` | Siapa |
|---|---|---|
| R51-IQA-01/02/03 | **OPEN** (perbaikan di cabang codex belum digabung) | Engineering (integrasi), lalu IQA |
| DC-IQA-01 (timing recovery 150 ms) | OPEN/BLOCKED | Owner (Windows native) |
| Storage ~1,1 GiB/hari | Sebagian: R5.2 ≈ 0,30 GiB/hari pada 4 tick/s, masih ≈ 1,08 GiB/hari pada 20 tick/s (SINTETIS); belum ada retensi/rotasi | Densitas asli: owner (pilot); retensi: engineering |
| Drift jam asimetris, provider UTC tunggal | Ditangani R5.2 (sintetis) | Verifikasi W32Time/QPC: owner |
| Linux child containment | OPEN, prioritas rendah (bukan target pilot) | Engineering |
| Prosedur pemulihan karantina | OPEN (belum ada alat rebuild) | Engineering |

Yang baru:
- `python -m xauusd.realtime.market_data.tick_density --db <journal>`: alat **offline baca-saja** (SQLite
  `mode=ro`) untuk kepadatan tick aktual: tick/detik dan /menit (median, p95, p99, max) per jam UTC, celah
  terpanjang, byte per tick dan per poll, proyeksi 2 jam/24 jam, dan rekomendasi budget dari `recommend_limits`.
  Fail-closed (exit 1) untuk journal rusak/dikarantina, exit 3 untuk journal kosong. Keluaran tanpa harga, login,
  atau nama server. 25 tes + 1 xfail strict; 13/13 mutan manual mati.
- Bug kecil diperbaiki: `storage_limits.measured_bytes_per_poll` meninggalkan berkas `-wal`/`-shm` di folder pilot,
  sehingga pengukuran berikutnya membengkak 32 KiB. Kini lewat `open_readonly`, dikunci tes.
- `docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md`: prosedur pilot diagnostik dua jam (izin tertulis wajib dengan templat,
  akun DEMO, checkout terpatok, satu writer, tujuh kriteria abort, bukti yang boleh/tidak boleh dikirim). Flag CLI
  dicek terhadap `--help` yang sebenarnya; `mt5-batch` tidak punya flag durasi, jadi batas dua jam ditegakkan
  operator. Anggaran memakai baris terburuk sintetis 20 tick/s: budget 350 MiB, min-free 700 MiB.

Angka SINTETIS alat baru (profil random, 1.800 poll): 1 / 4 / 10 / 20 tick/s → 2.064 / 3.833 / 7.246 / 13.813
B/poll → proyeksi 166 / 308 / 583 / 1.111 MiB per 24 jam. Belum ada angka **DIUKUR DARI JOURNAL** pilot sungguhan.
**Pilot tetap NO-GO** sampai izin tertulis owner. Collector tidak mengirim order dan tidak menghasilkan sinyal.

## 6. Hasil pengujian

Lingkungan lokal: container Linux, Python 3.13.18, NumPy 2.5.3, pandas 3.0.5 (pin CI: Python 3.12, NumPy 2.5.5,
pandas 3.1.2), Node 22, dashboard `web/quantlab` dibangun.

| Perintah | Hasil |
|---|---|
| `python -m pytest tests/ --ignore=tests/realtime` | **1100 passed, 3 xfailed** (8 menit 37 detik) |
| `python -m pytest tests/realtime` | sub-agen, basis `d439f64` + R5.3: **617 passed, 4 failed, 5 skipped, 1 xfailed** (sebelum R5.3: 592 / 4 / 5 / 0). Keempat kegagalan identik di kedua run: `web/quantlab/dist` tidak dibangun di lingkungan sub-agen (baseline yang dikenal); di CI hosted dashboard dibangun. |
| Tes baru v1.26 (`test_diagnostik` 11, `test_smallcap_kelayakan` 8, `test_secret_guard` 9, `test_owner_mt5_export` +7, `test_smallcap` +3, `test_cekdata` +1) | semua lolos |
| `scripts/b16_review` + `scripts/smallcap_qa` + tes simulator | 323 passed, 3 failed (probe usang, baseline) |
| `node web/tests/parity.mjs` | cocok: 9 kasus, 420 trade, 30.000 bar |
| `node web/tests/no_lookahead.mjs` | 4.308 pemeriksaan, lolos |
| `python web/tests/make_fixture.py` | fixture tidak berubah |
| `python scripts/check_secrets_tracked.py` | `SECRET_TRACKED_OK` |
| `python -m pytest tests/realtime` (sesi ini, keadaan `17381e5`, dashboard dibangun) | **596 passed, 5 skipped, 0 failed** (14 menit 42 detik) |
| CI hosted, PR [#48](https://github.com/2013tib-droid/Xauusd/pull/48) di `7ad7f55` | `Situs & Uji` (check wajib `uji`, termasuk tes penuh, paritas, no-lookahead, fixture, dataset, kredensial) [48294151152](https://github.com/2013tib-droid/Xauusd/actions/runs/48294151152) **success**; `Main INT-CAL provenance` 48294150996 **success**; `Phase 02B INT-CAL` 48294151160 **success** |

## 7. Commit dan PR

| Commit | Isi |
|---|---|
| `17381e5` | Spec Standard/Micro (exporter, profil, kelayakan), `NY+7`, statistik loader, `xauusd.diagnostik`, penjaga kredensial di `uji`, dokumen `DATA.md` dan `SMALL_CAPITAL_SIMULATOR.md`. |
| `64fd905` | R5.3: `tick_density`, perbaikan `storage_limits` baca-saja, runbook pilot 2 jam, laporan R5.3 (cherry-pick dari `0aab2a4`, worktree sub-agen). |
| commit dokumentasi | Laporan ini, lembar tugas laptop, log master v1.26, `web/progres.html`. |

PR: [#48](https://github.com/2013tib-droid/Xauusd/pull/48), dibuka sesi ini, **tidak** di-merge. Merge = keputusan owner.

## 8. Blocker tersisa

| Blocker | Pemilik | Catatan |
|---|---|---|
| Revisi `cekdata` owner belum di GitHub (DATA-01) | Owner (L1) | v1.26 juga mengubah `cekdata.py`; penggabungan dikerjakan engineering. |
| Pilihan zona `NY+7` vs `Europe/Athens` (D-TZ) | Owner (L2) | Bukti dari tabel `cekdata` atas export asli. |
| Candle 29 Jan 2026 17:15 (DATA-02) | Owner (L3) | Tidak diubah atau dihapus tanpa bukti. |
| Spec Standard dan Micro terverifikasi + biaya (B17, C1, C2) | Owner (L4) | Spec GOLD.i# saat ini **dilaporkan**, bukan diekspor. Micro belum ada bukti. |
| Hak data broker (C3) | Owner | NOT VERIFIED; tidak diasumsikan. |
| D-B16-1..3, LOW-3, D-SCOPE, D-H1 | Owner | Lembar keputusan PR #47. |
| Merge PR #45, #46, #47, dan PR v1.26 | Owner | Sesi ini tidak me-merge. |
| Tick berkualifikasi, kalender point-in-time, izin Phase 04 | Owner, lalu IQA | Phase 04 tetap BLOCKED. |
| OAuth native, backup independen | Owner (L6) | Backup tetap NOT ESTABLISHED. |
| Pilot 2 jam | Owner (izin tertulis) | Lihat §5. |

## 9. Handoff untuk QA independen

Objek: commit `17381e5` (dan commit realtime/dokumentasi di cabang yang sama). Yang perlu diuji, tanpa membaca tes
penulis lebih dulu:

1. **Exporter** (`tools/owner/export_mt5_symbol_spec.py`): dengan MT5 palsu, simbol bersufiks ditemukan; `--symbol`
   yang tidak ada gagal tertutup; cek USC, margin, tick value memberi kode yang benar dan tidak pernah "lolos" saat
   datanya hilang; tidak ada identitas akun di keluaran; tidak ada panggilan order (AST).
2. **Kelayakan** (`xauusd/smallcap/kelayakan.py`): oracle tangan untuk lot (floor ke step), modal minimum, anak tangga,
   margin; field `null` tidak pernah diisi; komisi masuk risiko per lot.
3. **`NY+7`** (`xauusd/data.py`): konversi di kedua pergantian DST AS 2020–2022, jam ambigu/tidak ada menjadi NaT dan
   terhitung; `utc_to_server` kebalikan `server_to_utc`; tidak ada efek pada zona IANA biasa.
4. **Diagnostik** (`xauusd/diagnostik.py`): coba buka holdout lewat `--until`, `--since`, data yang berakhir sesudah
   2023, atau manifest yang diedit; pastikan gate `cekdata` STOP tidak bisa dilewati; digest stabil lintas run dan
   berubah bila data atau hasil berubah.
5. **Penjaga kredensial**: variasi nama/isi yang lolos (mis. token di berkas biner, path dengan huruf besar).
6. Realtime: alat kepadatan tick dan runbook pilot (lihat §5).

## 10. Verdict

| Area | Status |
|---|---|
| Simulator USD 100 | Engineering lengkap untuk mekanika; HIGH/MED tertutup; B16 menunggu merge PR #46 + D-B16-1..3. **NOT READY** untuk input non-sintetis (spec belum qualified). |
| Backtest diagnostik 2020–2022 | **Siap di kode**; menunggu L1–L3 owner. Bukan Phase 04. |
| Phase 04 / validasi historis | **BLOCKED / NOT AUTHORIZED**. Tidak ada historical validation PASS. |
| Data historis | Tersedia menurut owner; **NOT QUALIFIED**. |
| Spec broker | Standard: dilaporkan, NOT VERIFIED. Micro: NOT VERIFIED. |
| Realtime pilot | NO-GO sampai izin tertulis owner. |
| Profitabilitas | **UNKNOWN**. Target win rate > 60% dan expectancy positif belum diuji pada data qualified. |
| Paper/live trading | NO-GO. |
