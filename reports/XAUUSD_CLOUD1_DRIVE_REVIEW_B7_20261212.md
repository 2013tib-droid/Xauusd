# Cloud 1 — Review independen Drive (OA-NAT-02, restore) dan kesiapan B4/B7 — 12 Desember 2026

Sesi Claude Code cloud (Linux, kontainer sementara), terpisah dari sesi Claude Laptop yang menulis kode dan bukti
yang direview. **Bukan eksekusi native, bukan review penulis sendiri.** Tidak ada perubahan kode produksi, upload,
akun penyimpanan, pembelian, order, backtest, atau akses isi data holdout. Semua klaim Claude Laptop diperlakukan
sebagai *reported* sampai dicek ulang di sini; tabel di §2 memisahkan keduanya.

Batas scope: interupsi di tengah transfer dan OA-NAT-03 milik Cloud 2; L8/PowerShell milik Cloud 3; pemisahan
holdout (D-01) milik Cloud 4. Temuan yang menyentuh scope itu hanya dicatat sebagai *handoff*.

Status gate tidak berubah: **historical BLOCKED, pilot NO-GO, backup aktual tidak diotorisasi, profitabilitas UNKNOWN.**

## Rekonsiliasi 13 Desember 2026 · v1.52

Basis #81 (`246a858`). [CI Drive Linux dan Windows](https://github.com/2013tib-droid/Xauusd/actions/runs/49121228119) lulus pada merge #79 (`00eac4a`), dengan direktori `scripts/low_storage` identik hingga #81. C1-03 dan C1-04 teruji. OA-NAT-02 diterima bersyarat. SHA native `9a28523` dan `a8736be` belum tersedia di GitHub. Restore sintetis terbatas, B4 OPEN dan B7 NOT ESTABLISHED. #80 memblokir pemindaian G1-SEALED, tetapi manifest lama tetap memuat holdout (C1-20) dan penulis backup data owner belum tersedia (C1-25).

- B4-10 terpenuhi pada pengujian sintetis. Hasil enam mutan terarah tercatat di [log pengujian](cloud1_drive_review_20261212/regresi_20261213.txt). Setiap mutan menyebabkan satu kegagalan. Suite awal lengkap 34 mutan tidak diulang.
- Regresi Linux dengan tiga berkas tes Drive, probe Cloud 1, Cloud 4 dan pengaman manifest B7 menghasilkan 128 lulus, 5 dilewati. B4-3 masih terbuka (GitHub mengembalikan HTTP 422 untuk kedua SHA native).
- D-01/D-02 terbuka. Jangan menjalankan transfer dari manifest historis. Tidak ada akses isi holdout, upload atau restore native pada review ini.

Bagian berikut mempertahankan hasil dan checklist pada snapshot 12 Desember.

## 1. Snapshot

