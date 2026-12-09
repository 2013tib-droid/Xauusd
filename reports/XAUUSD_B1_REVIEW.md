# Review B1 — CR-IQA-01 (kursor bukti stop) di `933cce5`

**Tanggal:** 8 Desember 2026. **Disposisi akhir (9 Des, sesudah adendum): CLOSED WITH LIMITATIONS, diterima owner lewat D1.** Disposisi saat review: **OPEN** (alasan di bagian akhir). Perbaikan CR-IQA-01 sendiri
terverifikasi. Namun review menemukan satu jalur HIGH yang sudah ada sebelumnya (pra-ada) dan masih dalam lingkup
butir 4 handoff. Tanda ekonominya sama dengan cacat aslinya: stop yang teramati dilewati, lalu exit DATA_GAP
justru menguntungkan.

## Identitas peninjau

Peninjau adalah **sesi Claude khusus review yang tidak memegang engineering. Laporan ini sah hanya bila owner
menerimanya lewat D1.** Sesi ini belum pernah menulis atau mengubah kode di `xauusd/`, `tests/`, `scripts/` yang
sudah ada, `configs/`, atau `web/`. Riwayat git tidak memuat commit dari sesi ini sebelum laporan ini. Sesi ini
juga tidak menulis kandidat CR-IQA-01 (Codex) maupun verifikasi lintas-agen.

Keterbatasan independensi perlu disebut terus terang. Peninjau adalah model yang sama dengan pemegang
engineering sementara (Claude), dan bekerja dari dokumen handoff yang disusun pemegang engineering itu. Karena
itu laporan ini **bukan** "diverifikasi independen" dalam arti handoff. Statusnya hanya sah bila owner
menerimanya secara tertulis (jalur D1).

Satu-satunya yang ditulis sesi ini: folder baru `scripts/b1_review/` (probe dan runner mutasi) dan laporan ini.
Log master, blocker matrix, checklist, dan `progres.html` tidak diubah.

## Objek yang ditinjau

| Item | Nilai | Cocok |
|---|---|---|
| Commit | `933cce5de043b2a7174465b4605703aba45b19e2` (checkout detached, worktree terpisah) | — |
| Blob `xauusd/research/replay.py` (03B) | `46cbba111be7c538ef7a845c1c57a246c6251234` | ✔ `git rev-parse 933cce5:<path>` |
| Blob `xauusd/research/phase03c/execution.py` (M1) | `8541e82398ba1317e5f4de7b6bebeb7691520877` | ✔ |
| Baseline cacat | `829528b5afb49cf329c2c74c704bdc330cfb5ad0` (worktree terpisah) | — |
| Diff engine baseline→target | 2 file, +24/−7 (sama dengan klaim verifikasi lintas-agen) | ✔ |
| Blob probe konsekutif | `205d6563c862a8dcdc8fe5c6205161cf7e60ae46` | ✔ |

## Lingkungan

- Container cloud Linux, 4 vCPU. **Python 3.12.3** (`/usr/bin/python3.12`, venv bersih), sesuai pin CI 3.12.
- Paket dipasang persis menurut perintah handoff: `requirements-data.txt`, `jsonschema==4.26.0`,
  `requirements-realtime.txt`, `httpx==0.28.1` (numpy 2.5.5, pandas 3.1.2, pytest 9.2.0, pyarrow 21.0.0,
  duckdb 1.4.3, fastapi 0.141.1, pydantic 2.14.4, tzdata 2026.6).
- Node v22.23.5. `npm ci` dan `npm run build` di `web/quantlab` sukses (`tsc --noEmit` bersih).
- Probe dijalankan dengan `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` dan `-p no:cacheprovider`. Untuk perintah handoff
  B1 ditambahkan juga `PYTHONTZPATH=""`.

## Hasil butir B1

### 1. Blob — **cocok**

Kedua blob cocok dengan tabel pin (lihat tabel objek).

### 2. Kontrol baseline — **sesuai klaim**

