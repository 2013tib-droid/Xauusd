# Phase 05C-R5.2 — Envelope jam simetris dan re-attestation UTC berkala

Basis: kandidat R5.1 `5acf8ec`. Lingkup: temuan audit independen R5.1 soal
drift jam asimetris (+2 s / −250 ms), attestation UTC satu kali per start
journal, dan provider UTC tunggal yang tidak diungkap (F-10). Collector tetap
diagnostik, read-only, akun demo. Tidak ada kode order, sinyal, atau strategi
yang disentuh.

**Kesimpulan tetap sama dengan audit:** waktu yang dicatat collector memadai
untuk diagnostik M15 dan **tidak boleh** disajikan sebagai waktu presisi tick.

## 1. Envelope wall-vs-monotonic

`ReadClock.sample` (`xauusd/realtime/market_data/batch.py`) membandingkan
selisih wall clock dan selisih monotonic terhadap dua titik: sampel sebelumnya
(`previous`) dan anchor (sampel pada attestation eksternal terakhir yang
sukses).

| Pembanding | R5.1 (lama) | R5.2 (baru) |
|---|---|---|
| Per langkah, wall mendahului monotonic | ≤ 2 s (`CLOCK_TOLERANCE_NS`) | ≤ 100 ms (`STEP_TOLERANCE_NS`) |
| Per langkah, wall tertinggal dari monotonic | ≤ 250 ms | ≤ 100 ms |
| Kumulatif vs anchor, wall mendahului | ≤ 2 s | ≤ 250 ms (`ANCHOR_TOLERANCE_NS`) |
| Kumulatif vs anchor, wall tertinggal | ≤ 250 ms | ≤ 250 ms |
| Anchor diperbarui | tidak pernah (hanya sampel pertama) | hanya setelah attestation eksternal sukses (`ReadClock.reanchor`) |
| Regresi wall (`CLOCK_REGRESSION`) | ditolak | ditolak (tidak berubah) |
| Regresi monotonic | ditolak | ditolak (tidak berubah) |

Batas inklusif: tepat di batas diterima, batas + 1 ns ditolak, di kedua arah
(dikunci oleh tes matriks).

Justifikasi angka:

- **Per langkah 100 ms.** Dua sampel berurutan terpisah paling lama satu
  siklus poll/back-off (≤ ~30 s). Slew NTP/W32Time maksimum yang lazim
  (500 ppm) hanya menggeser wall 15 ms dalam 30 s; satu tick timer Windows
  ~15,6 ms. 100 ms memberi ruang untuk preempsi di antara dua pembacaan jam,
  dan apa pun yang lebih besar diperlakukan sebagai *step* jam.
- **Kumulatif 250 ms.** Dengan interval re-attestation default 300 s,
  250 ms setara ~833 ppm — di atas plafon slew 500 ppm, sehingga koreksi NTP
  yang sah tidak memicu fault. Batas belakang (−250 ms) sama dengan R5.1; yang
  diketatkan adalah sisi depan (2 s → 250 ms). Tidak ada sisi yang dilonggarkan.
- Interval > 500 s masih diizinkan (sampai 900 s), tetapi pada slew maksimum
  bisa memicu `CLOCK_SKEW`. Itu fail-closed (collector berhenti), bukan tidak
  aman.

Nama `CLOCK_TOLERANCE_NS` dipertahankan agar impor lama tidak patah; nilainya
sekarang alias dari batas kumulatif (250 ms).

Galat terhadap UTC sejati setelah perubahan ini: ketidakpastian attestation
(≤ ±(750 ms + RTT/2), RTT ≤ 500 ms → ≤ ±1 s) ditambah ≤ 250 ms drift sejak
anchor. Karena setiap re-attestation kembali memeriksa jam host terhadap UTC
eksternal, drift tidak bisa menumpuk melewati ketidakpastian attestation.

## 2. Re-attestation berkala

- Collector pilot (`tick_capture._collect` dengan `reference_provider`)
  menyimpan `attested_ns` (monotonic) dari attestation terakhir yang sukses.
- Di awal setiap siklus, sebelum BATCH/RECOVERY/NATIVE apa pun, jika
  `timer_ns() − attested_ns ≥ reattest_ns`: minta observasi UTC baru, ambil
  sampel jam, `journal.attest(..., renew=True)`, lalu **baru**
  `clock.reanchor(clock.previous)`. Urutannya memastikan anchor hanya bergeser
  setelah evidence tertulis durable.