| Peran | SHA |
|---|---|
| `main` saat review | `2bfa0ab50f6c92a69da147da3788c9fc9997e91a` (PR #75, log v1.45) |
| Snapshot review (kepala `claude/native-round2-20261212`) | `3cbd8a63510b184d38520910a476d18b60d88ba8` (log v1.49) |
| Kepala `claude/native-oa-nat-02-20261212` | `ddd18db26f6064ecb026c655e3685ad340f8f633` (log v1.48; leluhur `3cbd8a6`) |
| OA-NAT-02 / restore | `9e8a188159b22ec8580f498f547a9c03effda4f0` / `3da96a4a7249df4dee9ad491e76a3b61df81ce11` |
| SHA yang diuji native menurut laporan | `9a285232…` (upload), `a8736be4…` (restore) — **tidak ada di GitHub** (API: *No commit found*) |
| PR terbuka saat review | #76 (v1.46), #77 (v1.47), #78 (v1.48), #79 (`ddd18db`, basis #77), #80 (`3cbd8a6`, basis #79), #81 Cloud 4 (v1.50). #79/#80 dibuka 06:09Z, sesudah review ini dimulai |
| Branch review ini | `cloud/drive-independent-review-b7-20261212`, ditumpuk di atas `3cbd8a6` |

Isi `scripts/low_storage/drive_diagnostic.py` pada `3cbd8a6` sama dengan `3da96a4` (tidak ada commit kode sesudahnya).

**Susulan 12 Des sore — tumpukan PR ditulis ulang.** Setelah review ini di-push, branch #76–#80 dan branch review ini
ditulis ulang di remote (committer "GitHub", SHA baru, pesan sama). Cloud 1 memeriksa: **tree tiap commit identik**,
jadi semua temuan dan hasil uji berlaku tanpa perubahan. Pemetaan:

| SHA lama (dipakai di laporan ini) | SHA baru di remote |
|---|---|
| `ab02254` (PR #76) | `a6079ace96f1777d100b2dbb4524892aa11e6300` |
| `e09cddf` (PR #77) | `26748809e6b79e6c25b8dbf05f7d7282406600cd` |
| `9e8a188` (OA-NAT-02) | `f3a8d9f169eea5d0c448a9bc6fa41dfca148c238` |
| `3da96a4` (restore) | `9be8379c34b0b96417f7cee9439877c4b987f338` |
| `ddd18db` (PR #79) | `b0643ac0f1deb2a21eda4e756ab44a4dc09b11f2` |
| `3cbd8a6` (PR #80, snapshot review) | `eba48846a4e85d342a212c07ec12f654062f888a` |
| `f530e02` (commit review ini) | `81deadc3ce968ee4ff9fdb43469c55fccaa7cb15` |

Run CI 48940860543 dijalankan pada `f530e02`, yang tree-nya sama dengan `81deadc`. Commit lama tidak lagi dirujuk branch
mana pun dan bisa hilang dari GitHub; rujukan masa depan sebaiknya memakai SHA baru.

## 2. Apa yang dicek ulang di sini

| Klaim Claude Laptop | Dicek ulang | Hasil |
|---|---|---|
| 29 tes OA-NAT-02, 8 tes restore, suite Drive lulus | Jalankan 3 berkas tes CI low-storage pada `3cbd8a6` (venv pin CI, Python 3.13 Linux) | **84 lulus, 5 skip** (DPAPI/NTFS khusus Windows); + `test_low_storage.py`: 95 lulus, 5 skip. Hitungan 29 tes OA-NAT-02 cocok |
| Mutasi guard 11/11 | Mutation testing independen, 17 mutan guard, suite penuh tanpa `-x` ([skrip](cloud1_drive_review_20261212/mutate.py), [hasil](cloud1_drive_review_20261212/mutasi_independen.txt)) | **15/16 mutan non-ekuivalen terbunuh**; 1 lolos nyata (G06), 1 ekuivalen (G17) |
| Mutasi restore 6/7, sisa ekuivalen | 17 mutan restore | 7/17 terbunuh. Dari 10 yang lolos, 5 ekuivalen/hampir ekuivalen, **5 celah nyata** (R05, R06, R07, R08, R12) |
| SHA-256 restore cocok `Get-FileHash` | Fixture deterministik dihitung ulang | Prefiks 12 hex di transkrip cocok dengan SHA penuh: `e3b0c44298fc…b855` (0 B), `4b68ab3847fe…8015` (1 B, `"X"`), `f5f9e475b371…1cfb` (26.214.400 B, `"X"×25 MiB`). Manifest 853 B tidak bisa direproduksi (memuat ID Drive) |
| `free_bytes` turun tepat 26.215.254 B | Aritmetika | 26.214.400 + 853 + 1 + 0 = 26.215.254 ✔ |
| Uji native di `9a28523`/`a8736be`, isi `scripts/` identik dengan `9e8a188`/`3da96a4` | Cari SHA di GitHub | **Tidak bisa diverifikasi** — SHA tidak pernah di-push |
| CI menjalankan tes baru | Workflow runs per SHA | `9e8a188`, `3da96a4`: 0 run. `ddd18db`/`3cbd8a6`: hanya "Situs & Uji" (PR #79/#80, sedang berjalan saat ditulis); workflow low-storage yang memuat tes Drive **tidak** terpicu karena basis PR bukan `main` |
| Manifest B7: 70 berkas, 80,9 MB | Parse JSON | 70 entri, 80.879.478 B (= 80,9 MB desimal = 77,1 MiB); total per grup konsisten; semua SHA 64 hex; tidak ada path ganda. SHA-256 manifest `dca95cd8…ad2b9` |
| Refresh token Testing kedaluwarsa 7 hari | Dokumentasi Google | Konsisten: aplikasi External + Testing dengan scope di luar profil dasar mendapat refresh token 7 hari; `drive.file` termasuk |

Probe perilaku tambahan: [`test_cloud1_probes.py`](cloud1_drive_review_20261212/test_cloud1_probes.py) (9 lulus;
assert mendokumentasikan perilaku *saat ini*, bukan perilaku yang diharapkan). Jalankan dari root repo:
`python -m pytest -q reports/cloud1_drive_review_20261212/test_cloud1_probes.py`.

## 3. Tugas A — OA-NAT-02

**Ketepatan patch.** `session_endpoint()` (`drive_diagnostic.py:51–65`) mematok skema `https`, netloc persis
`www.googleapis.com` (port eksplisit, userinfo, sufiks host, huruf besar ditolak), path persis
`/upload/drive/v3/files`, tanpa fragment; query di-parse `strict_parsing=True`, setiap kunci tunggal,
`upload_id` wajib, kunci gema (`uploadType=resumable`, `fields=<FIELDS>`) harus sama persis, kunci opak
(`upload_id`, `session_crd`, `upload_protocol`) 1–4096 karakter ASCII tercetak tanpa spasi, kunci lain ditolak.
Guard berjalan sebelum token diminta (`BoundDrive.request`), dan transport menolak redirect. Logika ini benar dan
sempit. Tidak ada jalur yang meneruskan token ke origin lain.

**Kesesuaian dengan dokumentasi Google Drive.** Dokumentasi resmi menyatakan URI sesi dikembalikan di header
`Location`, berlaku satu minggu, 308 berarti lanjut dengan header `Range` sebagai bukti byte yang diterima (tanpa
`Range` = belum ada byte), dan 404/410 berarti sesi harus dimulai ulang. `Drive.put` cocok dengan itu
(`drive.py:195–211`). Dua hal berbeda dari dokumentasi dan sengaja fail-closed:
1. URI sesi diperlakukan **tidak opak**: host, path dan himpunan kunci dipatok. Bila Google mengubah bentuk URI
   (kunci baru, host lain, urutan `fields` lain), upload berhenti, tidak bocor. Ini konsisten dengan prinsip
   proyek, tetapi berarti OA-NAT-02 bisa kambuh sebagai masalah **ketersediaan** (C1-06).
2. Dokumentasi menyarankan memulai ulang untuk 4xx lain (mis. 403) saat resumable; kode memetakan 403 ke
   `RemoteError` dan berhenti. Aman, hanya ketersediaan. Diserahkan ke Cloud 2 (perilaku transfer terputus).

**Fail-closed.** Terkonfirmasi: setiap URI yang ditolak berhenti sebelum PUT apa pun (`refused()` di tes memastikan
tidak ada PUT di `api.mutations`). Penolakan menghasilkan exit 2 tanpa tulisan jurnal.

**Kecukupan tes.** Bentuk Google dan bentuk minimal diterima; 5 varian host/skema dan 12 URI rusak ditolak lewat
jalur `run("upload")`; 9 kasus unit. Adapter `Endpoint` kini memakai bentuk Google, sehingga seluruh suite
diagnostik berjalan di atas bentuk asli. Celah: kunci asing dengan **nilai kosong** (`&redirect=`) tidak dikunci tes
— mutan `keep_blank_values=False` (G06) lolos; dengan mutan itu `…&redirect=` diterima. Kode sekarang benar, tes
saja yang belum mengunci.

**Mutation testing 11/11.** Hasil pada [`mutasi_oa_nat_02.txt`](owner_evidence_20261212_native/drive/mutasi_oa_nat_02.txt)
hanya berupa baris status; definisi mutan dan perintah tidak di-commit, jadi **tidak bisa direproduksi**. Pola
"1 failed, N passed" dengan N berbeda-beda mengisyaratkan `-x` atau subset tes. Karena itu Cloud 1 menjalankan set
sendiri: 17 mutan, 15 terbunuh, G17 ekuivalen (menambah `uploadType` ke kunci opak tidak menghapus cek gema), G06 lolos
nyata. Kesimpulan: klaim 11/11 **masuk akal tetapi tidak terbukti dari artefak**; ambang mutasi guard independen
15/16 non-ekuivalen.

**Klaim verifikasi native.** Transkrip konsisten secara internal (`free_bytes`, prefiks SHA, urutan penolakan
duplikat). Namun kode yang dijalankan native (`9a28523`, `a8736be`) tidak dipublikasikan, sehingga klaim "isi
`scripts/` identik byte-per-byte" tidak bisa diuji pihak lain. Klaim "kontrol 13 gagal / 14 lulus" berjumlah 27,
sedangkan berkas sekarang berisi 29 tes; selisih tidak dijelaskan.

**Bukti SHA-256 dan ukuran.** Transkrip hanya memuat prefiks 12 hex. Untuk fixture deterministik itu cukup (diverifikasi
di §2), tetapi untuk data owner nanti **wajib SHA-256 penuh** di manifest dan transkrip restore.

**Cakupan CI.** `phase-02b-low-storage.yml` (diubah di `ddd18db`) menjalankan ketiga berkas tes, tetapi hanya pada
push ke `main`/tiga branch codex dan `pull_request` ke `main`. PR #79/#80 berbasis branch bertumpuk, bukan `main`, sehingga
workflow ini **tidak terpicu**; yang jalan hanya "Situs & Uji" (`pages.yml`, tanpa tes Drive). Jadi sampai review ini dimulai **belum ada run CI
atas tes Drive** untuk kode ini. **Susulan 12 Des 06:38Z:** Cloud 1 memicu workflow lewat `workflow_dispatch` pada
branch review ini (`f530e02`, kode `scripts/` identik dengan `3cbd8a6`): [run 48940860543](https://github.com/2013tib-droid/Xauusd/actions/runs/48940860543) **success, 9/9 job**. Langkah Drive:
Linux 84 lulus/5 skip, **Windows 89 lulus** (lima tes DPAPI/NTFS ikut jalan), plus suite low-storage, IQA, reverify dan
lima sweep fault. Syarat (1) verdict OA-NAT-02 terpenuhi untuk kode ini; pemicu untuk PR bertumpuk tetap perlu dibenahi. Fixture `windows_store` memanggil `pwsh.exe`; runner Windows GitHub biasanya
menyediakannya, jadi lima tes DPAPI/NTFS bisa berjalan di CI, sedangkan di laptop owner mereka error karena `pwsh`
tidak terpasang (ENV-PWSH-01, scope Cloud 3). Di Linux kelimanya di-skip.

**Inkonsistensi desain (informasi).** Guard ketat hanya ada di `BoundDrive` (jalur diagnostik). Jalur arsip produksi
(`Archive` → `Drive.put`) hanya memeriksa origin di `Drive.request` (`drive.py:73`), tanpa path/query. Origin tetap
dipatok, jadi tidak ada kebocoran token, tetapi klaim "path dan query dipatok" hanya berlaku untuk diagnostik.

## 4. Tugas B — restore

| Kriteria (handoff v1.45 §10.4 dan mandat) | Bukti | Penilaian |
|---|---|---|
| Restore ke direktori terpisah | Target wajib absolut, belum ada, dibuat `mkdir()`; di luar folder privat dan di luar repo Git | ✔ sintetis + native (reported) |
| Tidak menimpa data asli | Target yang ada ditolak, isi utuh (tes + native); berkas kosong dibuat `open("xb")`; unduhan lewat `.part` lalu `os.replace` | ✔ |
| Integritas | `Drive.download` memverifikasi rentang byte, versi, SHA-256; restore menghitung ulang SHA-256 dari berkas hasil | ✔ (pengecekan ulang = lapisan kedua, mutan R14 lolos karena ekuivalen) |
| Duplikat/overwrite di Drive | `upload`/`interrupt`/`resume`/`provision` kedua ditolak; `free_bytes` tepat | ✔ native (reported), konsisten aritmetika |
| Konsistensi manifest | Catatan jurnal harus cocok dengan fixture lokal (ID, versi, ukuran, SHA) sebelum unduh | ✔ untuk fixture; untuk data owner belum ada pemetaan nama/path (berkas dinamai SHA-256) |
| Perilaku saat gagal | Probe P1: korupsi 1 byte di objek multi-chunk → `RemoteError`, `.part` dihapus, **tetapi direktori target tetap ada berisi `.capture.lock` dan dua berkas yang sudah lolos**, tanpa penanda gagal | ✗ parsial (C1-11) |
| Pemulihan di lingkungan terpisah | Restore membutuhkan state DPAPI laptop, jurnal lokal, dan fixture asli lokal (probe P2: fixture hilang → restore ditolak) | ✗ oleh desain (C1-10) |
| Interupsi di tengah transfer | NOT TESTED native | Scope Cloud 2 |

**Mutasi 6/7.** Untuk tujuh mutan penulis, hasilnya valid: survivor `mkdir(exist_ok=True)` memang ekuivalen tanpa race
(Cloud 1 setuju, R11). Tetapi ketujuh mutan itu melewatkan pemeriksaan lain. Set independen (17 mutan) menunjukkan lima
pemeriksaan yang **tidak dikunci tes sama sekali**:

| Mutan | Pemeriksaan yang dihapus | Dampak bila regresi |
|---|---|---|
| R05 | `root in parent.parents` (target bersarang di dalam folder privat, mis. `DriveOAuth\a\b`) | Restore bisa menulis ke dalam folder state |
| R06 | `private_root` (target di dalam repo Git) | Data owner bisa masuk ke checkout dan ter-commit |
| R07 | `record["id"] == plan.ids[role]` | Jurnal yang tertukar tidak terdeteksi sebelum unduh |
| R08 | versi jurnal harus numerik | Unduhan tanpa versi terpatok |
| R12 | `drive.match()` untuk berkas 0 byte | Berkas kosong "dipulihkan" walau objek remote hilang |

Mutan lolos lain dinilai ekuivalen atau lapisan kedua: R09 (cek ukuran lokal; digest menutupnya), R11, R13
(`wb` vs `xb` di direktori baru), R14, R16 (restore dengan klien tulis; restore tidak memanggil mutasi).

**Keterbatasan sintetis.** Satu akun Google, satu laptop, fixture 25 MiB yang bisa dibangun ulang dari dua byte,
jaringan rumah. Tidak ada data owner, tidak ada akses primer yang dimatikan, tidak ada restore dari mesin lain,
tidak ada umur sesi > beberapa menit, tidak ada OAuth kedaluwarsa di tengah jalan.

**Verdict restore: PASS WITH LIMITATIONS untuk mekanisme sintetis** — memenuhi kriteria §10.4 (direktori terpisah,
tolak tujuan yang ada, bandingkan SHA-256). **Tidak memenuhi** kriteria restore untuk B7 (lingkungan terpisah,
data aktual, setelah kehilangan laptop).

## 5. Tugas C — audit kesiapan B7

### 5.1 Manifest `manifest_rencana_20261212.json`

Struktur sehat (§2). Cakupan: G1-DEV 2 berkas 73,8 MB; G1-SEALED 1 berkas 5,8 MB; G2-CEKDATA 3 berkas 7,5 KB;
G3-EVIDENCE 64 berkas 1,24 MB. Isi berkas tidak dibuka di review ini (berkas ada di laptop, dan G1-SEALED berisi holdout).

| Aspek | Temuan |
|---|---|
| Holdout | **G1-SEALED = `XAUUSD_M15.csv` yang memuat holdout 2025-01-01…2026-12-01** (D-01) masuk cakupan sebagai blob. Belum ada otorisasi dan pemisahan fisik (Cloud 4). Memasukkannya ke backup pihak ketiga sebelum keputusan itu tidak boleh (C1-20) |
| Kredensial | Aturan `EXCLUDE` menolak berkas DPAPI, klien OAuth, `.env`, konfigurasi MT5 (`accounts.dat`, `servers.dat`, `common.ini`), `.git`, `.venv`. Baik, dan fail-closed (abort, bukan skip) |
| Pemindaian rahasia | Hanya berkas < 5 MB, hanya pola byte ASCII (`GOCSPX-`, `ya29.`, `1//`, beberapa kata kunci). Berkas UTF-16LE (sudah ada di data owner; `>` di Windows PowerShell 5.1 juga menulis UTF-16) **lolos tanpa terdeteksi**. Tidak ada pola untuk nomor akun MT5, email, nama pengguna Windows, atau `password`. Laporan R2 menulis "scan: 0 nomor akun", tetapi skrip yang di-commit tidak memindai nomor akun (C1-21) |
| Klasifikasi sensitivitas | Hanya di tingkat grup (semua "WAJIB"). Berkas seperti `owner_20261210/xm_account_type_confirmation.txt`, `akun_netting_20261209/*`, `b19/*.png`, `uji_native_console.txt` perlu kelas per berkas (akun/PII/screenshot) dan pemeriksaan manual owner (C1-22) |
| Checksum | Lengkap: 70/70 SHA-256 penuh. Tiga SHA berulang (berkas identik di run berbeda: `pip-check.txt`, `pip-freeze.txt`, `ringkasan.txt`) — wajar, tapi pemetaan path→objek harus eksplisit bila disimpan berdasarkan isi |
| Provenance | `created_local_clock` ditulis sebagai UTC padahal jam laptop tertinggal ±3.750 dtk (stempel nyata ±05:39Z, bukan 04:37Z); `mtime_local` tanpa offset; tidak ada SHA commit generator, host, atau hash diri manifest; hubungan G1-DEV ke keputusan D-TZ hanya di teks (C1-23) |
| Retensi | Hanya "usulan": tanpa jumlah versi, durasi, perlindungan hapus (versioning/object lock), atau jadwal uji restore (C1-24) |

### 5.2 Kesiapan mekanisme

Ini temuan paling penting untuk B7 (**C1-25, HIGH**): **tidak ada jalur kode yang bisa mencadangkan G1–G3 hari ini.**
- `archive.py`/`Archive` hanya mempublikasikan partisi collector yang diadmisi (diakui di docstring `manifest_rencana.py`);
  tidak ada perintah backup untuk berkas owner.
- Sisi backup kedua di repo hanya **verifier**: `backup_attest.py` membaca objek S3 (`get_object`) dan menandatangani
  tanda terima; `backup.py` memverifikasinya. **Tidak ada penulis ke S3**, dan `boto3` tidak dipatok di
  `requirements-low-storage-backup.txt`.
- `backup.valid_destination` hanya menerima `aws-s3` (ARN `arn:aws:s3:::…`, akun 12 digit). Memilih B2, R2, Wasabi,
  atau disk offline berarti mengubah protokol dan membutuhkan review independen baru.

### 5.3 Perlunya backup kedua

Ya. Saat ini satu-satunya salinan selain laptop adalah satu akun Google Drive yang token-nya juga tersimpan di laptop
yang sama (DPAPI). Kehilangan akun Google, pencabutan token, kesalahan hapus di folder `drive.file`, atau kompromi
laptop dapat menghapus kedua salinan sekaligus. Dengan beban collector ±1,1 GiB/hari dan disk yang habis ±54 hari
tanpa eviction (v1.49), B7 harus ada paling lambat hari ke-24 sejak collector mulai; eviction lokal apa pun tanpa
salinan kedua terverifikasi dilarang (B7 memblokir penghapusan data sumber).

### 5.4 Matriks perbandingan penyimpanan kedua

Harga daftar dari halaman/dokumen resmi per 12 Des 2026, dibaca lewat hasil pencarian (halaman harga tidak bisa
diunduh langsung dari kontainer karena aturan jaringan). Region default/US. Angka yang tidak terkonfirmasi
ditandai. Kurs dan pajak tidak dihitung.

| Aspek | AWS S3 Standard | S3 Glacier Deep Archive | Backblaze B2 | Cloudflare R2 Standard | Wasabi (pay-as-you-go) | Disk eksternal offline |
|---|---|---|---|---|---|---|
| Penyimpanan | USD 0,023/GB-bulan (50 TB pertama) | USD 0,00099/GB-bulan | USD 6,95/TB-bulan, 10 GB pertama gratis | USD 0,015/GB-bulan, 10 GB-bulan gratis | USD 7,99/TB-bulan | Biaya beli sekali (harga lokal, tidak diverifikasi) |
| Request | PUT/COPY/POST/LIST USD 0,005/1.000; GET ±USD 0,0004/1.000 (sumber lama, cek ulang) | Lebih mahal + biaya retrieval (tidak diverifikasi) | Kelas A–C gratis; D USD 0,004/10.000 (2.500/hari gratis) | Kelas A USD 4,50/juta (1 juta gratis), B USD 0,36/juta (10 juta gratis) | Gratis (fair use) | — |
| Egress / restore | 100 GB/bulan pertama gratis (agregat semua layanan AWS); tarif sesudahnya **tidak terkonfirmasi** (umumnya ±USD 0,09/GB) | Retrieval berjam-jam + biaya; **tidak diverifikasi** | Gratis s.d. 3× rata-rata data tersimpan, lalu USD 0,01/GB | Gratis | Gratis selama wajar (fair use) | Gratis, tapi harus ada secara fisik |
| Minimum | Tidak ada | 180 hari | Tidak ada | Tidak ada (kelas IA: retrieval USD 0,01/GB, tanpa free tier) | **1 TB/bulan** dan **90 hari** | — |
| Failure domain vs Google+laptop | Independen (perusahaan, akun, region) | Independen | Independen | Independen | Independen | Independen dari cloud, **tidak** dari lokasi fisik bila disimpan di tempat yang sama |
| Didukung kode `backup.py` | **Ya** (satu-satunya; penulis belum ada) | Ya secara ARN, tetapi restore tidak instan → verifier TTL 900 dtk tidak cocok | Tidak — perlu ubah protokol | Tidak | Tidak | Tidak |
| Bukti operasional otomatis | Bisa (receipt Ed25519) | Sulit | Perlu kode baru | Perlu kode baru | Perlu kode baru | Manual (`Get-FileHash` + catatan) |

**Proyeksi biaya penyimpanan per bulan (USD, harga daftar, tanpa pajak):**

| Volume | S3 Standard | S3 Deep Archive | B2 | R2 Standard | Wasabi | Offline |
|---|---|---|---|---|---|---|
| 80,9 MB (manifest B7 sekarang) | < 0,01 | < 0,01 | 0 (free 10 GB) | 0 (free 10 GB) | **7,99** (minimum 1 TB) | 0/bulan |
| 50 GB | 1,15 | 0,05 | 0,28 | 0,60 | 7,99 | 0/bulan |
| 100 GB | 2,30 | 0,10 | 0,63 | 1,35 | 7,99 | 0/bulan |
| 400 GB (±1 tahun collector pada 1,1 GiB/hari) | 9,20 | 0,40 | 2,71 | 5,85 | 7,99 | 0/bulan |

Per tahun (×12): S3 Standard 0,02 / 13,80 / 27,60 / 110,40; B2 0 / 3,34 / 7,51 / 32,53; R2 0 / 7,20 / 16,20 / 70,20;
Wasabi 95,88 untuk keempat volume. Restore penuh sekali: S3 gratis s.d. 100 GB per bulan; 400 GB → ±300 GB berbayar
(tarif belum terkonfirmasi, kira-kira USD 27 pada USD 0,09/GB); B2, R2, Wasabi gratis dalam batas di atas. Biaya
request diabaikan pada volume ini (puluhan sampai ribuan objek). Deep Archive murah tetapi minimum 180 hari, restore
berjam-jam dan biaya retrieval yang belum diverifikasi; tidak cocok untuk uji restore berkala.

**Rekomendasi (keputusan owner, bukan pembelian):** jalur tercepat menuju B7 adalah **AWS S3 Standard di akun AWS
terpisah** karena satu-satunya yang sudah punya protokol receipt di kode (biaya < USD 3/bulan s.d. 100 GB, ±USD 9/bulan
pada 400 GB), ditambah **disk eksternal offline yang disimpan di lokasi lain** sebagai salinan ketiga. B2 lebih
murah dan egress-nya lebih ramah, tetapi butuh perubahan protokol dan review. Wasabi tidak efisien di bawah 1 TB.
Apa pun pilihannya, engineering harus membuat penulis backup + jalur restore lintas lingkungan dulu (C1-25).

Sumber harga: [S3 pricing](https://aws.amazon.com/s3/pricing/), [S3 Glacier classes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/glacier-storage-classes.html),
[B2 pricing](https://www.backblaze.com/cloud-storage/pricing), [R2 pricing](https://developers.cloudflare.com/r2/pricing/),
[Wasabi pricing](https://wasabi.com/pricing), [Wasabi FAQ Mei 2026](https://docs.wasabi.com/docs/may-2026-wasabi-pricing-faqs).
Dokumentasi Google: [Drive upload](https://developers.google.com/workspace/drive/api/guides/manage-uploads),
[OAuth 2.0](https://developers.google.com/identity/protocols/oauth2).

## 6. Daftar temuan berdasarkan severity

| ID | Severity | Area | Ringkasan | Pemilik |
|---|---|---|---|---|
| C1-20 | **HIGH** | B7 manifest | Holdout (`XAUUSD_M15.csv`, D-01) masuk cakupan backup tanpa otorisasi dan sebelum pemisahan fisik | Owner + Cloud 4 |
| C1-25 | **HIGH** | B7 mekanisme | Tidak ada jalur kode untuk mencadangkan G1–G3; sisi S3 hanya verifier (tanpa penulis, `boto3` tak dipatok); protokol hanya menerima AWS S3 | Engineering |
| C1-01 | MEDIUM | Bukti | SHA uji native `9a28523`/`a8736be` tidak dipublikasikan; klaim isi identik tidak bisa diverifikasi | Claude Laptop |
| C1-02 | MEDIUM → mitigasi | CI | Tes Drive belum pernah jalan di CI sebelum review ini (kini hijau via `workflow_dispatch`, [run 48940860543](https://github.com/2013tib-droid/Xauusd/actions/runs/48940860543)): workflow low-storage hanya terpicu push ke `main`/branch codex dan PR ke `main`; PR #79/#80 berbasis branch bertumpuk | Engineering (`workflow_dispatch`/pemicu) atau retarget ke `main` |
| C1-10 | MEDIUM | Restore | Restore butuh state DPAPI, jurnal, dan fixture asli di laptop → bukan pemulihan di lingkungan terpisah | Engineering |
| C1-11 | MEDIUM | Restore | Restore gagal meninggalkan direktori target berisi berkas sebagian + lock, tanpa penanda gagal | Engineering |
| C1-21 | MEDIUM | B7 manifest | Pemindaian rahasia: hanya < 5 MB, ASCII saja (UTF-16 lolos), tanpa pola nomor akun/email/password; klaim "0 nomor akun" tidak didukung skrip | Engineering + owner |
| C1-22 | MEDIUM | B7 manifest | Tidak ada klasifikasi sensitivitas per berkas untuk berkas akun/screenshot/console | Owner |
| C1-03 | LOW | Tes | Mutan G06 lolos: kunci asing bernilai kosong tidak dikunci tes | Engineering |
| C1-04 | LOW | Tes | Lima pemeriksaan restore tanpa tes (R05, R06, R07, R08, R12) | Engineering |
| C1-05 | LOW | Bukti | Definisi mutan tidak di-commit; 11/11 dan 6/7 tidak bisa direproduksi; kontrol 13+14 = 27 ≠ 29 tes | Claude Laptop |
| C1-06 | LOW | Desain | URI sesi tidak diperlakukan opak (bertentangan dengan anjuran Google); perubahan bentuk dari Google → upload berhenti (ketersediaan, bukan keamanan) | Engineering (terima tertulis) |
| C1-23 | LOW | B7 manifest | Provenance: stempel "UTC" salah ±1 jam, mtime tanpa offset, tanpa SHA generator/hash diri | Engineering |
| C1-24 | LOW | B7 | Kebijakan retensi belum ditetapkan | Owner |
| C1-07 | INFO | Desain | Guard ketat hanya di `BoundDrive`; jalur `Archive` produksi hanya memeriksa origin | Engineering |
| C1-08 | INFO | Bukti | Transkrip memuat prefiks SHA 12 hex; untuk data owner wajib SHA penuh | Semua |
| C1-09 | INFO | Restore | Berkas hasil restore dinamai SHA-256, tanpa pemetaan ke nama/path asli | Engineering |
| — | handoff | Transfer | 403 saat resumable → berhenti, dokumentasi menyarankan mulai ulang; interupsi native | Cloud 2 |

Tidak ada temuan CRITICAL: tidak ditemukan jalur yang membocorkan token, menimpa data owner, atau melaporkan sukses palsu.

## 7. Verdict

| Item | Verdict | Alasan singkat |
|---|---|---|
| **OA-NAT-02** (`9e8a188`) | **ACCEPTED WITH CONDITIONS** | Guard benar, sempit, fail-closed; tes cukup (15/16 mutan non-ekuivalen). Syarat penutupan: (1) CI hijau — **terpenuhi** ([run 48940860543](https://github.com/2013tib-droid/Xauusd/actions/runs/48940860543), Linux + Windows); (2) SHA uji native dipublikasikan atau uji native diulang pada SHA yang ada di GitHub; (3) tes untuk C1-03 |
| **Restore** (`3da96a4`) | **PASS WITH LIMITATIONS (mekanisme sintetis)** | Memenuhi §10.4; gagal di lingkungan terpisah dan pembersihan saat gagal; 5 pemeriksaan tanpa tes. Bukan bukti backup aktual |
| **B4** | **OPEN — belum bisa ditutup** | Butuh: CI hijau, OA-NAT-03 (Cloud 2), uji interupsi native (Cloud 2), keputusan mode OAuth sebelum ±17 Des, C1-10/C1-11 |
| **B7** | **NOT ESTABLISHED / NOT READY** | Tidak ada mekanisme backup data owner, tidak ada failure domain kedua, manifest belum disetujui dan memuat holdout, tidak ada restore di lingkungan terpisah |

## 8. Tugas D — checklist penerimaan B4 dan B7

Setiap butir butuh **bukti tertaut** (SHA commit di GitHub, run CI, transkrip dengan SHA-256 penuh). Bukti upload
sintetis **tidak** cukup untuk B7.

### 8.1 B4 — Drive sebagai arsip primer

| # | Butir | Status 12 Des |
|---|---|---|
| B4-1 | Review independen OA-NAT-01, OA-NAT-02, `restore` | OA-NAT-02 dan restore: **dokumen ini**; OA-NAT-01 pending |
| B4-2 | CI hijau (Linux + Windows) pada SHA yang akan dipakai, mencakup 3 berkas tes Drive | ✔ untuk kode `3cbd8a6` lewat [run 48940860543](https://github.com/2013tib-droid/Xauusd/actions/runs/48940860543) (`f530e02`); ulang pada SHA akhir merge |
| B4-3 | SHA uji native = SHA di GitHub | ✗ (C1-01) |
| B4-4 | Upload sintetis native `SYNTHETIC_SHA256_VERIFIED` | ✔ reported |
| B4-5 | OA-NAT-03 diperbaiki atau diterima tertulis | ✗ (Cloud 2) |
| B4-6 | Interupsi di tengah transfer: kill pada byte > 0 dan < total, lalu `resume` tanpa duplikat, `free_bytes` tepat | ✗ NOT TESTED (Cloud 2) |
| B4-7 | Gangguan jaringan: exit 4, grant tidak hilang, run berikutnya sukses | ✔ teramati native (reported, R2 §9) |
| B4-8 | Kedaluwarsa OAuth: `invalid_grant` → exit 2 tanpa tulisan; `reauthorize` → `REAUTHORIZED_RECONCILED`; keputusan Testing vs Production dicatat | Kode ✔; native ✗ (±17 Des) |
| B4-9 | Restore ke direktori baru dengan SHA-256 penuh | ✔ sintetis; C1-11 terbuka |
| B4-10 | Tes untuk C1-03 dan C1-04 | ✗ |

### 8.2 B7 — backup independen

| # | Butir | Status |
|---|---|---|
| B7-1 | Review independen mekanisme backup kedua (penulis + restore + receipt) | ✗ mekanisme belum ada (C1-25) |
| B7-2 | Manifest disetujui owner per SHA-256, versi bertanggal, dengan SHA generator dan hash diri | ✗ `approved:false` |
| B7-3 | Keputusan tertulis perlakuan holdout (dikeluarkan, atau blob terenkripsi terpisah) setelah D-01 dipisah (Cloud 4) | ✗ |
| B7-4 | Pemindaian rahasia/PII per berkas, termasuk UTF-16 dan nomor akun; klasifikasi per berkas | ✗ (C1-21, C1-22) |
| B7-5 | Pilihan failure domain kedua dan akun dibuat **oleh owner**; kredensial tidak di laptop yang sama dengan token Drive, MFA aktif | ✗ |
| B7-6 | Izin tertulis terpisah untuk backup aktual (siapa, apa, ke mana, kapan, batas biaya) | ✗ tidak diotorisasi |
| B7-7 | Backup aktual: SHA-256 penuh sebelum dan sesudah transfer, jumlah dan ukuran cocok manifest | ✗ |
| B7-8 | Restore verification dari salinan kedua dengan **akses primer (Drive) dimatikan** | ✗ |
| B7-9 | Pemulihan di lingkungan terpisah (mesin/akun lain, tanpa state laptop) ke direktori baru; `Get-FileHash` atau `sha256sum` independen | ✗ (C1-10) |
| B7-10 | Kegagalan jaringan saat backup dan restore: berhenti tertutup, lanjut tanpa duplikat, tanpa sukses palsu | ✗ |
| B7-11 | Retensi tertulis: jumlah versi, durasi, perlindungan hapus (versioning/object lock), jadwal uji restore | ✗ |
| B7-12 | Kedaluwarsa kredensial: OAuth Drive (Testing 7 hari) dan kredensial penyimpanan kedua punya runbook dan tanggal | Drive: runbook ada; kedua: ✗ |
| B7-13 | Bukti operasional backup kedua: minimal dua siklus backup+restore terjadwal berhasil, dengan receipt atau catatan bertanggal | ✗ |
| B7-14 | Baru setelah B7-1…13: eviction lokal diizinkan | ✗ eviction dilarang |

### 8.3 Checklist otorisasi backup (diisi owner sebelum transfer aktual pertama)

1. Saya sudah membaca dokumen ini dan laporan R2 §6.
2. Manifest yang disetujui: path ………, SHA-256 manifest ………, jumlah berkas ……, total byte ……
3. Holdout: [ ] dikeluarkan  [ ] disertakan sebagai blob terpisah terenkripsi, setelah pemisahan fisik D-01, alasan ………
4. Berkas akun/screenshot/console sudah saya periksa manual: [ ] ya, daftar yang dikeluarkan ………
5. Tujuan: [ ] Google Drive (primer) [ ] backup kedua ……… (penyedia, region, nama bucket, akun bukan milik Google)
6. Kredensial backup kedua disimpan di ……… (bukan di folder DriveOAuth laptop); MFA aktif: [ ] ya
7. Batas biaya bulanan: USD ……; batas waktu otorisasi: s.d. ………
8. Kode yang dipakai: SHA ……… (ada di GitHub, CI hijau run ………, review independen ………)
9. Retensi: ……… versi / ……… hari; perlindungan hapus: [ ] versioning [ ] object lock
10. Uji restore wajib sesudah backup: lingkungan terpisah ………, direktori baru ………
11. Tidak ada eviction/penghapusan lokal sampai B7 ditutup.
12. Tanggal, tanda tangan/konfirmasi tertulis owner.

## 9. Rekomendasi tindakan owner

1. **Jangan** mengizinkan backup aktual dulu. Tidak ada mekanisme untuk data owner, dan manifest memuat holdout.
2. Sebelum **±17 Des 22:00 WIB**: putuskan mode OAuth (tetap Testing dengan reautorisasi mingguan, atau pindah ke
   Production lalu `reauthorize`). Ikuti runbook R2 §9. Status Testing harus dicek sendiri di Google Cloud Console.
3. PR #79/#80 sudah ada, tetapi tes Drive baru jalan di CI setelah retarget ke `main` (atau pemicu workflow
   ditambah engineering). Minta SHA uji native `9a28523`/`a8736be` di-push.
4. Pilih failure domain kedua. Rekomendasi Cloud 1: AWS S3 Standard di akun terpisah + disk offline di lokasi lain.
   Pembuatan akun dan pembayaran dilakukan owner sendiri, bukan sesi Claude.
5. Tunggu keputusan pemisahan holdout dari Cloud 4 sebelum menyetujui manifest.
6. Periksa manual berkas `owner_20261210/xm_account_type_confirmation.txt`, `akun_netting_20261209/*`, `b19/*.png`,
   `owner_20261210/uji_native_console.txt` sebelum masuk backup apa pun.
7. Untuk engineering: C1-25 (penulis backup + restore lintas lingkungan), C1-10, C1-11, tes C1-03/C1-04, pemindai
   rahasia UTF-16 dan nomor akun (C1-21), provenance manifest (C1-23).

## 10. Bukti review ini

| Berkas | Isi |
|---|---|
| [`cloud1_drive_review_20261212/mutate.py`](cloud1_drive_review_20261212/mutate.py) | 34 mutan (17 guard, 17 restore), suite CI tanpa `-x` |
| [`cloud1_drive_review_20261212/mutasi_independen.txt`](cloud1_drive_review_20261212/mutasi_independen.txt) | Hasil per mutan |
| [`cloud1_drive_review_20261212/test_cloud1_probes.py`](cloud1_drive_review_20261212/test_cloud1_probes.py) | Probe perilaku restore gagal, ketergantungan fixture lokal, target di repo Git, tepi guard |

Lingkungan: Linux, Python 3.13, `google-auth-oauthlib==1.2.2` + pin CI (`numpy 2.3.5`, `pandas 2.2.3`,
`pytest 8.4.2`, `pyarrow 21.0.0`, `duckdb 1.4.3`, `PyYAML 6.0.3`, `tzdata 2026.6`). Uji Windows/DPAPI tidak dijalankan di sini.
