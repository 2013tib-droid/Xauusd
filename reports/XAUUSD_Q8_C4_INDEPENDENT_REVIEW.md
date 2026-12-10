# Q8 — Review independen C4 `journal_rebuild` (rebuild karantina dan inventaris retensi)

Tanggal: 10 Desember 2026 · Basis review: `main` = `a5a0c91` (PR #63). Modul yang direview tidak
berubah sejak PR #61 (`5b784f1`, merge 10 Des 07:56 UTC, 0 review); commit terakhir yang menyentuh
`journal_rebuild.py`, `tick_journal.py` dan `storage_limits.py` tetap `640f81a`/`2e7c724`.
Reviewer: sesi Claude cloud terpisah, bukan penulis PR #61 dan tidak menulis C4. Independensinya
sebatas sesi dan bukti (model sama, data sintetis saja). Kode produksi **tidak diubah**.

## 0. Ringkasan

**Verdict Q8: ACCEPTED WITH FINDINGS.**

- **`rebuild` lolos** di semua butir yang diminta. Aturan potong prefix benar di batasnya (`<`, bukan
  `<=`), dengan banyak marker, marker di id pertama, marker tanpa input, dan journal tanpa marker.
  BATCH tepat waktu yang ACK-nya gagal tetap dikeluarkan. Sumber tidak berubah byte demi byte (db dan
  WAL), marker tetap ada, dan kegagalan di tengah jalan (disk penuh sungguhan, link, fsync, integrity,
  proses dibunuh) tidak meninggalkan artefak yang tampak sah.
- **`inventaris` punya dua cacat MEDIUM.** **Q8-F1**: writer yang baru membuka journal (WAL 0 B +
  `-shm`) lolos dari heuristik `MUNGKIN_AKTIF`, lalu journal itu dibuka dan bisa diberi label
  `TERCADANG`. **Q8-F2**: artefak replay yang gagal `integrity_check` tetap membuat journal tertutup
  berlabel `TERCADANG`. Keduanya menyentuh dasar keputusan retensi owner. Alat ini tetap tidak
  menghapus apa pun, dan penghapusan tetap butuh otorisasi tertulis owner.
- **Oracle penulis tidak independen dan fixture-nya kosong** (Q8-F9). Oracle memakai jalur replay yang
  sama dengan implementasinya, dan fixture-nya berisi 0 tick dan 0 candle. Review ini menutup celah itu
  dengan oracle lain (journal *live* + OHLC dihitung ulang + workload R5.2 berformat campuran), dan
  `rebuild` lolos di semuanya.
- Temuan LOW/INFO: Q8-F3 (label `TERCADANG` mengabaikan settings), Q8-F4 (OSError keluar sebagai
  traceback, bukan JSON `DITOLAK`), Q8-F5 (sidecar basi di nama output), Q8-F6–F8 dan F10–F11
  (observasi).
- Usul tindak lanjut: tugas engineering **C9** (perbaiki Q8-F1..F5), lalu review independen **Q11**.
  (ID C7 dan Q10 dipakai PR #64, yang merge selama review ini berjalan; C8 dipakai PR #65. Log naik
  ke versi 1.37 karena v1.35 dipakai PR #64/#65 dan v1.36 dipakai PR #66.)
  Tidak ada gerbang yang berubah: pilot **NO-GO**, Phase 04 **BLOCKED**, native **NOT VERIFIED**,
  profitabilitas **UNKNOWN**.

## 1. Lingkup dan batasan

Diperiksa: `xauusd/realtime/market_data/journal_rebuild.py`, jalur yang dipakainya di
`tick_journal.py` (`_publish_replay`, `_integrity`, `private_path`, guard publikasi) dan
`storage_limits.open_readonly`, laporan penulis `reports/PHASE_05C_C4_REBUILD_RETENSI.md` §1–3,
tes penulis `tests/realtime/test_phase_05c_c4_rebuild.py`, dan runbook pilot §5.4–5.5.

Batasan:
- **Windows native tidak bisa diuji dari cloud.** Perilaku `immutable=1`, `os.link` (NTFS; exFAT/FAT
  pada flashdisk tidak punya hard link), pembuatan `-shm` di Windows, dan pemetaan `PermissionError`
  belum diverifikasi. Semua hasil di sini dari Linux.
- Data sintetis saja. Tidak ada data pasar, pilot, backtest, holdout, atau penghapusan berkas.
- Probe izin dan disk penuh butuh root (`setpriv`, `mount tmpfs`), jadi tidak masuk pytest. Skripnya
  ada di `qa/q8_c4/probe_root.py`.

## 2. Lingkungan dan cara uji

Linux, Python 3.13.18, SQLite 3.53.1, Node v22.23.5. Semua `requirements*.txt` dipasang, lalu
`npm ci && npm run build --prefix web/quantlab` (berhasil). Ini bukan pin CI.

Tes baru: `tests/realtime/test_q8_c4_independent.py`, 38 tes: 32 lolos dan 6
`xfail(strict=True)` untuk cacat. Fixture-nya tidak memakai helper `quarantine` penulis:

- **Journal bertick.** Ada 185 BATCH dengan 3 tick per detik dan tiga candle M1 tersegel (555 tick).
  Karantina dibuat lewat jalur nyata `ingest(deadline_ns=…)`: `overrun` (COMMIT selesai, deadline lalu
  terlihat lewat) dan `ack` (COMMIT tepat waktu, ACK gagal karena lock pesaing).
- **Workload R5.2.** Ada 240 input: payload legacy sampai input ke-121 dan kompak `zlib-b64-json/1`
  sesudahnya, RECOVERY bertick, gagal baca, dan dua FAULT penutup. Snapshot *live* diambil tepat
  sebelum input 122, 184 dan 239.

```bash
python3 -m pytest -q tests/realtime/test_q8_c4_independent.py              # 32 passed, 6 xfailed
python3 -m pytest -q tests/realtime/test_q8_c4_independent.py --runxfail   # 6 failed: alasan cacat
sudo python3 qa/q8_c4/probe_root.py /home/<user>/q8probe                   # izin + disk penuh
```

## 3. Hasil per butir

### 3.1 Aturan potong prefix — NOT REPRODUCED (tidak ada cacat)

| Kasus | Tes | Hasil |
|---|---|---|
| ACK gagal, BATCH ter-COMMIT tepat waktu | `test_cutoff_drops_the_quarantined_batch_and_matches_the_live_journal[ack]` | marker `[186]`, BATCH 186 ada di sumber tetapi tidak ikut; output id 1..185 persis; tick BATCH 186 tidak bocor ke `ticks` |
| Deadline lewat sesudah COMMIT | `…[overrun]` | sama |
| Batas `<` vs `<=` | `test_cutoff_boundary_is_strictly_below_the_first_marker[2,3,20,39,40]` | output = id `< k` byte demi byte (`typeof` + `hex(payload)`); `k−1` ikut, `k` tidak |
| Banyak marker, urutan sisip acak (33, 12, 25) | `test_many_markers_use_the_lowest_regardless_of_insertion_order` | cutoff 12; ketiganya bertanda `dikarantina` |
| Marker kedua lewat jalur nyata (FAULT ber-deadline) | `test_second_real_marker_after_quarantine_keeps_the_first_cutoff` | marker `[186, 188]`, cutoff 186 |
| Marker di id pertama | `test_marker_on_the_first_input_publishes_nothing` | `TIDAK_ADA_INPUT_SAH`; folder identik (tanpa output, tanpa staging) |
| Marker sesudah input terakhir | `test_marker_beyond_the_last_input_is_refused` | `MARKER_TANPA_INPUT` |
| Tanpa marker, settings bergerbang | `test_journal_without_marker_is_refused_even_with_gated_settings` | `TIDAK_DIKARANTINA` |

### 3.2 Sumber read-only — NOT REPRODUCED untuk perubahan isi; dua observasi

- **Sumber bersih** (`test_clean_source_folder_is_byte_identical_and_gets_no_sidecars`): SHA-256 dan
  mtime semua berkas di folder sumber tidak berubah. Tidak ada sidecar baru karena jalur `immutable=1`
  dipakai. Marker tetap `[186]`.
- **Writer masih terbuka, WAL berisi** (`test_source_with_a_live_writer_keeps_db_and_wal_bytes`): byte
  db dan `-wal` tidak berubah. Snapshot konsisten memotong di marker pertama, dan FAULT yang hanya ada
  di WAL ikut tercatat di manifest. `-shm` berubah, seperti pada setiap pembaca WAL. Lihat Q8-F7.
- **Salinan sisa crash** (db + `-wal` berisi, tanpa writer;
  `test_crash_copy_source_keeps_db_and_wal_bytes`): db dan WAL tidak di-checkpoint dan byte-nya tidak
  berubah. SQLite membuat `capture.db-shm` baru (32 KiB) di folder sumber. Lihat Q8-F6.
- **`-journal` panas di samping sumber**
  (`test_source_with_hot_rollback_journal_fails_closed_via_cli`): exit 1, JSON `DITOLAK`
  (`OperationalError: attempt to write a readonly database`), dan folder tetap identik.
- **Izin berkas** (`qa/q8_c4/probe_root.py`, uid 65534, sumber `0444` dalam folder `0555`):

  ```
  [izin] sumber read-only: exit 0 | folder sumber [('q.db', 364544)] | sha sama True | output [('r.db', 372736)]
  ```

### 3.3 Publikasi no-clobber — NOT REPRODUCED untuk artefak setengah jadi; dua temuan LOW

- Output yang sudah ada sebagai berkas, symlink ke berkas (di Windows tanpa hak symlink: hard link),
  atau direktori ditolak, dan folder tetap identik
  (`test_existing_output_in_any_form_is_never_clobbered`).
- Symlink menggantung di nama output diikuti (Q8-F8). Probe (Linux):

  ```
  hasil.nama = target.db | target ada: True | rebuild.db symlink: True
  ```
- Kegagalan yang disuntikkan sebelum publikasi meninggalkan nol output, nol staging `.tick-replay-*`,
  dan SHA sumber yang sama. Yang diuji: disk penuh di append replay ke-10, `integrity_check` gagal,
  `fsync_file` ENOSPC, dan `os.link` ENOSPC
  (`test_failure_before_publication_leaves_no_output_and_no_staging`, 4 kasus).
- Kegagalan **sesudah** `os.link` (fsync direktori EIO) hanya meninggalkan artefak utuh: integrity
  `ok`, `replay_complete` = (185, 185), provenance ada, dan input = prefix
  (`test_failure_after_link_leaves_only_a_complete_artefact`). CLI tetap melaporkan kegagalan,
  walaupun artefaknya sudah terbit (lihat Q8-F4).
- Replay yang diam-diam menjatuhkan BATCH terakhir sebelum marker ditolak dengan
  `REPLAY_TIDAK_IDENTIK`. Replay yang meninggalkan marker ditolak dengan `REPLAY_MENINGGALKAN_MARKER`.
  Keduanya tanpa output.
- **Proses dibunuh** (`os._exit(9)` di tengah replay;
  `test_killed_process_leaves_no_output_only_a_private_staging_folder`): tidak ada output. Yang tersisa
  hanya folder privat `.tick-replay-*`. `private_path` menolak memakainya sebagai sumber, dan
  `inventaris` tidak melihatnya (Q8-F10).
- **Disk penuh sungguhan** (tmpfs, `qa/q8_c4/probe_root.py`, sumber 364 544 B / 187 input):

  ```
  [ENOSPC] tmpfs 128 KiB: exit 1 "database or disk is full"} | sisa [] | artefak None
  [ENOSPC] tmpfs 1024 KiB: exit 1 "database or disk is full"} | sisa [] | artefak None
  [ENOSPC] tmpfs 4096 KiB: exit 1 "database or disk is full"} | sisa [] | artefak None
  [ENOSPC] tmpfs 6144 KiB: exit 0  | sisa [('r.db', 372736)] | artefak ('ok', (185, 185))
  [ENOSPC] tmpfs 12288 KiB: exit 0  | sisa [('r.db', 372736)] | artefak ('ok', (185, 185))
  ```

  Pada setiap ukuran yang gagal, JSON `DITOLAK` keluar dengan exit 1 dan tidak ada sisa apa pun.
  Puncak kebutuhan ruang ≈ 4–6 MiB untuk artefak 0,37 MB, karena WAL staging tumbuh sampai
  autocheckpoint (Q8-F11).

### 3.4 Inventaris — sebagian CONFIRMED (Q8-F1, F2, F3)

- Isi folder campuran tetap identik byte demi byte dan mtime-nya tidak berubah, termasuk `-wal` dan
  `-shm` writer yang masih hidup. Tidak ada penghapusan. Writer dengan WAL berisi dan berkas dengan
  `-journal` panas berstatus `MUNGKIN_AKTIF` tanpa dibaca. Artefak rebuild (prefix) tidak pernah
  membuat berkas lain `TERCADANG`
  (`test_inventory_mixed_folder_is_byte_identical_and_deletes_nothing`).
- `rebuild_tersedia` turun ke `False` bila journal karantina masih tumbuh sesudah rebuild. Ini
  konservatif (`test_rebuild_available_flag_follows_a_still_growing_quarantined_journal`).
- Heuristik "mungkin aktif" bolong (Q8-F1), label `TERCADANG` tidak memeriksa artefaknya (Q8-F2), dan
  label itu tidak membandingkan settings (Q8-F3).

### 3.5 Oracle penulis — CONFIRMED tidak independen (Q8-F9); perilaku rebuild terverifikasi

Oracle penulis membandingkan rebuild dengan `replay_ticks(snapshot)`. Keduanya memakai
`TickJournal.append(_replay=True, _stored=…)` dan `decode_payload` yang sama, jadi cacat bersama di
jalur replay tidak akan terlihat. Fixture-nya juga lemah. Probe atas fixture `quarantine()` penulis
(daftar input diringkas; baris hitungan tabel apa adanya):

```
overrun inputs 72 (63 BATCH 98 B, CLOCK_ATTESTED, RECONNECT, BATCH, 4 RECOVERY, BATCH, FAULT) marker [(71,)]
  ticks 0;  candles 0;  quality 2;  coverage_intervals 65;  coverage_reads 69;  clock_trust 1;  reconciliation 0;  corrections 0;
```

Jadi "tick dan candle identik" di laporan penulis membandingkan tabel kosong, dan codec kompak R5.2
tidak tersentuh. Oracle pengganti di review ini:

1. state turunan rebuild dibandingkan dengan **journal live** (snapshot `backup()` dari writer tepat
   sebelum BATCH yang dikarantina, bukan hasil replay): identik untuk `overrun`, `ack`, dan workload
   R5.2 pada cutoff 122/184/239 (`test_rebuild_of_mixed_format_workload_matches_the_live_journal`);
2. tick dan OHLC bid/ask M1 dihitung ulang dari daftar tick masukan, tanpa kode journal: identik, dan
   tick BATCH karantina tidak ada;
3. digest input reviewer sendiri pada tingkat byte (`typeof` + `hex`), bukan `jr.inputs_digest`.

### 3.6 Kontrol negatif — lihat §5

## 4. Temuan

| ID | Sev. | Verdict | Ringkasan |
|---|---|---|---|
| Q8-F1 | MEDIUM | CONFIRMED | `MUNGKIN_AKTIF` hanya melihat `-journal` atau `-wal` > 0 B. Writer yang baru membuka journal (konstruktor `TickJournal` tanpa append; pada collector di antara `TickJournal(...)` dan `attest`, juga saat dibuka ulang) meninggalkan `-wal` 0 B + `-shm`. Journal itu lalu digolongkan `JOURNAL_TERTUTUP`, dibuka `immutable=1`, dan bisa diberi label `TERCADANG` walau writer akan menambah input. Kombinasi berkas yang sama ditinggalkan `replay_ticks` pada sumbernya; itu alasan penulis membuat pengecualian, dan dari ukuran berkas saja keduanya tak bisa dibedakan. |
| Q8-F2 | MEDIUM | CONFIRMED | `TERCADANG` hanya membandingkan digest `inputs`. Artefak replay yang rusak (`integrity_check` → `database disk image is malformed`) tetap dihitung sebagai cadangan. `replay_complete` juga tidak dicocokkan dengan isi. Artefaknya ada di folder dan disk yang sama, jadi label ini juga bukan bukti cadangan independen. |
| Q8-F3 | LOW | CONFIRMED | Digest `TERCADANG` tidak mencakup `settings` (binding/origin/closures). Journal akun lain dengan input identik ikut `TERCADANG` oleh replay journal pertama. Pada data nyata hampir mustahil (tick dan waktu terima berbeda), tetapi labelnya mengklaim lebih dari yang diperiksa. |
| Q8-F4 | LOW | CONFIRMED | `main()` hanya menangkap `RebuildError`, `ValueError`, `FileNotFoundError` dan `sqlite3.DatabaseError`. `PermissionError` (folder output read-only), ENOSPC di `os.link`/`fsync_file`, `FileExistsError` (race link) dan `EIO` sesudah link keluar sebagai traceback tanpa JSON `DITOLAK`. Exit-nya tetap 1 (bawaan Python) dan tidak ada output tersisa, kecuali pada kasus sesudah link, di mana artefak utuh sudah terbit tetapi CLI tampak gagal. |
| Q8-F5 | LOW | CONFIRMED (bawaan jalur no-clobber `replay_ticks`) | Publikasi no-clobber hanya memeriksa berkas utama. `-journal` panas basi milik database lain di nama output membuat artefak terbit di sampingnya. Pembuka read-write lalu me-rollback journal asing itu ke artefak: 126 976 → 53 248 B, `no such table: inputs`. Pembuka `mode=ro` gagal tertutup, dan `inventaris` menandai nama itu `MUNGKIN_AKTIF`. Jalur `replace=True` sudah memeriksa sidecar; jalur no-clobber belum. |
| Q8-F6 | INFO | CONFIRMED | Pada sumber ber-`-wal` tanpa `-shm`, `open_readonly` memakai `mode=ro`, dan SQLite membuat `-shm` 32 KiB baru di folder sumber. Isi db dan WAL tidak berubah. Klaim "baca-saja" benar untuk isi, tetapi foldernya tidak nol-tulis. Pada folder sumber yang read-only, kasus ini belum diuji. |
| Q8-F7 | LOW | CONFIRMED (desain) | `rebuild` tidak punya penjaga "mungkin aktif" dan berjalan pada sumber yang masih dipegang writer. Hasilnya tetap benar (snapshot konsisten, prefix tidak diubah kode mana pun), tetapi digest sumber di manifest hanya snapshot. Runbook §5.4 tidak meminta collector dihentikan dulu. |
| Q8-F8 | INFO | CONFIRMED | Symlink menggantung di nama output diikuti (`private_path` me-resolve), sehingga artefak terbit di target symlink dan `hasil.nama` = nama target. Tidak ada yang tertimpa. Perilakunya sama dengan `replay_ticks`. |
| Q8-F9 | LOW (bukti) | CONFIRMED | Oracle penulis memakai mesin replay yang sama, dan fixture-nya berisi 0 tick dan 0 candle serta tanpa payload kompak. Celah bukti ini ditutup oleh tes review (§3.5); perilaku produk tidak cacat. |
| Q8-F10 | INFO | CONFIRMED | Proses yang dibunuh meninggalkan folder `.tick-replay-*` berisi `building.sqlite3` di folder output. Folder itu tidak tampak sebagai artefak dan tidak dilaporkan `inventaris`, sehingga ruang terpakai tanpa terlihat. |
| Q8-F11 | INFO | CONFIRMED | `rebuild` tidak memanggil `check_replay_space`, padahal CLI replay memanggilnya (2× sumber + 128 MiB). Disk penuh tetap gagal tertutup (§3.3). Puncak ruang ≈ artefak + ±4 MiB WAL. |

Perintah dan output untuk temuan dengan tes `xfail(strict=True)`. Perintah:
`python3 -m pytest -q tests/realtime/test_q8_c4_independent.py --runxfail`.

```
test_inventory_never_opens_a_journal_held_by_a_writer[False]   AssertionError: assert 'JOURNAL_TERTUTUP' == 'MUNGKIN_AKTIF'   (Q8-F1)
test_inventory_never_opens_a_journal_held_by_a_writer[True]    AssertionError: assert 'JOURNAL_TERTUTUP' == 'MUNGKIN_AKTIF'   (Q8-F1)
test_corrupt_replay_artefact_does_not_count_as_backup          AssertionError: assert 'TERCADANG' != 'TERCADANG'              (Q8-F2)
test_backup_label_requires_identical_settings                  AssertionError: assert 'TERCADANG' != 'TERCADANG'              (Q8-F3)
test_cli_reports_os_errors_as_refusal                          OSError: [Errno 28] No space left on device                    (Q8-F4)
test_stale_hot_journal_at_output_name_is_refused_or_harmless   sqlite3.OperationalError: no such table: inputs               (Q8-F5)
```

Probe Q8-F1 (writer membuka journal yang sudah di-replay):

```
after open: [('closed-replay.db', 122880), ('closed.db', 118784), ('closed.db-shm', 32768), ('closed.db-wal', 0)]
closed.db JOURNAL_TERTUTUP TERCADANG True
```

Probe Q8-F4 (uid 65534, folder output `0555`):

```
[izin] output read-only: exit 1 | stdout '' | stderr terakhir PermissionError: [Errno 13] Permission denied: '/home/user/q8probe/ro_out2/.tick-replay-…'
```

Rekomendasi (untuk C9, bukan dikerjakan di review ini):
- **F1.** Akar masalahnya ada di `replay_ticks`, yang membuka sumbernya dengan `mode=ro` biasa sehingga
  meninggalkan `-wal`/`-shm` kosong. Pakai `open_readonly` di sana. Sesudah itu `inventaris` bisa
  menganggap **sidecar apa pun** sebagai `MUNGKIN_AKTIF`. Bila sisa lama harus diterima, pakai probe
  lock yang tidak mengganggu (POSIX: `F_GETLK` pada byte DMS `-shm` dari proses lain; Windows: perlu
  desain dan uji native).
- **F2.** Sebelum menghitung artefak sebagai cadangan, jalankan `integrity_check` (atau `quick_check`)
  dan cocokkan `replay_complete` dengan `_ids`. Ganti juga label atau saran supaya jelas bahwa artefak
  di disk yang sama bukan cadangan independen (B7 tetap NOT ESTABLISHED).
- **F3.** Masukkan teks `settings` (tanpa kunci gerbang) ke perbandingan.
- **F4.** Tangkap `OSError` di `main()` menjadi JSON `DITOLAK`. Untuk kegagalan sesudah link, sebut
  bahwa artefak sudah terbit.
- **F5.** Tolak publikasi bila `<output>-wal`, `-shm` atau `-journal` sudah ada (berlaku juga untuk
  `replay_ticks`).
- **F7 dan F11.** Tambahkan ke runbook §5.4 bahwa collector harus sudah berhenti. Pertimbangkan
  `check_replay_space` sebelum staging.

## 5. Kontrol negatif (mutasi)

Mutan dijalankan pada salinan repo (`git archive HEAD`) di scratchpad, bukan di working tree. Setiap
mutan diuji dengan tes penulis (9) dan tes review (38 = 32 lolos + 6 xfail). "Terbunuh" berarti
minimal satu tes yang semula lolos menjadi gagal.

| Mutan | Perubahan | Tes penulis (9) | Tes review (32 + 6 xfail) |
|---|---|---|---|
| — | baseline | 9 passed | 32 passed, 6 xfailed |
| A1 (penulis) | prefix `<` → `<=` (dan `>=` → `>`) | **5 failed** | **24 failed** |
| A2 (penulis) | cek digest `REPLAY_TIDAK_IDENTIK` dihapus | **1 failed** | **1 failed** |
| A3 (penulis) | deteksi `MUNGKIN_AKTIF` dihapus | **1 failed** | **1 failed** |
| R1 | cutoff = marker **terakhir** | 9 passed (lolos) | **2 failed** |
| R2 | marker diurutkan `rowid DESC`, bukan `input_id` | 9 passed (lolos) | **2 failed** |
| R3 | cek `MARKER_TANPA_INPUT` dihapus | **1 failed** | **1 failed** |
| R4 | cek `TIDAK_ADA_INPUT_SAH` dihapus | 9 passed (lolos) | **1 failed** |
| R5 | cek `REPLAY_MENINGGALKAN_MARKER` dihapus | 9 passed (lolos) | **1 failed** |
| R6 | `_integrity(db)` dihapus | 9 passed (lolos) | **1 failed** |
| R7 | pra-cek `output.exists()` dihapus | **2 failed** | 32 passed (setara-aman, lihat bawah) |
| R8 | sumber dibuka `sqlite3.connect(source)` read-write | 9 passed (lolos) | **2 failed** |
| R9 | inventaris `mode=ro` tanpa `immutable=1` | **1 failed** | **1 failed** |
| R10 | penolakan `TIDAK_DIKARANTINA` dihapus | **1 failed** | **1 failed** |
| R11 | `fsync_file(staged)` dihapus | 9 passed (lolos) | **1 failed** (tes injeksi fsync) |

Perintah: `python3 qa/q8_c4/mutants.py <folder-kerja-baru>` (salinan `git archive HEAD`, substitusi teks satu per satu,
`pytest -q` pada kedua berkas tes, berkas asli dipulihkan di blok `finally`).

Kesimpulan mutasi:
- Ketiga mutan penulis terbunuh lagi oleh tesnya sendiri dan juga oleh tes review.
- Tujuh mutan reviewer (R1, R2, R4, R5, R6, R8, R11) lolos dari tes penulis dan semuanya terbunuh
  oleh tes review. R11 hanya terbunuh lewat injeksi kegagalan `fsync`; daya tahan crash sungguhan tidak
  bisa diuji di sini. Yang terpenting: R1/R2 (memilih
  marker yang salah saat ada banyak marker), R8 (sumber dibuka read-write sehingga WAL sisa crash
  di-checkpoint ke db sumber), serta R5 dan R6 (pemeriksaan marker dan integritas sebelum terbit
  dihapus).
- R7 (pra-cek `output.exists()` dihapus) hanya mengubah jenis error. `os.link` tetap menolak
  menimpa, jadi mutan ini setara untuk keamanan. Tes review sengaja menerima kedua jenis error.

## 6. Suite

Lokal, Linux, Python 3.13.18, semua `requirements*.txt` terpasang, dashboard dibangun (`npm ci` +
`npm run build` di `web/quantlab`). Ini bukan pin CI.

| Perintah | Hasil |
|---|---|
| `python3 -m pytest -q tests/realtime/test_q8_c4_independent.py` | 32 passed, 6 xfailed |
| `python3 -m pytest -q tests/realtime/test_phase_05c_c4_rebuild.py` (tes penulis) | 9 passed |
| `python3 -m pytest -q tests/realtime` | **683 passed, 5 skipped, 7 xfailed** (11 menit 11 detik) |
| `python3 -m pytest -q tests/` | **1857 passed, 5 skipped, 10 xfailed** (19 menit 46 detik) |
| `node web/tests/parity.mjs` | cocok: 9 kasus, 420 trade, 30 000 bar |
| `node web/tests/no_lookahead.mjs` | 4308 pemeriksaan, tidak ada lookahead |
| `python3 scripts/check_secrets_tracked.py` / `check_dataset_commit.py` | `SECRET_TRACKED_OK` / exit 0 |

Selisih terhadap v1.34 (1825 passed, 5 skipped, 4 xfailed) adalah tepat 32 lolos + 6 xfail dari berkas tes
baru. Satu-satunya peringatan di `tests/realtime` adalah `DeprecationWarning` milik starlette/anyio, tidak
terkait C4. Run penuh pertama terhenti oleh batas waktu job latar (30 menit) dan diulang dengan batas lebih
panjang; angka di atas berasal dari run ulang yang lengkap. Angka di atas diambil pada basis `a5a0c91`
ditambah perubahan review ini, sebelum `main` (PR #64, `6a11d6f`) digabung ke branch. Sesudah
penggabungan, berkas tes yang dibawa PR #64 dan berkas tes review ini dijalankan ulang (lihat log §4).
Hasil workflow Windows hosted untuk PR ini belum ada saat laporan ditulis; itu pun bukan bukti native.

## 7. Status dan langkah berikutnya

- **Q8: DONE (independen, sintetis, Linux) — ACCEPTED WITH FINDINGS.**
- **C4: ACCEPTED WITH FINDINGS (Q8).** `rebuild` boleh dipakai sesuai runbook §5.4 sesudah collector
  berhenti, bersama uji ulang native W-NAT. Untuk keputusan retensi, `inventaris` **jangan dijadikan
  dasar penghapusan** sampai Q8-F1/F2 diperbaiki (C9) dan lolos review Q11. Penghapusan apa pun tetap butuh
  otorisasi tertulis owner.
- **C9 (baru): perbaiki Q8-F1..F5**, lalu review independen **Q11** oleh sesi lain. Selesai berarti
  keenam `xfail(strict=True)` di `tests/realtime/test_q8_c4_independent.py` menjadi lolos sesudah
  tandanya dicabut.
- Untuk owner: saat uji ulang native W-NAT (L8), sertakan juga `journal_rebuild` di Windows (NTFS) bila
  ingin bukti native C4. Ini **NEEDS OWNER EVIDENCE**.
- Gerbang tidak berubah: pilot realtime **NO-GO**, Phase 04 **BLOCKED / NOT AUTHORIZED**, native
  **NOT VERIFIED**, backup **NOT ESTABLISHED**, profitabilitas **UNKNOWN**.
