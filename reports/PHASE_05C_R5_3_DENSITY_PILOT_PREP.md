# Phase 05C-R5.3 — Rekonsiliasi residual R5.1, alat kepadatan tick, dan persiapan pilot dua jam

Basis: `main` @ `d439f64` (R5.2 sudah tergabung). Lingkup: collector tick diagnostik read-only
`xauusd/realtime/market_data/`. Tidak ada kode order, sinyal, strategi, `engine.py`, atau `web/` yang
disentuh. Tidak ada koneksi broker, terminal MT5, Windows, atau jaringan yang dipakai.

> **Semua angka di laporan ini SINTETIS** (Linux, Python 3.13.18, SQLite 3.53.1, 4 vCPU, feed
> tiruan dan jam virtual), kecuali yang secara eksplisit disebut "kode" atau "dokumen". Belum ada satu
> pun angka **DIUKUR DARI JOURNAL** pilot sungguhan. Status pilot tetap **NO-GO** sampai owner
> menandatangani persetujuan tertulis dan menjalankan runbook.

## 1. Rekonsiliasi residual R5.1

Sumber temuan: `reports/PHASE_05C_R5_1_INDEPENDENT_QA.md`, `reports/PHASE_05C_R5_1_IQA_FINDINGS.json`,
`reports/XAUUSD_CONSOLIDATED_RELEASE_READINESS_IQA.md` (DC-IQA-01), dan laporan R5.2.

**Temuan penting rekonsiliasi.** `XAUUSD_CONSOLIDATED_RELEASE_READINESS_IQA.md` §9/§13 menulis
"R51-IQA-01/02/03 remain closed". Penutupan itu berlaku untuk jalur collector
`origin/codex/coordinated-collector` (`6e2608d` … `a417d0c`; perbaikannya di `82f5177` dan
`9023a40`). Jalur itu bercabang dari kandidat R5.1 `5acf8ec` (merge-base dengan `main` = `5acf8ec`),
sejajar dengan R5.2, dan **tidak pernah digabung ke `main`** (`git merge-base --is-ancestor a417d0c HEAD`
→ bukan leluhur). Di `main`, `CaptureAckFailed`, `pending_config`, dan `recover(..., deadline_ns=...)`
tidak ada. Jadi **di `main` ketiganya masih terbuka**, dan R51-IQA-01 terbukti ulang oleh tes di bawah.