| Checkout | `test_dqa_r01_consecutive.py` (6 probe) |
|---|---|
| `829528b` | **6 failed**. Tanda tiap kegagalan: DATA_GAP di 2003,00, P&L **+22,40**, padahal seharusnya ≤ −24,00. Modul yang dimuat `/home/user/base829/xauusd/research/replay.py` (sudah diverifikasi). |
| `933cce5` | **6 passed** |

### Suite yang diminta handoff (di `933cce5`)

| Perintah | Hasil |
|---|---|
| `pytest -q tests/` | **1.624 passed, 5 skipped, 3 xfailed** (14 m 22 d) |
| `node web/tests/parity.mjs` | cocok: 9 kasus, 420 trade, 30.000 bar. Ditambah 48 eksekusi manual, 14 konfigurasi invalid, 2 kasus annualisasi, 4 batas presisi |
| `test_dqa_r01_consecutive.py` + `test_stop_coverage.py` | **278 passed** |
| `pytest -q --dense scripts/coordinated_delta_iqa/research` | **46 passed** (12 m 02 d) |

### 5. Mutasi S19/S20 dengan `mutate_delta.py` — **keduanya KILLED**

Perintah di handoff **gagal apa adanya**, karena `mutate_delta.py` mewajibkan argumen `--out` (exit 2:
`the following arguments are required: --out`). Lihat INFO-3. Setelah `--out` ditambahkan:

| Mutan | Suite implementer | Suite independen |
|---|---|---|
| S19 (kursor stop 03B tidak maju) | KILLED (1 failed, 9 passed, `-x`) | KILLED (1 failed, `-x`) |
| S20 (kursor stop M1 tidak maju) | KILLED (1 failed, 8 passed, `-x`) | KILLED (1 failed, 10 passed, `-x`) |

Klaim bahwa "S19 hanya menggagalkan empat probe 03B dan S20 hanya dua probe M1" juga diperiksa ulang dengan
salinan termutasi buatan peninjau: S19 → 4 failed, 2 passed (keempatnya probe 03B). S20 → 2 failed, 4 passed
(keduanya probe M1). **Cocok.** Kedua mutan juga dibunuh oleh probe baru peninjau tanpa `-x`: S19 → 2.488 failed,
S20 → 2.454 failed.

### 3, 4, 6. Probe adversarial baru (`scripts/b1_review/`)

Semua probe ditulis baru. Tidak ada helper yang diimpor dari probe lain. Engine dijalankan lewat jalur publiknya:
entry lewat `on_quote`/`feed` dengan sinyal pending, bukan dengan menyuntik `OpenTrade`. Konfigurasi memakai
biaya bukan nol (slippage 0,05, komisi 7/lot) supaya kesalahan slippage dan komisi ikut terlihat.

**Oracle.** `b1_harness.oracle` merumuskan DQA-R-01 dalam bentuk *prefiks*, bukan kursor seperti kode yang
ditinjau:

- STOP terjadi di bar i bila semua bar 0..i sah dan bar i menyentuh SL.
- TARGET butuh tambahan: semua open 0..i terkonfirmasi.
- Quote tepat waktu di slot k menghasilkan DATA_GAP bila ada bar j < k yang tidak sah, belum tersedia, atau
  open-nya tidak terkonfirmasi.
- Harga fill, waktu observasi, dan P&L dihitung ulang di oracle.

Angka P&L di `test_b1_targeted.py` dihitung tangan (rumusnya ada di docstring):

| Kasus | P&L |
|---|---|
| Lot | 0,08 |
| Rugi rencana | 24,96 |
| STOP tepat di SL | −24,96 |
| STOP di open tembus 1995 | −42,96 |
| TARGET | +47,44 |
| DATA_GAP @2003 | +21,04 |

