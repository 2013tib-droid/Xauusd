# MAS-A · Penutupan blocker infrastruktur Drive, backup dan restore (15 Des 2026)

Pelaksana: Claude Cloud (sesi engineering, **penulis kode**, bukan review independen). Lingkungan: kontainer
Linux cloud, Python 3.13, dependensi CI (`requirements-drive-oauth.txt`, `requirements-low-storage-backup.txt`,
pin pytest/pyarrow/duckdb sama dengan workflow). Tidak ada akses Google Drive, token nyata, kredensial
produksi, laptop owner, data historis, holdout, strategi, pilot, trading, atau backtest.

Branch `claude/mas-a-infrastructure-20261215`, basis main `bc2d4f5` (#107, log v1.73). Kode kandidat:
`221710859077a651c66983820510d1911e96528e` (`2217108`).

## 1. Ringkasan

| Butir | Hasil | Jenis bukti |
|---|---|---|
| OA-NAT-03 akar masalah | **H1 terkonfirmasi native 14 Des** (5/5 objek, laporan NATIVE-VPS/R2 di branch yang belum di-merge). Bukan temuan sesi ini, hanya direkonsiliasi | native (owner laptop) |
| OA-NAT-03 perbaikan | **FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW + NATIVE** — settle-before-pin, satu langkah `v→v+1` saja, hanya sebelum pin pertama | sintetis Linux |
| Strict xfail `test_first_publication_survives_async_version_bump` | jadi tes biasa, lulus | sintetis |
| C1-11 (restore gagal meninggalkan target sebagian tanpa penanda) | **FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW** — restore ditulis ke `<target>.RESTORE_INCOMPLETE`, di-rename ke target hanya setelah semua byte terverifikasi; tanpa penghapusan | sintetis Linux |
| Regresi Drive/backup penuh | **0 gagal** (angka §6) | sintetis Linux |
| Mutasi terarah kode baru | **21/21 terbunuh** | sintetis Linux |
| Blocker yang **ditutup** | **tidak ada** | — |

Tidak ada blocker yang ditutup. OA-NAT-03 dan C1-11 berpindah dari "belum diperbaiki" ke "perbaikan ada,
menunggu review independen dan bukti native". B4 tetap OPEN, B7 tetap NOT ESTABLISHED.

## 2. Rekonsiliasi status awal

Sumber yang dibaca: Master Log v1.73, `web/progres.html`, blocker matrix, laporan Cloud 2
(`XAUUSD_OA_NAT_03_TRANSFER_RECOVERY_20261212.md`), runbook OA-NAT-03, Paket 3, Paket 7, P7-01, Cloud 1, dan
PR #67–#107. Tidak ada PR terbuka saat mulai (`gh api …/pulls?state=open` kosong).

**Laporan native 14 Desember tidak ada di main.** Laporan itu ada di dua branch tanpa PR:
`claude/native-acceleration-vps-20261214` (`0ba6a86`, mengklaim log v1.74) dan
`claude/native-round2-20261214` (`935c36e`, berisi `0ba6a86` dan mengklaim v1.75). Dari
`reports/XAUUSD_NATIVE_ACCELERATION_VPS_TRANSITION_20261214.md` §5 dan trace `drive/a1–a4.jsonl`:

| Peran | Urutan versi (W = respons tulis, angka = `t_ms`) | Naik ke v2 sesudah tulis |
|---|---|---|
| reservation | W1@16984, 1@17406, 2@18312 | +1.328 ms |
| empty | W1@23453, 2@23890 | ≤ +437 ms |
| one-byte | W1@32859, 1@33312, 2@34984 | +2.125 ms |
| multi-chunk | W1@45968, 1@46453, 2@47390 | +1.422 ms |
| publication | W1@56562, 1@57250, 2@58172 | +1.610 ms |

Ukuran dan `sha256_prefix` tidak berubah saat versi naik; tidak ada versi turun (H2 tidak teramati); tidak ada
konflik identitas lain (H3 tidak teramati). Lane A berhenti di `UPLOADED_NOT_PUBLISHED` karena setiap objek baru
ditolak sekali; lane B/C dan restore tidak dijalankan. Laporan itu menyerahkan desain perbaikan ke cloud dengan
syarat penulis ≠ reviewer.

| ID | Status sebelum sesi ini | Status sesudah sesi ini |
|---|---|---|
| OA-NAT-01 | VERIFIED NATIVE (v1.45, `PRIVATE_ROOT_PINNED`); review independen + ambang mutasi OA-IQA-01 pending. Lane A 14 Des menjalankan `provision` lagi dengan hasil `PRIVATE_ROOT_PINNED` (bukti tambahan, belum di main) | **tidak berubah, tidak dikerjakan ulang.** Masih butuh review independen |
| OA-NAT-02 | ACCEPTED WITH CONDITIONS (v1.52; syarat C1-01: SHA uji native tidak terbit). Lane A 14 Des memakai sesi resumable asli Google pada SHA terbit `f151155` (PUT 308/200 diterima guard) | **tidak berubah, tidak dikerjakan ulang.** Bukti 14 Des pada SHA terbit dapat dipakai Codex/reviewer untuk menilai C1-01, tetapi laporannya belum di main |
| OA-NAT-03 | OPEN; akar masalah H1 terkonfirmasi native; perbaikan belum ada; strict xfail di main | **FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW + NATIVE** (§3) |
| C1-11 | OPEN (Cloud 1, MEDIUM, engineering) | **FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW** (§4) |
| C1-10, C1-25, P7-01, B4, B7 | lihat §8 | tidak berubah |

Pemeriksaan "jangan mengulang": `drive.py`, `archive.py`, `drive_diagnostic.py` dan `drive_reliability.py` di
main identik dengan worktree native 14 Des (`f151155`), dan strict xfail OA-NAT-03 masih ada di main. Jadi
perbaikan OA-NAT-03 belum pernah dibuat dan ini bukan patch duplikat.

## 3. Perbaikan OA-NAT-03: settle-before-pin

### 3.1 Kontrak

`Drive.settle(record, wait)` (`scripts/low_storage/drive.py`) dipanggil **hanya** untuk record yang belum punya
pin versi, tepat sebelum pin pertama:

1. Baca pertama lewat `match` (identitas penuh dan ACL owner-only). `base` = versi yang terbaca.
2. Baca ulang metadata tiap `SETTLE_INTERVAL` = 0,5 dtk. Pin dipasang setelah `SETTLE_QUIET` = 10 baca berturut
   tanpa perubahan (≥ 5 dtk jeda, belum termasuk waktu jaringan; data native terburuk 2,125 dtk).
3. Diterima: **tepat satu** langkah ke `base + 1`. Sesudah langkah itu masa tenang mulai dari nol.
4. Ditolak `VersionChanged` (fail-closed, bukan `Retryable`): langkah kedua, lompatan (≥ +2), versi turun,
   kembali ke versi lama, dan objek yang tidak tenang dalam `SETTLE_MAX_READS` = 40 baca.
5. Ditolak `RemoteError`: konflik identitas apa pun (`id`, `parents`, `trashed`, `appProperties.archiveKey`,
   `size`, checksum ≠ SHA lokal, versi bukan desimal), objek hilang, perubahan `name`, `mimeType`,
   `appProperties` (termasuk kunci tambahan), munculnya field baru, dan checksum yang berubah atau hilang.
   Checksum hanya boleh muncul dari kosong ke SHA lokal.
6. ACL owner-only diperiksa lagi setelah tenang.
7. Record yang sudah berpin **tidak pernah** di-settle: `settle` menolaknya, dan `Archive._settle` memakai
   `match` ketat seperti sebelumnya. Sesudah pin, setiap perubahan versi tetap `VersionChanged`, termasuk saat
   readback, reconciliation, `status` (`VERSION_DRIFT`) dan restore.
8. Settle hanya membaca. Isi tetap diverifikasi oleh readback SHA-256 penuh sesudahnya; settle tidak
   membuktikan apa pun tentang isi.

Titik pin yang diubah: `Archive._put` (objek data dan manifest), `Archive.reserve` (reservasi baru), dan jalur
reservasi tertunda di `drive_diagnostic.transfer` (pola a1 native). Pin lain tidak disentuh.

Jeda settle terpisah dari backoff retry (`Archive(settle_wait=…)`, bawaan mengikuti `wait`; CLI diagnostik
memakai `drive_diagnostic.SETTLE_WAIT = time.sleep`). Tes sintetis mengganti jeda lewat
`scripts/low_storage/conftest.py`; nilai produksi diuji tetap `time.sleep`.

### 3.2 Yang sengaja tidak dilakukan

- Tidak ada pengabaian perubahan versi secara global, tidak ada retry otomatis atas `VersionChanged`, dan tidak
  ada perubahan kondisi `conflicts()` (anchor mutasi IQA C2 tetap utuh).
- Pin tidak dilonggarkan untuk record yang dipatok run sebelumnya.
- Tidak ada perubahan OAuth, transport, kuota, penyimpanan lokal, S3 (`owner_backup.py`), engine strategi,
  pipeline historis atau jam Windows.

## 4. Perbaikan C1-11: restore tanpa target sebagian

Sebelumnya restore membuat target lebih dulu. Bila objek ketiga gagal, target tetap ada berisi `.capture.lock`
dan berkas yang sudah lolos, tanpa penanda gagal (Cloud 1, probe P1). Sekarang (`drive_diagnostic.restore`):

- berkas ditulis ke `<target>.RESTORE_INCOMPLETE` yang dibuat eksklusif;
- sisa restore tak lengkap dengan nama itu memblokir pemakaian ulang nama target (`An earlier incomplete
  restore exists; choose a new target`), tidak dipakai ulang dan tidak dibersihkan diam-diam;
- setelah semua objek terverifikasi, direktori di-rename ke target. Bila target muncul di tengah jalan
  (termasuk direktori kosong yang di POSIX akan ditimpa `rename`), restore menolak dan tidak menyentuhnya;
- **tidak ada penghapusan.** Versi pertama memakai penanda berkas yang dihapus saat sukses, tetapi audit
  statis independen `test_static_deletion_surface` menandai `unlink` baru itu. Desain diganti, audit tidak
  diubah.

Kontrak lama tetap: target harus baru, absolut, di luar store privat dan di luar repo Git; Drive tetap read-only.

## 5. Regression tests baru

`scripts/low_storage/test_oa_nat_03_settle.py` (46 tes) dan tambahan di
`test_drive_diagnostic_restore.py` (7 tes) serta `test_oa_nat_03_transfer_recovery.py`.

| Kategori yang diminta | Tes |
|---|---|
| Perubahan versi benign | `test_single_async_step_is_pinned_after_quiet_period[1,2,3,5]`, `test_object_already_stepped_or_never_stepping…`, `test_checksum_may_appear_late…`, `test_native_lane_a_shape_publishes_in_one_run` (5/5 objek naik, satu run, restore 4 berkas), `test_first_publication_survives_async_version_bump` (eks-xfail), `test_async_version_bump_native_signature_now_publishes_first_time[2]` |
| Perubahan konten aktual | `test_content_change_under_same_identity_is_never_accepted` (versi naik **dan** byte berubah di balik metadata yang sama → SHA-256 readback menolak di upload dan setiap resume), `test_identity_change_while_settling_is_refused[size, checksum]`, `test_content_change_after_publication_blocks_restore` |
| Metadata yang tidak diizinkan | `test_metadata_change_while_settling_is_refused[name, mimeType, appProperties-extra, new-field, checksum-vanishes]`, `test_identity_change_while_settling_is_refused[trashed, parents, id, archive-key, version-not-decimal]`, `test_sharing_change_while_settling_is_refused`, `test_metadata_change_on_new_object_fails_closed`, `test_any_other_version_movement_is_refused[second-step, jump, decrease, flip-back, late-second-step]`, `test_double_step_on_new_object_fails_closed_and_stays_unpublished` |
| Timeout | `test_timeout_while_settling_is_retryable_not_success`, `test_timeouts_while_settling_retry_then_fail_closed_then_resume`, `test_object_that_never_settles_is_refused`, `test_failed_restore_never_creates_the_target[timeout]` |
| Partial upload | `test_partial_upload_then_bump_resumes_and_publishes` (sesi sama, tidak ada byte dikirim dua kali), `test_lost_final_response_and_bump_is_settled_on_resume[one-byte, multi-chunk, publication]`, `test_pending_reservation_with_bump_is_settled_on_resume` |
| Restore mismatch | `test_step_on_pinned_object_after_publication_blocks_restore`, `test_content_change_after_publication_blocks_restore`, `test_failed_restore_never_creates_the_target[content, version, timeout]`, `test_target_appearing_during_restore_is_not_replaced[keep, None]`, `test_files_are_written_only_into_the_incomplete_directory`, `test_successful_restore_appears_only_under_the_target_name` |
| Pin tetap ketat | `test_pinned_record_is_never_settled`, `test_resume_of_pinned_record_keeps_strict_pin`, `test_readback_still_refuses_a_step_after_the_pin` |
| Idempotency, budget, retry | `test_settle_is_read_only`, `test_native_lane_a_shape…` (5 POST, 0 respons 409, tanpa duplikat), `test_archive_keeps_retry_backoff_separate_from_settle_pauses`, `test_production_pauses_are_real` |

Dua tes lama yang mengunci perilaku penolakan diubah ke kontrak baru dan dicatat di sini, bukan dilonggarkan:
`test_async_version_bump_reproduces_native_signature` → `…now_publishes_first_time` (trace tetap harus
menunjukkan transisi `1,1,2`), dan `test_content_change_under_same_identity_is_never_accepted` kini memaksa
perubahan byte lewat `tamper_after` karena upload pertama tidak lagi berhenti di `VersionChanged`.

## 6. Hasil verifikasi (synthetic/cloud, Linux)

| Suite | Main `bc2d4f5` | Kandidat |
|---|---|---|
| `scripts/low_storage` + `scripts/low_storage_iqa` + `scripts/low_storage_reverify` + `reports/paket7_20261214`, `-k "not sweep"` | 452 passed, 6 skipped, 7 deselected, 1 xfailed | **506 passed, 6 skipped, 7 deselected, 0 xfailed, 0 failed** (+54 = 46 settle + 7 restore + 1 eks-xfail) |
| Sweep IQA `test_remote_fault_sweep_restart_is_exact[crash, crash-after, lose, timeout]` (fault juga jatuh di baca settle) | — | 4/4 passed |
| Sweep IQA `test_local_write_crash_sweep` | — | passed |
| Sweep reverify `test_03_…_search_lag_sweep[crash-after, lose]` | — | 2/2 passed |
| Harness mutasi Cloud 2 `reports/oa_nat_03_evidence_20261212/mutasi_n.py` | 10/10 | **10/10 terbunuh** (anchor tetap berlaku) |
| Mutasi baru [`mas_a_20261215/mutasi_settle.py`](mas_a_20261215/mutasi_settle.py) | — | **21/21 terbunuh** ([log](mas_a_20261215/mutasi_settle.txt)) |
| `tests/` (backtester, tidak disentuh) | — | lokal: 2359 passed, 5 skipped, 4 xfailed, **4 failed karena lingkungan** (`web/quantlab/dist` tidak dibangun di kontainer ini; 4 tes dashboard realtime). CI `uji` pada `9202249` (membangun frontend) **success** |
| CI GitHub pada `9202249` (low-storage Linux 9 job + **Windows core**, `uji`, INT-CAL) | — | **semua success** ([run low-storage](https://github.com/2013tib-droid/Xauusd/actions/runs/49413993514), [uji](https://github.com/2013tib-droid/Xauusd/actions/runs/49413993489)) |

Catatan jujur:
- Pada iterasi pertama mutan S1 ("langkah kedua diterima") bertahan. Mutan itu ekuivalen: setelah satu langkah,
  `current` sudah `base+1`, jadi guard `not stepped` tidak pernah menentukan hasil. Guard dihapus dan S1 diganti
  mutan bermakna (langkah +1 berulang dari versi saat ini), yang terbunuh. Begitu juga R2 (`mkdir(exist_ok=True)`
  hanya berpengaruh saat race). Mutannya diganti "hapus pemeriksaan dan pakai ulang sisa staging", dan terbunuh.
- Harness mutasi IQA `scripts/low_storage_iqa/mutate.py` tidak bisa dijalankan apa adanya karena anchor C10/C11
  sudah hilang sebelum sesi ini (tercatat di laporan Cloud 2). Harness itu tidak diubah.
- Lima skip DPAPI/NTFS dan satu skip "baseline history unavailable" sama dengan main.
- Workflow `phase-02b-low-storage.yml` kini juga menjalankan `test_oa_nat_03_settle.py` (Linux dan Windows).
  CI pada `9202249` hijau di Linux dan `windows-latest`. Runner Windows GitHub **bukan** laptop owner dan bukan
  bukti native.

**Tidak ada bukti native untuk kode ini.** Semua angka di atas berasal dari server tiruan dan fault injection
lokal di Linux.

## 7. Pemeriksaan jalur (tugas 6)

| Jalur | Temuan | Tindakan |
|---|---|---|
| Upload | Objek baru ditolak sekali oleh H1 | settle-before-pin (§3) |
| Download/replay cache | Memakai pin ketat dan `.part` per `id.version`; tidak berubah. Pin yang di-settle membuat `.part` memakai versi tenang | tidak ada |
| Restore | C1-11 | §4. C1-10 (restore butuh state laptop) tetap terbuka, butuh keputusan desain lintas lingkungan |
| Retry | `Retryable` saat settle mengulang settle dari awal (dibatasi 3× oleh `Archive.retry`); `VersionChanged` tidak pernah di-retry | lihat R-MAS-A-1 |
| Idempotency | Settle hanya GET; tidak ada 409, duplikat, atau unggah ulang di semua tes lane | tidak ada |
| Storage budget | Settle tidak menulis disk lokal maupun Drive; `cloud_admit`/`Admission` tidak berubah. Staging restore memakai admission dan budget yang sama | tidak ada |
| Crash recovery | Jurnal disimpan sesudah readback, jadi crash saat settle meninggalkan record tanpa pin. `resume` mengulang settle (tes reservasi tertunda, `dropkill`, `kill`). Sweep IQA lulus | tidak ada |

## 8. Status blocker

**Benar-benar tertutup oleh sesi ini: tidak ada.**

| ID | Status | Yang masih dibutuhkan |
|---|---|---|
| OA-NAT-03 | FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW + NATIVE | review independen (penulis ≠ reviewer) atas kode dan mutasi; runbook §10 di laptop pada SHA kandidat |
| C1-11 | FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW | review independen; restore A/B/C native (§10) sebagai konfirmasi |
| B4 | OPEN | OA-NAT-03 native + lane B/C + restore A/B/C, lalu review trace |
| B7 | NOT ESTABLISHED | C1-25 (penulis backup data owner), C1-10, keputusan owner. Upload Drive yang lulus tidak membuktikan backup independen |
| OA-NAT-01 | VERIFIED NATIVE, review independen pending | tidak disentuh |
| OA-NAT-02 | ACCEPTED WITH CONDITIONS | C1-01 bisa dinilai ulang dengan bukti 14 Des (SHA terbit `f151155`) setelah laporan itu masuk main |
| P7-01 | FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW | tidak disentuh (S3) |
| C1-10, C1-25 | OPEN | di luar sesi ini |

### Residual risk

| ID | Risiko | Tingkat | Mitigasi |
|---|---|---|---|
| R-MAS-A-1 | Bila `Retryable` atau crash terjadi saat settle, settle berikutnya mulai dari versi yang terbaca saat itu. Satu langkah tambahan `v+1` bisa diterima sekali lagi | LOW | identitas, metadata dan ACL tetap dipatok, dan isi diverifikasi SHA-256 penuh. Hasil terburuk: pin `v+2` untuk byte yang sama |
| R-MAS-A-2 | Kenaikan versi yang datang setelah ≥ 5 dtk tenang tidak terserap. Sebelum pin disimpan → `VersionChanged`, `resume` memulihkan. Sesudah publikasi → `VERSION_DRIFT`, restore menolak, tanpa jalur rekonsiliasi otomatis | MEDIUM sampai bukti native | runbook §10 mencatat `status` +10 menit dan restore. Bila terjadi, konstanta tidak dinaikkan tanpa trace baru dan review |
| R-MAS-A-3 | Konstanta berasal dari 5 sampel, satu akun, satu malam. Google bisa mengubah perilaku | MEDIUM | kontrak tetap fail-closed bila perilaku berubah |
| R-MAS-A-4 | Biaya: ≥ 11 GET metadata dan ≥ 5 dtk per objek baru (native ±10–15 dtk/objek, ±1 menit/jendela sintetis) | LOW | dalam batas 10 menit runbook |
| R-MAS-A-5 | Sisa `<target>.RESTORE_INCOMPLETE` tidak dibersihkan otomatis | LOW (disengaja) | cleanup hanya dengan izin owner |
| R-MAS-A-6 | Race pada `rename` staging → target masih punya jendela sangat sempit antara cek dan rename | LOW | target diperiksa tepat sebelum rename. Di Windows `rename` gagal sendiri bila target ada |

## 9. Commit dan angka akhir

| Commit | Isi |
|---|---|
| `221710859077a651c66983820510d1911e96528e` | **kode kandidat**: `drive.py`, `archive.py`, `drive_diagnostic.py`, `drive_reliability.py`, `conftest.py`, tes, workflow |
| commit sesudahnya | laporan ini dan `reports/mas_a_20261215/` (harness + log mutasi), tanpa perubahan kode |

Hash berkas kandidat (SHA-256) untuk runbook §10.0 tercantum di [`mas_a_20261215/hash_kandidat.txt`](mas_a_20261215/hash_kandidat.txt).

## 10. Runbook verifikasi native (Claude Laptop, setelah kandidat tersedia)

Dasar: [runbook OA-NAT-03](XAUUSD_OA_NAT_03_NATIVE_ACCEPTANCE_RUNBOOK.md) §1–§9 tetap berlaku. Yang berubah
ada di bawah. Semua data sintetis. Tidak ada transfer data owner, holdout, pilot, order, backtest atau
penghapusan. `DriveOAuth` asli tidak disentuh.

### 10.0 Prasyarat (satu gagal → BLOCKED)

1. Izin tertulis owner untuk sesi ini (izin Paket 8 B4 bersyarat: hanya fixture sintetis, setelah QA
   independen **kandidat ini** dan preflight kanonik lulus). Izin 14 Des 14:18 UTC tidak otomatis berlaku untuk
   SHA baru. Minta konfirmasi ulang.
2. Review independen kandidat ini sudah ada, atau owner menyatakan tertulis menjalankan native sebelum review
   sebagai *diagnosis*. Hasilnya lalu dicatat sebagai diagnosis, bukan penerimaan.
3. Grant lane A dibuat 14 Des ±14:20 UTC. Aplikasi OAuth masih Testing, jadi refresh token diperkirakan
   kedaluwarsa ±21 Des. Bila `AUTHORIZATION_REQUIRED_OR_REFUSED`, berhenti dan minta izin `reauthorize`.
4. Worktree bersih pada SHA kandidat:

```powershell
git fetch origin claude/mas-a-infrastructure-20261215
git worktree add "$env:LOCALAPPDATA\QuantLab\wt-mas-a" 221710859077a651c66983820510d1911e96528e
Set-Location "$env:LOCALAPPDATA\QuantLab\wt-mas-a"
git rev-parse HEAD
git status --porcelain            # harus kosong
git hash-object scripts/low_storage/drive.py scripts/low_storage/archive.py scripts/low_storage/drive_diagnostic.py scripts/low_storage/drive_reliability.py   # = blob di mas_a_20261215/hash_kandidat.txt
& $python -m pip check
& $python -m pytest -q -rs scripts\low_storage\test_oa_nat_03_transfer_recovery.py scripts\low_storage\test_oa_nat_03_settle.py scripts\low_storage\test_drive_diagnostic_restore.py --basetemp "$env:LOCALAPPDATA\QuantLab\pytest-mas-a"
```

   Harapan: `107 passed` (41 + 46 + 20 per berkas; DPAPI/NTFS tidak ada di tiga berkas ini) tanpa xfail. Hasil
   lain → BLOCKED, laporkan output. Preflight Windows kanonik (jam, ruang, charger) harus lulus.

### 10.1 Lane A — lanjutkan jendela yang tertahan (bukti utama)

Lane A berada di `UPLOADED_NOT_PUBLISHED` (`publication: remote-unpinned`, v2 stabil sejak 14 Des). Jangan
buat lane A baru.

| Langkah | Perintah | Harapan |
|---|---|---|
| A6 | `& $r status` | `UPLOADED_NOT_PUBLISHED`, `publication: remote-unpinned`. Lainnya → berhenti |
| A7 | `& $r resume --approve RESUME_SYNTHETIC --trace "$ev\a7.jsonl"` | exit 0 `SYNTHETIC_SHA256_VERIFIED`, durasi ±15–60 dtk |
| A8 | `& $r status` segera dan lagi ≥ 10 menit kemudian | `PUBLISHED` dua-duanya. `VERSION_DRIFT` → temuan R-MAS-A-2, berhenti |
| A9 | `& $r restore --approve RESTORE_SYNTHETIC --target "$env:LOCALAPPDATA\QuantLab\restore-mas-a-a"` | `RESTORE_SHA256_VERIFIED files=4 bytes=…`; `restore-mas-a-a.RESTORE_INCOMPLETE` **tidak ada**; `Get-FileHash` tiap berkas = namanya |

Di `a7.jsonl`, untuk `publication` harus ada ≥ 11 event `metadata` status 200 berturut, semua `version=2`, dan
jarak `t_ms` baca pertama sampai terakhir ≥ 5.000 ms. Tidak boleh ada `upload-*`/`session-put` ber-body.

### 10.2 Lane B dan C — seperti runbook §4–§5, dengan harapan baru

Siapkan lane `b` dan `c` seperti runbook §2 (izin, grant dan folder baru per lane). Tabel §4 dan §5 tetap
berlaku dengan perubahan ini:
- **Tidak boleh ada** `LANE_REFUSED class=VersionChanged`. Pengecualian lama "boleh diselingi penolakan
  `VersionChanged`" **dicabut**. Satu `VersionChanged` atau `…while settling` → berhenti, simpan trace
  (sampel R-MAS-A-2/3).
- B1–B4 harus tepat `75 → 76 → 75 → 0`; C1 exit 0.
- Restore B6/C3 harus memenuhi syarat A9.

### 10.3 Analisis trace (semua lane)

Per peran, ambil `kind=metadata` `status=200` urut `seq`:

```powershell
Get-Content "$ev\a7.jsonl" | ConvertFrom-Json | ? { $_.kind -eq 'metadata' -and $_.status -eq 200 } | select seq,t_ms,role,version,size,sha256_prefix
```

| Pola sesudah tulis terakhir objek | Kesimpulan |
|---|---|
| `v` (0–n kali) → `v+1` → ≥ 10 baca `v+1` → lanjut readback, exit 0 | settle bekerja native (sampel H1 baru) |
| ≥ 11 baca `v` tanpa langkah, exit 0 | objek tidak naik versi pada sampel itu; tetap valid |
| Langkah kedua, turun, atau perubahan ukuran/checksum | fail-closed seperti yang dimaksud. Berhenti, laporkan sebagai temuan Drive baru |
| `VersionChanged` di readback sesudah ≥ 10 baca tenang | R-MAS-A-2 terjadi. Berhenti, jangan ubah konstanta |

### 10.4 Kriteria

- **PASS native (kandidat MAS-A):** A7 exit 0, A8 `PUBLISHED` dua kali, A9 dan restore B/C terverifikasi tanpa
  direktori `.RESTORE_INCOMPLETE`; lane B `75→76→75→0` dan lane C exit 0 tanpa `VersionChanged`; trace §10.3
  sesuai; tidak ada rahasia di trace (runbook §7); F0 − F1 tepat seperti runbook §4.
- **FAIL:** exit 0 tanpa `PUBLISHED`, `PUBLISHED` dengan exit ≠ 0, duplikat atau 409, objek lengkap diunggah
  ulang, byte restore tidak cocok, target restore muncul padahal restore gagal, atau rahasia di trace.
- **BLOCKED:** prasyarat §10.0 tidak terpenuhi, OAuth/kuota/jaringan menghalangi sebelum tulis pertama.

PASS native **tidak** menutup OA-NAT-03 sendirian. Penutupan butuh review independen atas kode dan trace, lalu
dicatat Codex. B4 baru bisa ditutup setelah itu, dan B7 tetap terpisah.

Bukti disimpan di `reports/owner_evidence_<tanggal>_mas_a/`: SHA dan hash berkas, output pytest §10.0,
transkrip per perintah, semua `*.jsonl`, `LANE_STATUS`, F0/F1, output restore + `Get-FileHash`, tabel §10.3.

Cleanup (folder Drive lane, folder lokal lane, folder restore) hanya dengan izin owner.

## 11. Blok siap pakai untuk Codex

Sesi ini **tidak** mengubah `XAUUSD_MASTER_PROJECT_LOG.md`, `web/progres.html` atau blocker matrix, sesuai
permintaan agar Codex yang memasukkannya. Ini menyimpang dari aturan CLAUDE.md "catatan proyek ikut di PR yang
sama" atas instruksi eksplisit user. Nomor versi usulan **v1.76**: main v1.73, dan branch native tanpa PR sudah
mengklaim v1.74 (`0ba6a86`) dan v1.75 (`935c36e`). Periksa ulang PR terbuka sebelum memakai nomor.

### 11.1 Master Log §2 (paragraf baru, paling atas)

> **MAS-A-20261215 · v1.76 · Drive, backup dan restore.** Branch `claude/mas-a-infrastructure-20261215`, basis
> main `bc2d4f5` (#107, v1.73); kode kandidat `2217108`. Rekonsiliasi: laporan native 14 Des (branch
> `claude/native-round2-20261214`, belum di main) mengonfirmasi OA-NAT-03 = H1 pada 5/5 objek (`version` 1→2
> tanpa tulis, 0,4–2,2 dtk sesudah respons tulis; ukuran dan checksum tetap). Perbaikan belum ada di main
> (strict xfail masih ada), jadi bukan duplikat. **OA-NAT-03 FIX IMPLEMENTED (synthetic) / PENDING
> INDEPENDENT REVIEW + NATIVE:** record yang belum berpin baru dipatok setelah metadata tenang 10 baca
> berturut (≥ 5 dtk jeda). Tepat satu langkah `v→v+1` diterima, hanya sebelum pin pertama. Langkah kedua,
> lompatan, penurunan, perubahan nama/mime/appProperties/field baru/ACL, checksum berubah atau hilang, dan
> objek yang tidak tenang tetap ditolak. Pin yang sudah ada tetap ketat, dan isi tetap diverifikasi SHA-256
> penuh. Strict xfail menjadi tes biasa. **C1-11 FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW:**
> restore ditulis ke `<target>.RESTORE_INCOMPLETE` dan di-rename ke target hanya setelah semua byte
> terverifikasi, tanpa penghapusan. Regresi Drive/backup 506 passed (0 gagal, 0 xfail), 7 sweep IQA/reverify lulus, mutasi
> baru 21/21, mutasi Cloud 2 10/10. Tidak ada blocker ditutup: B4 OPEN, B7 NOT ESTABLISHED, OA-NAT-01/02
> tidak berubah. Runbook native di laporan §10 (lane A `resume`, lane B/C, restore A/B/C). Tanpa Drive nyata,
> kredensial, data owner, pilot, trading atau backtest. [Laporan](reports/XAUUSD_MAS_A_20261215.md)

### 11.2 Master Log, tabel temuan dan riwayat versi

- Baris OA-NAT-03: `FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW + NATIVE (v1.76)` — settle-before-pin
  `2217108`. Akar masalah H1 VERIFIED NATIVE 14 Des (laporan NATIVE-VPS §5).
- Baris C1-11: `FIX IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW (v1.76)`.
- Riwayat versi: `| 1.76 | 2026-12-15 | MAS-A: perbaikan OA-NAT-03 settle-before-pin dan C1-11 restore via staging; sintetis, review independen dan native pending; tidak ada blocker ditutup. |`

### 11.3 Blocker matrix, baris B4 (awal sel status)

> **OPEN v1.76.** OA-NAT-03 dan C1-11 FIX IMPLEMENTED (synthetic) di `2217108`, menunggu review independen dan
> runbook MAS-A §10 (lane A `resume` + restore, lane B/C tanpa `VersionChanged`). Strict xfail OA-NAT-03 sudah
> menjadi regresi biasa. **Riwayat v1.64.** …

### 11.4 `web/progres.html` (paragraf ringkasan baru, paling atas)

```html
<p class="hint"><strong>15 Des · v1.76 · MAS-A — perbaikan Google Drive dan restore.</strong> Penyebab masalah Drive dari laptop 14 Des sudah jelas: Google menaikkan nomor versi file baru satu kali, 0,4–2,2 detik sesudah upload, tanpa mengubah isinya. Kode lama menganggap itu perubahan dan menolak setiap file baru sekali. Sekarang alat menunggu sampai nomor versi tenang (sekitar 5 detik) sebelum mencatatnya. Hanya satu kenaikan yang diterima; perubahan lain, termasuk isi, nama, ukuran, checksum atau izin berbagi, tetap ditolak, dan isi tetap dicek byte per byte. Restore yang gagal kini tidak lagi meninggalkan folder tujuan setengah jadi. Semua ini baru diuji di cloud dengan server tiruan. Perlu review sesi lain dan uji di laptopmu (lanjutkan lane A, lalu lane B/C dan restore) sebelum dianggap beres. B4 tetap terbuka, backup independen B7 tetap belum terbukti. <a href="https://github.com/2013tib-droid/Xauusd/blob/claude/mas-a-infrastructure-20261215/reports/XAUUSD_MAS_A_20261215.md">Laporan</a></p>
```

Ganti juga "v1.73" di catatan "Batas halaman ini" menjadi versi yang dipakai.