| Residual | Status di `main` | Bukti | Klasifikasi | Yang dibutuhkan |
|---|---|---|---|---|
| **R51-IQA-01** (LOW) — kegagalan ACK sesudah COMMIT tepat waktu tidak terklasifikasi | **TERBUKA** | Tes `test_r51_iqa_01_ack_failure_after_timely_commit_is_classified` (xfail *strict*): writer kedua memegang lock di antara COMMIT payload dan ACK → `OperationalError('database is locked')`, marker `capture_publication_pending` tertinggal, tanpa FAULT. Bila perbaikan digabung, tes ini menjadi XPASS dan memaksa pembaruan. | Terbuka-engineering (integrasi) | Gabungkan `9023a40`/`82f5177` ke atas R5.2 (bentrok di `TickJournal.append`: `_stored`/`_renewing` vs ACK baru, dan di loop `tick_capture`). Sementara itu: kontrol operasional satu writer (runbook §1.4). |
| **R51-IQA-02** (LOW) — kode pra-R5.1 bisa mengekspor journal yang dikarantina | **TERBUKA** | Probe scratch (tidak di-commit): `replay_ticks` dari arsip R5 `4bd6979` terhadap journal R5.2 yang dikarantina gagal `KeyError`, hanya karena BATCH ringkas; `replay_ticks` `main` menolak `CAPTURE_PUBLICATION_UNCONFIRMED`. Itu kebetulan, bukan gerbang: BATCH kecil/kosong tetap JSON polos. Pembaca baru `tick_density` menolak journal dikarantina (tes `karantina_publikasi`). | Terbuka-engineering + **butuh owner** | Kontrol deployment: satu checkout terpatok (runbook §1.3). Gerbang skema (`pending_config`) ada di `82f5177`, belum digabung. |
| **R51-IQA-03** (INFO) — commit recovery tanpa deadline publikasi | **TERBUKA** | Kode: `tick_capture.py` memanggil `journal.recover(interval, pages, now, checkpoint, failure=failure)` tanpa `deadline_ns`. | Terbuka-engineering (integrasi) | Perbaikan ada di `9023a40`, belum digabung. Dampak hanya data diagnostik. |
| **DC-IQA-01** (MEDIUM) — recovery melewati batas 150 ms (`RECOVERY_TIMEOUT = 0.15`) | **TERBUKA/BLOCKED** | Dokumen: `XAUUSD_CONSOLIDATED_RELEASE_READINESS_IQA.md` §9 dan `XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md` B8. Tidak bisa diukur di cloud. | **Butuh mesin Windows owner** | Pengukuran timing native (runbook delta tersendiri). Pilot dua jam tidak menutupnya. |
| **Storage ~1,1 GiB/hari** (IQA-R3-07) | **Ditangani sebagian oleh R5.2** | `tests/realtime/test_phase_05c_r5_2_storage.py` lulus di run ini. Ukur ulang SINTETIS (§3): 3.833 B/poll pada 4 tick/s ≈ 0,30 GiB/hari (dulu 1,1); tetapi pada 20 tick/s masih 13.813 B/poll ≈ 1,08 GiB/hari. Tidak ada retensi/rotasi; pertumbuhan hanya dibatasi fail-stop `STORAGE_JOURNAL_BUDGET`. | Densitas asli **butuh owner**; retensi/rotasi terbuka-engineering (sengaja ditunda di R5.2 §5) | Pilot + alat R5.3 untuk angka DIUKUR DARI JOURNAL. Perbaikan kecil R5.3: §2.2. |
| **Clock drift asimetris** (IQA-R3-04, +2 s/−250 ms) dan provider UTC tunggal (IQA-R3-03) | **Ditangani R5.2 (sintetis)** | `tests/realtime/test_phase_05c_r5_2_clock.py` dan `test_phase_05c_r5_2_integration.py` lulus di run ini: ±100 ms per langkah, ±250 ms kumulatif, re-attestation tiap 300 s, kuorum dua provider. | Verifikasi native **butuh owner** | Perilaku W32Time/QPC dan kedua provider di host target belum diukur. |
| **Linux child containment** (R5.1 §4 baris 8; IQA-R3-10) | **TERBUKA, tidak disentuh R5.2** | `sdk_worker.py` terakhir berubah di `4bd6979`. IQA R5.1: cucu proses selamat dari kill di Linux; pembersihan bergantung pada Job Object Windows. | Linux: terbuka-engineering, prioritas rendah (paket `MetaTrader5` hanya Windows, Linux bukan target pilot). Windows: **butuh owner** | Uji Job Object kill-on-close di host target (prasyarat IQA §8 no. 1). |
| **Recovery** (karantina tanpa prosedur pemulihan; recovery di bawah overload belum diukur ulang) | **TERBUKA** | IQA R5.1 §4 baris 4 dan 6. Tidak ada alat rebuild journal dari input eligible. | Alat rebuild: terbuka-engineering. Kinerja native: **butuh owner** | Runbook melarang membersihkan marker di tempat; sesi baru selalu memakai journal baru. |

Tidak ada residual yang saya nyatakan PASS tanpa tes. "Ditangani R5.2" di atas berarti tes R5.2 lulus
di lingkungan sintetis ini, bukan bahwa perilaku native sudah terverifikasi.

## 2. Perubahan R5.3

### 2.1 Alat kepadatan tick: `xauusd/realtime/market_data/tick_density.py`

Dipilih sebagai modul (bukan `scripts/`) supaya owner menjalankannya dari checkout terpatok dengan
`python -m xauusd.realtime.market_data.tick_density`, tanpa trik `sys.path`, dan memakai impor yang
sama dengan collector.