| File | Isi | `933cce5` | `829528b` (kontrol) |
|---|---|---|---|
| `test_b1_oracle_fuzz.py` | 1.500 skenario × long/short × 2 engine. Rantai acak 1–6 bar: open timely/missing/late/invalid/mismatch; bar ok/absen/tidak lengkap/terlambat ≤60 d/terlambat 75 d/tumpang tindih kalender/OHLC rusak; harga condong ke sentuhan tepat SL/TP. Paritas P&L 03B↔M1 bila tidak ada bar telat-ditoleransi | 3.001 passed | 2 failed |
| `test_b1_targeted.py` | Angka tangan. Enumerasi penuh rantai open tidak tepat waktu (missing/late/invalid panjang 1–5, plus mismatch di depan) × {sentuhan tepat SL, open tembus SL, SL+TP satu bar} × 2 sisi × 2 engine. SL vs TP di bar yang sama di semua jenis quote dan posisi open. Bukti target-saja. Interupsi (tidak lengkap/telat/OHLC rusak/absen/tumpang tindih) dengan pemulihan hanya di quote valid (quote invalid, telat, atau di dalam penutupan ditolak). Bar telat-ditoleransi 03B. Penutupan terjadwal. Censoring M1 dan 03B | 4.961 passed | 4.792 failed |
| `test_b1_findings.py` | Reproduksi temuan: xfail strict = perilaku konservatif yang diharapkan peninjau | 5 passed, 14 xfailed | 14 xfailed |
| **Total** | | **7.967 passed, 14 xfailed, 0 failed** | **4.794 failed**, 3.173 passed, 14 xfailed |

Pada distribusi fuzz di `933cce5`, P&L 03B↔M1 identik di semua skenario yang sebanding:

| Engine | STOP | DATA_GAP | TARGET | STOP_GAP | TARGET(_GAP) | Censored |
|---|---|---|---|---|---|---|
| 03B | 1.611 | 980 | 365 | 21 | 10 | 13 |
| M1 | 1.531 | 1.070 | 365 | 21 | — | 13 |

**Mutasi milik peninjau** (`mutate_b1.py`, 22 mutan; suite = `scripts/b1_review`): **20 KILLED, 2 SURVIVED**.

- Yang terbunuh: S19 dan S20, serta B01–B03, B05–B08, B10–B20. Isinya mencakup sentuhan tepat SL, prioritas
  TP>SL di kedua engine, fill di open yang tembus, slippage stop, waktu observasi, sisi bid/ask yang salah,
  pemulihan dengan bukti stop-saja, bar terlambat/tidak lengkap/tumpang tindih yang diterima, dan censoring yang
  diganti likuidasi.
- Yang selamat:
  - **B09** (M1: syarat `p.covered == bar.opens_at` dihapus dari `timely`) adalah **mutan ekuivalen**. Quote
    tepat waktu dan valid di menit k selalu berakhir dengan salah satu dari: exit, `covered = now`, atau
    penolakan karena pasar tutup tanpa memperbarui `opening`. Jadi `timely` sudah menyiratkan `covered == opens_at`.
  - **B04** (03B: `covered_until != bar.opens_at` dihapus dari syarat target) ekuivalen di kode sekarang karena
    alasan serupa. Satu-satunya jalur yang bisa membedakannya, yaitu bar sesudah penutupan terjadwal, sudah
    diblokir lebih dulu oleh kursor stop. Itulah temuan F0.

Saat pengembangan, putaran awal probe sempat gagal karena **bug harness milik peninjau**, bukan bug kode yang
ditinjau. Rinciannya: `finish` dipanggil sebelum bar terlambat terakhir; label M1 `TARGET` vs 03B `TARGET_GAP`;
quote `mismatch` yang valid ternyata menjadi titik pemulihan; OHLC `bad_ohlc` yang tidak benar-benar dirusak.
Semuanya diperbaiki di harness. Kode yang ditinjau tidak disentuh.

## Temuan

### F0 — HIGH, pra-ada (juga di `829528b`): 03B tidak melanjutkan cakupan sesudah penutupan pasar terjadwal