- Interval: `--reattest-seconds`, default 300 s, rentang 60–900 s
  (`check_reattest_seconds`).
- Gagal saat jatuh tempo — provider tak terjangkau (exception apa pun dari
  provider diubah jadi `CLOCK_REFERENCE_UNAVAILABLE`), mismatch, provider
  tidak sepakat, replay challenge — menjadi `ClockAnomaly`. Handler yang ada
  menulis `FAULT` dengan `clock_latch: true` → `clock_trust = UNTRUSTED`, dan
  karena mode pilot, collector berhenti (`clock_trust=UNRESOLVED`). Tidak ada
  BATCH/RECOVERY baru sampai attestation baru sukses (yaitu start ulang
  dengan attestation awal yang segar). Mekanisme latch tidak diubah.
- Keterlambatan maksimum: pemeriksaan jatuh tempo dilakukan per siklus, jadi
  satu siklus yang sedang berjalan (dibatasi anggaran baca/recovery yang ada)
  bisa selesai sedikit melewati jatuh tempo sebelum re-attestation berikutnya.

### Epoch writer

- Attestation awal (bukan renewal) tetap menaikkan epoch dan memagari writer
  lama — perilaku R5.1 tidak berubah.
- Renewal (`renew=True` → `_renewing`) **tidak** menaikkan epoch, sehingga
  writer yang sama tidak membuat dirinya sendiri "stale".
- Renewal hanya diterima dari pemilik epoch saat ini (`owner`) pada journal
  dengan kebijakan attestation; selain itu `RuntimeError("Stale batch
  collector")`. Writer lain tidak bisa memakai renewal untuk mengambil alih,
  dan writer lama yang sudah dipagari tidak bisa memperbarui diri.
- Renewal ditolak (`CLOCK_UNTRUSTED`) bila journal sudah ter-latch: renewal
  tidak pernah menghapus latch.
- Challenge renewal tetap masuk `pilot_utc_challenges`; challenge yang dipakai
  ulang → `CLOCK_ATTESTATION_REPLAY` dan transaksi di-rollback.
- Evidence renewal diberi `"renewal": true`.

Perubahan di `tick_journal.py` dibatasi ke `attest` dan cabang
`CLOCK_ATTESTED` di `append` (parameter baru `_renewing`). `encode`,
`_encode_pages`, `replay_ticks`, dan `storage_limits.py` tidak disentuh.

## 3. Provider UTC: dikonfigurasi, diungkap, multi-provider

Provider default (diungkap di kode, `--help`, log start, dan dokumentasi
`docs/PHASE_05C_WINDOWS_DEPLOYMENT.md`):

| Provider | URL | Status yang diharapkan |
|---|---|---|
| Google | `https://www.google.com/generate_204` | 204 |
| Cloudflare | `https://www.cloudflare.com/cdn-cgi/trace` | 200 |

Bisa diganti dengan `--utc-provider URL` (diulang per provider; hanya
`https://host/path` polos, tanpa port/query/userinfo). Minimal dua host
berbeda.

Desain yang dipilih: **semua provider harus setuju (kuorum = semua yang
dikonfigurasi, minimal 2), tanpa fallback.** Alasannya: fallback berurutan
berarti satu provider yang salah atau dibajak cukup untuk meng-attest jam;
kuorum penuh berarti satu provider yang tidak tersedia cukup untuk
menghentikan collector. Untuk alat diagnostik dengan uang sungguhan di
belakangnya, berhenti lebih murah daripada percaya pada jam yang salah.

`UTCConsensus.check`:
1. Minimal dua observasi, host berbeda, satu challenge yang sama
   (`CLOCK_ATTESTATION_QUORUM`).
2. Offset UTC−monotonic tiap pasangan provider harus berbeda tidak lebih dari
   jumlah ketidakpastian keduanya (`CLOCK_ATTESTATION_DISAGREEMENT`).