- **Baca-saja.** Membuka journal lewat `storage_limits.open_readonly` (URI `mode=ro`; ditambah
  `immutable=1` bila tidak ada sidecar). Ukuran berkas diambil sebelum koneksi dibuka. Tes memastikan
  SHA-256 dan daftar berkas folder tidak berubah, dan berkas `chmod 444` tetap terbaca.
- **Memakai kodek yang ada.** Setiap payload BATCH/RECOVERY didekode dengan `decode_payload`, lalu
  fold tick (maks multiplicity per `(event_ms, fingerprint)`) dicocokkan dengan tabel `ticks`. Tidak ada
  dekoder baru.
- **Fail-closed**, kode keluar 1: `integrity_check` gagal, bukan tick journal, karantina publikasi
  (`CAPTURE_PUBLICATION_UNCONFIRMED`), settings rusak, jenis input asing, payload rusak/kodek tak
  dikenal, `ticks` tidak konsisten dengan halaman input, tick di luar jendela, error SQLite. Kode 3 untuk
  journal kosong (tanpa BATCH/jendela/tick). Kegagalan tidak menghasilkan angka parsial.
- **Keluaran.** Ringkasan teks di stdout dan JSON opsional (`--json`, berkas baru saja, tidak menimpa
  bukti): tick per detik dan per menit (median, p95, p99, max; nearest-rank; detik tanpa tick = 0) untuk
  seluruh jendela dan per jam UTC; 5 celah antar tick terpanjang beserta waktunya; byte journal per tick,
  byte payload per tick (tersimpan dan kanonik, rasio kodek); byte per poll (`measured_bytes_per_poll`
  yang sudah ada); proyeksi MiB per 2 jam dan per 24 jam; rekomendasi `recommend_limits` untuk 2 dan
  24 jam; perbandingan dengan `--journal-budget-mib/--min-free-mib` yang dipakai; ringkasan kesehatan
  (clock trust, status interval recovery, alasan kualitas menit, FAULT per alasan).
- **Tanpa data mentah.** JSON tidak memuat harga, login, atau server (dikunci tes); hanya nama berkas,
  SHA-256, simbol, dan agregat.
- **Label.** `DIUKUR DARI JOURNAL` hanya untuk journal berbentuk pilot (kebijakan attestation aktif,
  `DEMO LIVE`, `CLOCK_ATTESTED` berkuorum ≥ 2) dan tanpa `--sintetis`. Selainnya `SINTETIS`. Journal
  non-pilot hanya bisa dibuat jalur fixture/tes. Batasannya: tes yang memakai provider UTC palsu
  menghasilkan journal berbentuk pilot, jadi label tidak membuktikan asal MT5; asal dibuktikan SHA-256
  journal dan log owner. Tes pilot sintetis memakai `--sintetis`.

### 2.2 Perbaikan kecil: `storage_limits.open_readonly`

Bug: `measured_bytes_per_poll` (dipakai `tick_capture sizing --from-journal`) membuka journal dengan
`mode=ro`. Pada journal WAL yang sudah berhenti bersih, SQLite tetap membuat `-wal` (0 B) dan `-shm`
(32 KiB) yang tertinggal setelah koneksi ditutup. Akibatnya alat "read-only" menulis ke folder pilot,
dan pengukuran kedua bertambah 32 KiB. Perbaikan: helper `open_readonly` membuka `immutable=1` bila
tidak ada sidecar; bila ada (`-wal`, `-shm`, atau `-journal`), tetap `mode=ro` biasa agar WAL writer
yang masih jalan ikut terbaca. Dikunci oleh `test_sizing_measurement_leaves_no_sidecars_and_is_repeatable`
dan `test_open_readonly_reads_committed_wal_of_a_running_writer`. Tidak ada perubahan pada
`StorageLimits.inspect`, `WRITE_RESERVE`, `check_replay_space`, atau rumus sizing.

### 2.3 Runbook pilot: `docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md`