Saat celah tertutup kalender (`scheduled`), `Execution.on_quote` (`xauusd/research/replay.py:111–124`) hanya
menjalankan pemeriksaan gap. Fungsi itu tidak pernah memajukan `covered_until` atau `stop_covered_until` ke
waktu buka kembali. Akibatnya:

- Bar pertama sesudah pasar buka kembali — lengkap, tepat waktu, dan open-nya terkonfirmasi — dilewati di
  `on_candle:74`, termasuk sentuhan SL-nya.
- Quote berikutnya lalu menutup posisi sebagai DATA_GAP di harga pasar.
- Engine M1 (`phase03c/execution.py:171–185`) memajukan `covered` dan `stop_covered_until` di jalur yang sama,
  jadi M1 memberi STOP.

Reproduksi persis (`test_b1_findings.py::test_f0_*`). Posisi long, entry quote 09:00 bid 2000,00/ask 2000,20,
lalu:

1. Bar 09:00–09:15 datar.
2. Penutupan terjadwal 09:15–09:45, diketahui sejak hari sebelumnya.
3. Quote buka kembali 09:45 bid 2000,50, valid dan tepat waktu.
4. Bar 09:45–10:00 lengkap dan tepat waktu: O 2000,5, H 2001, **L 1990** (SL 1997,25), C 2000,5.
5. Quote 10:00 bid 2003,00.

| Engine | Hasil |
|---|---|
| 03B | **DATA_GAP 2002,95, P&L +21,04** |
| M1 | STOP 1997,20, P&L **−24,96** |

Kode yang sama di `829528b` menghasilkan +21,04 juga, jadi jalur ini tidak disebabkan perbaikan CR-IQA-01.
Tes yang ada (`tests/test_phase_03b_iqa.py::test_iqa_scheduled_close_blocks_entry_and_preserves_target_gap_order`)
hanya memeriksa quote buka kembali, tidak memeriksa kelanjutannya.

**Dampak.** Setiap posisi 03B yang melewati penutupan terjadwal kehilangan bukti stop untuk satu bar penuh. Pada
data emas sungguhan, penutupan terjadwal mencakup jeda harian dan akhir pekan. Kerugian bisa terbukukan sebagai
untung. Exit DATA_GAP pada posisi itu tidak konservatif, padahal spesifikasi 03B §47 menyebutnya "likuidasi
konservatif". Hasil 03B juga menyimpang dari M1 pada input yang sama.

Seberapa besar dampaknya bergantung pada dipakai atau tidaknya keluaran 03B (`legacy`) dalam keputusan. Itu di
luar wewenang peninjau. Karena tanda ekonominya identik dengan CR-IQA-01, peninjau menilainya HIGH.

### F1 — MEDIUM, pra-ada dan sesuai desain: bukti SL dari bar sah diabaikan sesudah bukti stop putus

Situasinya: ada bar yang rusak, yaitu tidak lengkap, terlambat melewati toleransi, absen, tumpang tindih
kalender, atau OHLC-nya tidak sah. Sesudahnya datang bar yang lengkap, tepat waktu, dan menyentuh SL. Bar ini
**tidak** menghasilkan STOP. Quote valid berikutnya menutup DATA_GAP di harga quote, yang bisa menguntungkan.

Desain ini disengaja: probe yang ada `test_recovery_respects_stop_evidence_boundary` mengunci DATA_GAP +8 untuk
kasus serupa, dan laporan lintas-agen merumuskannya sebagai "tidak ada fill dari bar basi". Waktu dan harga fill
bar basi memang tidak diketahui. Tetapi bar sah yang menyentuh SL membuktikan hasil trade **paling baik** salah
satu dari dua: SL di suatu titik, atau TP di interval yang tidak teramati. Menurut aturan konservatif repo
("bila SL dan TP sama-sama mungkin, SL yang dianggap kena"), batas atas P&L adalah −rugi rencana, bukan harga
quote pemulihan.

Reproduksi (`test_f1_*`, 10 xfail, kedua engine × 5 jenis putus):

