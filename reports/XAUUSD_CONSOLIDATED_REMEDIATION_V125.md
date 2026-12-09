# Remediasi konsolidasi v1.25 — rekonsiliasi, simulator, CI, dan kesiapan validasi historis

**Tanggal:** 9 Desember 2026. **Sesi:** Claude engineering (`016CYgmy4MbFo53AbcGsra8i`). **PR:**
[#42](https://github.com/2013tib-droid/Xauusd/pull/42), cabang `claude/zen-einstein-plidya`, basis `main` `d274123`.

Laporan ini berasal dari sesi engineering. Tidak ada klaim QA independen di sini. Pengujian Claude terhadap
pekerjaan Claude sendiri tidak dihitung sebagai independen.

## A. Ringkasan eksekutif

- **Simulator B16:** semua temuan yang bisa diperbaiki tanpa keputusan metodologis baru sudah diperbaiki: MED-A,
  MED-B, teks MED-4, LOW-A, LOW-B, LOW-C, LOW-1b, LOW-2. Probe peninjau 124/124 lolos tanpa diubah. B16 tetap
  **OPEN** sampai review ulang. Tiga hal baru butuh keputusan owner: aturan agregasi lintas fold, pemetaan alasan
  penolakan 03C, dan urutan skip.
- **CI:** ditemukan dan ditutup tiga celah. (1) `web/tests/no_lookahead.mjs` tidak pernah dijalankan CI; sekarang
  menjadi bagian check wajib `uji`. (2) `configs/historical_data.yaml` dibaca suite low-storage, tetapi tidak
  memicu workflow-nya. (3) Job regresi DQA-R-01 merah di setiap PR riset karena dashboard tidak dibangun.
- **Holdout:** tugas 5 di `tugas.html` akan membuka holdout terkunci Phase 04 (2025-01-01 – 2026-12-01). CLI
  `xauusd.run` sekarang punya `--until` dan peringatan, dan tugas 5 dibatasi ke jendela development.
- **Data MT5 owner:** revisi `cekdata` (heuristik puncak sesi New York) yang dipakai owner untuk verdict BOLEH
  LANJUT **tidak ada di GitHub**. Hasil owner belum bisa direproduksi dari repo.
- **B1 (CR-IQA-01):** tetap OPEN. F0 (HIGH, pra-ada) sudah punya kandidat perbaikan di
  [PR #41](https://github.com/2013tib-droid/Xauusd/pull/41) dari sesi lain. Penulisnya juga peninjau B1, jadi PR
  itu butuh peninjau lain.
- **Tidak ada** eksekusi historis, optimasi, sinyal, paper atau live trading, order, atau penghapusan data.
  Verdict strategi tetap **tidak diketahui**.

## B. Kondisi repository sebelum dan sesudah

| | Sebelum (rekonsiliasi, 9 Des) | Sesudah (PR #42, belum di-merge) |
|---|---|---|
| `main` | `d274123` (merge PR #38). Run `Situs & Uji` [48193961366](https://github.com/2013tib-droid/Xauusd/actions/runs/48193961366) sukses. | Tidak berubah sampai owner merge |
| PR open | #39 (progres v1.24), #40 (brief B16), #41 (perbaikan F0 B1, dibuka ±01:17 UTC) | #42 (ini, sudah memuat #39 dan #40), #41 |
| PR #19–#28 | Semua merged. **#28 merged** 8 Des 00:25 UTC (`0be4f8e`). Cross-check GPT yang menyebut #28 masih open sudah usang. | — |
| Ruleset | 28935160 *Protect main* aktif: PR wajib, `uji` wajib (integration 15368), non-fast-forward dan deletion diblokir, **0 approval**, `require_extra_approval_for_unattributed_changes: true` | Tidak diubah |
| JS no-lookahead di CI | **Tidak dijalankan** | Dijalankan di `uji` |
| Simulator | B16 OPEN: MED-A, MED-B, LOW-A/B/C, LOW-1b, LOW-2 terbuka | Diperbaiki; menunggu review ulang |

## C. Temuan audit — ditutup dan masih terbuka

| Temuan | Sebelum | Sesudah | Catatan |
|---|---|---|---|
| HIGH-1, MED-1 (simulator) | CLOSED (review B16) | CLOSED | — |
| MED-2 | CLOSED WITH LIMITATIONS (LOW-C) | Batasan LOW-C diperbaiki | Menunggu review ulang |
| MED-3 | CLOSED WITH LIMITATIONS (LOW-B) | Batasan LOW-B diperbaiki | Menunggu review ulang |
| MED-4 | Tafsiran OPEN | Keputusan owner 9 Des (v1.1) dicatat di kode dan dokumen | — |
| MED-5 | CLOSED WITH LIMITATIONS (LOW-A, INFO-A) | LOW-A diperbaiki; INFO-A tetap | — |
| MED-A, MED-B | OPEN | Diperbaiki di kode | Agregasi lintas fold dan pemetaan 03C menunggu owner |
| LOW-1b, LOW-2 | OPEN | Diperbaiki | Fuzz P1 QA menjadi usang (dicatat) |
| LOW-3 | OPEN | **OPEN** | Butuh keputusan tafsiran |
| B1 F0 (HIGH) | OPEN | Kandidat di PR #41 (bukan sesi ini) | Butuh peninjau lain dan catatan re-freeze `source_tree` |
| B1 F1 (MED), F2 (LOW) | OPEN | **OPEN** | Keputusan spesifikasi owner |
| CI-01 JS no-lookahead tidak dijalankan | (baru) | **Diperbaiki** di PR #42 | — |
| CI-02 config low-storage tidak memicu | (baru) | **Diperbaiki** di PR #42 | — |
| CI-03 regresi DQA-R-01 tanpa build dashboard | (baru; merah di #41) | **Diperbaiki** di PR #42 | — |
| DATA-01 revisi `cekdata` owner tidak dipublikasikan | (baru) | **OPEN — owner** | Lihat [kesiapan historis](XAUUSD_HISTORICAL_VALIDATION_READINESS.md) §4 |
| DATA-02 candle 29 Jan 2026 17:15, range ≈ USD 282 | (baru) | **OPEN — verifikasi manual** | Tidak diubah atau dihapus |
| HOLD-01 tugas 5 membuka holdout | (baru) | **Dimitigasi** (`--until`, peringatan, tugas 5 diubah) | Penegakan default = keputusan D-H1 |

### Pemeriksaan scope low-storage (PR #26)

Penelusuran impor (AST, rekursif, termasuk impor relatif) dari semua suite yang dijalankan workflow low-storage
menemukan 61 berkas Python. Yang tidak tercakup filter `paths` hanya `xauusd/__init__.py` dan rantai impornya
(`engine.py`, `data.py`, `indicators.py`, `strategies/*`). Rantai itu ikut terimpor karena paket diinisialisasi,
bukan karena dipakai low-storage. Kerusakan impor di berkas-berkas itu tetap tertangkap check wajib `uji`, yang
menjalankan seluruh `tests/`. Satu dependensi **non-Python** tidak tercakup: `configs/historical_data.yaml`, yang
dibaca `test_d_replay.py` dan `test_replay_reverify.py`. Berkas itu ditambahkan ke filter. Pin dan gerbang
protected-paths tidak diubah.

## D. Commit, PR, dan CI

| Commit | Isi |
|---|---|
| `02d3dc6` | Perbaikan B16 (kode, 25 tes, dokumen simulator, `scripts/b16_fix/mutants.py`) |
| `209e3fa` | CI: JS no-lookahead di `uji`; config memicu low-storage |
| `3fafb7a`, `b9d5e65` | Merge #39 (progres v1.24) dan #40 (brief B16) |
| `0739821` | `--until` dan peringatan holdout di `xauusd.run`, saran di `cekdata`, 2 tes |
| `41c3726` | CI DQA-R-01: build dashboard sebelum regresi |
| (commit dokumen sesudah `41c3726`) | Dokumen: laporan ini, laporan penyelesaian B16, kesiapan historis, log v1.25, blocker matrix, progres, tugas |

CI pada SHA kode terakhir `41c3726` (PR #42): **semua check hijau**. Check yang lolos: `uji` (wajib, sekarang termasuk JS no-lookahead), INT-CAL provenance, Main INT-CAL provenance, DQA-R-01 `stops (regression)`, `stops (independent)`, dan `stops (mutations)`, serta 9 job low-storage `synthetic` (ubuntu dan windows). Yang `skipped` adalah `build`/`deploy` Pages (hanya berjalan di `main`) dan job `regression` INT-CAL (`phase02b-int-cal.yml`, hanya berjalan saat push). Commit dokumen sesudahnya diverifikasi ulang di PR. Kegagalan `stops (regression)` di PR #41 (run 48203529851) adalah celah CI yang ditutup `41c3726`, bukan regresi kode.

## E. Hasil pengujian aktual

Lihat [laporan penyelesaian B16](XAUUSD_B16_FIX_COMPLETION.md) untuk rincian simulator dan mutasi.

| Suite | Lingkungan | Hasil |
|---|---|---|
| `pytest tests/` | lokal 3.12.3 + pin CI, setelah build dashboard | 1649 passed, 5 skipped, 3 xfailed (12 menit 16 detik) |
| `tests/test_smallcap.py` | lokal | 96 passed (25 baru; 25/25 gagal di `d274123`) |
| `tests/test_cekdata.py` | lokal | 13 passed (2 baru) |
| `scripts/b16_review` | lokal | 124 passed, 0 failed |
| `scripts/smallcap_qa` | lokal | 82 passed, 3 failed (usang: P4, karakterisasi MED-5, fuzz P1) |
| `node web/tests/parity.mjs` | lokal | 9 kasus, 420 trade, 30.000 bar, cocok; fixture tidak berubah |
| `node web/tests/no_lookahead.mjs` | lokal | 4.308 pemeriksaan, lolos |
| Mutasi | lokal | tes penulis 23/23; probe QA 16/23; probe B16 30/32 (M03, M11 lolos, sama dengan baseline review); mutan F 14/14 (tes penulis, bukan independen) |
| Suite B1 (`scripts/b1_review`, fuzz 400 skenario `scripts/takeover_qa`) | — | **Tidak dijalankan ulang** di sesi ini. Kode riset tidak diubah PR ini. Angka terakhir dari review B1 (`933cce5`) dan PR #41. |

## F. Perubahan status blocker

| # | Sebelum (v1.24) | Sesudah (v1.25) |
|---|---|---|
| B1 | REPRODUCED, CROSS-AGENT VERIFIED; review B1 → OPEN (F0) | OPEN. Perbaikan F0 kandidat di PR #41 (belum ditinjau). F1/F2 menunggu owner. |
| B10 | CLOSED | CLOSED. Diverifikasi ulang 9 Des via API. Required check `uji` kini juga menjalankan JS no-lookahead (setelah #42 merge). |
| B12 | Tertulis "PR #18 refresh pending" | **CLOSED (koreksi catatan):** PR #18 merged 7 Des 14:06 UTC. Workflow `int-cal-provenance.yml` aktif di setiap PR ke `main` dan hijau (contoh run 48206398872 di #42). |
| B15 | ON MAIN, D5 pending | Tidak berubah |
| B16 | OPEN (review B16) | **OPEN — perbaikan selesai, menunggu review ulang** (`02d3dc6`) |
| B17 | NOT STARTED | Tidak berubah |
| B18 (baru) | — | Revisi `cekdata` owner belum dipublikasikan; candle ekstrem belum diverifikasi. Owner. |
| B19 (baru) | — | Risiko kontaminasi holdout di backtest diagnostik: dimitigasi; penegakan default menunggu D-H1. |

## G. Independent QA handoff untuk GPT/Codex

Peninjau yang sah: **bukan** sesi engineering ini. Untuk B16, sesi peninjau B16 yang sama boleh, dengan status
"diterima owner lewat D1". Codex/GPT boleh meninjau B16 dan perubahan CI.

**Pin:** commit kode `02d3dc6`. Untuk CI dan holdout, kepala PR #42 (`41c3726` untuk kode; commit dokumen sesudahnya tidak mengubah kode).

**Tugas:**
1. B16: jalankan definisi selesai di [laporan penyelesaian](XAUUSD_B16_FIX_COMPLETION.md). Tulis probe baru MED-A
   dan MED-B dari preregistrasi, bukan dari `tests/test_smallcap.py`. Nilai tafsiran: fold = kolom baru, agregasi
   lintas fold tidak dihitung, urutan skip, `censored` tetap dieksekusi.
2. CI: pastikan `uji` menjalankan `node web/tests/no_lookahead.mjs`. Uji negatif: suntik lookahead di
   `web/js/indicators.js` di salinan, lalu pastikan step itu merah. Pastikan perubahan `configs/historical_data.yaml`
   memicu workflow low-storage, dan job `stops (regression)` hijau.
3. Holdout: `xauusd.run --until` membuang bar ≥ batas (UTC, eksklusif), menolak hasil kosong, dan peringatan
   muncul untuk data ≥ 2023-01-01 dan ≥ 2025-01-01. Pastikan engine, strategi, dan fixture paritas tidak berubah.
4. Laporkan PASS/FAIL per butir dengan SHA, lingkungan, dan angka persis.

**Perintah:**
```bash
python -m pip install -r requirements-data.txt jsonschema==4.26.0 -r requirements-realtime.txt httpx==0.28.1
npm ci --prefix web/quantlab && npm run build --prefix web/quantlab
python -m pytest -q tests/
node web/tests/parity.mjs && node web/tests/no_lookahead.mjs
SMALLCAP_QA_ROOT=$PWD python -m pytest -q -p no:cacheprovider scripts/b16_review
python -m pytest -q -p no:cacheprovider scripts/smallcap_qa
python scripts/smallcap_qa/mutation_probe.py && python scripts/b16_review/run_mutants.py
```

## H. Tugas owner berikutnya

| # | Tugas | Durasi | Instruksi |
|---|---|---|---|
| O1 | Publikasikan revisi lokal `cekdata` | 5–10 menit | Lihat di bawah |
| O2 | Verifikasi candle 29 Jan 2026 17:15 | 10–15 menit | [Kesiapan historis §4](XAUUSD_HISTORICAL_VALIDATION_READINESS.md) |
| O3 | Jawab keputusan di bagian J | 1 pesan | — |
| O4 | Review dan merge PR #42 (termasuk #39 dan #40) setelah CI hijau | 10 menit | GitHub |
| O5 | Kirim pertanyaan XM (C1–C3), B4/B4b export spec | 30 menit + menunggu | [Laporan pra-bukti §6](XAUUSD_BROKER_EVIDENCE_PRELIM_C1_C3.md) |
| O6 | Backtest diagnostik, **hanya** dengan `--until 2023-01-01` dan setelah O1 | 5 menit | [Kesiapan historis §3](XAUUSD_HISTORICAL_VALIDATION_READINESS.md) |

**O1 — Windows (PowerShell, dari folder repo di laptop):**

```powershell
git status
git diff --stat
git diff -- xauusd/cekdata.py tests/test_cekdata.py docs/DATA.md tests/mt5_palsu.py > data\cekdata_lokal.diff
python -m pytest tests/test_cekdata.py -q
```

Kirim `data\cekdata_lokal.diff` dan keluaran pytest ke Claude. Kalau perubahan dibuat di sesi Claude lain, cukup
sebutkan sesi atau cabangnya. Revisi itu mengubah gerbang STOP, jadi perlu ditinjau sebelum masuk `main`.

## I. Critical path menuju validasi historis

1. Merge PR #42, lalu review ulang B16 (peninjau) → B16 CLOSED WITH LIMITATIONS atau diterima lewat D1.
2. PR #41 ditinjau peninjau lain, dan owner memutuskan F1/F2 → B1 CLOSED WITH LIMITATIONS. Perubahan
   `source_tree` dicatat sebagai delta re-freeze.
3. Keputusan D-B16-1..3 dibekukan sebelum ada data qualified (klausul amandemen preregistrasi).
4. Bukti broker C1–C3 dan export B4/B4b → spec qualified (B17) → D6.
5. Kalender point-in-time (B3, D3).
6. Owner: OAuth native, N1, N4–N5. Hak dan akses provider tick (B2).
7. Otorisasi tertulis pilot historis terbatas (B5) → pilot → kualifikasi provider independen → akuisisi penuh.
8. Otorisasi Phase 04 → validasi walk-forward beku → RQ-01 di keluaran trade Phase 04 → holdout.

Langkah 1–3 bisa berjalan sekarang. Langkah 4–8 bergantung pada owner. Backtest diagnostik (O6) **tidak** ada
di jalur kritis dan tidak menggantikan langkah mana pun.

## J. Keputusan yang membutuhkan persetujuan owner

| ID | Keputusan | Opsi dan dampak | Rekomendasi |
|---|---|---|---|
| D-B16-1 | Agregasi probabilitas RQ-01 lintas fold | (a) Hanya per fold, tanpa agregat (status sekarang): paling jujur, tetapi tidak ada satu angka ringkas. (b) Gabungkan jalur semua fold dengan bobot sama: satu angka, tetapi fold dengan sedikit trade ikut berbobot penuh. (c) Laporkan fold terburuk sebagai ringkasan konservatif, ditambah (a). | **(c)**, dicatat sebagai amandemen bertanggal sebelum data qualified |
| D-B16-2 | Pemetaan alasan penolakan 03C ke kategori preregistrasi | Usulan: `NEWS_BLACKOUT` → BLACKOUT; `POSITION_*` → EXPOSURE_CAP; `ENTRY_QUOTE_MISSING`/`INVALID_QUOTE`/`ATR_UNAVAILABLE`/`NEWS_UNAVAILABLE` → MISSING_EVIDENCE. Belum dipetakan: `SPREAD_ATR_LIMIT`, `MARKET_CLOSED_ENTRY`, `SESSION_EXPIRED`, `SUPERSEDED`, `INVALID_BRACKET`. Opsi: (a) dianggap bukan peluang sah dan dikeluarkan dari penyebut; (b) masuk MISSING_EVIDENCE; (c) kategori baru lewat amandemen. | Usulan pemetaan + **(c)** untuk lima yang tersisa, supaya tidak ada yang hilang diam-diam dari penyebut |
| D-B16-3 | Urutan skip di akun (hulu → RUINED → MIN_LOT → MARGIN) dan `censored` tetap dieksekusi | Konfirmasi atau ubah | Konfirmasi |
| LOW-3 | Financing di risiko rencana | (a) Tetap di luar (sekarang); (b) masukkan perkiraan swap ke risiko rencana, sehingga lebih konservatif dan lot sedikit lebih kecil | (b), setelah spec swap qualified (B17) |
| D-F0 | B1 F0 | (a) Merge perbaikan PR #41 setelah ditinjau peninjau lain, dan catat delta re-freeze; (b) nyatakan keluaran 03B `legacy` tidak dipakai untuk keputusan apa pun | **(a)** |
| D-F1/F2 | Semantik DATA_GAP sesudah bukti stop/target sah | (a) Pertahankan "tanpa fill dari bar basi" dan catat sebagai keterbatasan; (b) batasi P&L DATA_GAP ke fill SL (F1) / TP (F2) bila bukti sah menunjukkan sentuhan | **(b)**, karena sejalan dengan aturan konservatif repo "SL dianggap kena" |
| D-H1 | Cakupan backtest diagnostik | (A) Hanya < 2023-01-01; kalau export tidak sampai ke sana, backtest diagnostik tidak dijalankan. (B) Izinkan 2023–2025 dan catat kontaminasi fold validasi bergulir. (C) Seluruh data: holdout terbuka, sehingga holdout harus dideklarasikan ulang. Tambahan: jadikan `--until` wajib (fail-closed) di `xauusd.run` untuk data nyata. | **(A) + penegakan fail-closed** |
| D-CI | Review independen wajib di ruleset | (1) `required_approving_review_count: 1`: PR yang dibuat Claude atas nama akun owner tidak bisa di-approve oleh owner sendiri, jadi butuh akun GitHub kedua atau bypass. (2) Check wajib baru yang memastikan ada catatan review untuk SHA kepala PR di path `xauusd/smallcap/**` dan `xauusd/research/**`. Murah, tetapi tetap pernyataan diri. (3) Tetap 0 approval, dengan disiplin proses D1 (sekarang). | **(2) + (3)** sekarang; (1) bila ada akun peninjau kedua. **Ruleset tidak diubah tanpa persetujuan.** |
| D1, D5, D6, D2 (S3), D3 (kalender) | Keputusan lama | Lihat [checklist](XAUUSD_OWNER_CHECKLIST_CONSOLIDATED.md) bagian D | — |

## Verdict terpisah

| Area | Verdict |
|---|---|
| Engineering readiness | **PARTIAL (sintetis).** Perbaikan simulator selesai dan menunggu review ulang. B1 OPEN (F0 di PR #41; F1/F2 menunggu owner). Celah CI ditutup di PR #42 (belum merge). |
| Historical data qualification | **BLOCKED.** Pemeriksaan awal export M15 owner bukan kualifikasi historis. Revisi `cekdata` belum dipublikasikan. |
| Small-capital simulator readiness | **NOT READY untuk input non-sintetis.** B16 OPEN (review ulang), B17 belum dimulai, D-B16-1..3 belum diputuskan. Mekanika sintetis: perbaikan diterapkan. |
| Strategy profitability | **TIDAK DIKETAHUI.** Belum ada bukti berkualifikasi. |
| Native realtime readiness | **NO-GO.** DC-IQA-01 (timing native) BLOCKED, dan pilot belum diotorisasi. |
| Paper trading readiness | **NO-GO.** Belum diotorisasi; TRADING_PLAN §8 mensyaratkan backtest lolos lebih dulu. |
| Live trading readiness | **NO-GO.** |

## Adendum 9 Desember 2026 — status merge

- **PR #42 sudah merge** pukul 06:18 UTC dengan commit merge `43fdfc5`. #39 dan #40 ikut masuk. Semua check di `main` pada `43fdfc5` sukses (`uji` dan 9 job low-storage). Merge tidak menutup temuan apa pun: **B16 tetap OPEN** sampai peninjau B16 meninjau ulang, dan keputusan D-B16-1..3 masih terbuka.
- **PR #41 (perbaikan F0) sudah merge** pukul 07:29 UTC (`ff38fa3`). PR ini merge **tanpa review dari sesi selain penulisnya**; API GitHub tidak mencatat review apa pun. Syarat B1 yang tersisa adalah review itu, atau penerimaan owner lewat D1. `replay.py` termasuk berkas yang membentuk digest `source_tree` walk-forward, jadi delta re-freeze wajib dicatat sebelum Phase 04 dipakai.
- **PR #44:** owner menerima F1 dan F2 sebagai keterbatasan yang tercatat. Dengan begitu D-F1/F2 di bagian J sudah diputuskan. D-F0 kini berarti "siapa yang meninjau perbaikan F0 yang sudah merge".
- **PR #43:** owner mencatat data XM 2020–2022 tersedia, spesifikasi GOLD.i# Standard, dan agenda. Semua itu laporan owner, belum dikualifikasi, jadi B17 tetap belum qualified.
- `main` sekarang `d439f64`. Semua verdict di atas tidak berubah.