Prasyarat (persetujuan tertulis owner dengan templat, akun DEMO, satu checkout terpatok untuk
R51-IQA-02, kontrol satu writer untuk R51-IQA-01), langkah PowerShell, batas waktu dua jam dengan
Ctrl+C, tujuh kriteria abort, pengukuran offline (alat R5.3, `sizing --from-journal`, replay), daftar
bukti yang boleh dan tidak boleh dikirim, serta pernyataan tegas tidak ada order dan tidak ada sinyal.
Semua flag diperiksa terhadap `--help` yang sebenarnya: `mt5-batch` (`--db --symbol
--environment {DEMO LIVE} --poll-seconds --closures --reconcile-bid --min-free-mib
--journal-budget-mib --utc-provider --reattest-seconds`), `sizing`, `replay`, dan `tick_density`.
`mt5-batch` **tidak punya** flag durasi, jadi batas waktu ditegakkan operator. Satu kalimat rujukan
ditambahkan di `docs/PHASE_05C_WINDOWS_DEPLOYMENT.md`.

## 3. Angka SINTETIS dari alat baru

Journal dibangkitkan `scripts/measure_phase_05c_r5_2_storage.py --profile random --polls 1800`
(collector operasional sintetis R5.2, tick ~ Poisson), lalu diukur dengan `tick_density`. Semua
berlabel **SINTETIS** oleh alat itu sendiri (journal non-pilot). Byte per poll cocok dengan angka R5.2
(3.832 vs 3.833 hanya beda pembulatan `round` vs `ceil`).

| Densitas sintetis | Tick/s median / p95 / p99 / max | Tick/menit median / p95 / max | Celah terpanjang | Byte/tick journal | B/poll | Proyeksi 2 jam | Proyeksi 24 jam | Rekomendasi 2 jam (budget / min-free / ruang awal, MiB) |
|---:|---|---|---:|---:|---:|---:|---:|---|
| 1 | 1 / 3 / 4 / 6 | 59 / 71 / 75 | 9.228 ms | 2.035,7 | 2.064 | 13,8 MiB | 166,0 MiB | 189 / 378 / 695 |
| 4 | 4 / 8 / 10 / 13 | 237 / 276 / 282 | 2.450 ms | 932,1 | 3.833 | 25,7 MiB | 308,2 MiB | 213 / 426 / 767 |
| 10 | 10 / 15 / 18 / 25 | 591 / 638 / 641 | 1.098 ms | 706,1 | 7.246 | 48,6 MiB | 582,8 MiB | 260 / 520 / 908 |
| 20 | 20 / 28 / 31 / 36 | 1.197 / 1.249 / 1.259 | 586 ms | 672,0 | 13.813 | 92,6 MiB | 1.111,0 MiB | 350 / 700 / 1.178 |

Jendela tiap journal 1.844 detik (30 menit penuh). Proyeksi linier dari ukuran berkas, termasuk
overhead skema, jadi untuk journal pendek sedikit berlebihan (konservatif). Rasio kodek
(kanonik/tersimpan) 2,3× pada 1 tick/s sampai 8,6× pada 20 tick/s. Budget untuk runbook diambil dari
baris 20 tick/s (terburuk): `--journal-budget-mib 350 --min-free-mib 700`, ruang awal ≥ 1.178 MiB.

## 4. Hasil tes

Tes baru `tests/realtime/test_phase_05c_r5_3_density.py`: **25 lulus, 1 xfail (strict)**. Isinya:
- hitungan tangan journal 120 detik yang melintasi batas jam 18:00Z (12 tick, 11 baris unik, per detik
  median 0 / p95 0 / p99 3 / max 4, per menit [7, 5], per jam, 5 celah terpanjang 48.500 … 100 ms,
  celah tepi), ukuran dan proyeksi, serta ringkasan kesehatan;
- journal dari collector operasional R5.2 (3 tick/detik → per detik 3/3/3/3, per menit 180, celah 398 ms),
  label, baca-saja (SHA-256 dan daftar berkas tetap, berkas read-only), perbandingan budget;
- journal berbentuk pilot (provider palsu) → `DIUKUR DARI JOURNAL`, `--sintetis` → `SINTETIS`;
  kebijakan pilot tanpa kuorum → `SINTETIS`;