1. Bar 0 datar.
2. Bar 1 rusak, tanpa sentuhan, open hilang.
3. Bar 2 lengkap dan tepat waktu: O 2000, H 2001, **L 1990**, C 2000,5. Open hilang.
4. Quote pemulihan bid 2003,00.

Hasil: **DATA_GAP 2002,95, +21,04**. Batas konservatif: ≤ −24,96.

Frekuensi di fuzz 3.000 skenario:

| Engine | DATA_GAP untung/dangkal dengan sentuhan SL sebelum exit | Versi tajam: bar sah yang menyentuh SL sudah tersedia sebelum DATA_GAP |
|---|---|---|
| 03B | 427 | 134 |
| M1 | 493 | 174 |

Varian LOW (`test_f1_variant_03b_tolerated_late_bar_after_recovery_quote`, 03B saja). Bar terlambat 30 detik
(masih dalam toleransi 60 detik) yang menyentuh SL tiba **sesudah** quote batas berikutnya. Saat quote diproses,
bukti itu belum ada, jadi urutan ketersediaannya benar. Tetapi P&L tidak pernah dikoreksi: DATA_GAP +21,04.

Keputusan apakah jalur ini diubah, misalnya P&L DATA_GAP dibatasi ke fill SL bila bukti sah menunjukkan
sentuhan, adalah keputusan spesifikasi milik owner. Peninjau tidak mengusulkan kode.

### F2 — LOW, pra-ada: DATA_GAP sesudah bukti target-saja bisa mengisi di atas TP

Bar dengan open tidak terkonfirmasi menyentuh TP. Bar itu dengan benar tidak memberi TARGET. Tetapi quote
pemulihan di atas TP menghasilkan DATA_GAP di harga pasar, yang **lebih baik dari TP**. Ini lebih optimistis
daripada aturan engine sendiri: `TARGET_GAP` dibatasi di TP.

Reproduksi (`test_f2_*`, 2 xfail):

1. Bar 1 dengan open hilang: O 2000, **H 2009**, L 1999,5, C 2008,5.
2. Quote pemulihan bid 2009,00.

Hasil: **DATA_GAP 2008,95, +69,04**. Maksimum konservatif: TP 2006,25, +47,44.

Frekuensi di fuzz: 101 skenario (03B), 111 (M1).

### INFO

- **INFO-1 (03B, konservatif).** Quote tepat waktu yang **invalid** di batas berikutnya menggantikan `last_open`
  bila tiba sebelum bar terlambat-tapi-ditoleransi. Akibatnya TARGET bar itu ditolak walau open-nya
  terkonfirmasi (`test_info1_*`). Arah kesalahannya aman, dan sudah dimodelkan eksplisit di oracle.
- **INFO-2 (M1, label).** `ambiguous=True` juga dipasang pada bar yang open-nya tidak terkonfirmasi, padahal TP
  tidak eligible di bar itu (`test_info2_*`). Fill-nya tetap benar, yaitu SL dengan fallback
  `OHLC_STOP_MODEL`. Tetapi hitungan `ambiguous_fills` di registry 03C ikut menggelembung.
- **INFO-3 (handoff).** Perintah mutasi di handoff tidak menyertakan `--out` yang wajib, sehingga gagal
  dijalankan apa adanya.
- **INFO-4 (harness bukti).** `scripts/consolidated_release_iqa/conftest.py` tidak fail-closed. Dengan
  `IQA_CANDIDATE_ROOT=/nonexistent`, keenam probe tetap dikoleksi dan memakai `xauusd` mana pun yang bisa
  diimpor dari direktori kerja:

  | Direktori kerja | Hasil |
  |---|---|
  | `933cce5` | 6 passed |
  | `829528b` | 6 failed |

  Hasil kontrol baseline dengan cara ini bisa salah tanpa terlihat bila dijalankan dari direktori yang keliru.
  Peninjau sudah memverifikasi bahwa hasil kontrol di atas memuat modul dari checkout yang dimaksud.
