# Phase 05C — Integrasi perbaikan R51-IQA-01/02/03 ke atas R5.2 (C1, log v1.31)

Tanggal: 10 Desember 2026. Basis: `main` = `fc37ce3` (merge PR #59). Branch: `claude/bold-turing-j87z60`.
Pekerjaan engineering satu sesi Claude. **Ini bukan QA independen.** Semua angka sintetis (Linux, Python 3.13.18,
bukan pin CI).

## 1. Latar

Temuan R51-IQA-01/02/03 berasal dari [QA independen R5.1](PHASE_05C_R5_1_INDEPENDENT_QA.md). Perbaikannya dibuat
Codex di `origin/codex/coordinated-collector` (`9023a40`, `82f5177`) dan diterima QA independen terkoordinasi pada
collector `a417d0c` (log §4, 7 Des). Cabang itu bercabang dari kandidat R5.1 `5acf8ec`, sejajar dengan R5.2, dan
tidak pernah digabung. Jadi di `main` ketiganya masih terbuka. Itu dikoreksi di v1.26 dan dicatat sebagai tugas
C1 di papan kerja §2a.

## 2. Yang diintegrasikan

Hanya bagian perbaikan R51-IQA dari dua commit itu. Logikanya dipindahkan apa adanya, lalu disesuaikan dengan
`TickJournal.append` versi R5.2 (parameter `_stored`/`_renewing`, payload ringkas). Tidak ada perilaku R5.2 yang
diubah.

| Temuan | Perubahan | Berkas |
|---|---|---|
| **R51-IQA-01** (LOW): kegagalan ACK sesudah COMMIT payload tepat waktu tidak terklasifikasi | Transaksi ACK sekarang `BEGIN IMMEDIATE` tersendiri. Setiap `sqlite3.Error` di dalamnya menjadi `CaptureAckFailed("CAPTURE_ACK_FAILED")`. Collector menangkapnya lewat `stop_publication`: FAULT `CAPTURE_ACK_FAILED` ditulis kalau lock sudah lepas; kalau tidak, dicatat di log dan collector berhenti. Marker karantina tetap ada, dan pembaca tetap menolak. | `tick_journal.py`, `tick_capture.py` |
| **R51-IQA-02** (LOW): kode pra-R5.1 bisa mengekspor journal yang dikarantina | Gerbang skema: selama marker ada, `settings` memuat `publication_unconfirmed: true`. Replay R5 meneruskan settings apa adanya ke konstruktornya, jadi ia gagal dengan `TypeError` sebelum membaca input. Kunci ini ditulis atomik bersama marker dan dihapus atomik bersama ACK. Karantina lama (tanpa kunci itu) dinaikkan saat journal dibuka ulang, **tanpa** menghapus marker. | `tick_journal.py` |
| **R51-IQA-03** (INFO): commit RECOVERY tanpa deadline publikasi | `recover(..., deadline_ns, timer_ns)`. Di jalur operasional, recovery yang berhasil (tanpa `failure`) memakai deadline capture dan marker yang sama dengan BATCH. Deadline yang lewat menjadi stop terklasifikasi. | `tick_journal.py`, `tick_capture.py` |

## 3. Yang sengaja tidak diintegrasikan

- **Perubahan `sdk_worker.py` di `9023a40`** (satu thread I/O per generasi, `SimpleQueue`, deadline berbasis ns).
  Ini optimasi overhead untuk DC-IQA-01, bukan perbaikan R51-IQA. `sdk_worker.py` di `main` belum berubah sejak
  `5acf8ec`, tetapi harness lintas-OS-nya baru disesuaikan W-NAT (PR #55) dan hijau di Windows hosted. Mengubah
  jalur IPC sebelum uji ulang native W-NAT akan mencampur dua sumber regresi. Keputusan terpisah, terkait DC-IQA-01.
- **Skrip timing** `scripts/collector_timing_case.py` dan `collector_timing_protocol.sh`, serta perubahan workflow
  `xauusd-dashboard-integration-qa.yml`. Keduanya alat ukur DC-IQA-01 yang dipatok ke cabang codex.
- **Commit codex lain** (`ecbbb8d`, `5dc46a0`, `69b4506`: zona waktu History di dashboard; `d054c28`, `6e2608d`,
  `3fd824e`, `d5393db`, `a417d0c`: kontrak collector sintetis dan CI-nya). Bukan bagian dari C1.
- **Rekomendasi QA R5.1 yang tidak pernah dibuat Codex.** Ini juga tidak dibuat di sini:
  - lock file eksklusif tingkat OS untuk satu writer;
  - alat rebuild journal dari input yang eligible (sudah tercakup tugas C4).

  Aturan satu writer dan satu checkout terpatok di runbook pilot ([R5.3](PHASE_05C_R5_3_DENSITY_PILOT_PREP.md) §1.3–1.4)
  **tetap berlaku**.

## 4. Bukti

Tes baru di `tests/realtime/test_phase_05c_r5_1_publication.py`. Tiga tes pertama dipindahkan dari cabang codex,
tes keempat adalah kontrol baru:

- `test_ack_lock_failure_stops_and_records_fault_when_lock_releases`: collector sintetis. Writer kedua memegang lock
  di antara COMMIT dan ACK. Hasilnya FAULT `CAPTURE_ACK_FAILED`, `batch_health` kosong, dan replay ditolak.
- `test_recovery_publication_obeys_capture_deadline[before_commit|inside_commit]`. Sebelum commit: tidak ada yang
  ditulis, dan interval recovery tetap terjadwal. Di dalam commit: dikarantina, replay ditolak, dan konstruktor gaya
  R5 gagal dengan `TypeError publication_unconfirmed`.
- `test_reopen_upgrades_an_existing_quarantine_without_publishing`: karantina lama dinaikkan, marker tetap, replay
  ditolak.
- `test_timely_ack_restores_plain_settings` (kontrol): ACK yang berhasil tidak meninggalkan kunci gerbang, dan replay
  normal tetap jalan.

Tes `test_r51_iqa_01_ack_failure_after_timely_commit_is_classified` di
`tests/realtime/test_phase_05c_r5_3_density.py` dulunya xfail *strict*. Sekarang tes ini tes biasa yang memeriksa
`CaptureAckFailed`, pesan `CAPTURE_ACK_FAILED`, dan penyebab `OperationalError`.

**Kontrol negatif.** `tick_journal.py` dan `tick_capture.py` dikembalikan ke `fc37ce3`, ditambah shim kelas kosong
`CaptureAckFailed` supaya modul tes bisa diimpor. Hasilnya **5 gagal, 34 lulus**: keempat tes R51 yang dipindahkan
gagal, ditambah tes bekas xfail. Kontrol `test_timely_ack_restores_plain_settings` lulus di kedua versi, sesuai
harapan.

**Suite lokal** (Python 3.13.18, dashboard di-build dengan `npm ci`/`npm run build`):

| Suite | Hasil |
|---|---|
| `tests/realtime` | 642 lulus, 5 dilewati, 1 xfail (W-NAT-06 strict, disengaja) |
| `tests/` tanpa realtime | 1150 lulus, 3 xfail |
| `scripts/coordinated_delta_iqa/test_dqa_realtime_writer.py` | 49 lulus |
| `scripts/consolidated_release_iqa/test_rt_dqa01_provider.py` | 3 lulus |
| Paritas JS (`web/tests/parity.mjs`) | 9 kasus / 420 trade cocok |
| No-lookahead JS | 4.308 pemeriksaan |
| `check_secrets_tracked.py` | OK |

**Tidak dijalankan:**
- `qa/phase_05c_r5/test_independent.py`: paket bukti historis yang butuh worktree R4/R5 terpatok (lihat
  `REPRODUCE.md`) dan tidak dijalankan CI.
- Windows native.
- Pengukuran timing DC-IQA-01.

## 5. Status dan yang dibutuhkan

| Temuan | Status sesudah integrasi | Sisa |
|---|---|---|
| R51-IQA-01 | **FIX ON BRANCH, IQA PENDING** | Review independen. Lock file tingkat OS tidak ada, jadi aturan satu writer di runbook tetap wajib. Alat rebuild ada di C4. |
| R51-IQA-02 | **FIX ON BRANCH, IQA PENDING** | Gerbang hanya menghentikan pembaca yang meneruskan settings apa adanya (replay R5). Pembaca lain yang membaca tabel mentah tetap bisa membacanya, jadi kontrol deployment (satu checkout terpatok) tetap wajib. |
| R51-IQA-03 | **FIX ON BRANCH, IQA PENDING** | Recovery dengan `failure` (tanpa halaman) tidak diberi deadline, sama dengan desain codex. Recovery itu tidak memajukan cursor atau seal. |

Verdict tetap:
- Pilot realtime **NO-GO**, DC-IQA-01 **OPEN/BLOCKED**, native Windows **NOT VERIFIED**.
- Phase 04 **BLOCKED**.
- Tidak ada data pasar yang disentuh, tidak ada backtest, dan holdout tidak dibuka.
