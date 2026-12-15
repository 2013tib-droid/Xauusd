# Finalization Sprint C · Storage dan Google Drive (Fase 6) · 15 Desember 2026

Pelaksana: Claude Cloud, sesi engineering (**penulis kode**, bukan review independen). Lingkungan: kontainer
Linux cloud, Python 3.13.18, pytest 8.4.2, dependensi sama dengan workflow low-storage. Tidak ada akses Google
Drive, S3, token, kredensial owner, laptop owner, data asli, holdout, strategi, pilot, trading atau backtest.

Branch `finalization/c-storage-delivery-20261215`, basis main `5f17bab` (#110). Kode kandidat:
`97d71093d4be95c550515e8f79e5034317f5c38e` (`97d7109`) (lihat [`finalization_c_20261215/hash_kandidat.txt`](finalization_c_20261215/hash_kandidat.txt)).

## 0. Dua label yang tidak boleh tertukar

| Label | Arti di laporan ini |
|---|---|
| **CLOUD IMPLEMENTATION DONE** | Kode ada di kandidat, tes sintetis dan mutasi lulus di Linux cloud. Tidak ada objek Google nyata yang disentuh |
| **NATIVE VERIFICATION PENDING** | Belum ada bukti di laptop owner atau host target. Hasil sintetis **bukan** bukti native dan tidak menggantikannya |

Tidak ada butir di laporan ini yang berstatus native verified karena sesi ini.

## 1. Rekonsiliasi awal

Main `5f17bab` (#109 MAS-B dan #110 MAS-D sudah merge). `gh api pulls?state=open` = kosong saat mulai, jadi
tidak ada PR lain yang menyentuh berkas ini. Sumber yang dibaca: Master Log v1.76 (tabel temuan dan §2a),
blocker matrix, laporan MAS-A, MAS-B, Cloud 1, Cloud 2, runbook OA-NAT-03, Q6 dan re-review B20.

| ID | Status di main | Keputusan sesi ini |
|---|---|---|
| OA-NAT-01 | VERIFIED NATIVE (v1.45), review independen pending | **Tidak disentuh.** Tidak ada cacat cloud yang tersisa. Sisa: review independen (ambang mutasi OA-IQA-01) |
| OA-NAT-02 | ACCEPTED WITH CONDITIONS (v1.52), syarat C1-01 | **Tidak disentuh.** Sisa: C1-01 dinilai reviewer dengan bukti native 14 Des pada SHA terbit |
| OA-NAT-03 | Settle-before-pin sudah di main (#108, `2217108`). Residual R-MAS-A-1 LOW terbuka | **Tidak diulang.** Hanya R-MAS-A-1 yang ditutup (§2) |
| C1-11 | Sudah di main (#108) | **Tidak diulang.** Hanya ditambah flush direktori staging (§3) |
| Q6 / Q6-F1 | Q6-F1 diterima pada re-review POSIX sintetis (v1.43). L8 dan W-NAT-08 terbuka (di luar storage) | **Tidak diulang.** Audit fsync dilanjutkan ke jalur Drive dan S3 yang belum tercakup Q6 (§3) |
| B4 | OPEN, menunggu native lane A/B/C dan restore | Kode cloud siap. Tetap OPEN, NATIVE VERIFICATION PENDING |
| B21 W-NAT-06/07 | Dibekukan (keputusan owner: unfreeze untuk Windows atau Linux-only) | **Tidak disentuh**, karena butuh keputusan owner dan menyentuh `xauusd/data_pipeline` yang dibekukan |
| C1-10, C1-25, B7 | OPEN / NOT ESTABLISHED | Di luar cakupan: butuh desain lintas lingkungan dan keputusan owner. Kebijakan backup tidak diubah |

Pemeriksaan "jangan mengulang": `Drive.settle`, `Archive._settle` dan restore staging di main identik dengan
#108. Tidak ada PR atau branch lain yang memuat jangkar settle atau flush direktori untuk jalur ini.

## 2. OA-NAT-03: jangkar settle yang dipersist (menutup R-MAS-A-1)

**Masalah (R-MAS-A-1, MAS-A §8).** `settle` menentukan basis dari baca pertama di setiap pemanggilan. Bila
`Retryable` (timeout) atau crash terjadi sesudah langkah `v→v+1`, pemanggilan berikutnya memakai `v+1` sebagai
basis dan bisa menerima satu langkah lagi. Akibatnya kenaikan kumulatif `v→v+2` bisa dipin. Isi tetap
diverifikasi SHA-256, jadi tidak ada byte salah yang diterima, tetapi kontrak "tepat satu langkah" bocor.
Tes kontrol `test_retry_after_step_cannot_buy_a_second_step` mereproduksinya di jalur lama (pin `3` dari `1`).

**Perbaikan.**

- `Drive.settle(record, wait, anchor=None)`: versi pertama yang terlihat dipersist lewat `anchor(version)`
  **sebelum** jeda dan baca berikutnya, sebagai `settle_base` di record jurnal.
- Record yang sudah punya `settle_base`: basis tetap dari jangkar. Baca pertama harus `base` atau `base+1`.
  Nilai lain (`base+2`, di bawah basis) → `VersionChanged`. Langkah kedua, kembali ke basis, lompatan dan
  semua aturan metadata MAS-A tetap berlaku. Jangkar yang sudah ada tidak pernah dipindah.
- Jangkar rusak (bukan string desimal ASCII) → `RemoteError` sebelum request apa pun.
  `valid_journal_version` kini juga memvalidasi `settle_base`, jadi `_put` dan `classify` menolaknya
  (`journal-conflict`).
- `Archive._settle` menyimpan jurnal saat jangkar (retry terbatas 3× di proses yang sama dan resume sesudah
  crash memakai basis yang sama). Reservasi: `DiagnosticArchive._anchor_reservation` dan jalur
  `pending_reservation` di `drive_diagnostic.transfer` menyimpan jangkar ke state terproteksi.
- Objek yang sudah teramati (punya jangkar) lalu hilang sebelum dipin **tidak diunggah ulang**: `_put` dan jalur
  reservasi tertunda menolak (`Previously observed … disappeared`), `classify` menandai `anchored-missing` →
  window `INCONSISTENT`.

**Yang tidak berubah.** Konstanta settle (0,5 dtk, 10 baca tenang, maks. 40 baca), `conflicts()`, pin ketat
sesudah pin pertama, readback SHA-256 penuh, ACL owner-only, `VersionChanged` tanpa retry otomatis. Record
lama tanpa `settle_base` (mis. lane A native yang tertahan di `UPLOADED_NOT_PUBLISHED`) tetap bisa di-resume.
Baca pertama menjadi jangkarnya.

**Mutasi konten tidak sah.** Settle tidak pernah membuktikan isi. Byte yang berubah di balik metadata yang
sama tetap ditolak readback (tes MAS-A `test_content_change_under_same_identity_is_never_accepted` dan
`test_content_change_after_publication_blocks_restore` lulus tanpa perubahan).

## 3. Durabilitas fsync (POSIX/Linux)

Audit semua titik tulis di `scripts/low_storage` jalur Drive dan S3. `storage.durable` (berkas + direktori)
dan jurnal sudah benar dan error selalu naik. Celah yang ditemukan dan ditutup:

| Titik | Sebelumnya | Sekarang |
|---|---|---|
| `Drive._download` (cache replay, dipakai restore) | data di-fsync per blok, tetapi `os.replace(partial, target)` tanpa flush direktori | `sync_directory(target.parent)` sesudah rename; error naik |
| `drive_diagnostic.restore` (staging C1-11) | rename staging → target lalu flush parent, tetapi entri berkas di staging tidak pernah di-flush (berkas kosong juga) | `sync_directory(staging)` sebelum rename. Bila gagal, EIO naik, target tidak ada, staging `.RESTORE_INCOMPLETE` tetap |
| `owner_backup.checkpoint` (pin versi S3) | berkas pin di-fsync, entri direktori state tidak | `sync_directory(state)` sesudah pin baru |
| `owner_backup.restore` | `mkdir` target, `link` dan `unlink` staging tanpa flush direktori | flush parent sesudah `mkdir`, flush target sesudah `link` (sebelum staging dilepas) dan sesudah `unlink`. Gagal flush → error naik, `.partial` tetap |

Tidak ada `except OSError: pass` di jalur tulis yang diubah. `sync_directory` tetap no-op di Windows
(NTFS tidak punya fsync direktori). Durabilitas rename NTFS tetap keputusan owner N1.4
(`XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md`) dan **tidak** dibuktikan oleh perubahan ini.

## 4. Regression test

Berkas baru [`scripts/low_storage/test_finalization_c_storage.py`](../scripts/low_storage/test_finalization_c_storage.py)
(36 tes, sintetis). Satu tes lama diubah hanya pada tanda tangan monkeypatch (`crash_first` meneruskan
`anchor`), tanpa mengubah asersi: `test_oa_nat_03_settle.py::test_pending_reservation_with_bump_is_settled_on_resume`.
Workflow `phase-02b-low-storage.yml` menjalankan berkas baru di Linux dan Windows core.

| Kategori | Tes |
|---|---|
| Jangkar sebelum jeda pertama | `test_anchor_is_persisted_before_the_first_pause` |
| Retry tidak membeli langkah kedua (kontrol lama + kontrak baru) | `test_retry_after_step_cannot_buy_a_second_step` |
| Resume berjangkar: hanya `base`/`base+1` | `test_anchored_record_accepts_only_base_or_one_step[3]`, `test_anchored_record_refuses_any_other_movement[5]` |
| Jangkar rusak | `test_malformed_anchor_is_refused_before_any_request[9]`, `test_valid_anchor_and_pin_pass_journal_validation`, `test_corrupt_anchor_in_journal_is_refused` |
| Crash sesudah jangkar (lane penuh) | `test_crash_after_anchor_then_single_step_publishes`, `test_crash_after_anchor_then_two_steps_fails_closed` |
| Reservasi tertunda | `test_pending_reservation_anchor_survives_a_crash`, `test_pending_reservation_anchor_then_single_step_publishes` |
| Objek berjangkar hilang | `test_anchored_object_that_disappears_is_never_uploaded_again` |
| fsync restore/cache | `test_restore_flushes_staging_before_rename_and_parent_after`, `test_restore_flush_failure_is_raised_and_leaves_no_target[staging, cache-entry]`, `test_cache_download_flushes_its_directory` |
| fsync primitive | `test_durable_write_propagates_fsync_and_directory_errors` |
| fsync S3 | `test_owner_backup_pin_directory_is_flushed_and_failure_raised`, `test_owner_backup_restore_flushes_link_before_dropping_staging`, `test_owner_backup_restore_flush_failure_never_drops_staging` |

### Hasil (sintetis, Linux cloud, bukan CI, bukan native)

| Suite | Main `5f17bab` | Kandidat `97d7109` |
|---|---|---|
| `scripts/low_storage` + `low_storage_iqa` + `low_storage_reverify` + `reports/paket7_20261214`, `-k "not sweep"` | 506 passed, 6 skipped, 7 deselected | — |
| Sama, ditambah `reports/paket16` | — | **546 passed, 6 skipped, 7 deselected, 0 failed, 0 xfail** (= 510 lama + 36 baru) |
| `test_finalization_c_storage.py` pada kode main (kontrol) | **30 dari 34 gagal** (versi awal 34 tes; 4 yang lulus adalah kontrol `durable` dan validasi) | 36/36 passed |
| Mutasi baru [`finalization_c_20261215/mutasi.py`](finalization_c_20261215/mutasi.py) | — | **18/18 terbunuh** ([log](finalization_c_20261215/mutasi.txt)) |
| Mutasi MAS-A `mas_a_20261215/mutasi_settle.py` (anchor S14/S15 disesuaikan) | 21/21 | **21/21 terbunuh** ([log](finalization_c_20261215/mutasi_mas_a_ulang.txt)) |
| Mutasi Cloud 2 `oa_nat_03_evidence_20261212/mutasi_n.py` | 10/10 | **10/10 terbunuh** ([log](finalization_c_20261215/mutasi_cloud2_ulang.txt)) |
| Sweep IQA `test_c_archive.py` + reverify `test_archive_reverify.py` (`-k sweep`: remote fault crash, crash-after, lose, timeout; local write crash; reverify crash-after, lose) | — | **7 passed** (21 menit), pada kode `97d7109` |

Lima skip DPAPI/NTFS dan satu skip "baseline history unavailable" sama dengan main. `tests/` (backtester) dan
`xauusd/` tidak disentuh, jadi tidak dijalankan ulang di sini. CI hosted (Linux dan `windows-latest`) berjalan
pada PR; runner Windows GitHub **bukan** laptop owner.

Catatan jujur: pada putaran mutasi pertama, J9 (jalur reservasi tertunda saat resume tidak menyimpan jangkar)
dan J10 (reservasi berjangkar yang hilang dibuat ulang) **bertahan**. Dua tes ditambahkan
(`test_resumed_pending_reservation_journals_its_anchor`, `test_anchored_pending_reservation_that_disappears_is_never_recreated`),
lalu harness dijalankan ulang penuh: 18/18. Anchor S14/S15 di harness MAS-A dan anchor N4 di harness Cloud 2 sempat
tidak cocok setelah perubahan. S14/S15 diperbarui ke tanda tangan baru dengan makna mutan yang sama. Cabang baru
di `classify` dipindah agar anchor N4 tetap utuh.

## 5. Blocker cloud yang ditutup

| ID | Status sesudah sesi ini |
|---|---|
| R-MAS-A-1 (residual OA-NAT-03, LOW) | **CLOUD IMPLEMENTATION DONE / PENDING INDEPENDENT REVIEW** |
| Celah flush direktori Drive/S3 (§3, temuan sesi ini, tanpa ID lama) | **CLOUD IMPLEMENTATION DONE / PENDING INDEPENDENT REVIEW**. Native Windows: tidak berlaku (no-op), lihat N1.4 |
| OA-NAT-03 | Kode cloud lengkap (#108 + jangkar). **NATIVE VERIFICATION PENDING** + review independen |
| B4 | **OPEN.** Tidak ada sisa pekerjaan kode cloud yang diketahui. Menunggu native §6 dan review trace |
| OA-NAT-01, OA-NAT-02, Q6, C1-11 | Tidak berubah (lihat §1) |
| C1-10, C1-25, B7, B21 | Tidak berubah. Butuh keputusan owner atau desain di luar Fase 6 cloud |

Tidak ada gate operasional yang ditutup. Penutupan formal hanya oleh review independen dan pencatatan Paket B.

## 6. Native acceptance yang masih diperlukan (siap dijalankan malam ini, **jangan** dijalankan sesi ini)

Dasar tetap [runbook OA-NAT-03](XAUUSD_OA_NAT_03_NATIVE_ACCEPTANCE_RUNBOOK.md) §1–§9 dan
[MAS-A §10](XAUUSD_MAS_A_20261215.md). Yang berubah hanya SHA kandidat, jumlah tes prasyarat, dan butir
jangkar di analisis trace. Semua fixture sintetis. Tanpa data owner, holdout, `DriveOAuth` asli, atau
penghapusan.

### 6.0 Prasyarat (satu gagal → BLOCKED)

1. Izin tertulis owner yang menyebut SHA kandidat ini. Izin untuk `2217108` tidak otomatis berlaku.
2. Review independen kandidat, **atau** pernyataan tertulis owner bahwa run malam ini adalah *diagnosis*.
3. Grant lane A masih berlaku (Testing, kedaluwarsa ±21 Des). Bila `AUTHORIZATION_REQUIRED_OR_REFUSED`,
   berhenti dan minta izin `reauthorize`.
4. Preflight Windows kanonik lulus (jam B22, ruang, charger). Tanpa proxy.

```powershell
git fetch origin finalization/c-storage-delivery-20261215
git worktree add "$env:LOCALAPPDATA\QuantLab\wt-fin-c" 97d71093d4be95c550515e8f79e5034317f5c38e
Set-Location "$env:LOCALAPPDATA\QuantLab\wt-fin-c"
git rev-parse HEAD                 # harus 97d71093d4be95c550515e8f79e5034317f5c38e
git status --porcelain             # harus kosong
git hash-object scripts/low_storage/drive.py scripts/low_storage/archive.py scripts/low_storage/drive_diagnostic.py scripts/low_storage/drive_reliability.py scripts/low_storage/owner_backup.py
# bandingkan dengan reports/finalization_c_20261215/hash_kandidat.txt
& $python -m pip check
& $python -m pytest -q -rs scripts\low_storage\test_oa_nat_03_transfer_recovery.py scripts\low_storage\test_oa_nat_03_settle.py scripts\low_storage\test_drive_diagnostic_restore.py scripts\low_storage\test_finalization_c_storage.py --basetemp "$env:LOCALAPPDATA\QuantLab\pytest-fin-c"
```

Harapan: `143 passed`, 0 failed, 0 xfail, 0 skip. Hasil lain → BLOCKED, simpan output.

Pakai kolom pertama `hash_kandidat.txt` (blob `git hash-object`). Kolom SHA-256 hanya cocok untuk checkout LF;
dengan `core.autocrlf=true` di Windows `Get-FileHash` akan berbeda. Itu bukan tanda kode berubah selama blob sama.

### 6.1 Kriteria native yang masih diperlukan

| # | Kriteria | Perintah (runbook) | PASS bila |
|---|---|---|---|
| N-C1 | Lane A tertahan dilanjutkan | MAS-A §10.1 A6–A9 (`status`, `resume`, `status` +0 dan +10 menit, `restore`) | `UPLOADED_NOT_PUBLISHED` → exit 0 `SYNTHETIC_SHA256_VERIFIED` → `PUBLISHED` dua kali → `RESTORE_SHA256_VERIFIED files=4`, tanpa `*.RESTORE_INCOMPLETE`, `Get-FileHash` = nama berkas |
| N-C2 | Jangkar tercatat di jurnal | sesudah A7: `& $r status` dan lihat trace store | `publication` dipin; tidak ada `anchored-missing`, `journal-conflict` |
| N-C3 | Lane B (kill, respons hilang) | runbook §4 B1–B4 dengan harapan MAS-A §10.2 | exit `75 → 76 → 75 → 0`, tanpa `VersionChanged`, tanpa 409/duplikat |
| N-C4 | Lane C (putus di tengah body) | runbook §5 C1 | exit 0 tanpa `VersionChanged` |
| N-C5 | Restore B dan C | MAS-A §10.1 A9 untuk lane `b` dan `c`, target baru | sama dengan N-C1 restore |
| N-C6 | Trace settle per objek baru | MAS-A §10.3 | `v` (0–n) → `v+1` → ≥ 10 baca `v+1`, atau ≥ 11 baca `v`. Tidak ada `persisted settle anchor` |
| N-C7 | Rahasia | runbook §7 | 0 token, 0 URL sesi utuh, 0 email |
| N-C8 | Drift sesudah pin (R-MAS-A-2) | `status` ≥ 10 menit sesudah PUBLISHED, tiap lane | tetap `PUBLISHED`. `VERSION_DRIFT` → temuan, konstanta tidak diubah |
| N-C9 | Durabilitas NTFS (N1.4) | tidak ada perintah; keputusan owner tertulis | owner menerima atau menolak rename NTFS tanpa flush direktori. Perubahan §3 tidak berpengaruh di Windows |
| N-C10 | (opsional, hanya bila host target Linux/VPS) | tes §6.0 di host itu, ditambah `test_owner_backup.py` | lulus di Python dan filesystem target. Tetap sintetis, bukan bukti power-loss |

Kondisi berhenti: semua kondisi runbook §7, ditambah `VersionChanged … persisted settle anchor` atau
`Previously observed … disappeared` (keduanya fail-closed yang disengaja; simpan trace, jangan resume ulang
tanpa analisis).

**FAIL** bila: exit 0 tanpa `PUBLISHED`, `PUBLISHED` dengan exit ≠ 0, duplikat/409, unggah ulang objek lengkap,
byte restore tidak cocok, target restore muncul padahal gagal, atau rahasia di trace.

Bukti disimpan di `reports/owner_evidence_<tanggal>_fin_c/`: SHA dan `git hash-object`, output pytest §6.0,
transkrip per perintah, semua `*.jsonl`, `LANE_STATUS`, F0/F1, output restore dan `Get-FileHash`, tabel trace.
Cleanup folder lane atau restore hanya dengan izin owner.

PASS native **tidak** menutup OA-NAT-03 atau B4 sendirian. Penutupan butuh review independen kode dan trace,
lalu pencatatan oleh Paket B. B7 tetap terpisah (C1-10, C1-25, keputusan owner).

## 7. Residual risk

| ID | Risiko | Tingkat |
|---|---|---|
| R-MAS-A-1 | Ditutup secara cloud (§2) | — |
| R-MAS-A-2 | Kenaikan versi sesudah ≥ 5 dtk tenang. Sesudah publikasi → `VERSION_DRIFT`, tanpa rekonsiliasi otomatis | MEDIUM sampai bukti native |
| R-MAS-A-3 | Konstanta dari 5 sampel, satu akun, satu malam | MEDIUM |
| R-FIN-C-1 | Jangkar tersimpan dari versi yang sudah naik (crash terjadi sesudah langkah tetapi sebelum baca pertama). Resume menerima `base` atau `base+1` dari nilai itu. Ini sama dengan perilaku run tunggal MAS-A, dan tidak lagi bisa diulang | LOW |
| R-FIN-C-2 | Objek berjangkar yang hilang menahan window di `INCONSISTENT` tanpa jalur otomatis | LOW (disengaja, butuh rekonsiliasi operator) |
| R-FIN-C-3 | Flush direktori hanya bermakna di POSIX. Tes memeriksa urutan panggilan dan propagasi error, bukan pemadaman listrik nyata | LOW/INFO |

## 8. Handoff ke Paket B (integrasi)

Sesuai instruksi, sesi ini **tidak** mengedit `XAUUSD_MASTER_PROJECT_LOG.md`, `web/progres.html` atau blocker
matrix, dan tidak menyentuh engine trading (`xauusd/`). Ini menyimpang dari aturan CLAUDE.md "catatan proyek
ikut di PR yang sama" atas instruksi eksplisit user. Paket B mencatatnya. Nomor versi tidak dipilih di sini.
Periksa PR terbuka sebelum memakai nomor.

Usulan isi:

- **Tabel temuan, baris OA-NAT-03:** `CLOUD IMPLEMENTATION DONE (#108 + jangkar settle Finalization C) /
  NATIVE VERIFICATION PENDING + IQA`. R-MAS-A-1 ditutup di cloud.
- **Matriks B4:** `OPEN. Tidak ada sisa kode cloud yang diketahui. Menunggu N-C1…N-C8 (laporan Finalization C
  §6) dan review independen.`
- **Baris baru (temuan sesi ini):** flush direktori Drive/S3 di jalur restore, cache dan pin. CLOUD
  IMPLEMENTATION DONE / PENDING INDEPENDENT REVIEW. Windows no-op, keputusan N1.4 tetap milik owner.
- **Q6, OA-NAT-01/02, C1-10, C1-25, B7, B21:** tidak berubah.
