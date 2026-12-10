# Review independen Q7 — integrasi C1 (R51-IQA-01/02/03 di atas R5.2)

**Tanggal:** 10 Desember 2026. **Basis:** `main` = `a5a0c91` (merge PR #63, v1.34). **Branch review:**
`claude/q7-xauusd-r51-iqa-review-phb55k`. **Lingkup:** log §2a Q7, laporan penulis
[`PHASE_05C_R51_IQA_INTEGRATION.md`](PHASE_05C_R51_IQA_INTEGRATION.md) §4–5, merge PR #60 (`75dd179`, 0 review).

**Kode produksi tidak diubah.** Yang ditambahkan: laporan ini, tes
`tests/realtime/test_phase_05c_q7_c1_independent.py` (37 tes, 1 di antaranya xfail strict), runner mutan
`tests/independent/q7_c1_mutants.py`, dan pembaruan catatan proyek (log v1.38, karena v1.35–1.37 sudah dipakai PR #64, #66 dan #67 yang muncul saat review ini berjalan; blocker matrix B13, `web/progres.html`).

**Independensi.** Peninjau adalah sesi Claude Code cloud terpisah yang tidak menulis C1 (PR #60) maupun C4. Peninjau
**bukan manusia** dan berasal dari keluarga model yang sama dengan penulis, jadi independensinya hanya independensi sesi
dan bukti. Semua journal di sini **sintetis** dan sekali pakai (`tmp_path`). Tidak ada data pasar, backtest, pilot,
akuisisi data, atau holdout. Lingkungan: Linux, Python 3.13.18, `requirements*.txt` terpasang, dashboard di-build
(`npm ci && npm run build --prefix web/quantlab`). Bukan pin CI dan **bukan Windows native**.

## 1. Ringkasan

| Butir | Verdict |
|---|---|
| R51-IQA-01 — klasifikasi ACK | **DITERIMA.** Transaksi ACK punya `BEGIN IMMEDIATE` sendiri. Semua `sqlite3.Error` (4 kelas × 4 titik: BEGIN, DELETE marker, UPDATE settings, COMMIT) menjadi `CaptureAckFailed("CAPTURE_ACK_FAILED")` dengan `__cause__` asli, dan karantina tetap utuh. Collector menangkapnya di jalur BATCH **dan** RECOVERY. Satu jalur lolos di sisi collector: **Q7-F1 (LOW)**. |
| R51-IQA-02 — gerbang skema | **DITERIMA DENGAN BATASAN.** `publication_unconfirmed` ditulis atomik bersama marker dan dihapus atomik bersama ACK. `replay_ticks` asli R5 (`4bd6979`) gagal di konstruktor dengan `TypeError` sebelum membaca input. Upgrade saat reopen idempoten dan tidak pernah menghapus marker. Batasan **L1** (tabel mentah) dan **L2** (karantina lama yang belum dibuka ulang) dikonfirmasi. |
| R51-IQA-03 — deadline recovery | **DITERIMA.** Kasus `before_commit` (tidak ada yang ditulis, interval tetap terjadwal) dan `inside_commit` (dikarantina) lulus di tingkat journal **dan** collector. Recovery gagal tanpa halaman memang tanpa deadline. Dibuktikan bahwa ia tidak memajukan cursor/seal, tidak menulis tick/candle/koreksi, dan tidak membuat marker. |
| Interaksi R5.2 / W-NAT-01 | **TIDAK ADA MASALAH DITEMUKAN.** Payload ringkas yang dikarantina ditolak sebelum staging. `fsync_file` dan `_publish_replay` tidak dipanggil. `replace=True` ke artefak yang sudah ada ditolak dan artefak tidak berubah (SHA-256, inode, mtime). Hanya ACK yang menghapus marker. |
| Perbandingan dengan `9023a40`/`82f5177` | **LOGIKA IDENTIK.** Di hunk R51 hanya komentar yang berubah. Tiga tes codex dipindahkan apa adanya. Yang tidak diporting sudah disebut di laporan penulis §3, kecuali satu penggantian tes di `test_phase_05c_r3_iqa_delta.py` (O6). |
| Kontrol negatif | 17 mutan, **17/17 tertangkap tes Q7**. **6/17 lolos dari tes penulis** (M02, M03, M09, M10, M16, M17). Lihat §5 untuk hasil suite `tests/realtime` penuh terhadap mutan yang lolos. |

**Status sesudah review:** R51-IQA-01/02/03 → **CLOSED WITH LIMITATIONS (independen, sintetis, Linux)**. Q7-F1 tetap
terbuka sebagai LOW. Celah tes Q7-F2/F3 ditutup oleh tes baru di review ini.

Gerbang tidak berubah: pilot realtime **NO-GO**, DC-IQA-01 **OPEN/BLOCKED**, Windows native **NOT VERIFIED**, Phase 04
**BLOCKED / NOT AUTHORIZED**. Aturan satu writer dan satu checkout terpatok di runbook pilot (R5.3 §1.3–1.4) **tetap wajib**.

## 2. Temuan

Format: ID, severity, verdict, perintah, output.

### Q7-F1 (LOW) — kegagalan menulis FAULT selain `OperationalError` lolos sebagai exception mentah — **CONFIRMED**

`stop_publication` (`xauusd/realtime/market_data/tick_capture.py:129-136`) hanya menangkap
`(sqlite3.OperationalError, RuntimeError)` dari `safe_stop`. Kalau penulisan FAULT sesudah `CAPTURE_ACK_FAILED` gagal
dengan `sqlite3.DatabaseError` (mis. `SQLITE_CORRUPT`) atau `IntegrityError`, exception itu keluar dari `_collect` dan
collector **tidak** mengembalikan `False` seperti stop terklasifikasi lain.

Dampaknya kecil dan tetap **fail-closed**:
- `safe_stop` sudah menulis log `collector_stopped reason=CAPTURE_ACK_FAILED` sebelum mencoba FAULT;
- `main()` menangkap `sqlite3.Error` dan keluar dengan kode 1;
- marker dan settings bergerbang tetap ada, dan replay ditolak.

Perilaku yang sama ada di `9023a40`, jadi ini bukan regresi porting.

```
$ python3 -m pytest tests/realtime/test_phase_05c_q7_c1_independent.py -q -rx -k "fault_write"
XFAIL ...::test_q7_f1_fault_write_failure_is_a_classified_stop - Q7-F1 (LOW): stop_publication hanya menangkap ...
1 passed, 1 xfailed
```

Tes pendamping `test_q7_fault_write_failure_after_ack_failure_still_fails_closed` (lulus) mengunci sisi amannya: run
melempar `sqlite3.DatabaseError`, marker tetap, settings tetap bergerbang, keempat view diagnostik kosong, replay
ditolak. **Usulan perbaikan (bukan bagian review ini):** perluas `except` di `stop_publication` ke `sqlite3.Error`.
Tes xfail strict akan gagal begitu perbaikannya masuk, supaya tandanya ikut dicabut.

### Q7-F2 (LOW, celah tes) — sambungan R51-IQA-03 di collector tidak dikunci tes penulis — **CONFIRMED, DITUTUP**

Tes penulis untuk R51-IQA-03 memanggil `TickJournal.recover` langsung. Tidak ada tes penulis yang membuktikan bahwa
collector benar-benar meneruskan `deadline_ns=capture_deadline()` ke recovery, atau menangkap
`CaptureDeadlineExpired`/`CaptureAckFailed` di jalur RECOVERY. Mutan M09 (deadline tidak diteruskan) dan M10 (except
di jalur RECOVERY dihapus) **lolos** dari tes penulis (`14 passed`). Ditutup oleh:

- `test_q7_collector_recovery_commit_overrun_is_quarantined`: waktu disimulasikan maju 3,5 s di dalam COMMIT recovery
  pertama. Recovery itu jatuh di masa tenggang awal 3 s karena belum ada BATCH. Hasil: `return False`, FAULT
  `CAPTURE_COMMIT_OVERRUN`, karantina utuh;
- `test_q7_collector_recovery_ack_failure_is_classified`: lock dipegang di antara COMMIT dan ACK recovery. Hasil: FAULT
  `CAPTURE_ACK_FAILED`, dua input terakhir `RECOVERY`, `FAULT`, dan karantina utuh.

### Q7-F3 (LOW, celah tes) — keluasan klasifikasi ACK tidak dikunci — **CONFIRMED, DITUTUP**

Tes penulis hanya memicu `OperationalError` (lock). Mutan M02 (`except sqlite3.OperationalError`) lolos.
`test_q7_every_sqlite_error_inside_ack_is_classified` memparametrisasi 4 kelas galat (`OperationalError`,
`DatabaseError`, `IntegrityError`, `ProgrammingError`) × 4 titik di transaksi ACK. 16/16 lulus di `main`, dan M02
tertangkap.

### L1 — pembaca tabel mentah tidak tertahan gerbang — **CONFIRMED (batasan terdokumentasi)**

`test_q7_limitation_raw_tables_remain_readable`: pada journal yang dikarantina, `SELECT count(*) FROM ticks` dan
`state.cursor_ms` tetap terbaca. Yang tertahan adalah keempat view diagnostik, `replay_ticks`, `tick_density`
(`CAPTURE_PUBLICATION_UNCONFIRMED`), dan `journal_rebuild` (memotong di marker pertama). Kontrol deployment
(satu checkout terpatok) tetap wajib, sesuai laporan penulis §5.

### L2 — karantina buatan R5.1/R5.2 pra-C1 yang belum dibuka ulang tidak bergerbang — **CONFIRMED; keberadaannya di laptop: NEEDS OWNER EVIDENCE**

Upgrade gerbang hanya terjadi saat journal dibuka oleh **writer** C1 (`TickJournal.__init__`). Alat baca-saja
(`journal_rebuild`, `inventaris`, `tick_density`) tidak meng-upgrade. Diuji dengan modul historis yang dimuat dari git
(`test_q7_limitation_unreopened_old_quarantine_is_exported_by_r5`):

| Pembuat karantina | Payload | `replay_ticks` R5 (`4bd6979`) |
|---|---|---|
| R5.1 `5acf8ec` | JSON polos | **mengekspor** (bocor) |
| R5.2 pra-C1 `0a3a760` | halaman kecil, JSON polos | **mengekspor** (bocor) |
| R5.2 pra-C1 `0a3a760` | ringkas (`zlib-b64-json/1`) | gagal `KeyError`. Ini kebetulan, bukan gerbang. |
| Sesudah dibuka ulang oleh kode C1 | — | `TypeError publication_unconfirmed`, marker tetap |

Replay R5.1/R5.2 sendiri memeriksa marker, jadi yang berisiko hanya pembaca pra-R5.1. Pilot belum pernah jalan (NO-GO),
jadi kemungkinan journal seperti itu tidak ada. Pastikan saja tidak ada journal hasil collector pra-`75dd179` di laptop.
Kalau ada, buka sekali dengan collector `main`, atau perlakukan sebagai karantina lewat `journal_rebuild`.

### Observasi (INFO)

- **O1.** Exception di luar `sqlite3.Error` di dalam ACK (mis. `MemoryError`, `KeyboardInterrupt`) tidak diklasifikasi,
  tetapi karantina tetap utuh (`test_q7_non_sqlite_error_inside_ack_is_unclassified_but_fails_closed`). Ini sesuai desain.
- **O2.** Kegagalan COMMIT **payload** (sebelum ACK) dan `BEGIN IMMEDIATE` yang sibuk sebelum deadline keluar sebagai
  `sqlite3.Error` mentah dari `collect`. Ini perilaku R5.1, bukan C1, dan tidak ada yang durable. `main()` keluar dengan
  kode 1. *Observasi kode, tidak diuji khusus.*
- **O3.** ACK menghapus hanya marker miliknya (`WHERE input_id=?`) lalu mengembalikan settings polos tanpa syarat.
  Ini benar karena trigger `block_unconfirmed_capture` menolak input non-FAULT selama marker apa pun ada, jadi pada
  saat ACK hanya ada satu marker. M17 (hapus semua marker) karena itu **setara secara perilaku**. Mutan ini tertangkap
  hanya oleh tes struktural `test_q7_no_production_path_clears_the_marker`.
- **O4.** Sesudah RECOVERY operasional yang berhasil tidak ada pemeriksaan "ACK overrun" seperti `CAPTURE_ACK_OVERRUN`
  di BATCH. Keterlambatan tertangkap di awal siklus berikutnya sebagai `CAPTURE_STALE`. Sama dengan codex.
- **O5.** Tes penulis (dan dua tes collector Q7) menyisipkan lock pada panggilan `timer_ns` ke-4 di `append`. Kalau
  jumlah panggilan timer berubah, tes itu gagal keras (lock `timeout=0`), tidak lulus diam-diam. Tetap rapuh.
- **O6.** `9023a40` juga mengganti `test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts` dengan
  `test_recovery_timeout_stops_without_accepting_late_evidence` dan memindahkan `LatencySDK` ke
  `scripts/collector_timing_case.py`. Penggantian ini tidak diporting (`main` tetap memakai tes lama). Ini terkait
  DC-IQA-01/timing, bukan R51, dan laporan penulis §3 hanya menyebut skripnya. `RECOVERY_SESSION_LOST` tetap diuji di
  `test_phase_05c_r5_isolation.py` dan `test_collector_v2_handoff.py`.
- **O7.** Hipotesis yang **tidak bisa direproduksi**: kalau ACK gagal dan ROLLBACK implisit dari `with self.db` juga
  gagal, galat ROLLBACK bisa menggantikan `CaptureAckFailed`. ROLLBACK itu dipanggil dari C, jadi tidak bisa disuntik
  lewat subclass. **NOT REPRODUCED.**

## 3. Pemeriksaan per butir tugas

### 3.1 Klasifikasi ACK (R51-IQA-01)

`tick_journal.py:426-443`. Urutannya: `INSERT` marker dan `UPDATE settings` bergerbang, `check_capture_deadline`,
`COMMIT`, cek timer sesudah COMMIT (`CaptureDeadlineExpired(committed=True)`), lalu ACK dalam `try` dengan
`BEGIN IMMEDIATE` → `DELETE` marker → `UPDATE settings` polos → `COMMIT`, dan `except sqlite3.Error` →
`CaptureAckFailed`. Collector menangkap `(CaptureDeadlineExpired, CaptureAckFailed)` di BATCH (`tick_capture.py:255`)
dan RECOVERY (`:321`) lewat `stop_publication`.

```
$ python3 -m pytest tests/realtime/test_phase_05c_q7_c1_independent.py -q -k "ack"
20 passed, 17 deselected
(16 matriks ACK, non-sqlite, timely ACK, collector recovery ACK, dan tes pendamping Q7-F1 yang lulus)
```

Jalur yang lolos dari klasifikasi: Q7-F1 (penulisan FAULT), O1 (non-sqlite, sesuai desain), O2 (sebelum ACK,
pra-C1), O7 (tidak terreproduksi).

### 3.2 Gerbang skema (R51-IQA-02)

- Signature konstruktor R5 menolak settings bergerbang dan menerima settings polos
  (`test_q7_r5_signature_rejects_gated_settings_before_reading_inputs`).
- `replay_ticks` asli dari `4bd6979`, dimuat dari git, gagal dengan `TypeError ... publication_unconfirmed`, dan
  output tidak dibuat (`test_q7_real_r5_replay_refuses_c1_quarantine`).
- Reopen tiga kali: settings tetap bergerbang, marker `(7,)` tetap, `RECONNECT` ditolak `IntegrityError`
  (`test_q7_reopen_upgrade_is_idempotent_and_never_clears_marker`).
- Settings bergerbang **tanpa** marker (tidak konsisten) ditolak writer (`RuntimeError configuration changed`) dan
  ditolak replay (`TypeError`), tidak dipercaya diam-diam (`test_q7_gated_settings_without_marker_is_refused_not_trusted`).
- Batasan: L1 dan L2 (§2).

Tes historis butuh riwayat git penuh dan dilewati (`skip`) di checkout dangkal.

### 3.3 Deadline recovery (R51-IQA-03)

- `before_commit`: deadline sudah lewat sebelum `BEGIN`. `CaptureDeadlineExpired(committed=False)`, checkpoint sama,
  `next_recovery` mengembalikan interval yang sama, tidak ada marker
  (`test_q7_recovery_deadline_expired_before_begin_writes_nothing`; tes penulis menguji titik sesudah INSERT marker).
- `inside_commit`: tes penulis (journal) dan `test_q7_collector_recovery_commit_overrun_is_quarantined` (collector).
- Recovery gagal tanpa halaman: dipanggil tanpa deadline. `cursor`/`sealed`/`recovery_until`/`accepted` sama, jumlah
  `ticks`/`candles`/`corrections` sama, tidak ada marker, settings polos, `attempts` +1
  (`test_q7_failed_recovery_without_pages_has_no_deadline_and_publishes_nothing`). Selama karantina, insert RECOVERY
  apa pun sudah ditolak trigger.
- Struktur: satu-satunya `journal.recover(` dengan deadline dijaga `if operational and failure is None`
  (`test_q7_collector_passes_deadline_only_to_successful_operational_recovery`).

### 3.4 Interaksi dengan R5.2

- `_stored`/payload ringkas: BATCH 40 tick tersimpan dengan `pages_codec = zlib-b64-json/1`. Karantina berlaku sama.
  Replay ditolak **sebelum** `TickJournal` staging dibuat dan sebelum `_stored` dibaca, tidak tersisa direktori
  `.tick-replay-*`, `fsync_file` (W-NAT-01) dan `_publish_replay` tidak dipanggil, dan `tick_density` menolak
  (`test_q7_compact_payload_quarantine_refused_without_staging_or_fsync`).
- `replace=True` ke artefak replay yang sudah ada dengan sumber dikarantina: ditolak, artefak tidak berubah
  (`test_q7_replace_onto_existing_artifact_is_refused_and_artifact_untouched`).
- FAULT selama karantina dan reopen sesudahnya tidak menghapus marker atau gerbang
  (`test_q7_quarantine_survives_fault_and_reopen_with_compact_payload`).
- Pemindaian `xauusd/**/*.py`: satu-satunya `DELETE/DROP/UPDATE/ALTER` terhadap `capture_publication_pending` adalah
  `DELETE FROM capture_publication_pending WHERE input_id=?` di ACK (`test_q7_no_production_path_clears_the_marker`).
  `journal_rebuild` membuka sumber baca-saja (`open_readonly`) dan tidak menulis ke sana (detail C4 adalah lingkup Q8).

### 3.5 Perbandingan dengan `9023a40`/`82f5177`

```
$ git log --oneline 82f5177..origin/codex/coordinated-collector -- xauusd/realtime/market_data/tick_journal.py \
      xauusd/realtime/market_data/tick_capture.py
(kosong: tidak ada perubahan codex sesudah 82f5177 di kedua berkas)
$ git diff 82f5177 a5a0c91 -- xauusd/realtime/market_data/tick_journal.py
```

Di hunk R51 (`CaptureAckFailed`, `pending_config`, syarat reopen, upgrade, transaksi ACK, `recover`) hanya komentar
yang berubah. Perbedaan lain berasal dari R5.2/W-NAT (`_stored`, `_renewing`, kodek ringkas, `decode_payload` di
`_restore_coverage`, `fsync_file`) dan tidak menyentuh logika R51. Di `tick_capture.py`, blok `stop_publication`, blok
except BATCH, dan blok recovery diekstrak dari kedua revisi lalu dibandingkan: **identik** (`diff` kosong). Satu-satunya
tambahan adalah komentar. Tiga tes codex di `test_phase_05c_r5_1_publication.py` identik kecuali `perf_counter`
(W-NAT-10) dan komentar. **Tidak ada logika R51 yang hilang atau berubah makna.** Yang tidak diporting: §2 O6 dan
laporan penulis §3.

## 4. Tes baru

`tests/realtime/test_phase_05c_q7_c1_independent.py`, 37 kasus (16 dari matriks ACK dan 3 dari parametrisasi
karantina historis):

```
$ python3 -m pytest tests/realtime/test_phase_05c_q7_c1_independent.py -q -rx
36 passed, 1 xfailed
```

Dengan checkout dangkal, 4 tes historis menjadi `skip`. Di salinan tanpa `.git` hasilnya `32 passed, 4 skipped,
1 xfailed`.

## 5. Kontrol negatif (mutan)

`python3 tests/independent/q7_c1_mutants.py` menyalin pohon kerja ke direktori sementara. Repo asli tidak disentuh dan
`data/` tidak disalin. Setiap mutan diterapkan dengan penggantian teks unik, lalu tes penulis (`test_phase_05c_r5_1_publication.py`
dan `test_r51_iqa_01_...`) dan tes Q7 dijalankan dengan `-x`. Baseline: penulis `14 passed`, Q7
`32 passed, 4 skipped, 1 xfailed`.

| Mutan | Perubahan | Tes penulis | Tes Q7 |
|---|---|---|---|
| M01 | klasifikasi ACK dihapus | tertangkap | tertangkap |
| M02 | klasifikasi ACK hanya `OperationalError` | **lolos** | tertangkap |
| M03 | ACK tanpa `BEGIN IMMEDIATE` sendiri | **lolos** | tertangkap¹ |
| M04 | settings bergerbang tidak ditulis bersama marker | tertangkap | tertangkap |
| M05 | ACK tidak mengembalikan settings polos | tertangkap | tertangkap |
| M06 | upgrade karantina lama saat reopen dihapus | tertangkap | tertangkap |
| M07 | reopen menghapus marker | tertangkap | tertangkap |
| M08 | `TickJournal.recover` mengabaikan deadline | tertangkap | tertangkap |
| M09 | collector tidak meneruskan deadline ke recovery | **lolos** | tertangkap |
| M10 | collector tidak menangkap stop publikasi di RECOVERY | **lolos** | tertangkap |
| M11 | collector tidak menangkap `CaptureAckFailed` di BATCH | tertangkap | tertangkap |
| M12 | `stop_publication` tidak menulis FAULT | tertangkap | tertangkap |
| M13 | cek deadline sesudah COMMIT dihapus | tertangkap | tertangkap |
| M14 | cek deadline sebelum COMMIT dihapus | tertangkap | tertangkap |
| M15 | `replay_ticks` tidak memeriksa marker | tertangkap² | tertangkap |
| M16 | `tick_density` tidak memeriksa marker | **lolos** | tertangkap |
| M17 | ACK menghapus semua marker | **lolos** | tertangkap³ |

¹ Hanya lewat instrumen: injeksi galat Q7 menghitung `BEGIN IMMEDIATE` kedua. Secara perilaku M03 hampir setara,
karena transaksi implisit sqlite3 tetap membungkus DELETE dan UPDATE secara atomik dan galat lock tetap terklasifikasi.
² Tanpa pemeriksaan marker, gerbang skema tetap menahan replay (`TypeError`). Tes menangkapnya karena mengharapkan
`ValueError CAPTURE_PUBLICATION_UNCONFIRMED`. Ini bukti pertahanan berlapis.
³ Hanya lewat tes struktural. Secara perilaku setara (O3).

**Mutan yang lolos dari tes penulis, dijalankan ke `tests/realtime` penuh (tanpa berkas Q7):**

Perintah: salinan pohon kerja dengan mutan diterapkan dan berkas tes Q7 dihapus, lalu
`python3 -m pytest -q tests/realtime`. Baseline tanpa mutan di `a5a0c91`: `651 passed, 5 skipped, 1 xfailed`.

| Mutan | `tests/realtime` penuh (tanpa Q7) | Arti |
|---|---|---|
| M02 | `651 passed, 5 skipped, 1 xfailed` — **lolos** | Celah repo nyata (Q7-F3), sekarang ditutup tes Q7 |
| M03 | `651 passed, 5 skipped, 1 xfailed` — **lolos** | Hampir setara (¹) |
| M09 | `651 passed, 5 skipped, 1 xfailed` — **lolos** | Celah repo nyata (Q7-F2), sekarang ditutup tes Q7 |
| M10 | `651 passed, 5 skipped, 1 xfailed` — **lolos** | Celah repo nyata (Q7-F2), sekarang ditutup tes Q7 |
| M16 | `1 failed, 650 passed, ...` — tertangkap | Tes kepadatan R5.3 lain sudah menguncinya |
| M17 | `651 passed, 5 skipped, 1 xfailed` — **lolos** | Setara secara perilaku (O3) |

Jadi sebelum review ini, `tests/realtime` di `main` tidak menangkap penghapusan sambungan deadline recovery di
collector (M09), penghapusan penangkapan stop publikasi di jalur RECOVERY (M10), maupun penyempitan klasifikasi ACK
(M02).

## 6. Suite penuh

Lokal, Linux, Python 3.13.18, `requirements*.txt` terpasang, dashboard di-build. Bukan pin CI.

| Suite | Hasil |
|---|---|
| `tests/realtime` di `a5a0c91` (baseline, tanpa berkas Q7) | 651 passed, 5 skipped, 1 xfailed (W-NAT-06) |
| `tests/realtime` dengan berkas Q7 | **687 passed, 5 skipped, 2 xfailed** (W-NAT-06, Q7-F1) |
| `tests/` penuh dengan berkas Q7 | **1861 passed, 5 skipped, 5 xfailed** (4 xfail lama: IQA-F01/F02/F03, W-NAT-06; 1 baru: Q7-F1), 12 m 26 s |
| Berkas Q7 sendiri | 36 passed, 1 xfailed |
| Tes penulis C1 (`test_phase_05c_r5_1_publication.py` + `test_r51_iqa_01_...`) | 14 passed |
| `node web/tests/parity.mjs` | paritas JS ↔ Python cocok: 9 kasus, 420 trade, 30.000 bar |
| `scripts/check_secrets_tracked.py` | `SECRET_TRACKED_OK` |
| `scripts/check_dataset_commit.py` | exit 0 |

Tidak ada tes yang gagal. v1.34 mencatat `tests/` 1825 passed, 5 skipped, 4 xfailed. Selisih +36 passed dan +1 xfailed
sama persis dengan berkas Q7.

**Tidak dijalankan:** Windows native, timing DC-IQA-01, `qa/phase_05c_r5/test_independent.py` sebagai suite tersendiri
(paket bukti historis yang butuh worktree R4/R5 terpatok; helper-nya tetap diimpor tes R5.1).

## 7. Yang dibutuhkan

| Pihak | Butir |
|---|---|
| Engineering (sesi lain) | C8 (Q7-F1): perluas `except` di `stop_publication` ke `sqlite3.Error`, lalu cabut xfail strict. LOW, tidak memblokir apa pun. |
| Owner | L2: konfirmasi tidak ada journal collector buatan sebelum `75dd179` (10 Des 06:20 UTC) di laptop. Kalau ada, jangan buka dengan kode lama. Jangan hapus apa pun tanpa otorisasi tertulis. |
| Owner | Uji ulang native W-NAT (L8). C1 juga belum pernah jalan di Windows native. |

Verdict tetap: pilot realtime **NO-GO**, DC-IQA-01 **OPEN/BLOCKED**, Windows native **NOT VERIFIED**, Phase 04
**BLOCKED / NOT AUTHORIZED**, profitabilitas **UNKNOWN**. Review ini tidak mengotorisasi apa pun.
