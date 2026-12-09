# W-NAT — Remediasi kompatibilitas Windows native Phase 05C

Tanggal: 9 Desember 2026 · Branch: `claude/eloquent-bohr-yimolz` · PR: [#55](https://github.com/2013tib-droid/Xauusd/pull/55)
Status Tugas 8 (owner): **FAIL / ENGINEERING REMEDIATION REQUIRED**. Status Tugas 9: **BLOCKED**.

Dokumen ini adalah pekerjaan engineering satu penulis. Ini **bukan** QA independen dan **bukan** verifikasi native.
Verifikasi native tetap menunggu owner menjalankan ulang di laptopnya (§10). Gate tidak berubah:
Historical validation **NO-GO**, realtime pilot **NO-GO**, profitability **NOT VERIFIED**, paper/live trading **NO-GO**.

## 1. Rekonsiliasi

| Ref | SHA | Catatan |
|---|---|---|
| Diuji owner (native, 9 Des ±21:30–23:30 WIB) | `0c36cda` | Dinyatakan di laporan owner PR #56 §2 ("Basis sesi (sampai PR #48)") |
| `main` saat remediasi dimulai | `0c36cda` | |
| `main` sekarang | `5b27e83` | PR #49, #51, #52 merged 16:43 UTC. `git diff 0c36cda 5b27e83` **tidak** menyentuh `xauusd/realtime`, `tests/realtime`, maupun `requirements*.txt`, jadi hasil owner tetap berlaku untuk `main` sekarang |
| Branch W-NAT | lihat PR #55 | Sudah memuat merge `5b27e83`; merge bersih |

Angka owner untuk `tests/realtime`: **244 passed, 33 failed, 6 errors** (283 tes + 6 error koleksi).
Owner juga menjalankan `tests/` penuh: 918 passed, 33 failed, 17 collection errors.

## 2. Reproduksi di runner hosted (sebelum perbaikan)

Run [48349502653](https://github.com/2013tib-droid/Xauusd/actions/runs/48349502653), commit `9c07da6` (= `0c36cda` + workflow saja),
lingkungan persis runbook `docs/PHASE_05C_WINDOWS_DEPLOYMENT.md` (`requirements-data.txt` + `requirements-realtime.txt`, tanpa paket tambahan):

| Runner | Hasil `tests/realtime` |
|---|---|
| Windows hosted, Python 3.12.10 | **32 failed, 245 passed, 5 skipped, 1 xfailed, 6 errors** |
| Linux hosted, Python 3.12 | 1 failed, 276 passed, 5 skipped, 1 xfailed, 6 errors |
| Laptop owner (native) | 33 failed, 244 passed, 6 errors |

Jumlah tes (283) dan 6 error identik di ketiga tempat. Distribusi kegagalan per berkas cocok dengan laporan owner §9
untuk 9 dari 10 berkas; satu-satunya selisih adalah 1 tes di `test_phase_05c_r4_hardening.py` (W-NAT-08).

## 3. Matriks root cause

| ID | Root cause | Kelas | Jumlah (hosted) | Lokasi | Perbaikan |
|---|---|---|---|---|---|
| **W-NAT-01** | `os.fsync()` pada handle baca-saja. `FlushFileBuffers` Windows mensyaratkan akses tulis → `OSError [Errno 9]`. Di Linux diterima, jadi tak pernah terlihat di CI | **Cacat production code** | 27 F (25 langsung + 2 lewat subprocess: `assert 1 == 19`, `'' == 'ready'`) | `tick_journal.py:842–843` | `xauusd/durable.py::fsync_file` membuka `O_RDWR` di semua OS; kegagalan fsync tetap diteruskan |
| **W-NAT-02** | `replay_ticks(replace=True)`: `os.replace` dipanggil saat koneksi SQLite penjaga masih membuka tujuan. `MoveFileEx` menolak (`WinError 5`). **Laten**: baru muncul setelah W-NAT-01 diperbaiki | **Cacat production code** (fail-closed: output lama utuh, tapi fitur replace tak bisa dipakai di Windows) | 2 F (setelah W-NAT-01) | `tick_journal._publish_replay` | Jalur Windows: verifikasi di bawah `BEGIN EXCLUSIVE`, tutup SQLite, pegang tujuan via `CreateFile` share-mode **DELETE saja**, cek ulang identitas/ukuran/mtime/sidecar, lalu rename atomik **semantik POSIX** (`SetFileInformationByHandle` `FileRenameInfoEx`, `REPLACE_IF_EXISTS \| POSIX_SEMANTICS`) sementara handle penjaga masih terbuka. `MoveFileEx`/`os.replace` terbukti tetap menolak tujuan yang dibuka walau share-DELETE (run 48368521662). Satu primitif rename `_rename_replacement` untuk kedua OS. POSIX tidak berubah |
| **W-NAT-03** | Tes parent-death memakai `signal.SIGKILL` dan `/proc` | **Cacat test harness** | 1 F | `test_phase_05c_r3_iqa_delta.py` | `Popen.kill()` (TerminateProcess) + liveness lintas OS (`OpenProcess`/`WaitForSingleObject`). Di Windows tes kini benar-benar menguji Job Object `KILL_ON_JOB_CLOSE` |
| **W-NAT-04** | Harness `HostileSDK` khusus Linux: mencari `multiprocessing.connection.Connection` (Windows: `PipeConnection`), menulis mentah lewat `os.write` (Windows: `fileno()` = HANDLE), dan `ctypes.PyDLL(None).sleep` (tak ada libc). Child mati lebih awal → `SDK_INTERRUPTED_IPC`, bukan skenario yang dimaksud | **Cacat test harness** | 3 F ("regex tidak cocok": diharapkan `SDK_STALE_REPLY`/`SDK_TIMEOUT`/`SDK_STOPPING`, aktual `SDK_INTERRUPTED_IPC`) | `test_phase_05c_r3_iqa_delta.py::HostileSDK` | Kelas pipe lintas OS, `_winapi.WriteFile`, `PyDLL("kernel32").Sleep` (memegang GIL). Pada `low=2`, Windows (pipe mode pesan) memakai pesan nyata > `MAX_REPLY` |
| **W-NAT-05** | `httpx` (wajib untuk `starlette.testclient`) tidak ada di `requirements-realtime.txt`; CI hosted memasangnya terpisah | **Cacat dependensi/runbook (environment)** | 6 E + 1 F | `requirements-realtime.txt` | `httpx==0.28.1` dipin di requirements (pin sama dengan CI) |
| **W-NAT-06** | Pola fsync baca-saja yang sama di `xauusd/data_pipeline/storage.py:46–47` | **Cacat production code, tidak diperbaiki di PR ini** | 0 di `tests/realtime` | `storage.atomic` | Kode dipatok gerbang freeze `phase-02b-low-storage.yml`. Butuh keputusan audit/owner. Dikunci tes `xfail(strict=True)` yang akan gagal begitu cacatnya diperbaiki |
| **W-NAT-07** | `xauusd/data_pipeline/ingest.py` mengimpor `fcntl` (khusus POSIX) di tingkat modul → 11 dari 17 error koleksi `tests/` penuh di laptop owner | **Batasan platform / environment** (bukan bagian 33/6) | — | `ingest.py:3` | Tidak diubah (dipatok freeze yang sama). Keputusan: pipeline akuisisi dinyatakan Linux-only, atau dibuka untuk port Windows lewat audit |
| **W-NAT-08** | Kegagalan ke-33 hanya di laptop owner, `r4_hardening` (owner: "SDK_INTERRUPTED_IPC (1)"). Lulus di Windows hosted | **Belum terklasifikasi — butuh artefak** | 0 (hosted) | `test_rolling_worker_budget_survives_isolated_crashes_and_restores_after_cooldown` | Lihat §5 |
| **W-NAT-09** | Suite 05A di Windows jauh lebih lambat (tes `test_offline_replay…` 28 dt di Linux, > 3 menit di Windows hosted): setiap commit SQLite `synchronous=FULL` memanggil `FlushFileBuffers` | **Karakteristik environment, bukan cacat** | 0 | `xauusd/realtime/storage.py` | Tidak dilonggarkan. Relevan untuk DC-IQA-01 (timing native) — perlu diukur di laptop owner |
| **W-NAT-10** | Tes `test_foreground_transaction_deadline[lock]` mengukur batas **bawah** (tertahan lock ≥ 20 ms) dengan `time.monotonic()`. Di Python 3.12 Windows resolusinya ±15,6 ms (`GetTickCount64`), jadi 25 ms nyata terbaca 16 ms. Muncul terputus-putus setelah kegagalan lain hilang (run 48373964821) | **Cacat test harness** | 1 F (intermiten) | `test_phase_05c_r5_1_publication.py` | Diukur dengan `perf_counter()`; ambang 20 ms tidak diubah. Catatan produksi: tenggat di `sdk_worker`/`tick_capture` juga memakai `monotonic` sehingga di Python 3.12 Windows terkuantisasi ±15,6 ms (cadangan seperti `RECOVERY_SCHEDULING_RESERVE` 5 ms lebih kecil dari satu tick). Tidak diubah di PR ini; masuk DC-IQA-01. Skrip owner kini merekam resolusi jam |

Ringkas: **2 cacat production code diperbaiki** (W-NAT-01, -02), **1 cacat production code dicatat tapi dipatok freeze** (W-NAT-06),
**2 cacat test harness diperbaiki** (W-NAT-03, -04), **1 cacat dependensi diperbaiki** (W-NAT-05), **1 batasan platform** (W-NAT-07),
**1 belum terkonfirmasi** (W-NAT-08), **1 karakteristik environment** (W-NAT-09), **1 cacat harness intermiten** (W-NAT-10) yang juga membuka catatan timing produksi untuk DC-IQA-01.

## 4. Matriks per tes (baseline Windows hosted + kegagalan owner yang tidak tereproduksi)

F = failed, E = error koleksi. Root cause sesuai §3.

| # | | Tes (`tests/realtime/…`) | Root cause | Pesan di baseline |
|---|---|---|---|---|
| 1 | E | `test_phase_05a_iqa.py` | W-NAT-05 | RuntimeError: The starlette.testclient module requires the httpx package to be installed. |
| 2 | E | `test_phase_05a_latency_v2.py` | W-NAT-05 | RuntimeError: The starlette.testclient module requires the httpx package to be installed. |
| 3 | E | `test_phase_05a_writer_integration.py` | W-NAT-05 | RuntimeError: The starlette.testclient module requires the httpx package to be installed. |
| 4 | E | `test_phase_05c_market_data.py` | W-NAT-05 | RuntimeError: The starlette.testclient module requires the httpx package to be installed. |
| 5 | E | `test_phase_05c_r5_1_publication.py` | W-NAT-05 | RuntimeError: The starlette.testclient module requires the httpx package to be installed. |
| 6 | E | `test_realtime.py` | W-NAT-05 | RuntimeError: The starlette.testclient module requires the httpx package to be installed. |
| 7 | F | `test_phase_05c_r2_delta_iqa.py::test_both_boundaries_share_no_inferred_market_order[False]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 8 | F | `test_phase_05c_r2_delta_iqa.py::test_both_boundaries_share_no_inferred_market_order[True]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 9 | F | `test_phase_05c_r2_delta_iqa.py::test_directory_sync_failure_occurs_after_complete_publication` | W-NAT-01 → W-NAT-02 (laten) | OSError: [Errno 9] Bad file descriptor |
| 10 | F | `test_phase_05c_r2_delta_iqa.py::test_orphan_can_be_removed_after_producer_exits` | W-NAT-01 | AssertionError: assert 1 == 19 |
| 11 | F | `test_phase_05c_r2_delta_iqa.py::test_rename_failure_preserves_preexisting_complete_output` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 12 | F | `test_phase_05c_r2_delta_iqa.py::test_replay_reads_uncheckpointed_source_and_rejects_destination_sidecars` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 13 | F | `test_phase_05c_r2_integrity.py::test_existing_output_replacement_and_concurrent_no_clobber` | W-NAT-01 → W-NAT-02 (laten) | OSError: [Errno 9] Bad file descriptor |
| 14 | F | `test_phase_05c_r2_integrity.py::test_failed_replacement_preserves_completed_output[disk]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 15 | F | `test_phase_05c_r2_integrity.py::test_failed_replacement_preserves_completed_output[lock]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 16 | F | `test_phase_05c_r2_integrity.py::test_failed_replacement_preserves_completed_output[validation]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 17 | F | `test_phase_05c_r2_integrity.py::test_kill_before_publication_and_restart` | W-NAT-01 | AssertionError: assert '' == 'ready' |
| 18 | F | `test_phase_05c_r2_integrity.py::test_late_endpoint_ambiguity_is_per_side_order_independent_and_replayable` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 19 | F | `test_phase_05c_r2_integrity.py::test_unresolved_empty_and_missing_middle_and_tail_survive_restart` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 20 | F | `test_phase_05c_r3_iqa_delta.py::test_database_full_during_worker_replacement_fails_closed` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 21 | F | `test_phase_05c_r3_iqa_delta.py::test_disk_exhaustion_fails_closed_with_consistent_journal` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 22 | F | `test_phase_05c_r3_iqa_delta.py::test_hostile_transport_is_contained_and_worker_replaced[5-SDK_STALE_REPLY]` | W-NAT-04 | AssertionError: Regex pattern did not match. |
| 23 | F | `test_phase_05c_r3_iqa_delta.py::test_hostile_transport_is_contained_and_worker_replaced[7-SDK_TIMEOUT]` | W-NAT-04 | AssertionError: Regex pattern did not match. |
| 24 | F | `test_phase_05c_r3_iqa_delta.py::test_parent_death_reaps_worker_blocked_in_gil_holding_call` | W-NAT-03 | AttributeError: module 'signal' has no attribute 'SIGKILL'. Did you mean: 'SIGILL'? |
| 25 | F | `test_phase_05c_r3_iqa_delta.py::test_replay_reconstructs_trust_and_deferred_state` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 26 | F | `test_phase_05c_r3_iqa_delta.py::test_stop_during_gil_holding_call_is_bounded` | W-NAT-04 | AssertionError: Regex pattern did not match. |
| 27 | F | `test_phase_05c_r3_reliability.py::test_clock_latch_survives_reconnect_restart_and_stable_plateau[3608000]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 28 | F | `test_phase_05c_r3_reliability.py::test_clock_latch_survives_reconnect_restart_and_stable_plateau[7500]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 29 | F | `test_phase_05c_r5_2_integration.py::test_compressed_pilot_journal_with_renewals_replays_identically` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 30 | F | `test_phase_05c_r5_2_storage.py::test_codec_is_not_an_integrity_seal_replay_follows_stored_input` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 31 | F | `test_phase_05c_r5_2_storage.py::test_replay_is_identical_and_copies_input_text_verbatim[compact]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 32 | F | `test_phase_05c_r5_2_storage.py::test_replay_is_identical_and_copies_input_text_verbatim[legacy]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 33 | F | `test_phase_05c_r5_2_storage.py::test_replay_is_identical_and_copies_input_text_verbatim[mixed]` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 34 | F | `test_phase_05c_r5_isolation.py::test_attested_handoff_rollback_restart_and_replay` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 35 | F | `test_phase_05c_r5_isolation.py::test_blocked_recovery_does_not_put_capture_in_worker_cooldown` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 36 | F | `test_phase_05c_r_independent_qa.py::test_batch_db_cannot_feed_dashboard_or_execution_api` | W-NAT-05 | RuntimeError: The starlette.testclient module requires the httpx package to be installed. |
| 37 | F | `test_phase_05c_r_independent_qa.py::test_late_correction_is_deterministic_and_prefix_immutable` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 38 | F | `test_phase_05c_r_tick_capture.py::test_prefix_replay_and_execution_isolation` | W-NAT-01 | OSError: [Errno 9] Bad file descriptor |
| 39 | F | `test_phase_05c_r4_hardening.py::test_rolling_worker_budget_survives_isolated_crashes_and_restores_after_cooldown` (hanya di laptop owner) | W-NAT-08 (belum terkonfirmasi) | Owner: "SDK_INTERRUPTED_IPC"; lulus di Windows hosted |

Catatan rekonsiliasi dengan klasifikasi awal owner: "13 kegagalan fsync" adalah hitungan awal; di hosted ada 27 kegagalan dengan
root cause W-NAT-01 (termasuk 2 di subprocess yang pesannya tidak menyebut fsync). "Regex pesan error Windows: 3" dan
"SDK_INTERRUPTED_IPC: 1" bukan perbedaan teks pesan error Windows: ketiganya adalah W-NAT-04 (child harness mati duluan sehingga
`SDKWorker` dengan benar melaporkan `SDK_INTERRUPTED_IPC`). Kode `SDKWorker` sendiri berperilaku benar dan fail-closed.

## 5. Investigasi SDK_INTERRUPTED_IPC (terpisah)

1. **Bukan cacat `sdk_worker.py`.** Pada semua 3 kegagalan hosted, child harness mati sebelum mencapai skenario uji (W-NAT-04).
   Parent mendeteksi EOF/BrokenPipe dan mengembalikan `SDK_INTERRUPTED_IPC`, lalu mengganti worker. Itu perilaku fail-closed yang benar.
2. **Kandidat untuk kegagalan ke-33 (W-NAT-08)**, `test_rolling_worker_budget…` di `r4_hardening`: tes ini memakai `HostileSDK` `low=1`.
   Di `0c36cda`, di Windows, `low=1` tidak menulis frame parsial seperti di Linux; child mati karena `StopIteration` dari pencarian
   kelas pipe (W-NAT-04). Tes melakukan 9 spawn berturut-turut dengan `connect` timeout 5 dt dan `pages` timeout 2 dt. Di laptop owner
   (i7-8565U, RAM bebas 0,7–1,1 GB, Zscaler aktif sebagian sesi) spawn interpreter Windows + teardown child bertraceback bisa melewati
   batas itu. Hipotesis ini **belum terbukti**: pesan aktualnya tidak ada di laporan owner.
3. Perbaikan W-NAT-04 membuat `low=1` di Windows menjalankan skenario yang dimaksud (pesan mentah lalu `os._exit(3)`) tanpa traceback,
   sehingga lebih cepat dan deterministik. Kalau W-NAT-08 tetap gagal sesudah perbaikan ini, itu bukti timing native yang harus
   dibawa ke DC-IQA-01, **bukan** alasan menaikkan timeout atau melonggarkan assertion.
4. Yang dibutuhkan dari owner: JUnit XML dan log teks run native (perintah §10 menyimpannya otomatis).

## 6. Jaminan yang dipertahankan

| Jaminan | Status setelah W-NAT |
|---|---|
| Durability isi file | `fsync` tetap dipanggil di semua OS (kini lewat handle tulis). Tidak ada jalur "lewati fsync di Windows" |
| fsync gagal = fail-closed | `fsync_file` meneruskan exception; tes `test_tick_replay_fsync_failure_publishes_nothing` memastikan output tidak muncul |
| Directory fsync | POSIX tidak berubah. Windows: tetap no-op seperti sebelum W-NAT (Python tidak menyediakan handle direktori). Batasan residual, bukan pelonggaran |
| Publikasi atomik no-clobber | `os.link` tidak berubah |
| Replace atomik | POSIX tidak berubah. Windows: kini berfungsi; tujuan dipegang eksklusif (share DELETE saja) selama verifikasi **dan** rename. Rename semantik POSIX butuh Windows 10 1709+ dan NTFS; di sistem berkas lain panggilan gagal dengan exception tanpa jalur cadangan (fail-closed) |
| Containment child SDK | Linux `PDEATHSIG` dan Windows Job Object tidak diubah; tes parent-death kini menguji Job Object di Windows |
| Recovery / restart budget | Tidak diubah |
| Asumsi konservatif lain | Tidak ada assertion yang dilonggarkan, tidak ada tes yang di-skip untuk Windows. Satu-satunya cabang per-OS di tes adalah ekspektasi yang setara: pembaca yang membuka tujuan tidak pernah melihat file setengah jadi (Windows: replace ditolak; POSIX: pembaca tetap di snapshot lama) |

Perubahan perilaku yang perlu diketahui owner: di Windows, `replay_ticks(..., replace=True)` **ditolak** selama ada proses lain
(misalnya dashboard) yang membuka file tujuan. Ini lebih ketat dari POSIX dan sejalan dengan runbook ("restart dashboard untuk
mengganti jurnal").

## 7. Regression test per root cause

| Root cause | Tes |
|---|---|
| W-NAT-01 | `test_phase_05c_windows_native.py`: emulasi aturan `FlushFileBuffers` di POSIX (fsync pada descriptor baca-saja → EBADF), `test_emulation_reproduces_the_owner_failure`, `test_fsync_file_*`, `test_tick_replay_publishes_under_windows_fsync_rules`, `test_tick_replay_fsync_failure_publishes_nothing`. Terbukti gagal di kode lama, lulus di kode baru (Linux) |
| W-NAT-02 | `test_replacement_publishes_new_snapshot`, `test_replacement_with_open_reader_is_never_partial` (juga menuntut penggantian berhasil setelah pembaca menutup koneksi, jadi penolakan tidak bisa lulus secara trivial), `test_replacement_identity_guard_refuses_any_change[identity/size/mtime/sidecar]`; `test_rename_failure_preserves_preexisting_complete_output` kini menyuntikkan kegagalan di `_rename_replacement` (primitif yang dipakai kedua OS; mutan yang melewatinya di POSIX tertangkap) |
| W-NAT-03 | `test_parent_death_reaps_worker_blocked_in_gil_holding_call` kini lintas OS (nama tes dipertahankan) |
| W-NAT-04 | `HostileSDK` lintas OS; 5 tes yang ada (`hostile_transport[1..7]`, `stop_during_gil…`, `rolling_worker_budget…`) menjadi regresinya di Windows |
| W-NAT-05 | Workflow W-NAT memasang **hanya** requirements (tanpa `httpx` terpisah) + `pip check`; error koleksi akan muncul lagi kalau pin hilang |
| W-NAT-06 | `test_atomic_storage_publishes_under_windows_fsync_rules` `xfail(strict=True)` |
| W-NAT-08 | Belum ada; menunggu artefak |
| W-NAT-10 | `test_foreground_transaction_deadline` memakai `perf_counter`; `test_harness_lower_bound_clock_is_fine_grained` mengunci asumsi resolusi ≤ 1 ms dan batas bawah 20 ms pada lock SQLite nyata |

## 8. CI

Workflow baru `.github/workflows/phase-05c-windows-native.yml` (Windows + Linux hosted, job terpisah untuk suite 05C dan suite
realtime lain, ditambah job `owner-command` yang menjalankan perintah owner di Windows PowerShell 5.1). Hasil hosted dicatat di
deskripsi PR #55 dan di §11. Suite regresi yang ada (`uji` / Situs & Uji, low-storage, INT-CAL) tetap wajib dan tidak diubah.

## 9. Permintaan artefak ke owner

Bukti yang ada cukup untuk 32 dari 33 kegagalan dan 6 dari 6 error (direproduksi di hosted). Untuk menutup W-NAT-08 dan
memverifikasi native, kirim folder yang dibuat perintah §10 (`%USERPROFILE%\xauusd_evidence\wnat_<waktu>\`): JUnit XML per suite,
log teks lengkap, `pip-freeze.txt`, `environment.txt`, `SHA256SUMS.txt`. Kalau JUnit XML/log run 9 Des masih ada, kirim juga
(untuk pesan aktual W-NAT-08 di `0c36cda`).

## 10. Satu perintah uji ulang native (owner)

Dari folder repo di PowerShell (5.1 atau 7). Ganti `<SHA>` dengan head commit PR #55 yang tertera di deskripsi PR:

```powershell
powershell -ExecutionPolicy Bypass -File tools\owner\uji_native_05c.ps1 -Sha <SHA>
```

Skrip membuat worktree dan venv terpisah di `%LOCALAPPDATA%\QuantLab\wnat-<sha>` (checkout, stash, dan `.venv` kamu tidak
disentuh), memasang persis requirements, membangun dashboard, menjalankan `tests/realtime`, dan menyimpan artefak di
`%USERPROFILE%\xauusd_evidence\`. Tidak membuka MT5, tidak mengunduh data pasar, tidak menjalankan backtest. Tambahkan `-Hanya05C`
untuk suite 05C saja (±10–20 menit). Suite lengkap di Windows bisa ±1 jam (W-NAT-09).

Zscaler tidak perlu dimatikan untuk perintah ini: tesnya sintetis dan hanya pip/npm yang memakai jaringan.

## 11. Hasil CI hosted setelah perbaikan

Run [48377043483](https://github.com/2013tib-droid/Xauusd/actions/runs/48377043483) (PR #55, head `614ab96`, merge commit `83cef69`), lingkungan persis runbook:

| Job | Hasil |
|---|---|
| `05c (windows-latest)` — cakupan uji native owner + regresi W-NAT | **300 passed, 5 skipped, 2 xfailed, 0 failed** (12 m 33 d) |
| `owner-command` — `tools/owner/uji_native_05c.ps1 -Hanya05C` di Windows PowerShell 5.1 | **300 passed, 5 skipped, 2 xfailed** (exit 0), artefak tersimpan |
| `05c (ubuntu-latest)` | 300 passed, 5 skipped, 2 xfailed |
| `lain (ubuntu-latest)` — 05A, API dashboard | 336 passed |
| `lain (windows-latest)` | **336 passed** (43 m 05 d; run [48373964821](https://github.com/2013tib-droid/Xauusd/actions/runs/48373964821) di `0a3a760`, kode suite ini identik dengan `614ab96`). Tes terlama: `test_offline_replay_and_realtime_fixture_transport_have_identical_journal` 363 dt (Linux 28 dt); setup `test_observed_receipt_contains_actual_processing_and_commit_time` 762 dt — angka W-NAT-09 |
| `uji` (check wajib, Situs & Uji) | success |

5 skipped identik dengan baseline Linux dan Windows di `0c36cda` (tidak ada skip baru). 2 xfailed = R51-IQA-01 (sudah ada,
strict) dan W-NAT-06 (baru, strict). Riwayat iterasi yang gagal di hosted dan diperbaiki: W-NAT-02 dengan `MoveFileEx` biasa
(run 48368521662, 3 gagal), injeksi rename (run 48370409514, 1 gagal), W-NAT-10 flake timing (run 48373964821, 1 gagal).

Hijau di runner hosted **bukan** verifikasi native: Windows Server hosted bukan laptop owner (Windows 11 Home, 8 GB RAM, Zscaler).

## 12. Handoff QA independen

Reviewer harus bukan penulis PR ini. Yang perlu diperiksa:

1. **W-NAT-02** (bagian paling berisiko): `_publish_replay` jalur Windows. Pastikan (a) tidak ada jendela di mana tujuan bisa
   diganti proses lain tanpa terdeteksi di antara `db.close()` dan `CreateFile`; jendela itu ditutup oleh `_verify_unchanged` pada
   handle yang dipegang, (b) rename semantik POSIX (`_windows_posix_replace`: layout `FILE_RENAME_INFO` x64, prefiks `\\?\`,
   akses `DELETE`) benar-benar berhasil di Windows 11 owner, bukan hanya di Windows Server hosted, (c) kegagalan di setiap titik meninggalkan output lama utuh dan tanpa `.tick-replay-*`.
2. **W-NAT-01**: `fsync_file` membuka `O_RDWR` — pastikan tidak pernah membuat atau memotong file (tes `does_not_modify_or_truncate`)
   dan tidak dipanggil pada file yang bisa dibaca-saja secara sah.
3. **W-NAT-03/04**: harness Windows benar-benar menjalankan skenario yang sama (frame parsial, header oversize, stale token,
   panggilan pemegang GIL), bukan skenario yang lebih lunak.
4. Mutasi yang disarankan: kembalikan `staged.open("rb")` (W-NAT-01 harus gagal di Linux lewat emulasi); hapus `_verify_unchanged`
   dari jalur Windows; hapus flag `POSIX_SEMANTICS` (penggantian harus gagal selama handle penjaga terbuka); ganti share mode ke `FILE_SHARE_READ|WRITE|DELETE` (tes pembaca terbuka harus gagal di Windows);
   kembalikan `ctypes.PyDLL(None)` (tes `[7-SDK_TIMEOUT]` harus gagal di Windows).
5. Verifikasi native oleh owner (§10) tetap wajib sebelum DC-IQA-01 atau pilot dipertimbangkan.

## 13. Status tugas owner dan gate

| Tugas | Status |
|---|---|
| Tugas 8 — Native Windows + MT5 (05C) | **FAIL / ENGINEERING REMEDIATION REQUIRED**. Remediasi engineering di PR #55, belum di-merge, belum diverifikasi native. Jam Windows +0,93 dt (FAIL) tetap terbuka terpisah |
| Tugas 9 — Kesiapan backtest diagnostik | **BLOCKED**. `xauusd.run` punya `--until`; `xauusd.diagnostik` menolak batas setelah 2023-01-01; CSV lama owner mulai 2023-01-03 (tanpa bar development). Prasyarat: D-TZ, verifikasi candle anomali 29 Jan 2026, merge revisi cekdata (PR #52 sudah merged 16:43 UTC; status pemakaiannya di data owner perlu dikonfirmasi ulang), dan otorisasi tertulis L5. Diagnostik **tidak** menerapkan blackout berita (TRADING_PLAN §7); keterbatasan ini harus tetap dinyatakan di setiap hasil. Sesi ini tidak menjalankan backtest dan tidak membuka holdout |

Gate: Historical validation **NO-GO** · Realtime pilot **NO-GO** · Profitability **NOT VERIFIED** · Paper/live trading **NO-GO**.
Merge PR #55 mengikuti ruleset *Protect main* (PR + `uji`) dan persetujuan owner; sesi ini tidak me-merge.
