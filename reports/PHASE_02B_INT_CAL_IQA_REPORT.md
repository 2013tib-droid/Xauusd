# Phase 02B-INT-CAL · Independent QA

**SIGN-OFF: DITERIMA BERSYARAT untuk riset sintetis dalam research quarantine. MERGE KE `main`: DIBLOKIR sampai IQA-F01 diperbaiki.**

**HISTORICAL PROVIDER: NO QUALIFIED PROVIDER. HISTORICAL DATASET: NOT VERIFIED. PRODUCTION CALENDAR: NOT VERIFIED. STRATEGY PROFITABILITY: NOT VERIFIED. PHASE 04: BLOCKED. PRODUCTION TRADING: NOT AUTHORIZED.**

| Referensi | Nilai |
|---|---|
| Kandidat yang diaudit | `e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9` (`codex/phase-02b-int-cal`, sama dengan ref remote saat audit) |
| Baseline INT | `3cc61372ad2097982098efc49cc8e47183faa08c` (parent langsung kandidat; parent `9fa72ee…`, grandparent `4350230…` cocok dengan handoff) |
| Referensi engine | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` (leluhur baseline dan kandidat) |
| Hosted CI yang dikutip | [`47524119855`](https://github.com/2013tib-droid/Xauusd/actions/runs/47524119855) `Phase 02B INT-CAL`, push, **success** (223 passed; paritas 9/420/30000) |
| Hosted CI lain pada SHA yang sama | [`47524712298`](https://github.com/2013tib-droid/Xauusd/actions/runs/47524712298) `Situs & Uji` (`pages.yml`), pull_request PR #11, **failure** — lihat IQA-F01 |
| Cabang QA | `claude/phase-02b-int-cal-iqa-0md32w` (nama yang diminta `claude/phase-02b-int-cal-iqa`; sufiks ditetapkan oleh sesi) |

Audit ini membaca keenam laporan INT-CAL, lalu menguji implementasi lewat entry point publiknya, bukan lewat tes kandidat. Seluruh data sintetis. Tidak ada data broker, tidak ada optimasi strategi, tidak ada klaim profitabilitas. Tidak ada berkas engine, strategi, web, atau tes yang sudah ada yang diubah.

## 1. Provenance dan ruang lingkup

Bukti mentah: [`provenance.txt`](../qa/phase02b_int_cal_iqa/evidence/provenance.txt).

| Pemeriksaan | Hasil |
|---|---|
| SHA kandidat = ref remote `codex/phase-02b-int-cal` | Ya |
| Baseline leluhur kandidat; jumlah commit `B..C` | Ya; 1 commit, 0 merge |
| Selisih `B..C` | Tepat 13 berkas, semuanya `A` (1.190 penambahan, 0 penghapusan). SHA-256 `git diff --binary`: `7d7fa046…60be` |
| Kepemilikan berkas | `tools/phase02b_int_cal/` (3), `schemas/phase02b_int_cal/` (1), `tests/phase02b_int_cal/` (2), `reports/PHASE_02B_INT_CAL_*` (6), `.github/workflows/phase02b-int-cal.yml` (1) — sesuai otorisasi |
| `git diff E C -- xauusd ':!xauusd/data_pipeline' web tests/test_engine.py` | Kosong: engine, strategi, web, dan tes engine identik dengan referensi |
| Gate yang sudah ada (`pages.yml`, `scripts/`, `tools/phase02b_int/`, `xauusd/`, `web/`, tes lama, `requirements-data.txt`, `docs/`, `CLAUDE.md`) | Tidak berubah `B..C` |
| Konflik dengan `main` saat ini (`18f7510`) | Merge bersih, tanpa konflik |
| Workflow pada SHA kandidat | Dua run. Yang dikutip hijau; `Situs & Uji` **merah** |

## 2. Reproduksi regresi

Lingkungan audit: Python 3.12.3 (venv baru, paket persis `requirements-data.txt`: numpy 2.5.5, pandas 3.1.2, pytest 9.2.0, tzdata 2026.6), Node 22.23.5. Kandidat: Python 3.12.14 / Node 24.22.3 lokal; CI: CPython 3.12.16 / Node 22.

| Klaim kandidat | Hasil IQA | Status |
|---|---|---|
| 223 tes Python | `223 passed` | Tereproduksi |
| 32 tes INT-CAL | `32 passed` | Tereproduksi |
| 191 tes non-INT-CAL | `191 passed` | Tereproduksi |
| Paritas dasar 9 kasus / 420 trade / 30.000 bar (+48 manual, 14 invalid config, 2 annualisasi, 4 presisi) | Persis sama | Tereproduksi |
| `check_dataset_commit.py` lolos | exit 0 | Tereproduksi |
| Hash fixture (sumber M1, sumber kalender, evidence, TZif, M1 ternormalisasi, CSV engine) | Keenam hash identik | Tereproduksi |
| Hash audit `b1566502…2c43` | `fb2a95ca…0408` | Berbeda — sesuai klaim kandidat sendiri: versi dataset INT memuat versi patch Python (3.12.3 vs 3.12.14) |
| "Hosted CI hijau" | Hanya benar untuk workflow khusus INT-CAL. Gate repo `Situs & Uji` gagal pada SHA yang sama | **Tidak lengkap** (IQA-F01, F02) |

Kegagalan `Situs & Uji` direproduksi lokal ([`ci_simulation.txt`](../qa/phase02b_int_cal_iqa/evidence/ci_simulation.txt)): checkout kedalaman 1 → `1 failed, 222 passed`; kandidat di-merge ke `main` saat ini → `1 failed, 366 passed`, keduanya pada `test_protected_baseline`. Paritas pada pohon hasil merge tetap hijau.

## 3. Pengujian adversarial independen

Paket [`qa/phase02b_int_cal_iqa/`](../qa/phase02b_int_cal_iqa/README.md): **234 tes orisinal, semuanya lolos** pada kandidat. Fixture, encoding JSON evidence, harness replay Python, dan runner JavaScript ditulis ulang; tidak ada yang diimpor dari tes kandidat.

| Berkas | Tes | Cakupan utama |
|---|---|---|
| `test_iqa_calendar_evidence.py` | 73 | Status palsu (6 varian), mode non-riset, pin hash salah/huruf besar/kosong/milik dokumen lain, re-encoding, hash tertanam, byte sumber, 6 ketidakcocokan identitas, cakupan kedaluwarsa/terlambat/berlubang, 11 konflik span, 7 format stempel, JSON NaN/bool/duplikat bersarang, DST New York (spring) dan London (fold), kunci zona traversal, libur + early close + weekend dalam satu jendela, closure lebih pendek/lebih panjang dari gap data, pergeseran batas ±1 menit, locator berlagak produksi, publikasi non-sintetis |
| `test_iqa_gaps_aggregation.py` | 57 | Menit hilang di awal/akhir jendela, sebelum/sesudah closure, tersembunyi di tengah sesi (M5 dan M15); observasi di dalam closure; duplikat identik/berkonflik dan urutan terbalik di sumber; 13 manipulasi `M1.jsonl` yang di-pin ulang; OHLC vs referensi pandas independen (3 seed × M5/M15); tidak ada baris rekaan atau forward-fill; batas internal tidak sejajar; sesi bersebelahan; candle parsial di tepi; invarians terhadap perubahan data masa depan; prefix di 9 titik potong |
| `test_iqa_engine_compat.py` | 93 | Lihat §4 |
| `test_iqa_safety_integration.py` | 11 | Lihat §5 |

Semua safeguard yang diklaim terbukti fail-closed. Tidak ditemukan menit terbuka yang hilang lolos, closure parsial yang lolos, candle parsial internal, forward-fill, atau look-ahead. Temuan di bidang ini bersifat desain/keterbatasan (IQA-F03 sampai F07), bukan bug yang melonggarkan validasi.

## 4. Kompatibilitas engine

Setiap replay di bawah menjalankan **kedua** engine resmi (Python `xauusd.engine.Backtest` lewat `load_csv`; JavaScript `web/js` lewat `parseCsv`/`runBacktest`) pada byte CSV hasil handoff asli, dan menuntut seluruh keluaran sama: stempel, balance dan equity di setiap bar, setiap field trade, setiap fill.

| Skenario (M5 dan M15 bila relevan) | Hasil |
|---|---|
| Posisi long dan short dibawa melewati 3 closure (early close, overnight, libur) | Satu trade, tidak ada likuidasi antara, `end_of_data` hanya di bar terakhir, balance tetap sampai bar terakhir |
| Gap merugikan menembus SL (long; short dengan spread) | Keluar di open bar pembukaan kembali (1980 / 2025,25) |
| Gap menguntungkan menembus TP (long, short) | Keluar di harga TP, bukan open yang lebih baik (asumsi konservatif terjaga) |
| SL intrabar setelah reopen datar; gap di dalam band | SL di harga SL; posisi tetap terbuka |
| Gate harian, closure di hari WIB yang sama | Loss −1R sebelum closure memblokir entry setelah reopen; kontrol tanpa gate masuk di bar reopen |
| Gate harian, closure semalam melewati tengah malam WIB | Reset; entry di hari baru diizinkan |
| Gate mingguan dalam satu minggu ISO dan lintas weekend | Tetap berlaku dalam minggu; reset di minggu baru |
| Pending `time_stop` diset di bar terakhir sebelum closure | Dieksekusi di open bar reopen |
| Stop breakeven yang diamandemen sebelum closure | Gap menembus stop BE, keluar `be_stop` di open reopen |
| Invarians prefix: 3 seed × 5 titik potong, trade dua arah, gate dan time stop aktif | Keputusan, fill, balance dan equity identik dengan run penuh kecuali likuidasi terminal di bar terakhir |
| Determinisme: dua publikasi, dua handoff, dua run CLI, dua run engine | Byte-identik; hash audit sama |
| **Strategi resmi** (`breakout`, `trend`, `smc`) × 5 konfigurasi (3 konfigurasi paritas dasar, `hold_to_target` tanpa time stop, `news_blackout` dengan jendela UTC harian 15/15, Rabu 30/60, dan satu jam setelah reopen weekend) × M5/M15 × 2 seed, aliran mirip gold 6 minggu (29 closure: istirahat harian, weekend, early close, libur penuh, gap reopen acak) | 60 kasus, 385 trade (5 di antaranya dibawa melewati closure), Python ≡ JS dalam toleransi 1e-6 suite paritas dasar. Jendela blackout terbukti mengubah hasil (tes non-vakum). Lihat [`calendar_parity_counts.json`](../qa/phase02b_int_cal_iqa/evidence/calendar_parity_counts.json) |

**Paritas dasar ≠ paritas kalender.** Fixture paritas dasar (`web/tests/fixture.csv.gz`) terbukti rapat: 30.000 bar, semua selisih tepat 15 menit, termasuk akhir pekan (`test_baseline_parity_fixture_is_dense_and_cannot_prove_calendar_parity`). Suite itu tidak pernah melihat gap, jadi tidak membuktikan apa pun tentang aliran INT-CAL. Paritas kalender di atas adalah bukti terpisah, dan cakupannya terbatas pada konfigurasi yang diuji. Jumlah trade strategi resmi yang benar-benar dibawa melewati closure kecil (5); kontinuitas lintas closure terutama dibuktikan oleh skenario terskrip. Partial fill pada aliran jarang, margin/stop-out, dan parameter strategi non-default belum diuji.

## 5. Keamanan dan integrasi

| Pemeriksaan | Hasil |
|---|---|
| CLI tidak punya `--mode`, `--trusted-sha256`, `--publish`, atau keluaran berkas; opsi seperti itu ditolak argparse (exit 2, stdout kosong) | Lolos |
| Kegagalan pin, versi dataset, atau byte sumber: exit 1, stdout kosong | Lolos |
| `prepare` tidak menulis apa pun (snapshot mtime/ukuran sebelum/sesudah) | Lolos |
| Publikasi dipindah ke namespace produksi, atau evidence kualifikasi disuntikkan ke manifest yang di-pin ulang | Ditolak |
| Status `verified` atau mode `production` | Selalu ditolak (`production_calendar_not_verified`); tidak ada jalur otoritas |
| Tidak ada kode di `xauusd/`, `web/`, `scripts/`, `tools/phase02b_int/`, `.claude/` yang mengimpor INT-CAL | Lolos |
| Gate publikasi dan kualifikasi tidak berubah | Lolos |
| Audit memberi label `research` / `synthetic` / `synthetic_scheduled_closure` | Lolos, tetapi CSV-nya sendiri tanpa penanda (IQA-F07) |

INT-CAL standalone **tidak dapat** mengkualifikasi dataset historis, mengotorisasi publikasi produksi, atau mengaktifkan trading.

**Adopsi INT bersama yang ditunda** adalah keterbatasan yang dapat diterima untuk riset standalone, tetapi **blocker yang belum terselesaikan untuk integrasi end-to-end**: tidak ada entry point INT bersama yang memakai adapter ini, jembatan INT yang ada tetap menolak gap, dan belum ada evidence kalender produksi maupun kebijakan ketersediaan retrospektif (IQA-F05).

## 6. Mutation testing

Rincian: [`PHASE_02B_INT_CAL_IQA_MUTATION_REPORT.md`](PHASE_02B_INT_CAL_IQA_MUTATION_REPORT.md).

21 mutasi sementara, masing-masing di worktree buangan, dijalankan terhadap suite kandidat (32 tes) dan suite IQA (234 tes).

| Safeguard yang dimutasi | Suite kandidat | Suite IQA |
|---|---|---|
| Menerima gap tak dikenal (M01) | Killed | Killed |
| Menerima evidence closure tak lengkap: lubang antar span (M02a) / partisi berhenti lebih awal (M02b) | Killed / **Survived** | Killed / Killed |
| Menerima identitas evidence tidak cocok (M03) | Killed | Killed |
| Menerima kualifikasi sintetis sebagai produksi: mode produksi (M04a), status `verified` (M04b), publikasi non-sintetis (M04c) | Killed / Killed / **Survived** | Killed ×3 |
| Mengizinkan frame parsial internal (M05a) / memancarkan candle parsial (M05b) | Killed | Killed |
| Memecah replay kontinu menjadi sesi terpisah (M06a harness kandidat / M06b harness IQA) | Killed / n/a | n/a / Killed (86 tes) |
| Observasi di dalam closure, kalender terlambat, DST salah, hash evidence, byte sumber, OHLC salah, forward-fill, duplikat, look-ahead, urutan (M07–M16) | Killed | Killed |

Suite IQA membunuh 20 dari 20 mutan yang relevan. Suite kandidat membunuh 18 dari 20; M02b dan M04c lolos (IQA-F08). Kandidat dipulihkan dan diverifikasi bersih di `e9b5ffb` sesudahnya.

## 7. Matriks temuan

Register lengkap (kode terdampak, bukti, dampak, remediasi): [`PHASE_02B_INT_CAL_IQA_FINDINGS.json`](PHASE_02B_INT_CAL_IQA_FINDINGS.json).

| ID | Severity | Temuan | Memblokir |
|---|---|---|---|
| IQA-F01 | HIGH | `test_protected_baseline` mengunci topologi cabang; gate wajib `Situs & Uji` merah pada SHA kandidat dan akan merah permanen setelah merge (deploy Pages ikut terblokir) | Merge, integrasi INT bersama |
| IQA-F02 | LOW | Laporan hanya mengutip workflow khusus yang hijau | — |
| IQA-F03 | MEDIUM | Legitimasi closure sepenuhnya ditentukan evidence; tidak ada cek plausibilitas alasan/waktu/durasi | Jalur evidence non-sintetis |
| IQA-F04 | LOW | Zona waktu tidak membatasi span UTC; DST hanya dicek pada daftar transisi | — |
| IQA-F05 | MEDIUM | `available_at` diklaim sendiri (backdate apa pun lolos) namun menolak kalender retrospektif yang jujur | Pemakaian historis (Phase 04) |
| IQA-F06 | LOW | Satu sesi utuh di tepi jendela dapat terbuang sebagai omisi tepi | — |
| IQA-F07 | LOW | Status karantina tidak ikut di byte CSV | — |
| IQA-F08 | LOW | Probe engine kandidat sempit; suite kandidat lolos beberapa mutan | — |
| IQA-F09 | LOW | Pemrosesan in-memory (28 hari M1 ≈ 87 MB); terdokumentasi | Riwayat penuh |
| IQA-F10 | INFO | Skema JSON tidak dipakai runtime dan tidak dites | — |
| IQA-F11 | INFO | CLI menampilkan traceback untuk baris M1 bertipe salah (tetap exit 1) | — |
| IQA-F12 | INFO | Aturan engine pra-ada (larangan entry Jumat malam WIB, time stop per bar) menjadi material pada replay lintas weekend — di luar lingkup INT-CAL | Interpretasi hasil Phase 04 |

Tidak ada temuan CRITICAL. Tidak ada temuan yang melonggarkan validasi gap, kualifikasi, atau engine.

## 8. Verdict

| Area | Verdict | Dasar |
|---|---|---|
| Engineering implementation | **PASS WITH LIMITATIONS** | Adapter benar di seluruh uji adversarial; tetapi deliverable gagal gate repo (F01) |
| Calendar evidence integrity | **PASS WITH LIMITATIONS** | Hash, identitas, cakupan, konflik, DST, status fail-closed; legitimasi dan ketersediaan diklaim sendiri (F03, F04, F05) |
| Gap classification | **PASS WITH LIMITATIONS** | Setiap menit dipertanggungjawabkan; closure yang dideklarasikan tidak diuji plausibilitasnya (F03) |
| Aggregation correctness | **PASS** | Cocok dengan referensi independen; tanpa candle parsial internal, forward-fill, atau look-ahead |
| Python calendar compatibility | **PASS WITH LIMITATIONS** | Kontinuitas, gap, gate, pending exit, prefix terbukti pada fixture sintetis; F12 |
| JavaScript calendar compatibility | **PASS WITH LIMITATIONS** | Sama dengan Python |
| Cross-engine calendar-aware parity | **PASS WITH LIMITATIONS** | Skenario terskrip identik eksak; strategi resmi 60 kasus (termasuk blackout berita) pada aliran kalender sintetis; tidak semua konfigurasi dan tidak pada data riil |
| Qualification gate integrity | **PASS** | Tidak ada jalur kualifikasi/produksi; gate yang ada tidak berubah |
| Standalone research readiness | **PASS WITH LIMITATIONS** | Layak untuk riset sintetis dalam quarantine |
| Shared INT integration readiness | **BLOCKED** | F01, adopsi bersama ditunda, tidak ada evidence kalender produksi |
| Readiness for cross-branch reconciliation | **PASS WITH LIMITATIONS** | Penambahan murni, merge bersih dengan `main`; F01 wajib diperbaiki sebelum merge |

| Gate yang dipertahankan | Status |
|---|---|
| Historical provider | NO QUALIFIED PROVIDER |
| Historical dataset | NOT VERIFIED |
| Production calendar | NOT VERIFIED |
| Strategy profitability | NOT VERIFIED |
| Phase 04 | BLOCKED |
| Production trading | NOT AUTHORIZED |

**Keputusan sign-off:** kandidat `e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9` diterima bersyarat sebagai handoff riset sintetis dalam research quarantine. Tidak disetujui untuk merge ke `main` atau integrasi INT bersama sampai IQA-F01 diperbaiki dan kedua workflow hijau pada SHA baru. IQA-F03 dan IQA-F05 wajib diselesaikan sebelum evidence non-sintetis mana pun diterima. Persetujuan ini tidak didasarkan pada kelulusan tes implementasi; ia didasarkan pada 234 tes independen dan hasil mutasi di atas.
