# OA-NAT-03 dan pemulihan transfer terputus — laporan engineering Cloud 2

## Rekonsiliasi v1.53 · 13 Des 2026

Basis baru `main` di `d48506e`, termasuk #79–#82. OA-NAT-03 OPEN. Perubahan versi selama pembacaan ulang mereproduksi penolakan di lingkungan sintetis. Penyebab di Drive belum terbukti. `VersionChanged` tetap menolak objek tanpa retry otomatis. Pemulihan transfer terputus baru diuji secara sintetis. B4 OPEN dan B7 NOT ESTABLISHED.

- Status kini mencocokkan ID, folder induk, kunci arsip, versi dan ukuran. Nilai metadata dan rentang byte yang tidak sesuai format tidak disalin ke trace. Pesan penolakan dibatasi pada kalimat tetap.
- Regresi Linux Python 3.12 mencatat 177 lulus, 5 dilewati (DPAPI dan NTFS Windows), 1 xfail ketat. Uji ulang khusus OA-NAT-03 mencatat 38 lulus dan 1 xfail. Uji yang diharapkan gagal hanya menerima `VersionChanged` dan tetap strict. Anchor mutasi N8 disesuaikan dengan format baru. Hasil mutasi di bawah berasal dari snapshot awal.
- Runbook native mensyaratkan preflight Windows termasuk jam, dan persetujuan owner terpisah per lane. Tidak ada akses Drive aktual.

## Snapshot awal Cloud 2

Tanggal: 12 Desember 2026 · Pelaksana: Claude Cloud 2 (engineering implementer, *bukan* review independen)
Branch: `cloud/oa-nat-03-transfer-recovery-20261212`, ditumpuk di atas `3cbd8a6`
(`claude/native-round2-20261212`, log v1.49), yang berisi `9e8a188`, `3da96a4`, `ddd18db`.
Lingkungan: kontainer Linux cloud, Python 3.13, dependensi CI (`requirements-drive-oauth.txt`,
`requirements-low-storage-backup.txt`, pin pytest/pyarrow/duckdb sama dengan workflow). Tidak ada akses
Google Drive, token nyata, laptop owner, data historis, holdout, atau strategi.

## 1. Ringkasan dan verdict

| Butir | Hasil | Status |
|---|---|---|
| Jalur kode OA-NAT-03 | Dari kode dan reproduksi sintetis: penolakan di `drive.py:239 → :224` hanya bisa terjadi bila metadata objek **berubah di antara dua GET metadata selama readback**. Versi sudah dipatok di `archive.py:86` sebelum readback | **TERKONFIRMASI (statik + sintetis)** |
| Penyebab di sisi Drive (kenapa `version` berubah) | Tidak teramati langsung. Dua model sama-sama cocok dengan bukti native: H1 kenaikan versi asinkron setelah upload, H2 baca metadata yang tidak monoton (replika basi) | **INSUFFICIENT EVIDENCE** |
| Defect diagnosabilitas | Pengecekan eksplisit "changed during readback" (`drive.py:240`) tidak pernah tercapai saat versi sudah dipatok; perubahan versi tertutup pesan generik "conflicts with archive identity" | **DIPERBAIKI** (`VersionChanged`, tetap fail-closed) |
| Perbaikan perilaku OA-NAT-03 (agar upload pertama tidak ditolak) | Tidak dibuat: akar masalah di sisi Drive belum terkonfirmasi, dan dua model butuh perbaikan berbeda | **DITUNDA** — spesifikasi dikunci sebagai strict xfail |
| Uji transfer terputus | Transport sintetis + fault injection lokal; 6 kondisi yang diminta dibedakan dan diuji | **VERIFIED SINTETIS** (Linux) |
| Paket native | Modul `drive_reliability` (lane terisolasi, trace tersanitasi, fault injection, `status`) + runbook | **SIAP, NATIVE NOT EXECUTED** |

**Verdict engineering: PASS WITH LIMITATIONS untuk mekanisme recovery (sintetis); OA-NAT-03 tetap OPEN
dengan status INSUFFICIENT EVIDENCE untuk akar masalah sisi Drive.** Tidak ada gate yang berubah: B4 tetap
menunggu review independen dan bukti native, B7 NOT ESTABLISHED, pilot NO-GO.

## 2. Rekonsiliasi baseline