3. Setiap provider secara independen harus menempatkan jam host di dalam
   ketidakpastiannya sendiri, plus batas RTT ≤ 500 ms, umur ≤ 15 s, format
   challenge (`CLOCK_ATTESTATION_MISMATCH`). Ini setara dengan syarat jam host
   berada di irisan interval semua provider; langkah 2 secara matematis sudah
   tersirat oleh langkah 3, tetapi diperiksa lebih dulu agar alasan penolakan
   (provider saling tidak sepakat vs jam host salah) terbaca di journal.

Evidence `CLOCK_ATTESTED` memuat `source` (semua URL), `quorum`,
`providers` (evidence per provider termasuk `source`, RTT, umur,
ketidakpastian), `disagreement_ns`, dan `challenge`.

`UTCObservation` tetap ada dan kompatibel (argumen kelima `source` opsional,
default URL Google lama), sehingga tes dan probe lama tetap jalan. Journal
sendiri menerima objek apa pun yang punya `check()`; kuorum dipaksakan oleh
jalur produksi `collect()` → `acquire()`. Jalur sintetis (`collect_synthetic`)
tetap bisa memakai observasi tunggal untuk fixture.

## 4. Tes

File baru `tests/realtime/test_phase_05c_r5_2_clock.py` (42 kasus, semua
sintetis, tanpa jaringan — HTTPS dipalsukan lewat parameter `connect`):

- matriks batas per langkah dan kumulatif: batas −1 ns, tepat, +1 ns, wall
  mendahului dan tertinggal;
- simetri vonis untuk 7 besaran lead (0 s/d 1 jam);
- langkah +1,999 s yang dulu diterima sekarang ditolak; regresi wall dan
  monotonic tetap ditolak;
- `reanchor` hanya menerima sampel terbaru;
- konsensus: evidence mencatat semua provider, provider tidak sepakat →
  tolak, provider sepakat tapi jam host salah → tolak, satu provider / host
  sama / challenge terpisah → tolak;
- validasi konfigurasi provider dan interval; `acquire` memakai satu challenge
  untuk semua provider; provider gagal (status, transport, tanpa Date, Date
  rusak) → `CLOCK_REFERENCE_UNAVAILABLE`;
- journal: writer yang re-attest tetap pemilik (epoch tetap 1), writer lain
  yang belum attest tidak bisa renew dan tidak bisa publish, attestation baru
  dari writer lain memagari pemilik lama, renewal tidak menghapus latch,
  replay challenge saat renewal ditolak;
- collector: drift 40 ms/poll ter-latch tanpa re-attestation, tetapi berjalan
  TRUSTED dengan re-attestation (epoch tetap, BATCH berlanjut setelah renewal
  terakhir); re-attestation jatuh tempo gagal (provider tak terjangkau,
  mismatch, replay) → FAULT `clock_latch`, UNTRUSTED, collector berhenti, dan
  collector berikutnya tidak menerbitkan apa pun;
- `collect()` menolak satu provider atau interval di luar rentang sebelum
  connect.

Mutasi manual (11 mutasi pada kode baru: owner check renewal, epoch renewal,
latch renewal, reanchor di collector, pemeriksaan jatuh tempo, batas per
langkah, batas kumulatif, syarat `reanchor`, cek ketidaksepakatan, cek host
unik, pembungkus exception provider): semuanya dimatikan oleh tes baru.

### Hasil

- `python3 -m pytest tests/realtime -q -k 05c`: **4 failed, 209 passed,
  5 skipped** (baseline 4 failed, 167 passed, 5 skipped; +42 tes baru; 4
  kegagalan sama dengan baseline, karena `web/quantlab/dist` tidak ada).
- `python3 -m pytest tests/ -q`: **4 failed, 881 passed, 5 skipped** — 4
  kegagalan yang sama.
- `qa/phase_05c_r5/test_independent.py` (dengan `IQA_R4_CHECKOUT` diisi
  arsip `1e05168`): 2 failed, 17 passed — persis dua varian
  `test_publication_after_watchdog_expires[...]` yang memang diharapkan gagal
  oleh `check_phase_05c_r5_1_evidence.py probes`.
- Tidak ada tes lama yang diubah.

### Probe auditor R5.1 (`qa/phase_05c_r5_1_iqa/test_iqa_clock_isolation.py`)

Dijalankan terhadap hasil ini: 26 lulus, 4 gagal. Keempatnya berubah karena
perilaku asimetris memang diperbaiki:

