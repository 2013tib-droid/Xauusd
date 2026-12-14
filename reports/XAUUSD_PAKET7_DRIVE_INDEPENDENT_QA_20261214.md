# PAKET-7-20261214 · QA independen Drive dan backup
14 Desember 2026 · codex/independent-drive-qa-20261214

**Drive PASS terbatas untuk masuk preflight sintetis. Backup belum diterima.** Tidak ada perubahan implementasi. Seluruh bukti baru berasal dari fixture sementara dan layanan tiruan di Linux. Tidak ada akses data owner, holdout, OAuth aktual, Drive atau S3 nyata, transfer, eviction, pilot atau trading.

## Basis dan metode

Fetch awal main b078f8e952b7fe477663f654569728cd77f88ae5 (#93). Dibanding kandidat b82400d64487d3f88d62b9a98cae4237a784f48b hanya sembilan dokumen/web berbeda. Selama QA #94 masuk main f15115538d92d8fe4ce35e6757c9446879114ba2. Setelah integrasi, git diff b82400d6 origin/main -- scripts/low_storage* scripts/windows reports/cloud1_drive_review* kosong. #95 QA historis, #96 sizing dan #97 keputusan owner terbuka saat pemeriksaan. Pertahankan entri masing-masing saat integrasi. Tidak mengadopsi nomor versi dari PR terbuka.

SHA QA 13839e6357f3419faf671448739fc42149ed8898 (main #94 + tes 33803b154ff5247dda30d1563b7fa2ee08691e9b). Debian 13 x86_64, Python 3.12.14, pytest 9.2.0, pyarrow 21.0.0, numpy 2.3.5, pandas 2.2.3, google-auth-oauthlib 1.2.2, cryptography 50.0.0, PyNaCl 1.6.2, OpenJDK/javac 21.0.13. Venv /tmp/q7 dengan system-site-packages, compiler lokal di /tmp/qbin. Bukan replika pin CI. Hasil mandiri, urutan P/F/S/X/D = lulus/gagal/skip/xfail/deseleksi. Seleksi bertumpang tindih.

| Perintah dari root | P/F/S/X/D |
|---|---|
| `python -m pytest -q -rsx scripts/low_storage/test_owner_backup.py scripts/low_storage/test_oa_nat_03_transfer_recovery.py` | 65/0/0/1/0 |
| `python -m pytest -q -rsx scripts/low_storage scripts/windows/test_winprep.py` | 191/0/5/1/0 |
| `python -m pytest -q -rsx scripts/low_storage_reverify/test_archive_reverify.py reports/cloud1_drive_review_20261212/test_cloud1_probes.py -k "not sweep"` | 59/0/0/0/2 |
| `python -m pytest -q -rsx scripts/low_storage_iqa/test_c_archive.py -k "not sweep"` | 45/0/0/0/5 |
| `python -m pytest -q -rsx reports/paket7_20261214/test_independent.py` | 4/2/0/0/0 |
| `python -m pytest -q -rsx scripts/low_storage/test_oa_nat_03_transfer_recovery.py` | 40/0/0/1/0 |

Pada basis awal, koleksi low-storage sempat gagal (5 error impor OAuth/Arrow). Tanpa javac dan PyNaCl reverify menghasilkan 9/1/0/0/2 + 49 error harness, IQA 0/0/45/0/5. Setelah dependensi lengkap keduanya 59 dan 45 lulus. Lima skip low-storage memerlukan DPAPI/NTFS Windows. Sweep di luar dua seleksi arsip seperti [Paket 3](XAUUSD_DRIVE_BACKUP_ACCELERATION_20261214.md). Tidak ada perubahan tes lama. Angka Paket 3 direproduksi, hasil native sebelumnya hanya laporan owner.

Kontrol berpasangan pada b078f8e dan induk kandidat 5644a43e89d02da526f4baac828788460df2dca2, dengan tes yang sama. Jalankan dari root dengan direktori sementara baru.

```bash
python -m pytest -q -rsx scripts/low_storage/test_oa_nat_03_transfer_recovery.py -k 'blank_version or mutation_during_final'
mkdir /tmp/neg7
git archive 5644a43 scripts/low_storage scripts/mt5_history_export.py | tar -x -C /tmp/neg7
cp scripts/low_storage/test_oa_nat_03_transfer_recovery.py /tmp/neg7/scripts/low_storage/
export PYTHONPATH=$PWD
cd /tmp/neg7
python -m pytest -q -rsx scripts/low_storage/test_oa_nat_03_transfer_recovery.py -k 'blank_version or mutation_during_final'
```

Main 2/0/0/0/39, kontrol 0/2/0/0/39. Berbeda dari ringkasan penulis “DID NOT RAISE” untuk keduanya, tes pin berhenti dahulu pada TRANSFER_INCOMPLETE alih-alih INCONSISTENT. Mutasi memang tidak melempar RemoteError.

## Verdict dan handoff engineering

- **Pin Drive PASS sintetis.** drive.valid_journal_version membedakan belum ada pin dari nilai rusak. classify dan Archive menolak string kosong. [Regresi tambahan](paket7_20261214/test_independent.py) menolak spasi, None dan desimal tanpa mutasi remote atau publikasi.
- **Mutasi akhir PASS sintetis.** archive.py memeriksa ukuran dan digest lagi setelah readback dan pencarian duplikat sebelum save. Perubahan satu bit dengan panjang tetap juga ditolak. Ini bukti pada titik pemeriksaan, tanpa jaminan snapshot berkelanjutan.
- **OA-NAT-03 OPEN, B4 OPEN.** Strict xfail test_first_publication_survives_async_version_bump tetap memunculkan VersionChanged pada simulasi. Menolak drift aman untuk integritas tetapi publikasi pertama belum andal. [Cloud 2](XAUUSD_OA_NAT_03_TRANSFER_RECOVERY_20261212.md) belum memastikan sebab native. Jangan mengubah pin, retry otomatis atau xfail sebelum trace dan keputusan engineering.
- **P7-01 LOW baru, FAIL pada validasi awal S3.** owner_backup.checkpoint memeriksa nonempty, menerima spasi dan sentinel "null" dalam JSON kanonik. restore membuat target dan membuka .partial sebelum verify memanggil GET lalu menolak versi. Dua tes merah membuktikan target tertinggal tanpa file final. Tidak ada sukses palsu. Retry ke target sama terhalang mkdir. Tim writer perlu menyamakan validasi lokal dengan verify sebelum I/O remote atau staging, mempertahankan ID opaque yang sah, lalu mengulang dua kasus dan menambah assertion nol GET pada restart dan restore. Jangan membersihkan bukti atau menimpa target. Tidak memengaruhi jalur Drive.
- **Eligibility PASS terbatas.** inventory hanya metadata, menyamarkan nama asing dan tidak memberi izin transfer. Hanya dua nama M1/M15 2020–2022 dengan hash akuisisi tertanam, regular single-link, tanpa reparse, maksimum 128 MiB per objek saat backup. Nama cocok belum membuktikan isi atau klasifikasi. Pertahankan sumber privat stabil dan terpisah. Dilarang membuka termasuk untuk hashing berkas mixed, tersegel atau holdout. Jangan gunakan manifest lama. C1-20, klasifikasi PII/rahasia dan persetujuan per hash tetap perlu bukti.
- **C1-25 HIGH parsial, B7 NOT ESTABLISHED.** Library G1-DEV menguji PUT kondisional, checksum, SHA penuh, panjang, HEAD, pin terpisah dan restore SHA ke lokasi baru. GET membaca versi aktif dan mencocokkan pin, sehingga drift menghentikan restore, belum ada pemulihan versi historis. CLI sebatas dry-run. Belum ada integrasi SDK/IAM nyata, proteksi dan portabilitas pin, cakupan G1–G3 atau receipt arsip dari writer. backup.py mensyaratkan receipt Ed25519 terikat tujuan S3 tepercaya, sumber, objek, masa berlaku dan primary_access_disabled. Pin lokal dan salinan Google Drive tidak memenuhi bukti independensi.
- **Minimum B7** mengikuti [Cloud 1 §8](XAUUSD_CLOUD1_DRIVE_REVIEW_B7_20261212.md). Selesaikan P7-01 dan review writer–restore–receipt, manifest bersih bertanggal dan klasifikasi. Owner menetapkan domain kegagalan kedua, akun/MFA dan kustodi terpisah, biaya, cakupan, retensi, perlindungan hapus, rotasi dan mandat tertulis terpisah. Setelah mandat di luar QA ini perlu bukti dua siklus terjadwal, jumlah/ukuran/hash penuh, kegagalan jaringan dan restart tanpa duplikat, restore di mesin/akun lain tanpa state laptop dan dengan akses primer dinonaktifkan, hash independen dan receipt bertanggal. Eviction tetap dilarang.

## Kapasitas dan minimum Claude Laptop

Perhitungan ulang model Paket 3 valid untuk asumsi raw 1,1 GiB/hari, staging setara, temp 10% gabungan, restore satu hari dan cadangan 20 GiB. 21,1 + 2,42d memberi 38,04 / 93,70 / 238,90 / 456,70 / 904,40 GiB pada 7/30/90/180/365 hari. Restore penuh tambah 1,1(d−1). Dengan floor dan konversi 10^9/2^30, 50/100 GB dan 150,2 GiB memberi 10/29/53 hari, margin tiga hari berarti 7/26/50. Drive (390−50) GB hanya 287 hari raw. Simulasi R5.2 0,30–1,08 GiB/hari dan snapshot R2 belum mengukur laju atau ruang sekarang. Periksa tiap volume, kuota kedua dan overhead versi terpisah. Backup tidak menambah ruang lokal.

1. [Runbook](XAUUSD_OA_NAT_03_NATIVE_ACCEPTANCE_RUNBOOK.md) cukup untuk bukti tiga lane dengan koreksi operasional berikut. #97 mencatat izin bersyarat A/B/C sintetis. Cocokkan mandat tertulis sesi dan cakupan grant/folder sebelum tindakan. Izin inspect instalasi lama terpisah. Gunakan worktree bersih main f15115538d92d8fe4ce35e6757c9446879114ba2 yang diperiksa, catat SHA dan hash drive.py serta drive_reliability.py. Ganti acuan branch lama dan SHA preflight Paket 3 secara konsisten. Gunakan direktori bukti GUID baru seperti Paket 3, hindari penggunaan ulang basetemp tetap §1.7 karena pytest dapat membersihkannya.
2. Windows Python 3.12.10 x64, pip check, preflight_native.ps1 sesuai Paket 3, charger, tanpa proxy, RAM bebas ≥2 GiB, C: ≥40 GiB, CPU ≤25%, jam terbukti sinkron ≤2 detik, staging/restore cukup. Wajib 40 lulus + satu xfail sama. STOP jika berbeda.
3. Dengan izin inspect, jalankan python -m scripts.low_storage.drive_diagnostic preflight lalu python -m scripts.low_storage.drive_diagnostic inspect satu per satu. Wajib OFFLINE_PREFLIGHT_OK dan READ_ONLY_OK, cocok akun/folder dan ≥50 GB sesudah klaim. Inspect dapat menyegarkan token lokal. Periksa status External/Testing sebelum perkiraan 17 Des (bukan tanggal kedaluwarsa pasti). Exit 4 hentikan dan cek konektivitas, pertahankan grant. Revoked/expired perlu izin reauthorize dan inspect ulang sesuai [OAuth §5](XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md).
4. Isolasi grant, folder dan state baru tiap lane. A catat urutan versi tiap peran segera dan ≥10 menit, hanya VersionChanged sebelum pin boleh resume maksimal tiga dengan trace baru. Bedakan kenaikan stabil H1, penurunan H2, konflik lain H3 atau tidak tereproduksi. B wajib 75→76→75→0 dan TRANSFER_INCOMPLETE → UNCONFIRMED_REMOTE_COMPLETE → UPLOADED_NOT_PUBLISHED → PUBLISHED, cocok offset dan F0−F1 persis tanpa duplikat. C cut lalu recovery satu proses. STOP pada drift terpin, konflik, ruang kurang atau hasil menyimpang.
5. Per lane wajib SYNTHETIC_SHA256_VERIFIED, PUBLISHED, RESTORE_SHA256_VERIFIED ke target baru dan Get-FileHash empat berkas. Simpan waktu, exit, status, kuota, ACL, trace tersanitasi dan tabel versi privat sesuai §6–9. Redaksi ID, akun, URL, token dan path. Review independen trace sebelum keputusan OA/B4. Tidak ada langkah S3 atau transfer owner dalam sesi ini.