- `main` = `2bfa0ab` (PR #75, v1.45). PR terbuka: #76 (v1.46), #77 (v1.47), #78 (v1.48, Q21–Q23).
- `claude/native-oa-nat-02-20261212` (`ddd18db`, v1.48, tanpa PR) dan `claude/native-round2-20261212`
  (`3cbd8a6`, v1.49, tanpa PR). Nomor v1.48 dipakai dua kali (PR #78 dan `ddd18db`); itu tidak disentuh di sini.
- Branch ini ditumpuk di atas `3cbd8a6` agar memuat `9e8a188` (guard sesi OA-NAT-02) dan `3da96a4` (`restore`)
  yang sedang direview Cloud 1. **Kedua patch itu tidak diubah**: `drive_diagnostic.py`,
  `test_oa_nat_02_session_url.py`, `test_drive_diagnostic.py` dan `test_drive_diagnostic_restore.py` identik
  dengan `3cbd8a6`. Perubahan kode produksi hanya di `drive.py` (§4); tooling baru di modul terpisah.
- PR terbuka saat commit: #79 (`ddd18db`), #80 (`3cbd8a6`), #81 (Cloud 4, v1.50) dan #82 (Cloud 1, review
  independen Drive, v1.51, base `claude/native-round2-20261212`). Versi log: **v1.52**. PR #82 tidak menyentuh kode;
  dua butirnya diserahkan ke sini (OA-NAT-03, interupsi native) dan satu handoff (403 saat resumable, §5.2).

## 3. Analisis akar masalah OA-NAT-03

### 3.1 Bukti yang tersedia

Dari [transkrip native](owner_evidence_20261212_native/drive/transkrip_drive_20261212.txt) dan
[laporan §3.1](XAUUSD_NATIVE_EXECUTION_20261212.md):

1. Run `resume` 10:26 gagal: `archive.py:221 _publish_locked → :87 _put readback → drive.py:239 blocks → :224 match`,
   "Remote metadata conflicts with archive identity", pada objek multi-chunk 25 MiB yang **baru saja** diunggah.
2. Run 10:28 gagal dengan jejak sama di `archive.py:228`, pada manifest 853 B yang baru diunggah di run itu.
3. Run 10:29 lulus. Semua objek `version=2` stabil sepanjang run terinstrumentasi.
4. Probe read-only di antara run: objek lengkap, ukuran dan `sha256Checksum` cocok, `version=2`; jurnal
   `version=None` untuk objek yang gagal.
5. Objek `empty` (multipart) dan `one-byte` (resumable) dari run pertama lulus.

### 3.2 Penalaran dari kode (`drive.py`, `archive.py` di `3cbd8a6`)

`_put` memanggil `match(record)` di `archive.py:86` dan **langsung menyimpan `version` ke `record` di memori**
(tanpa `save`). Lalu `readback` → `blocks`: `match` pertama (`drive.py:229`), unduh rentang byte, `match` kedua
(`drive.py:239`). Ketiga `match` membandingkan field yang sama. Karena kegagalan terjadi di `:239` (bukan di
`:86` atau `:229`), salah satu field identitas **berubah setelah `:229`**. Dengan `record["version"]` terisi:

| Field di `match` | Bisa berubah antara `:229` dan `:239`? |
|---|---|
| `id`, `parents`, `appProperties.archiveKey`, `trashed` | Tidak ada proses yang mengubahnya (scope `drive.file`, tidak ada mutasi di jalur ini) |
| `size` | Tidak; probe menunjukkan cocok |
| `sha256Checksum` | Dari `None` ke nilai lain hanya gagal bila nilainya **berbeda** dari SHA lokal; probe menunjukkan cocok |
| `version` | **Ya** — satu-satunya field yang konsisten dengan semua bukti |

Akibat sampingan: pengecekan eksplisit `drive.py:240` ("Remote object changed during readback") tidak pernah
tercapai saat `record` sudah berversi, karena `match` di `:239` sudah melempar pesan generik lebih dulu. Itu
sebabnya laporan native harus menyebut "kemungkinan besar `version`" tanpa bisa memastikannya.

### 3.3 Reproduksi sintetis

Server sintetis `FaultDrive` dengan model "versi naik setelah 2 baca metadata" pada objek baru. Dijalankan
terhadap `drive.py` **lama** (kontrol), hasilnya identik dengan bukti native:

```
scripts/low_storage/drive.py:244: in readback
scripts/low_storage/drive.py:239: in blocks
scripts/low_storage/drive.py:224: RemoteError
E   scripts.low_storage.drive.RemoteError: Remote metadata conflicts with archive identity
```

Run pertama gagal, jurnal tetap `version=None` (status lane `UNCONFIRMED_REMOTE_COMPLETE`), run berikutnya
lulus tanpa unggah ulang dan tanpa duplikat. Dengan model pada multi-chunk *dan* manifest, polanya persis
dua penolakan lalu lulus, sama dengan urutan 10:26 / 10:28 / 10:29.

### 3.4 Yang belum terbukti

Model H2 (GET metadata kadang menjawab dari replika basi, mis. `2,2,1`) menghasilkan jejak dan pesan yang
sama. Bukti native tidak memuat urutan versi per GET, jadi H1 dan H2 **tidak bisa dibedakan**. Hipotesis H3
(proses lain di laptop menyentuh objek, mis. Drive for desktop) tidak didukung bukti apa pun tetapi juga belum
disingkirkan. Karena itu status akar masalah sisi Drive: **INSUFFICIENT EVIDENCE**.

Perbaikannya berbeda per model: H1 cukup "tunggu versi stabil sebelum memasang pin"; H2 butuh aturan baca
yang tahan terhadap jawaban basi; H3 tidak boleh "diperbaiki" sama sekali. Memilih salah satu sekarang berarti
menebak, jadi tidak dilakukan.

### 3.5 Diagnostik untuk Claude Laptop

`drive_reliability --trace` mencatat setiap GET metadata dengan `t_ms`, peran objek, `version`, `size`,
prefiks `sha256Checksum`, dan `trashed`. Aturan keputusan (runbook §5):

- **H1 terkonfirmasi**: untuk satu peran, versi `v` lalu `v+1` tanpa request tulis ke objek itu di antaranya,
  lalu stabil.
- **H2 terkonfirmasi**: urutan versi turun pada suatu titik (mis. `2` lalu `1`).
- **H3 / lain-lain**: `class=RemoteError reason=Remote metadata conflicts…` tanpa transisi versi di trace.
- **Tidak terulang**: semua objek baru lulus pada upload pertama di semua lane.

## 4. Patch (justifikasi: defect diagnosabilitas terkonfirmasi)

`scripts/low_storage/drive.py`:

- `class VersionChanged(RemoteError)` — **bukan** `Retryable`, jadi `Archive.retry` tidak mengulangnya.
- `match()` memisahkan dua kasus: semua field identitas cocok tetapi versi berbeda dari pin →
  `VersionChanged("Remote object version differs from the pinned version")`; field identitas lain berubah →
  `RemoteError("Remote metadata conflicts with archive identity")` seperti sebelumnya.
- Pengecekan akhir readback melempar `VersionChanged("Remote object changed during readback")`.
- Ekspresi konflik dipindah ke `conflicts()` **tanpa mengubah satu kondisi pun**; baris anchor mutan IQA C2
  tetap identik sehingga harness mutasi independen tetap berlaku.

Tidak ada validasi yang dilonggarkan, tidak ada retry baru, tidak ada perubahan ke `archive.py`,
`drive_diagnostic.py`, transport, OAuth, atau penyimpanan.

## 5. Uji transfer terputus (Tugas B)

### 5.1 Desain

`scripts/low_storage/test_oa_nat_03_transfer_recovery.py` memakai `FaultDrive` (turunan adapter `Endpoint`
yang sudah memakai bentuk URL sesi asli Google) dan jalur produksi penuh `drive_diagnostic.run` →
`DiagnosticArchive` → `Drive`. Fault disuntikkan oleh `drive_reliability.FaultExchange`, kelas yang sama yang
dipakai di laptop:

| Aksi | Arti | Dampak di server sintetis |
|---|---|---|
| `cut` | kirim sebagian body lalu putus | hanya kelipatan 256 KiB yang disimpan; klien melihat `ConnectionError` → `Retryable` |
| `kill` | kirim sebagian body lalu proses mati | sama, lalu `SimulatedCrash` (BaseException, tak tertangkap retry) |
| `drop` | request selesai di server, respons hilang | objek/rentang sudah diterapkan; klien tidak tahu |
| `dropkill` | seperti `drop`, lalu proses mati | respons akhir tidak pernah diproses |

Proses mati dimodelkan sebagai `SimulatedCrash`; state lokal hanya yang sudah lewat `store.save`, seperti
berkas di disk. Satu tes menjalankan `os._exit` sungguhan di subproses (exit 75, trace tetap tertulis). Satu
tes memotong body pada socket TLS lokal sungguhan (server menerima `Content-Length` 4 MiB, body ≤ 1,5 MB).

### 5.2 Kondisi yang dibedakan

`drive_reliability.classify()` membaca jurnal lokal + metadata remote (read-only) dan memberi status per
peran dan per jendela. `outcome()` menamai hasil satu perintah dari kode keluar dan status sebelum/sesudah.

| Kondisi yang diminta | Status / outcome | Tes |
|---|---|---|
| Transfer belum selesai | `TRANSFER_INCOMPLETE` (peran `session-open`) | `test_process_killed_mid_body_resumes_same_session`, `test_expired_session_after_kill…` |
| Transfer gagal | outcome `TRANSFER_FAILED` (exit ≠ 0, tidak `PUBLISHED`) | `test_stalled_server_fails_transfer_then_recovers[5xx, no-advance]` |
| Transfer berhasil, publikasi belum | `UPLOADED_NOT_PUBLISHED` | `test_kill_during_publication…`, `test_kill_after_manifest_before_published_flag` |
| Respons API tidak pasti | `UNCONFIRMED_REMOTE_COMPLETE` (peran `remote-unpinned`) | `test_lost_final_response_then_kill…[one-byte, multi-chunk]`, `test_async_version_bump…` |
| Recovery berhasil | outcome `RECOVERY_SUCCEEDED` + `verify_published` | semua tes di atas |
| Recovery gagal | outcome `RECOVERY_FAILED`, status `INCONSISTENT`, tetap ditolak di percobaan berikutnya | `test_corrupted_partial_data_fails_recovery_and_stays_refused[checksum, no-checksum]` |
| False success | outcome `FALSE_SUCCESS` / `UNREPORTED_PUBLICATION` | `test_outcome_flags_false_success…` + mutan N6 |
| 403 saat resumable (handoff Cloud 1) | outcome `TRANSFER_FAILED`, lalu sesi yang sama dilanjutkan → `RECOVERY_SUCCEEDED`; perilaku fail-closed tidak diubah | `test_forbidden_during_resumable_stops_without_restarting` |

`verify_published` memeriksa: manifest = jurnal = metadata remote (id, bytes, sha256, version), SHA-256 isi
remote dihitung ulang, payload manifest remote = berkas lokal, tidak ada sesi tersisa di jurnal, himpunan
objek remote = ID rencana + reservasi (tidak ada duplikat atau objek liar), dan **nol respons 409** (tidak ada
tulisan ke ID yang sudah ada). Tes juga memastikan tidak ada byte yang dikirim ulang setelah `drop`/`dropkill`,
sesi yang sama dipakai lagi setelah `kill` (atau sesi baru untuk ID yang sama bila sesi kedaluwarsa), dan
`restore` setelah recovery menghasilkan `RESTORE_SHA256_VERIFIED files=4`.

### 5.3 Hasil

| Suite | Hasil |
|---|---|
| `test_oa_nat_03_transfer_recovery.py` (baru) | **36 lulus, 1 xfail strict** (spesifikasi perbaikan OA-NAT-03 yang ditunda) |
| `test_drive_diagnostic.py` + `test_oa_nat_02_session_url.py` + `test_drive_diagnostic_restore.py` + baru | 120 lulus, 5 skip (DPAPI/NTFS Windows), 1 xfail |
| Baseline sebelum perubahan (tiga file lama) | 84 lulus, 5 skip — tidak berubah |
| `test_low_storage.py` | 11 lulus |
| `scripts/low_storage_iqa` + `scripts/low_storage_reverify` (`-k "not sweep"`, sama dengan baseline) | 193 lulus, 7 deselected — sama dengan baseline |
| Kontrol: tes baru terhadap `drive.py` lama | 5 gagal (semua yang bergantung `VersionChanged`), 31 lulus — tes mendeteksi perilaku lama ([log](oa_nat_03_evidence_20261212/kontrol_kode_lama.txt)) |
| Mutasi kode baru (N1–N8, N10, N11) | **10/10 terbunuh** ([log](oa_nat_03_evidence_20261212/mutasi_n.txt)) |
| Mutasi IQA independen grup C (C1–C9, C13, C15–C17) | suite independen membunuh 11/13; C16 dan C17 (`archive.py`) bertahan, **identik dengan baseline `3cbd8a6`** (pre-existing, bukan dari patch ini); C2 "version pin ignored" tetap terbunuh ([log](oa_nat_03_evidence_20261212/iqa_mutate_C.txt)) |

Catatan jujur: tes socket TLS sempat gagal dua kali selama pengembangan karena server uji tidak menangani
`ConnectionReset`/`BrokenPipe` saat klien memutus (perilaku yang benar). Server uji diperbaiki untuk
menerima keduanya, assertion tetap "body diterima > 0 dan ≤ potongan < Content-Length". Setelah itu tes
dijalankan tiga kali untuk memeriksa flakiness (3/3 lulus), bukan untuk mencari run yang kebetulan lulus.
Tidak ada assertion yang dilonggarkan dan tidak ada skip baru. `C10`/`C11` di harness mutasi IQA sudah tidak
punya anchor sejak sebelum perubahan ini (pre-existing, `archive.py` sudah tidak memuat teks itu); tidak diubah.

## 6. Residual risk

| ID | Risiko | Tingkat | Mitigasi / pemilik |
|---|---|---|---|
| R1 | OA-NAT-03 masih terjadi: upload pertama objek baru bisa ditolak sekali (ketersediaan, bukan integritas) | MEDIUM | Trace native lane A/B/C; keputusan perbaikan oleh engineering + review |
| R2 | Bila versi Drive bisa naik **setelah** pin dan publikasi, `restore`/`download` akan menolak objek yang sebenarnya utuh (fail-closed, tetapi restore tidak tersedia) | MEDIUM (belum teramati: restore 12 Des lulus) | `status` sesudah ≥ 10 menit di runbook memeriksa `pinned-version-drift` |
| R3 | Model server sintetis mungkin berbeda dari Google (granularitas persistensi, perilaku saat body terpotong, kedaluwarsa sesi) | MEDIUM | Lane B/C native; trace mencatat `server_range` yang benar-benar dijawab Google |
| R4 | Fault injection native membuka koneksi TLS sendiri (`http.client`), bukan urllib; menolak proxy | LOW | Runbook: tanpa proxy; kalau ada proxy → BLOCKED |
| R5 | `status` me-refresh token dengan validasi akun saja (tanpa rekonsiliasi penuh seperti `run`) | LOW | Hanya baca; akun dan folder tetap diverifikasi; tidak dipakai untuk menulis |
| R6 | Lane memakai grant OAuth baru per lane; mode Testing kedaluwarsa ±7 hari | LOW | Jalankan dalam satu sesi; lane tidak pernah menyentuh `DriveOAuth` asli |
| R7 | Semua bukti di sini sintetis, Linux, satu penulis | — | Review independen (Cloud 1 atau sesi lain) dan run native |
| R8 | 403 di tengah upload resumable menghentikan transfer; bila 403 menetap untuk sesi itu, jendela macet sampai rekonsiliasi manual (dokumentasi Google menyarankan mulai ulang sesi) | LOW (ketersediaan; belum teramati native) | Tidak diubah tanpa bukti; keputusan engineering + review bila muncul native |
| R9 | Mutan IQA C16/C17 bertahan dan anchor C10/C11 hilang (pre-existing) | LOW (celah tes, bukan defect yang diketahui) | Pemilik harness IQA |

Trace memakai prefiks 12 hex `sha256Checksum`. Itu cukup untuk fixture sintetis yang isinya publik; untuk data
owner aturan C1-08 (SHA penuh di bukti) tetap berlaku dan trace ini tidak dipakai untuk data owner.

## 7. Handoff

- **Claude Laptop:** ikuti [runbook native](XAUUSD_OA_NAT_03_NATIVE_ACCEPTANCE_RUNBOOK.md) setelah owner
  memberi izin tertulis per lane. Perlu ±60–90 menit, < 200 MiB lokal, ±80 MiB Drive.
- **Cloud 1 / reviewer independen:** review `drive.py` (patch kecil) dan `drive_reliability.py` (diagnostik,
  fault injection; terutama sanitasi trace dan pembatasan `--fault` ke perintah sintetis). Patch
  `9e8a188`/`3da96a4` tidak disentuh.
- **Engineering setelah trace native:** pilih perbaikan sesuai H1/H2/H3 (runbook §5), lalu ubah strict xfail
  `test_first_publication_survives_async_version_bump` menjadi tes biasa beserta mutasinya.
  `test_content_change_under_same_identity_is_never_accepted` harus tetap lulus apa pun perbaikannya.
- Tidak ada merge mandiri, backup aktual, pilot, atau trading.