| Probe | Assertion lama | Perilaku baru | Alasan |
|---|---|---|---|
| `test_single_wall_step[fwd_within]` | step +1999 ms diterima | ditolak `CLOCK_SKEW` | batas per langkah ±100 ms |
| `test_single_wall_step[lag_249ms]` | lag −249 ms diterima | ditolak `CLOCK_SKEW` | batas per langkah ±100 ms (simetris) |
| `test_slow_drift_trips_against_anchor_not_just_previous` | 19 × +100 ms diterima, trip di ~2 s | trip di langkah ke-3 (300 ms > 250 ms) | batas kumulatif ±250 ms |
| `test_tolerance_constant_is_two_seconds` | `CLOCK_TOLERANCE_NS == 2 s` | 250 ms | konstanta sengaja diketatkan; probe memang dibuat untuk menandai perubahan |

Probe `fwd_beyond`, `lag_251ms`, `below_previous_1ms`,
`monotonic_ahead...`, regresi monotonic, semua probe attestation, dan semua
probe isolasi (tanpa simbol trading, whitelist worker, account guard
`tradeapi_disabled`/`ACCOUNT_TRADE_MODE_DEMO`) tetap lulus.

### Dampak CI

`.github/workflows/phase-05c-r5-1.yml` dan
`scripts/check_phase_05c_r5_1_evidence.py` tidak diubah. Workflow itu
dipatok ke kandidat R5.1 (pemicu branch `codex/phase-05c-r5-1-...`, cek
`HEAD^ == 4bd6979`) dan mode `identities` membatasi file yang boleh berubah
terhadap `4bd6979`. Branch ini mengubah `batch.py`, `utc_reference.py`,
dokumentasi, dan menambah tes/laporan, jadi pemeriksaan itu **akan gagal**
bila dijalankan pada branch ini. Tidak ada tes lama yang dihapus atau diganti
nama (identitas lama seharusnya tetap utuh; hanya ditambah 42), tetapi
hitungan 887 tidak saya jalankan ulang di sini. Fase R5.2 butuh workflow/pemeriksa evidence sendiri — belum
dibuat di sini.

## 5. Yang TIDAK dikerjakan

- Tidak ada NTP/NTS atau Roughtime; sumber tetap header HTTP `Date`
  (resolusi 1 s). Ketidakpastian ±(750 ms + RTT/2) tidak berubah.
- `PROVIDER_ALLOWANCE_NS` (250 ms) tetap asumsi pilot, belum dikualifikasi.
- Cek drift 2 s pada jalur `clock_attestation` supervised non-pilot
  (`tick_capture.py`, cabang `elif supervised`) tidak diubah — jalur itu untuk
  fixture, bukan pilot.
- Batas waktu attestation tidak ditegakkan di level journal (journal tidak
  menyimpan monotonic); penegakan jatuh tempo ada di collector.
- Tidak ada perubahan pada encoding payload, storage limits, guard publikasi
  R5.1, account guard, maupun `xauusd/engine.py`, strategi, atau `web/`.
- Tidak ada workflow CI R5.2.

## 6. Risiko sisa

- **Semua bukti di sini SINTETIS dan berjalan di Linux.** Perilaku
  `time.monotonic_ns` (QPC) dan `datetime.now(timezone.utc)` di Windows,
  serta cara W32Time melakukan slew/step, **belum diverifikasi**. Batas
  100 ms/250 ms diturunkan dari angka slew umum, bukan dari pengukuran di host
  target.
- Provider default belum diuji dari host target: ketersediaan, latensi, dan
  offset `www.cloudflare.com/cdn-cgi/trace` maupun `www.google.com` terhadap
  referensi terkualifikasi belum diukur. Respons nyata `cdn-cgi/trace`
  (status 200, satu header `Date`, tanpa `Age`) diasumsikan dari perilaku
  umum, tidak diuji di sesi ini.
- Kuorum penuh menurunkan ketersediaan: gangguan pada salah satu provider
  menghentikan collector (by design).
- Kedua provider default adalah CDN besar; kesepakatan keduanya tidak
  membuktikan independensi sumber waktu upstream mereka.
- Interval di atas ~500 s dapat memicu `CLOCK_SKEW` palsu saat slew maksimum
  (fail-closed).
- Waktu collector cukup untuk diagnostik M15, **bukan** waktu presisi tick.
