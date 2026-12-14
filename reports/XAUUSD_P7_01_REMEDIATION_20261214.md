# PAKET-12-20261214 · Remediasi terarah P7-01

14 Desember 2026 · branch `claude/p7-01-remediation-20261214`

**Status: FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW.** Perbaikan ditulis Claude (sesi yang sama dengan tes defensif baru). Belum ada acceptance oleh reviewer terpisah. P7-01 belum ditutup, B7 tetap **NOT ESTABLISHED**, C1-25 tetap parsial. Hanya fixture sintetis dan S3 tiruan di Linux. Tidak ada akses S3 atau Drive nyata, data owner, holdout, pembelian layanan, penghapusan, pilot atau trading.

## Basis

| Item | Nilai |
|---|---|
| main saat fetch | `b35164f60c0721084415d25d962250974555565b` (merge #100, log v1.67) |
| PR #98 | **merged** (head `59d0b8f3843fa0830d9c21e0ab919f2539800195`); head QA `6e18f56c2c67e3c1ed3ea09194f613b1423dafee` adalah leluhur main |
| Tes resmi Paket 7 | `reports/paket7_20261214/test_independent.py` sudah ada di main, tidak disalin atau diubah |
| Commit kode kandidat | `ba83d27ad1cf7a70e5886147decd01cf39415b46` |
| SHA-256 `owner_backup.py` kandidat | `d9c063263131f10d0ab7d5e53c43cfa6684c52469734e30cde74a38cc22cee61` |
| Berkas kode yang berubah | `scripts/low_storage/owner_backup.py`, `scripts/low_storage/test_owner_backup.py` |

Karena #98 sudah merge, tidak ada diff #98 yang perlu dibawa. Branch hanya berisi perubahan P7-01 dan catatan proyek.

## Root cause

Kontrak versi S3 ada di dua tempat yang tidak sama:

- `verify()` menolak `VersionId` yang bukan string, kosong **setelah strip**, atau sentinel `"null"` (VersionId S3 untuk objek tanpa versioning).
- `checkpoint()` hanya memeriksa `isinstance(version, str)` dan `not version`. Spasi, tab, newline, spasi Unicode dan `"null"` lolos dari pin lokal.

`restore()` memanggil `checkpoint()` sebelum `target.mkdir()`, jadi urutannya benar, tetapi validasinya terlalu longgar. Pin `" "` atau `"null"` lolos, target dibuat, `.partial` dibuka, lalu `verify()` memanggil `get_object` dan baru menolak. Akibatnya target tertinggal tanpa berkas final, retry ke target yang sama terhalang `mkdir`, dan GET terjadi meski pin sudah pasti tidak sah. Tidak ada sukses palsu.

Celah sekunder yang ditemukan saat menulis tes defensif: JSON pin yang bukan objek (list, string, angka), tanpa kunci `version`, atau bersarang sangat dalam memunculkan `TypeError`, `KeyError` atau `RecursionError` mentah, bukan `ValueError("Invalid checkpoint")`. Semua tetap gagal sebelum I/O, tetapi tidak seragam bagi pemanggil.

## Perubahan minimal

`scripts/low_storage/owner_backup.py`:

1. Fungsi baru `valid_version(version)`: `isinstance(version, str) and version.strip() and version != "null"`. Ini persis predikat lama `verify()`, tidak lebih ketat dan tidak lebih longgar.
2. `verify()` memakai `valid_version`. Perilakunya tidak berubah.
3. `checkpoint()` memakai `valid_version` dan membungkus parsing (`ValueError`, `TypeError`, `KeyError`, `IndexError`, `RecursionError`) menjadi `ValueError("Invalid checkpoint")`. Batas 4096 byte dan kesamaan byte dengan JSON kanonik `{location, version}` dipertahankan.

Tidak berubah: urutan `restore()` (checkpoint → validasi parent → `mkdir` → `.partial` → verify → digest → `os.link` no-clobber), verifikasi integritas (SHA-256 penuh, panjang, HEAD ulang), PUT kondisional, batas 128 MiB, `.partial` tetap disimpan saat gagal, tidak ada penghapusan sumber, pin atau bukti parsial. Jalur Google Drive (`drive.py`, `archive.py`, `drive_reliability.py`), scope akses, kualifikasi historis, realtime dan sizing broker tidak disentuh.

ID versi opaque yang sah tetap diterima apa adanya, termasuk karakter `+ / = _ . - ~`, `"NULL"`, `"Null"`, `"0"`, dan string dengan spasi di tepi atau tab di tengah selama tidak kosong setelah strip. Kontrak sengaja tidak dipersempit melebihi `verify()`.

## Tes defensif baru (`test_owner_backup.py`)

| Tes | Kasus | Yang dibuktikan |
|---|---|---|
| `test_invalid_checkpoint_restore_no_remote_no_target` | 23 | `ValueError("Invalid checkpoint")`, **nol** `get_object`/`head_object`/`put_object` (spy memanggil `pytest.fail`), target tidak dibuat, pin rusak dan sumber tetap utuh |
| `test_invalid_checkpoint_restart_no_remote` | 23 | Restart `backup()` dengan pin invalid: nol panggilan remote, `puts` tetap 1, pin tidak ditimpa |
| `test_opaque_version_ids_round_trip` | 8 | ID opaque sah: backup → `ALREADY_VERIFIED` → restore `RESTORE_SHA256_VERIFIED` |
| `test_checkpoint_and_verify_share_one_contract` | 21 | Untuk setiap nilai, pin lokal diterima ⇔ respons S3 diterima ⇔ `valid_version` |
| `test_labels_cover_payloads` | 1 | Penjaga daftar parametrisasi |
| `test_unsafe_target_parent_rejected_before_remote` | 1 | Target di dalam state ditolak tanpa I/O remote dan tanpa `mkdir` |
| `test_failed_remote_restore_keeps_partial_and_blocks_reuse` | 1 | Gagal setelah checkpoint sah: `.partial` disimpan, tidak ada publikasi, reuse target ditolak `FileExistsError`, bukti tidak dihapus |

23 kasus invalid: versi `""`, `" "`, `"   "`, `"\t"`, `"\n"`, `"  "`, `"null"`, `None`, `0`, `1.0`, `True`, `[]`, `{}`; tanpa kunci `version`; JSON list, string, angka; berkas kosong; byte non-UTF-8; `[` × 4000; pin > 4096 byte; JSON non-kanonik; lokasi lain. Payload dibangun di dalam tes setelah fixture `case` mengganti `PINS`, dan kasus `version=` menegaskan bahwa satu-satunya cacat adalah nilai versi.

Catatan kejujuran: draf pertama membangun payload saat impor. Fixture `case` mengganti hash pin, sehingga semua kasus ditolak karena **lokasi**, bukan karena versi, dan kontrol negatif tampak lulus untuk `" "` dan `"null"`. Cacat tes itu terlihat dari kontrol berpasangan dan diperbaiki sebelum commit. Angka di bawah berasal dari versi yang sudah diperbaiki.

## Bukti berpasangan

Lingkungan: Ubuntu 24.04.5 LTS x86_64, CPython 3.13.18, venv `--system-site-packages` dengan pin CI low-storage (pytest 8.4.2, numpy 2.3.5, pandas 2.2.3, pyarrow 21.0.0, duckdb 1.4.3, google-auth-oauthlib 1.2.2, cryptography 50.0.0, PyNaCl 1.6.2), javac 21.0.13. **Bukan** Python 3.12 seperti CI. Hasil berikut dijalankan sendiri, tidak dilaporkan ulang. P/F/S/X/D = lulus/gagal/skip/xfail/deseleksi. Seleksi bertumpang tindih, jangan dijumlah.

Kontrol: `owner_backup.py` diganti sementara dengan versi `origin/main` (`git show origin/main:scripts/low_storage/owner_backup.py`), tes yang sama dijalankan, lalu berkas kandidat dikembalikan.

| Perintah dari root | main (kontrol) | kandidat |
|---|---|---|
| `python -m pytest -q -rsx reports/paket7_20261214/test_independent.py` | 4/2/0/0/0 | **6/0/0/0/0** |
| `… test_independent.py -k invalid_checkpoint` (`[   ]`, `[null]`) | 0/2 | **2/0** |
| `python -m pytest -q reports/paket7_20261214/test_independent.py scripts/low_storage/test_owner_backup.py` | 58/51/0/0/0 | **109/0/0/0/0** |

Rincian 51 gagal pada kontrol: 2 tes resmi Paket 7; 14 restore dan 14 restart (6 versi spasi/`"null"` + 8 struktural: tanpa kunci, list, string, angka, kosong, non-UTF-8, nesting dalam, oversized); 21 tes paritas kontrak (gagal karena `valid_version` belum ada di main, jadi tes ini **tidak** diskriminatif terhadap perilaku dan hanya berlaku sebagai regresi kontrak). Sembilan kasus restore/restart yang lulus di kontrol (`""`, non-string, non-kanonik, lokasi lain) memang sudah ditolak main dan berfungsi sebagai penjaga.

Reproduksi kontrol tanpa mengubah working tree permanen:

```bash
cp scripts/low_storage/owner_backup.py /tmp/fixed.py
git show origin/main:scripts/low_storage/owner_backup.py > scripts/low_storage/owner_backup.py
python -m pytest -q reports/paket7_20261214/test_independent.py scripts/low_storage/test_owner_backup.py
cp /tmp/fixed.py scripts/low_storage/owner_backup.py
```

## Regresi pada kandidat

| Perintah dari root | P/F/S/X/D |
|---|---|
| `python -m pytest -q -rsx scripts/low_storage/test_owner_backup.py scripts/low_storage/test_oa_nat_03_transfer_recovery.py` | 143/0/0/1/0 |
| `python -m pytest -q -rsx scripts/low_storage scripts/windows/test_winprep.py` | 269/0/5/1/0 |
| `python -m pytest -q -rsx scripts/low_storage/test_oa_nat_03_transfer_recovery.py` | 40/0/0/1/0 |
| `python -m pytest -q scripts/low_storage/test_low_storage.py scripts/windows/test_winprep.py scripts/winprep_iqa/test_adversarial.py scripts/winprep_r2 scripts/winprep_r3 scripts/test_phase_02b_hdr2.py scripts/test_phase_02b_hdr2_r1.py` (langkah CI core) | 135/0/0/0/0 |
| `python -m pytest -q scripts/low_storage_reverify/test_archive_reverify.py reports/cloud1_drive_review_20261212/test_cloud1_probes.py -k "not sweep"` | 59/0/0/0/2 |
| `python -m pytest -q scripts/low_storage_iqa/test_c_archive.py -k "not sweep"` | 45/0/0/0/5 |

Dibanding QA Paket 7 (65 dan 191), selisih +78 tepat sama dengan jumlah tes baru. Satu xfail adalah `test_first_publication_survives_async_version_bump` (`strict=True, raises=VersionChanged`, OA-NAT-03), tidak diubah. Lima skip memerlukan DPAPI/NTFS Windows. `git diff --check` bersih.

`python -m pytest tests/` tidak bisa dikoleksi di lingkungan ini (9 error `ModuleNotFoundError: fastapi`, realtime). Hasil yang sama terjadi pada main tanpa perubahan ini, dan berkas yang diubah tidak dipakai oleh `tests/`. Paritas `web/` tidak relevan karena backtester tidak disentuh.

## Batasan

- **Same-author.** Penulis perbaikan juga menulis tes defensif. Review independen perlu mengulang dua tes resmi Paket 7 dan menilai apakah kontrak `valid_version` cukup.
- **Kontrak tidak dipersempit.** Spasi di tepi (`" v1"`), tab di tengah, karakter kontrol non-whitespace dan non-ASCII tetap diterima selama `verify()` juga menerimanya. ID S3 nyata berupa ASCII tanpa spasi; mempersempit ke pola itu adalah keputusan engineering terpisah yang harus mengubah `verify()` dan `checkpoint()` bersamaan.
- **S3 tiruan.** Tidak ada SDK boto3, IAM, versioning bucket nyata atau perilaku `VersionId` dari AWS. Paritas kontrak hanya terhadap mock.
- **Target dari kegagalan lain tetap tertinggal.** Bila checkpoint sah tetapi GET, versi remote atau integritas gagal, target dan `.partial` tetap ada (disengaja: fail-closed, bukti tidak dihapus). Retry perlu target baru setelah investigasi.
- **Pemeriksaan titik waktu.** Pin dibaca sekali. Perubahan pin oleh proses lain setelah `checkpoint()` tidak terdeteksi; direktori state privat tetap prasyarat.
- Python 3.13, bukan 3.12 CI; Windows tidak dijalankan di sini. Bukti CI hosted bergantung pada run PR.

## Yang tidak ditutup

P7-01 menunggu acceptance reviewer terpisah. OA-NAT-03 dan B4 OPEN. C1-25 parsial. B7 NOT ESTABLISHED: minimum [Cloud 1 §8](XAUUSD_CLOUD1_DRIVE_REVIEW_B7_20261212.md) dan daftar di [QA Paket 7](XAUUSD_PAKET7_DRIVE_INDEPENDENT_QA_20261214.md) (review writer–restore–receipt, manifest bersih, klasifikasi, mandat owner, dua siklus terjadwal, restore lintas mesin dengan akses primer nonaktif, receipt bertanggal) tetap berlaku. Eviction tetap dilarang.

## Handoff reviewer

1. Checkout commit kandidat, catat SHA, jalankan tiga baris tabel bukti berpasangan termasuk kontrol `origin/main`.
2. Periksa bahwa `restore()` tetap memvalidasi checkpoint dan parent sebelum `mkdir`, dan bahwa tidak ada `unlink`/`rmtree` baru selain unlink link staging yang sudah ada setelah publikasi terverifikasi.
3. Nilai apakah `valid_version` sesuai kontrak terdokumentasi dan apakah kasus opaque perlu ditambah.
4. Jika diterima, catat sebagai acceptance terpisah. Jangan menutup B7 berdasarkan P7-01 saja.