- **Censoring.** Hasil yang diperiksa dan sudah benar:
  - M1 `finish` mencatat `INCOMPLETE/INPUT_ENDED_OPEN` tanpa trade.
  - Valuasi tetap dari close yang terkonfirmasi, bukan dari bar yang open-nya hilang.
  - Event sesudah `finish` ditolak (`ValueError`), jadi tidak ada fill fantom.
  - 03B tidak punya `finish`. `legacy_summary` melaporkan `incomplete=1` dan P&L 0 untuk posisi terbuka.

## Ringkasan yang terverifikasi

- Cacat CR-IQA-01 sebagaimana dirumuskan (dua atau lebih open tidak tepat waktu berturut-turut membuat breach di
  bar lengkap berikutnya terlewat) **sudah diperbaiki di kedua engine**. Bukti: enumerasi 403 rantai × 3 jenis
  breach × 2 sisi × 2 engine (4.836 kasus), fuzz 6.000 skenario-engine dengan oracle prefiks, mutasi S19/S20, dan kontrol baseline
  yang gagal 4.794 kali.
- Di semua jalur yang diuji, SL menang atas TP di bar yang sama. Open yang menembus SL diisi di open dengan
  slippage adverse. Sentuhan tepat SL dihitung sebagai stop. Waktu observasi sama dengan `available_at` bar.
  Pemulihan hanya terjadi di quote valid dan tepat waktu. Bukti target-saja tidak pernah menghasilkan TARGET.
- Tidak ada regresi di `tests/` maupun di paritas JS↔Python.

## Disposisi: **OPEN**

B1 belum bisa ditutup karena F0. Jalurnya berada di butir 4 handoff (bar tumpang tindih kalender, pemulihan di
quote valid), tingkatnya HIGH, dan tanda ekonominya sama persis dengan CR-IQA-01: stop yang teramati dilewati,
exit DATA_GAP menguntungkan. F0 bukan regresi dari perbaikan, tetapi menutup B1 berarti menyatakan kursor bukti
stop 03B sudah benar, dan pernyataan itu tidak benar untuk posisi yang melewati penutupan terjadwal.

Jalan menuju penutupan, semuanya keputusan owner atau engineering, bukan peninjau:

1. Perbaiki F0, atau putuskan secara tertulis bahwa keluaran 03B `legacy` tidak dipakai untuk keputusan apa pun
   sehingga F0 boleh diterima sebagai keterbatasan.
2. Putuskan F1/F2: pertahankan semantik "tanpa fill dari bar basi" sebagai keterbatasan yang tercatat, atau ubah
   spesifikasi DATA_GAP agar dibatasi oleh bukti sah.
3. Bila 1 dan 2 selesai tanpa mengubah kode lain, disposisi yang wajar adalah **CLOSED WITH LIMITATIONS**,
   dengan F1, F2, INFO-1, dan INFO-2 tercatat.

Laporan ini tidak mengotorisasi Phase 04. Urutan TRADING_PLAN §8 tetap berlaku.

## Adendum 9 Desember 2026 — perbaikan F0

Atas permintaan owner, sesi yang sama memperbaiki F0. **Akibatnya, sesi ini kini juga penulis perbaikan F0**,
sehingga tidak bisa lagi menjadi peninjau untuk perbaikan itu. Bagian review di atas tetap catatan bertanggal
untuk `933cce5`. F1, F2, dan INFO tidak diubah, karena itu keputusan spesifikasi milik owner.

**Perubahan.** Di `xauusd/research/replay.py` (`Execution.on_quote`): quote valid yang tidak memicu exit kini
memajukan `covered_until` dan `stop_covered_until` ke waktu quote. Ini meniru perilaku 03C M1
(`p.covered = now`). Dampaknya hanya ke jalur penutupan terjadwal, karena di jalur lain kedua kursor sudah sama
dengan waktu quote. Tes regresi engineering ditambahkan di
`tests/test_phase_03bc_stop_remediation.py::test_03b_resumes_stop_evidence_after_scheduled_reopen`
(stop/target/lanjut × long/short). Tanpa perbaikan: 6 gagal. Dengan perbaikan: lolos. Probe F0 di
`scripts/b1_review/test_b1_findings.py` diubah dari xfail menjadi tes biasa: 03B kini STOP −24,96, sama dengan M1.