- journal kosong (tanpa input, BATCH tanpa tick, cursor dimajukan tanpa BATCH) → exit 3;
- 12 bentuk kerusakan → exit 1 tanpa angka: bit-flip payload ringkas, kodek tak dikenal, JSON rusak,
  jenis input asing, tick hilang, multiplicity diubah, settings rusak, karantina publikasi, berkas
  terpotong, bukan SQLite, nol byte, berkas tidak ada;
- CLI lewat subprocess (exit 0/1/2/3, JSON = `measure`, bukti tidak ditimpa);
- `open_readonly` dan `measured_bytes_per_poll` tidak meninggalkan sidecar.

Mutasi manual (13 mutan pada alat dan `open_readonly`: rank persentil, cek konsistensi `ticks`,
cek karantina, `immutable`, bobot multiplicity, detik nol, menit parsial, kuorum label, payload rusak,
celah tepi, cek BATCH, cek tick kosong, urutan seri celah): **13/13 mati**.

`python3 -m pytest tests/realtime -q`:

| Run | Lulus | Gagal | Skip | Xfail |
|---|---:|---:|---:|---:|
| Baseline `main` @ `d439f64` (sebelum perubahan) | 592 | 4 | 5 | 0 |
| Sesudah R5.3 | 617 | 4 | 5 | 1 |

Selisih +25 lulus dan +1 xfail persis sama dengan tes baru. Keempat kegagalan identik di kedua run dan **disebabkan `web/quantlab/dist` tidak dibangun** di
lingkungan ini (`RuntimeError: Directory '.../web/quantlab/dist' does not exist`):
`test_phase_05c_market_data.py::test_dashboard_api_opt_in_and_execution_isolation[SYNTHETIC|DEMO LIVE|LIVE]`
dan `test_phase_05c_r_independent_qa.py::test_batch_db_cannot_feed_dashboard_or_execution_api`. CI
(`pages.yml`) membangun dashboard sebelum `pytest tests/`.

## 5. Yang butuh owner

1. **Keputusan dan persetujuan tertulis** untuk pilot dua jam (runbook §1.1). Tanpa itu: NO-GO.
2. **Pilot di Windows + MT5 demo** sesuai runbook, lalu kirim `densitas-*.json`, `sizing-*.json`,
   SHA-256 journal, potongan log yang disanitasi, dan versi. Ini satu-satunya jalan mengganti angka
   SINTETIS di §3 dengan angka DIUKUR DARI JOURNAL.
3. **Kontrol deployment R51-IQA-02**: satu checkout terpatok, checkout lama dihapus atau tidak dipakai.
4. **DC-IQA-01**: pengukuran timing recovery native (di luar pilot ini).
5. **Job Object Windows / IQA-R3-10**, **W32Time/QPC dan provider UTC** di host target.
6. **Keputusan integrasi** `codex/coordinated-collector` (R51-IQA-01/02/03) ke atas R5.2. Ini pekerjaan
   engineering, tetapi menyentuh jalur publikasi yang sudah diaudit, jadi sebaiknya diputuskan owner dan
   diaudit ulang secara sempit sesudahnya.

## 6. Batasan

- Semua bukti SINTETIS di Linux. Densitas tick XAUUSD asli, ukuran halaman `copy_ticks_from`,
  frekuensi FAULT/RECONNECT, dan perilaku WAL/NTFS belum diukur.
- Label alat tidak membuktikan asal MT5 (lihat §2.1).
- `open_readonly` dengan `immutable=1` mengasumsikan collector sudah berhenti (runbook mewajibkannya).
  Bila writer mulai tepat saat pembacaan, `integrity_check`/konsistensi `ticks` akan gagal tertutup,
  tetapi itu tidak dijamin untuk setiap interleaving.
- Tidak ada perubahan pada guard publikasi, epoch writer, attestation, kodek, `OVERLAP_MS`,
  `RECOVERY_ATTEMPTS`, maupun parameter keselamatan lain. Tidak ada workflow CI khusus R5.2/R5.3;
  tes baru ikut berjalan lewat `pytest tests/` di `pages.yml`.
- Tidak ada order, sinyal, atau koneksi broker dalam pekerjaan ini.
