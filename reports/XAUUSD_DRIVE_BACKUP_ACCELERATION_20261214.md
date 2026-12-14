# PAKET-3-20261214 · Pemulihan Drive dan kesiapan backup independen

**OA-NAT-03 OPEN · B4 OPEN · B7 NOT ESTABLISHED.** Langkah laptop pertama adalah preflight dan pemeriksaan OAuth baca-saja di bawah. Usahakan sebelum 17 Desember. Tidak ada izin transfer data owner, pilot, akses holdout atau penghapusan.

Basis main 14 Des `5644a43e89d02da526f4baac828788460df2dca2` (#86), kandidat kode `b82400d64487d3f88d62b9a98cae4237a784f48b` di `claude/drive-recovery-b7-20261214`. Daftar PR terbuka kosong saat diperiksa. Branch Cloud 1 dan Cloud 2 masih terlihat, komponen keduanya sudah ada di main. Tidak terlihat implementasi aktif yang bertabrakan. PR dokumentasi #92 muncul kemudian dan memakai v1.58. Paket 3 memakai v1.59. Rekonsiliasi dengan merge #92 (`2c5e826`) mempertahankan catatan v1.58 dan handoff Paket 3 pada SHA kode di atas. [CI low-storage](https://github.com/2013tib-droid/Xauusd/actions/runs/49197798847) lulus pada `834927b` sebelum rekonsiliasi.

## Diagnosis dan perubahan

[Cloud 2 §3](XAUUSD_OA_NAT_03_TRANSFER_RECOVERY_20261212.md) merekonsiliasi laporan 12 Des. Dua penolakan metadata terjadi saat readback objek 25 MiB lalu manifest 853 B. Probe berikutnya melihat ukuran dan checksum cocok serta versi 2. Run yang berhasil hanya merekam versi stabil. Perubahan 1 → 2 menghasilkan gejala yang sama di mock. Field yang berubah pada dua kegagalan asli belum terekam. Jangan menyimpulkan Drive pasti melakukan perubahan asinkron.

| Kondisi | Tindakan dan bukti |
|---|---|
| Putus saat PUT, aplikasi mati, sesi kedaluwarsa | Gunakan ID reservasi yang sama. Tanya offset server, lanjutkan dari byte terkonfirmasi. Bila sesi habis, cek objek sebelum membuka sesi baru. |
| Respons akhir hilang sebelum checkpoint | Objek lengkap tanpa pin tetap belum terverifikasi. Cocokkan ID, folder, key, ukuran, checksum bila tersedia, versi stabil dan SHA-256 seluruh rentang. Tidak mengirim ulang objek lengkap. |
| Mati sebelum publikasi, objek hilang atau tidak terbaca | Jangan klaim sukses. Periksa status dan jurnal, bedakan UPLOADED_NOT_PUBLISHED dari PUBLISHED. Hilangnya objek terpin atau konflik berarti STOP. |
| Versi berubah | VersionChanged tetap menolak. Hanya objek belum terpin dan tanpa konflik lain boleh dicoba ulang sesuai lane A. Jangan ganti pin yang sudah tersimpan. |
| Pin kosong atau rusak | **FIX IMPLEMENTED**. Sebelumnya string kosong diperlakukan seperti pin belum pernah dibuat. Sekarang status INCONSISTENT dan penulisan ditolak. Key internal harus sesuai jurnal. |
| Sumber berubah selama readback | **FIX IMPLEMENTED**. Sebelumnya cek lokal terakhir mendahului readback. Periksa kembali ukuran dan SHA-256 sebelum menyimpan pin. Perlu sumber diam dan direktori privat sepanjang operasi. Pemeriksaan titik waktu tidak mengunci penulis lain. |

Dua cacat terakhir terbukti terpisah dari dugaan penyebab native. Tidak ada pelonggaran verifikasi, retry otomatis untuk VersionChanged, perubahan scope atau penggantian token.

## Bukti pengujian

**VERIFIED SYNTHETIC** di Linux Python 3.12.14. Dua tes baru Drive dengan seleksi `-k "blank_version or mutation_during_final"` pada implementasi main gagal keduanya (DID NOT RAISE), lalu lulus pada kandidat. Hasil berikut tumpang tindih, jangan dijumlah.

| Perintah dari root | Hasil |
|---|---|
| `python -m pytest -q scripts/low_storage/test_owner_backup.py scripts/low_storage/test_oa_nat_03_transfer_recovery.py` | 65 lulus, 1 xfail ketat bawaan |
| `python -m pytest -q -rs scripts/low_storage scripts/windows/test_winprep.py` | 191 lulus, 5 khusus DPAPI/NTFS dilewati di Linux, 1 xfail yang sama |
| `python -m pytest -q scripts/low_storage_reverify/test_archive_reverify.py reports/cloud1_drive_review_20261212/test_cloud1_probes.py -k "not sweep"` | 59 lulus, 2 sweep terpisah |
| `python -m pytest -q scripts/low_storage_iqa/test_c_archive.py -k "not sweep"` | 45 lulus, 5 sweep di luar seleksi ini |

Probe tambahan sementara dengan botocore 1.44.23 Stubber tanpa jaringan memakai sumber sintetis 74 MiB. NoSuchKey → PUT → READBACK_VERIFIED → ALREADY_VERIFIED → RESTORE_SHA256_VERIFIED. Puncak alokasi Python 2.275.687 byte (tracemalloc setelah penyiapan fixture, bukan RSS). Stub memvalidasi parameter SDK tanpa menjalankan HTTP. Suite repo menguji isi PUT dengan mock terpisah.

Xfail `test_first_publication_survives_async_version_bump` tetap aktif. Uji meliputi putus sebagian, restart valid dan rusak, perubahan versi dan sumber, checksum salah, otorisasi kedaluwarsa, duplikasi, konflik restore, ENOSPC, hardlink dan masukan path POSIX/Windows. Mock S3 memeriksa conditional PUT dan checksum. Tidak ada koneksi Drive/S3 atau data owner pada tes. **VERIFIED NATIVE belum** untuk kandidat. **INDEPENDENTLY REVIEWED belum**. Menjalankan ulang probe [Cloud 1](XAUUSD_CLOUD1_DRIVE_REVIEW_B7_20261212.md) tidak memberi penerimaan independen baru.

## Cakupan backup

| Kelas | Keputusan sebelum membaca isi |
|---|---|
| G1-DEV | Hanya XAUUSD_M1_2020_2022.csv dan XAUUSD_M15_2020_2022.csv, terpisah dan dikonfirmasi kustodian. Wajib cocok dengan SHA-256 [akuisisi K2](XAUUSD_OWNER_EXECUTION_20261209.md) sebelum PUT. |
| G1-SEALED, XAUUSD_M15.csv, campuran, holdout | Dilarang buka, hash, pindai isi atau transfer. D-01 tetap terbuka. |
| G2-CEKDATA, G3-EVIDENCE, ekspor akun, gambar, kredensial, token, secret | Ditolak. Belum ada daftar file bersih yang disahkan dan dipatok per hash untuk G2/G3. |
| G5 collector | Di luar penulis G1. Tetap melalui jalur arsip dan attestation tersendiri. |
| Manifest lama, path arbitrer, link, lainnya | Tidak ada impor manifest. Unknown ditolak. Tidak rekursif. |

Dry-run offline hanya metadata pada direktori sumber terklasifikasi. Contoh pada folder sintetis, tanpa SDK atau kredensial.

```powershell
& $python -m scripts.low_storage.owner_backup --dry-run --root $fixtureDir --bucket synthetic-bucket
```

Nama eligible masih bersyarat, ukuran dalam byte. Nama di luar daftar disamarkan menjadi jumlah excluded dan unknown_denied. Tidak ada CLI transfer. Modul memakai S3 berversi mengikuti pilihan provider di backup.py. Keputusan provider dan biaya tetap pada owner. Kontrak untuk integrator setelah persetujuan terpisah adalah `backup(s3, bucket, owner, root, state, name, approval="BACKUP_G1_DEV")`, satu file per panggilan. Gunakan klien SDK tepercaya, bucket privat berversi di akun independen, ExpectedBucketOwner yang dipatok, TLS, kebijakan tanpa delete/overwrite, direktori privat terpisah di luar Git dan satu penulis. Pastikan hak penyimpanan broker, asal file dan pemisahan fisik sebelum membuka file. Jangan menaruh file lain dengan nama allowlist.

PUT kondisional IfNoneMatch=* dan ChecksumSHA256, batas 128 MiB per file, streaming, readback blok 1 MiB, cek versi lagi lewat HEAD. Resume per file dengan panggilan identik. PUT tidak selesai diulang utuh bila NoSuchKey dan tanpa pin. Objek yang sudah ada harus lolos readback lengkap. Setelah sukses, simpan .pin eksklusif berisi tujuan dan versi secara privat. Jika pin rusak atau hilang setelah sukses, hentikan dan rekonsiliasi dengan bukti eksternal. Tanpa pin, alat tidak bisa membedakan kehilangan jurnal dari respons akhir hilang.

Untuk uji lintas lingkungan kelak, bawa salinan pin terautentikasi secara terpisah ke verifier tanpa akses primer. Panggil `restore(s3, bucket, owner, state, name, target)` dengan direktori target baru per file di volume yang mendukung hardlink. Cocokkan SHA hasil dengan K2. Kegagalan menyisakan bukti parsial, pilih target baru setelah investigasi. Sumber tidak dihapus. Tidak ada cleanup otomatis sumber, staging akuisisi atau jurnal.

[N6.1–N6.3](XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md) tetap mensyaratkan bukti isolasi administrasi, kunci Ed25519 pada verifier independen, receipt terikat inventaris dan identitas primer dengan umur maksimum 900 detik serta restore satu hari lengkap (custody, Parquet, manifest) dan reproduksi jumlah bar saat primer tidak tersedia. Ini gate masa depan, jangan menjalankan pilot atau mencabut akses sekarang.

**C1-25 parsial.** SDK dan IAM nyata, perlindungan pin, pemulihan tanpa akses primer, pemisahan akun, cakupan lengkap serta review independen belum terbukti. Pin G1 bukan receipt Ed25519 milik backup_attest.py untuk objek arsip Drive. Jangan menerbitkan receipt palsu atau mengaktifkan eviction.

## Claude Laptop · urutan eksekusi

1. Baca [runbook tiga lane](XAUUSD_OA_NAT_03_NATIVE_ACCEPTANCE_RUNBOOK.md) dari PR. Di worktree bersih gunakan SHA kode berikut. PowerShell biasa, Gunakan venv aktif Python 3.12.10 x64 sesuai preflight kanonik, dengan dependensi §1 dan pytest. Jangan mengubah worktree yang berisi pekerjaan owner.
   ```powershell
   $venv = $env:VIRTUAL_ENV
   $python = Join-Path $venv 'Scripts\python.exe'
   git fetch origin claude/drive-recovery-b7-20261214
   git switch --detach b82400d64487d3f88d62b9a98cae4237a784f48b
   if ($LASTEXITCODE -ne 0 -or (git rev-parse HEAD) -ne 'b82400d64487d3f88d62b9a98cae4237a784f48b' -or (git status --porcelain)) { throw 'STOP' }
   Get-Volume -DriveLetter C | Select-Object SizeRemaining
   Get-Date -Format o
   w32tm /query /status
   powershell -NoProfile -File tools/owner/preflight_native.ps1 -Venv $venv -Sha b82400d64487d3f88d62b9a98cae4237a784f48b
   if ($LASTEXITCODE -ne 0) { throw 'STOP preflight' }
   $ev = Join-Path $env:LOCALAPPDATA ("QuantLab\Paket3-" + [guid]::NewGuid())
   New-Item -ItemType Directory -Path $ev -ErrorAction Stop
   & $python -m pytest -q -rs scripts/low_storage/test_oa_nat_03_transfer_recovery.py --basetemp "$ev\pytest"
   if ($LASTEXITCODE -ne 0) { throw 'STOP pytest' }
   ```
2. Periksa volume aktual staging dan restore, RAM tersedia, charger, sinkronisasi jam, jaringan langsung tanpa proxy dan preflight Windows. Preflight kanonik lebih ketat dari batas alat Drive (20 GB + 200 MiB). STOP bila gagal, RAM bebas <2 GiB, C: <40 GiB, CPU >25%, jam tidak terbukti sinkron dalam 2 detik atau tes berbeda dari 40 lulus dan 1 xfail lama.
3. Setelah izin pemeriksaan instalasi lama, jalankan satu per satu sesuai [OAuth §3–5](XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md). Perintah inspect hanya membaca Drive dan dapat menyegarkan token lokal.
   ```powershell
   & $python -m scripts.low_storage.drive_diagnostic preflight
   & $python -m scripts.low_storage.drive_diagnostic inspect
   ```
   Wajib OFFLINE_PREFLIGHT_OK, READ_ONLY_OK, akun dan folder sesuai, sisa Drive minimal 50 GB sesudah klaim. Catat free_bytes. Periksa status External/Testing di Console secara lokal. [R2 §9](XAUUSD_NATIVE_EXECUTION_20261212_R2.md) memperkirakan sekitar 17 Des 2026 dari indikasi grant 10 Des dan potensi batas tujuh hari. Tanggal aktual tidak diketahui. Exit 4 TOKEN_ENDPOINT_UNAVAILABLE_RETRY berarti berhenti dan cek jaringan dulu, pertahankan grant. Bila revoked/expired, STOP, minta persetujuan reauthorize sesuai §5 lalu inspect ulang. Jangan ubah scope, hapus token atau bagikan credential.
4. Hanya dengan izin tertulis khusus tiga lane, jalankan §2 runbook lane untuk masing-masing a/b/c. Gunakan folder dan grant privat baru, bukan state instalasi lama. Ikuti §3 lane A untuk upload sintetis dengan trace, status segera dan setelah ≥10 menit. Bila VersionChanged sebelum pin, ikuti batas tiga resume dan trace baru. Konflik lain STOP.
5. Lane B §4 jalankan B1–B7 berurutan. Kill terkendali (75), resume dengan respons hilang (76), putus sebelum publikasi (75), resume biasa (0). Periksa status tiap langkah. Lane C §5 uji cut di tengah body. Jangan menambahkan fault pada instalasi asli.
6. Per lane wajib SYNTHETIC_SHA256_VERIFIED dan PUBLISHED. Restore ke target baru terpisah sesuai A5/B6/C3, wajib RESTORE_SHA256_VERIFIED empat file. Periksa setiap SHA-256 dengan Get-FileHash terhadap nama file. STOP untuk mismatch, drift, status inkonsisten, ruang kurang, collision atau hasil berbeda dari tabel. Jangan menghapus bukti atau mengulang upload dari nol.
7. Simpan bukti privat sesuai §6–9 berupa SHA kode dan file, waktu dan exit code, kapasitas sebelum/sesudah, status, urutan versi per peran, trace tersanitasi dan hash restore. Redaksi akun, ID sensitif, URL sesi, path pribadi dan token sebelum review. Minta review independen. Lulus lane tidak menutup OA-NAT-03 otomatis.
8. Berhenti sebelum data owner. Perlu keputusan tujuan, persetujuan terpisah atas daftar dan hash, hak penyimpanan, serta verifikasi independen. Tidak ada pilot.

Untuk verifikasi tambahan setelah restore, ganti $lane sesuai lane yang selesai.

```powershell
$target = Join-Path $env:LOCALAPPDATA "QuantLab\restore-oanat03-$lane"
$files = @(Get-ChildItem -LiteralPath $target -File -Force -ErrorAction Stop)
if ($files.Count -ne 4) { throw 'STOP jumlah file' }
foreach ($f in $files) {
    $h = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($h -ne $f.Name) { throw 'STOP SHA' }
    $h
}
```

## Kapasitas dan tenggat

Sumber [R2](XAUUSD_NATIVE_EXECUTION_20261212_R2.md) mencatat journal 0 B dan estimasi R5.1 1,1 GiB/hari. [Engineering v1.26](XAUUSD_ENGINEERING_V126.md) mencatat simulasi R5.2 0,30 dan 1,08 GiB/hari pada 4 dan 20 tick/detik. Belum ada rasio kompresi terukur untuk stream ini. Ukuran cache MT5 terkompresi tidak dapat dikonversi menjadi rasio collector. Anggarkan ukuran penuh untuk setiap salinan remote.

Semua angka dalam GiB. Total lokal = raw R5.1 + staging sama besar + temp 10% keduanya + workspace restore satu hari 1,1 + reserve sistem 20. Restore seluruh periode memerlukan tambahan raw dikurangi 1,1. Belum termasuk pertumbuhan aplikasi lain atau salinan versi lama.

| Hari | R5.2 raw 4 / 20 | Raw rencana | Staging | Temp | Total lokal |
|---:|---:|---:|---:|---:|---:|
| 7 | 2,10 / 7,56 | 7,70 | 7,70 | 1,54 | 38,04 |
| 30 | 9 / 32,40 | 33 | 33 | 6,60 | 93,70 |
| 90 | 27 / 97,20 | 99 | 99 | 19,80 | 238,90 |
| 180 | 54 / 194,40 | 198 | 198 | 39,60 | 456,70 |
| 365 | 109,50 / 394,20 | 401,50 | 401,50 | 80,30 | 904,40 |

Untuk F GiB bebas, batas hari penuh = max(0, floor((F − 21,1) / 2,42)). Jika 50 atau 100 GB desimal, batas 10 atau 29 hari. Snapshot R2 150,2 GiB memberi 53 hari. Target verifikasi sebelum akuisisi berkelanjutan, paling lambat hari ke-7, 26 atau 50 sejak mulai jika menyisakan tiga hari respons. Bila sudah di bawah margin, hentikan rencana akuisisi. Ukur ulang sebelum memutuskan. Backup terverifikasi sendiri tidak membebaskan ruang. Drive 390 GB desimal bebas dikurangi reserve 50 GB hanya menampung sekitar 287 hari raw pada 1,1 GiB/hari. Kapasitas tujuan independen harus diperiksa tersendiri.