**Hasil di cabang perbaikan** (Python 3.12.3, lingkungan sama):

| Suite | Hasil |
|---|---|
| `tests/` | **1.630 passed**, 5 skipped, 3 xfailed (sebelumnya 1.624 + 6 tes baru) |
| Paritas JS↔Python | cocok, 9 kasus, 420 trade, 30.000 bar (fixture web tidak menyentuh kode riset) |
| Probe konsekutif + stop coverage + fuzz takeover | 678 passed |
| `--dense scripts/coordinated_delta_iqa/research` | 46 passed (11 m 00 d) |
| `scripts/b1_review` | 7.968 passed, 13 xfailed (F1 ×11, F2 ×2) |
| `mutate_b1.py` | 20/22 killed; B04, B09 ekuivalen seperti sebelumnya |
| `mutate_delta.py --group research` (20 mutan) | either 20/20, implementer 16, independen 17. S07, S08, S15 (ambang seleksi walk-forward) selamat dari suite independen tanpa `--dense`, **identik di `933cce5`**, jadi bukan akibat perbaikan ini |

**Status.** F0 diperbaiki tetapi **belum ditinjau**. B1 tetap OPEN sampai: (a) perbaikan F0 ditinjau sesi yang
tidak menulisnya, atau diterima owner lewat D1; (b) owner memutuskan F1/F2.

## Adendum 9 Desember 2026 — keputusan owner atas F1 dan F2

Owner memutuskan **F1 (MEDIUM) dan F2 (LOW) diterima sebagai keterbatasan yang tercatat**. Semantik DATA_GAP
tidak diubah: sesudah bukti stop putus, tidak ada fill dari bar basi, dan quote valid berikutnya menutup posisi di
harga quote itu. Konsekuensinya harus tetap terlihat saat hasil dipakai:

- **F1.** P&L DATA_GAP bisa lebih baik dari −rugi rencana walau bar sah sesudahnya menyentuh SL. Termasuk
  variannya di 03B: bar telat-tapi-ditoleransi yang tiba sesudah quote batas.
- **F2.** P&L DATA_GAP bisa melebihi TP sesudah bukti target-saja.
- Kedua keterbatasan ini membuat P&L DATA_GAP **cenderung optimistis**. Diagnostik Phase 04 sebaiknya
  melaporkan jumlah dan porsi P&L dari exit DATA_GAP secara terpisah, sehingga bias ini tidak tersembunyi di
  angka total.
- Reproduksi persisnya tetap dikunci sebagai xfail strict di `scripts/b1_review/test_b1_findings.py`. Bila
  perilakunya berubah, tes itu menjadi XPASS dan gagal, sehingga keterbatasan ini tidak bisa hilang atau berubah
  diam-diam.

**Status B1 sesudah keputusan ini: tetap OPEN.** Satu syarat tersisa: perbaikan F0 (PR #41, di `main` sejak
`ff38fa3`) ditinjau sesi yang tidak menulisnya, atau diterima owner lewat D1. Setelah itu disposisi yang wajar
adalah **CLOSED WITH LIMITATIONS** (F1, F2, INFO-1, INFO-2). Log master, blocker matrix, checklist, dan
`progres.html` tidak diubah oleh sesi ini. Pembaruan di sana diserahkan ke sesi engineering.

## Adendum 9 Desember 2026 — penerimaan owner atas F0 (D1) dan disposisi akhir

