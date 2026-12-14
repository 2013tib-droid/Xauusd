# B20 — Rekonsiliasi Windows native dan kesiapan collector

11 Desember 2026 · Branch `codex/b20-windows-readiness` · [Draft PR #73](https://github.com/2013tib-droid/Xauusd/pull/73)

## 1. Bukti dan akar masalah

`origin/main` setelah fetch adalah `a2c1f48fbedab52a78e252d1a3b31f6b468ca140`. [CI main](https://github.com/2013tib-droid/Xauusd/actions/runs/48714290624) lulus `Situs & Uji`. PR #55 (W-NAT), #65 (Q7), #67 (Q8) dan #69 (Q6-F1) sudah masuk main. PR #72 menangani Q12. Bukti owner 10 Des ada di commit `a6c1f25883dd31c4188f1e2e87fe929dec8c22d8` pada branch owner. SHA-256 delapan berkas W-NAT cocok dengan manifest. [Laporan lengkap owner](https://github.com/2013tib-droid/Xauusd/blob/a6c1f25883dd31c4188f1e2e87fe929dec8c22d8/reports/owner_evidence_20261210/README.md)

| Bukti laptop di `808c9b3feb00790fdf632f3b53744b4ba551c1a2` | Klasifikasi dan rekonsiliasi |
|---|---|
| Windows 11 Home build 26300, Python 3.12.10 AMD64, PS 5.1. JUnit 05C: 358 kasus, 2 gagal, 7 skip/xfail. | `[r5_1]` dan `[r5_2_polos]` gagal di `<4bd6979:tick_journal.py>:678` dengan `OSError [Errno 9]`. Tes Q7 memuat R5 historis langsung dari Git. Setelah merekonstruksi snapshot, R5 membuka staging dengan `rb` dan CRT Windows menolak flush. Ini cacat kompatibilitas di kode R5 historis yang menghentikan **harness** sebelum hasil publikasi dapat diperiksa. Main memakai `fsync_file` dengan handle tulis sejak PR #55. Probe Q7 masih sama pada main. |
| `[r5_2_ringkas]` lulus. | Jalur historis R5 gagal mendekode payload kompak dengan `KeyError` sebelum mencapai flush. Sesudah writer C1 membuka ulang journal sintetis, semua kasus membuktikan gerbang `publication_unconfirmed` menolak replay R5. Fasilitas baca tabel mentah dan karantina pra-C1 yang belum dibuka kembali tetap batasan Q7. |
| JUnit suite lain: 336 kasus, 2 error setup `test_writer_never_releases_a_rejected_checkpoint[queue]` dan `[clock-untrusted]`. | Konstruktor `Journal` menghentikan replay fixture dengan `v2 observed recovery budget exhausted` setelah 20,080 dan 20,550 detik. Ini paparan latensi host pada setup tes 05A dengan anggaran waktu produksi 20 detik. Harness kini mengendalikan jam monotonic yang dipakai replay fixture dan menguji batas anggaran waktu serta jumlah event secara deterministik. Batas produksi dan SQLite `synchronous=FULL` dipertahankan. Latensi workload operasional di laptop masih perlu bukti native. |
| Kedua suite berakhir dengan `PermissionError [WinError 5]` pada `pytest-current` saat `pytest_sessionfinish`. | Masalah direktori temporer bersama/pytest, terpisah dari entri JUnit di atas. Skrip memakai `--basetemp` unik untuk setiap suite dan percobaan. Pytest membuat direktori baru di luar Git, sejajar dengan worktree. Journal sintetis tetap mematuhi batas penyimpanan dan cache bersama owner tidak perlu dibersihkan. |
| W-NAT-08, rolling-worker di `r4_hardening`. | Kasus yang diduga gagal 9 Des lulus dalam JUnit 10 Des. Kasus timing `test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts` juga lulus 10 Des, namun pernah gagal pada [CI PR #69](https://github.com/2013tib-droid/Xauusd/actions/runs/48556634685). Traceback/JUnit 9 Des masih diperlukan untuk klasifikasi pasti W-NAT-08. |
| `pip check` owner lulus, `httpx` tersedia. | W-NAT-05 adalah celah dependensi yang sudah ditutup PR #55. Bukti 10 Des tidak menunjukkan regresi dependensi. W-NAT-06/07 tetap keputusan owner atas modul `data_pipeline` yang dibekukan. |
| Jam laptop masih `Local CMOS Clock`, `Last Sync` tidak tercatat dan `resync` ditolak karena akses admin. | Sampel offset 10 Des sekitar +0,015 sampai +0,035 detik. Ini pengukuran selisih sesaat. Bukti sinkronisasi NTP masih diperlukan untuk L8/B22 dan gate timing B8. |

Workflow W-NAT lama menggunakan checkout dangkal. Empat probe Q7 historis dapat dilewati ketika objek tidak tersedia. W-NAT di #73 mengambil riwayat lengkap, mematok Python 3.12.10 pada Windows, menampilkan SHA uji, dan menyimpan artefak PowerShell 5.1. Linux lokal juga menggunakan 3.12.10. [Workflow baseline](https://github.com/2013tib-droid/Xauusd/actions/runs/48738068472) · [Workflow SHA kode d15da5c](https://github.com/2013tib-droid/Xauusd/actions/runs/48739482415)

## 2. Remediasi engineering

- **B20 P0 (`d3c08a2`).** Adaptasi satu literal mode buka staging pada probe R5 Windows untuk dua kasus yang mencapai flush. Kode historis tetap dimuat dari Git, fsync asli dijalankan, ekspor dan hitungan tick tetap diperiksa, dan gerbang karantina diuji. Probe payload kompak dan gerbang yang berhenti sebelum fsync menjalankan sumber historis tanpa adaptasi. Uji 05A mempertahankan pemeriksaan penarikan receipt pada anggaran habis. Skrip owner mengunci interpreter, memakai temp tersendiri dan mengembalikan status suite.
- **C8 (`3c11fc1`).** Penulisan FAULT setelah stop publikasi menangkap semua `sqlite3.Error` dan tetap mencatat alasan asli serta penulisan FAULT yang gagal. Regresi memeriksa `DatabaseError` dan `IntegrityError`, stop terklasifikasi, ketiadaan FAULT baru dan karantina yang tetap menolak replay.
- **C9 (mulai `b61d00b`).** Inventaris menolak membuka journal yang punya sidecar SQLite, termasuk WAL kosong. Kandidat `TERCADANG` memerlukan kecocokan input dan settings, marker penyelesaian yang cocok dengan jumlah/id input, serta `integrity_check` lulus. Replay sumber tertutup bebas sidecar memakai pembaca read-only yang sama dengan alat lain. Jalur no-clobber menolak sidecar tujuan; CLI memberi status JSON untuk kegagalan OS dan membuat laporan JSON secara eksklusif. `GAGAL_MENULIS_LAPORAN` dapat terjadi setelah rebuild selesai dan menyertakan hasil operasi. Jalankan inventaris pada folder offline yang berhenti berubah. Artefak pada volume yang sama hanya kandidat retensi lokal. Konfirmasi bukti native dan SHA yang disetujui sebelum label dipakai dalam keputusan retensi.

## 3. Re-review independen Q6-F1 atas PR #69

Penulis perbaikan Q6-F1 adalah sesi Claude yang disebut di laporan #69. Re-review B20 memeriksa kode tersebut pada basis main `a2c1f48f`. Badan probe Q6 asli sama dengan `a5b701d`. Selisihnya hanya pelepasan xfail dan komentar.

Lima probe Linux sintetis dengan journal dan kontrol sendiri lulus. EIO setelah publikasi memulihkan replay lama byte demi byte (`ROLLED_BACK`). EIO tambahan pada flush pemulihan mengembalikan bytes lama dan `ROLLED_BACK_UNSYNCED`. Kegagalan hard link cadangan membiarkan replay lama di tempat. Kegagalan rename rollback dan penggantian path oleh pihak lain melaporkan `ROLLBACK_FAILED` dan mempertahankan replay lama di staging. Artefak asing tidak disentuh pada skenario penggantian tersebut. Descriptor staging menahan inode replay selama verifikasi. Hasil re-review POSIX **diterima dalam lingkup sintetis**. Jalur Windows memiliki flush direktori no-op yang terdokumentasi; pelindung rename dan penggantian diuji di suite W-NAT, dan NTFS laptop tetap memerlukan L8. [Handoff Q6-F1](XAUUSD_Q6F1_C7_REMEDIATION.md#61-re-review-q6-f1-disarankan-codex-peninjau-q6)

### Review independen kandidat B20 (C8 dan Q11/C9)

Agent terpisah mereproduksi dua race pada `b61d00b`: writer mulai setelah pemeriksaan sidecar sehingga inventaris atau replay membaca snapshot lama, dan rollback journal asing muncul tepat sebelum hard link. Kandidat `d15da5c856c7bc575b5ccbf87a0b4aa1a1a22a2d` mengikat mode SQLite pada satu pemeriksaan, memvalidasi ulang snapshot immutable, dan membatalkan publikasi bila sidecar muncul saat link. Peninjau mengulang probe dengan writer mulai saat pemeriksaan, urutan dua writer (aktif → berhenti → aktif) dan hot journal asing pada link, serta menjalankan dua replay bersamaan ke tujuan yang sama. **C8 dan Q11/C9 diterima dalam lingkup sintetis Linux pada SHA tersebut.** Probe memeriksa penolakan snapshot, preservasi sidecar asing, dan satu artefak utuh pada dua replay yang bersaing. Folder offline tetap syarat operasional. Pemeriksaan atas nama file hanya berlaku pada snapshot yang diamati.

## 4. Kesiapan dan sisa blocker

- **Karantina/prefix.** Q8 menerima rebuild pada input *sebelum* marker pertama, termasuk ACK gagal, banyak marker, payload campuran, dan snapshot sisa crash. Suite menjalankan ulang tes regresi itu bersama kontrol C9. Salinan crash dengan WAL dapat membuat `-shm` saat dibaca SQLite. Inventaris melewatkan sidecar; operator tetap harus menghentikan collector sebelum pemindaian. Q7 masih memerlukan konfirmasi owner tentang journal pra-`75dd179`. Simpan journal lama apa adanya jika ditemukan; jangan gunakan pembaca lama.
- **Disk, restart dan recovery.** Fixture mencakup disk penuh SQLite saat transaksi dan di tengah replay, ENOSPC saat flush/link, proses staging mati, restart ber-checkpoint, batas deadline/ACK dan recovery. Simulasi sizing pada 13.813 B/poll dan dua jam menghasilkan budget 350 MiB, batas minimum 700 MiB dan kebutuhan awal 1.178 MiB. Izin, perilaku volume, clock drift dan latensi pada laptop tetap perlu pengukuran.
- **Writer dan lifecycle.** Suite menguji fencing writer attested dan checkpoint stale pada journal yang sama, penolakan ketika transaksi pesaing memegang lock, shutdown dan recovery worker. Disiplin satu proses collector, satu checkout terpatok, satu journal baru per sesi serta tanpa pembaca/penyinkron aktif tetap syarat operasional. Isolasi Job Object terhadap terminal DEMO dan timing DC-IQA-01 masih memerlukan otorisasi dan verifikasi native tersendiri.
- **B20/L8/W-NAT-08.** Tunggu satu uji ulang lengkap dari laptop pada SHA kandidat yang disetujui. Traceback/JUnit 9 Des untuk W-NAT-08 hanya diperlukan bila masih tersimpan. Jika rolling-budget kembali gagal, simpan log pertama.
- **B8/B22, B21.** Clock NTP dan ambang ±0,1 detik harus dibuktikan pada laptop. W-NAT-06/07 menunggu keputusan freeze atau dukungan Linux saja untuk akuisisi historis. B7 backup masih belum established. C8/C9 memiliki sign-off independen sintetis; hasil hosted dan native dilacak terpisah. Phase 04 tetap BLOCKED, pilot NO-GO dan profitabilitas UNKNOWN.

## 5. Checklist Claude laptop

1. Tunggu bukti CI draft dan gunakan **satu SHA 40 karakter** dari kandidat yang disetujui, dari branch B20 atau `main` setelah kandidat benar-benar masuk. Verifikasi Windows 11 x64, volume NTFS lokal, Python **3.12.10 x64**, Node 22, Git dan **Windows PowerShell 5.1**. Gunakan checkout dengan riwayat Git lengkap.
2. Jalankan suite lengkap sekali. Ambil skrip dari SHA yang sama tanpa mengganti checkout/stash aktif. Dari root repo di PowerShell 5.1:

   ```powershell
   $sha = '<SHA 40 karakter yang disetujui>'
   $branch = 'codex/b20-windows-readiness'
   $bundle = Join-Path $env:LOCALAPPDATA ("QuantLab\wnat-launch-" + [Guid]::NewGuid().ToString('N'))
   New-Item -ItemType Directory -Path $bundle -ErrorAction Stop | Out-Null
   $archive = Join-Path $bundle 'launcher.zip'
   git fetch origin $branch
   if ($LASTEXITCODE -ne 0) { throw 'Fetch gagal' }
   git archive --format=zip "--output=$archive" $sha tools/owner/uji_native_05c.ps1
   if ($LASTEXITCODE -ne 0) { throw 'Skrip pada SHA tidak tersedia' }
   Expand-Archive -LiteralPath $archive -DestinationPath $bundle -ErrorAction Stop
   powershell.exe -ExecutionPolicy Bypass -File (Join-Path $bundle 'tools\owner\uji_native_05c.ps1') -Sha $sha -Branch $branch -TanpaFetch
   $LASTEXITCODE
   ```

   Simpan folder `%USERPROFILE%\xauusd_evidence\wnat_*` untuk percobaan tersebut. Verifikasi SHA di `environment.txt`, dua JUnit, log teks, `pip-check.txt`, `pip-freeze.txt`, `ringkasan.txt`, dan `SHA256SUMS.txt`. Jika gagal sebelum artefak lengkap terbentuk, simpan konsol dan error instalasi pertama.
3. Untuk L8/B22, jalankan `w32tm /query /status /verbose` dan `w32tm /stripchart /computer:time.windows.com /samples:5 /dataonly`. Jika belum sinkron, minta owner menjalankan resync dari terminal Administrator sesuai konfigurasi perangkat. Ambil status dan sampel sesudahnya, serta dengan dan tanpa Zscaler bila berlaku dan diizinkan owner. Bukti harus menunjukkan sumber waktu tersinkron dan offset < ±0,1 detik.
4. Sebelum meminta izin diagnostik dua jam, cocokkan [runbook pilot](../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md) §1–2 dengan hasil native. Cek ruang kosong ≥ 1.178 MiB di NTFS privat lokal, satu writer dan satu SHA, journal baru, dua provider UTC yang disetujui, serta prosedur stop dan preservasi artefak. Konfirmasi keberadaan journal pra-`75dd179` dengan inventaris nama berkas, tanpa membukanya. Serahkan bukti L8 dan status review terkait kepada owner. Pilot memerlukan persetujuan tertulis tersendiri.