Owner **menerima perbaikan F0 lewat jalur D1** (PR #41, di `main` sejak `ff38fa3`). Perbaikan itu ditulis oleh
sesi yang sama dengan peninjau dan **tidak ditinjau secara independen**. Statusnya karena itu dicatat sebagai
**"diterima owner"**, bukan "diverifikasi independen".

Risiko yang diterima owner secara eksplisit:

- Penulis dan peninjau perbaikan F0 adalah sesi dan model yang sama (Claude). Kesalahan yang luput dari penulis
  bisa luput juga dari pemeriksaan ini.
- Bukti perbaikan berasal dari penulisnya sendiri:
  - 6 tes regresi yang gagal tanpa perbaikan dan lolos dengan perbaikan;
  - probe F0 kini STOP −24,96 di 03B, sama dengan M1;
  - `tests/` 1.630 passed;
  - suite dense 46 passed;
  - CI PR #41 hijau.

**Disposisi B1: CLOSED WITH LIMITATIONS (diterima owner lewat D1).**

| Butir | Status |
|---|---|
| Cacat CR-IQA-01 (rantai open tidak tepat waktu) | diperbaiki, diverifikasi peninjau di `933cce5` |
| F0 (HIGH) — 03B sesudah penutupan terjadwal | diperbaiki di `ff38fa3`, **diterima owner (D1)**; sesudahnya diterima review independen (PR #46, lihat catatan di bawah) |
| F1 (MEDIUM), F2 (LOW) | keterbatasan tercatat, diterima owner; P&L DATA_GAP cenderung optimistis |
| INFO-1, INFO-2 | tercatat, tanpa tindakan |
| INFO-3 (perintah mutasi handoff tanpa `--out`), INFO-4 (conftest probe konsolidasi tidak fail-closed) | tercatat untuk sesi engineering |

Menutup B1 **tidak** mengotorisasi Phase 04. Phase 04 masih butuh data dan kalender yang qualified, spec broker
(B17), dan otorisasi tertulis owner (B5). Urutan TRADING_PLAN §8 tetap berlaku. Log master, blocker matrix,
checklist, dan `progres.html` tidak diubah oleh sesi ini; pembaruannya diserahkan ke sesi engineering.

**Catatan sesudahnya (v1.27, 9 Des).** Sesudah adendum ini ditulis, sesi lain yang tidak menulis perbaikan F0
meninjaunya ([XAUUSD_B1_F0_B16_REREVIEW.md](XAUUSD_B1_F0_B16_REREVIEW.md), PR #46). Verdict sesi itu: **DITERIMA**.
Perbaikan dinilai setara dengan 03C M1, dan mutan yang mencabut perbaikan maupun mutan yang hanya memajukan satu kursor
tertangkap. Peninjau itu masih model yang sama (Claude), jadi risiko kesalahan bersama tidak hilang sepenuhnya. Disposisi B1
tidak berubah: CLOSED WITH LIMITATIONS. Log master, blocker matrix, dan `progres.html` diperbarui di v1.27.

## Cara mengulang

```bash
# checkout terpisah
git worktree add --detach ../rev933 933cce5de043b2a7174465b4605703aba45b19e2
git worktree add --detach ../base829 829528b5afb49cf329c2c74c704bdc330cfb5ad0
cd ../rev933   # lingkungan sesuai bagian "Lingkungan"

# probe peninjau (target, lalu kontrol baseline)
IQA_CANDIDATE_ROOT=$PWD PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider \
    <repo>/scripts/b1_review                                 # 7967 passed, 14 xfailed
(cd ../base829 && IQA_CANDIDATE_ROOT=$PWD PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q \
    -p no:cacheprovider <repo>/scripts/b1_review)            # 4794 failed, 3173 passed, 14 xfailed
python -m pytest -q --runxfail <repo>/scripts/b1_review/test_b1_findings.py   # tampilkan temuan sebagai gagal

# mutasi peninjau
python <repo>/scripts/b1_review/mutate_b1.py --candidate "$PWD" --python "$(command -v python)" \
    --out /tmp/b1-mutants.json                               # 20/22 killed; B04, B09 ekuivalen

# mutasi handoff (dengan --out yang wajib)
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate "$PWD" --python "$(command -v python)" \
    --group research --only S19,S20 --out /tmp/xauusd-stop-mutations.json
```
