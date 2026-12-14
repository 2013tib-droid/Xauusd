# Q25 · QA independen kualifikasi historis

PAKET-9-20261214 · 14 Desember 2026 · kandidat log v1.62

**Penerimaan penuh ditolak. Q25 OPEN untuk remediasi. L5 BLOCKED / NOT AUTHORIZED.** Bukti sintetis mendukung pemeriksaan terbatas CSV development oleh kustodian setelah ada mandat. Data historis tetap NOT QUALIFIED, Phase 04 BLOCKED. Tidak ada verifikasi dataset asli, pembacaan berkas campuran atau holdout, backtest, transfer, pembelian, pilot atau trading. Tidak ada perubahan implementasi.

## Basis dan rekonsiliasi

- Branch `codex/q25-historical-independent-qa-20261214`. Main hasil fetch sama dengan baseline `f15115538d92d8fe4ce35e6757c9446879114ba2`, merge #94. Diff kosong terhadap head #94 `9a71cbcb8eededecede028041cae721261f4147d` untuk paket, kedua JSON dan tes Paket 2. Commit tes Q25 `1325c6631288345092c7588ccd6807b8ad11addc`.
- Main v1.60. #95 QA L8/Q24/Q22 terbuka, #96 modal kecil, #97 keputusan owner, #98 QA Drive dan #99 B19 masih draft saat cek. Kandidat log masing-masing 1.61/1.58/1.60/1.61/1.61. Pertahankan entri tiap PR dan rekonsiliasi ulang nomor saat integrasi. Tidak mengimpor status merge dari cabang paralel.
- [#97](https://github.com/2013tib-droid/Xauusd/pull/97) `fdeeaad94f8f1ecbc804e917128e9b912faba031` mencatat persetujuan A, B1–B4 dan C. B3 Paket 8 memprioritaskan ekspor ulang development bersih jika diperlukan. Tidak ada izin membuka, hash atau memproses campuran. D-01/D-02 dan D-TZ spesifik tetap perlu bukti. B4 hanya bersyarat untuk sintetis Drive. A, B1 dan B2 tidak memberi hak historis. C menunda L5/04 dan tidak memberi mandat B19. Kebijakan ini dipakai sebagai batas konservatif. B3 kalender di matriks tetap terpisah.
- Acuan [Paket 2 §0, §7 dan §9](XAUUSD_HISTORICAL_ACCELERATION_20261214.md), [Q10](XAUUSD_Q10_PHASE04_READINESS.md), [plan §7](../docs/TRADING_PLAN.md), CLAUDE.md, Master Log §2–6 dan matriks. SHA dataset di bawah adalah identitas yang dilaporkan dalam historical_readiness.json, tidak dihitung ulang.

## Bukti eksekusi lokal

Linux x86_64, UTC, CPython 3.12.14, pytest 9.2.0, NumPy 2.3.5, pandas 2.2.3, zoneinfo sistem 2026c. Sparse checkout kode, tes, skema dan dokumen. Venv /tmp/q25 dengan paket sistem dan pytest lokal. Tidak ada klaim CI atau native Windows. Dari root repo, aktifkan venv dan jalankan berurutan.

```bash
source /tmp/q25/bin/activate
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/test_kualifikasi_*.py
python -m pytest -q tests/test_cloud4.py tests/test_cekdata_q10_independent.py -k 'dst_gap_and_fold_are_not_guessed or cloud4'
python -m pytest -q -rxX tests/test_q25_independent.py
python -m pytest -q --runxfail tests/test_q25_independent.py
python -m pytest -q tests/test_kualifikasi_*.py tests/test_q25_independent.py tests/test_cloud4.py tests/test_cekdata_q10_independent.py -k 'not cekdata or dst_gap_and_fold_are_not_guessed'
python -m xauusd.kualifikasi kesiapan --json
```

| Run | Pass | Fail | Skip | Xfail | Deselected | Exit |
|---|---:|---:|---:|---:|---:|---:|
| #94 asli |63|0|0|0|0|0|
| Cloud 4 + DST Q10 |30|0|0|0|22|0|
| Q25 |7|0|0|5|0|0|
| Q25 tanpa perlakuan xfail |7|5|0|0|0|1|
| Gabungan pada commit tes |100|0|0|5|22|0|

XPASS 0. Run tumpang tindih, jangan dijumlahkan. CLI exit 3, BLOCKED, 15 gate. Awalnya pytest tidak tersedia, lalu empat modul gagal koleksi karena NumPy belum terlihat di venv. Sesudah paket sistem diaktifkan, 62 lulus dan satu gagal mencocokkan pesan penolakan checkout karena induk data/ absen pada sparse checkout. Direktori kosong dibuat dengan mkdir -p data (main memuat data/.gitkeep). Tanpa mengubah tes asli, 63/63 lulus. Q10 hanya kasus konversi DST, tidak menjalankan diagnostik. [Tes Q25](../tests/test_q25_independent.py) memakai pembuat fixture Paket 2, dengan ekspektasi dan mutasi independen. Xfail strict membatasi kegagalan ke AssertionError. Jalankan ulang tanpa xfail setelah remediasi.

## Verdict dan bukti per komponen

| Komponen | Verdict | Batas dan tindakan |
|---|---|---|
| bar.py | PASS terbatas pada masukan bersih | test_bucket menguji urutan terbalik, O pertama, H maksimum, L minimum, C terakhir M5/M15, satu menit hilang dan satu bucket kosong tanpa fabrikasi, PARSIAL dan TERPOTONG. Wajib periksa_m1 lulus dahulu dan tolak DST drop. F5 terbuka. |
| waktu.py | PASS sintetis | test_zona dan Q10 menguji gap/fold. Athens 03:15 pada 28 Mar/31 Okt 2021 ditolak. Zona eksplisit tidak membuktikan zona server. Pin basis tzdata aktual karena fallback hanya merekam path sistem. |
| pisah.py dan CLI | PASS terbatas untuk fixture terkendali | 22 tes asli, test_tolak_sebelum_hash dan test_identitas. Validasi tanpa referensi ditolak sebelum hash. Batas berdasarkan akhir bar UTC, BOM dan baris identik, digest manifest dihitung ulang, sumber tetap. Hash sebelum/sesudah, larangan overwrite direktori dan cleanup diuji dalam lingkup fixture. Batas mandat di bawah tetap berlaku. |
| manifest.py | FAIL F4 | Digest JSON kanonik dan reproduksi lokal lulus. Kelayakan hak simpan tidak terbukti. |
| kalender.py dan historical_calendar_sources.json | FAIL F1/F2 | Delapan keluarga sesuai plan. Daftar otoritas dan vendor merupakan rencana sumber. Sensus belum tersedia. |
| kesiapan.py dan historical_readiness.json | BLOCKED benar pada snapshot, FAIL F3 sebagai kontrol umum | L5 terpisah dari gate_phase04. Status dokumen BLOCKED mengunci hasil. Struktur tidak menjamin kelengkapan atau independensi. |

### Lima kegagalan yang direproduksi dan kriteria uji ulang

1. **F1 tinggi, test_bukti_pit.** CPI sintetis 13 Des 2022 13:30 UTC hanya punya versi RILIS yang diketahui pukul 13:30. Sensus akhir cocok. Pukul 13:25 hasil CLEAR meski bukti jadwal saat itu hilang. cakupan memilih versi tertinggi lintas waktu, status_blackout menyaring known_at setelah matriks dianggap lengkap. Engineering perlu memisahkan sensus final dari bukti yang tersedia saat keputusan, mempertahankan riwayat jadwal, perubahan, pembatalan dan waktu publikasi. Minta UNKNOWN bila jejak jadwal tidak terbukti. Jangan memajukan waktu diketahui untuk rilis tak terjadwal. test_revisi membuktikan pembatalan baru berlaku saat diketahui dan matriks kosong memberi UNKNOWN.
2. **F2 tinggi, test_satu_sel.** Satu sel CPI LENGKAP tanpa karantina memberi QUALIFIED_PENDING_IQA. Wajib validasi himpunan tepat 8 × 83 = 664 sel untuk target Phase 04, bukti nol eksplisit, tanpa konflik atau karantina. Pastikan cakupan bulan tetangga bila jendela melintas batas, jika kurang tetap UNKNOWN. status_blackout tidak menerima daftar karantina sehingga pemanggil harus mengunci status sebelum pemakaian.
3. **F3 tinggi, test_inventaris.** Salinan checklist dengan hanya L5 non-gate dan status dokumen READY_FOR_OWNER_AUTHORIZATION lolos validasi dan menghasilkan READY_FOR_OWNER_AUTHORIZATION. Wajib inventaris gate berversi dan tipe boolean tetap. Verifikasi substansi bukti dan identitas reviewer terpisah dari penulis. Saat ini hanya keberadaan nilai diperiksa. READY sendiri tidak pernah memberi izin. Tetap cek P1–6, P7, re-freeze dan keputusan owner sesuai governance di luar checklist.
4. **F4 tinggi, test_hak.** hak_simpan=False masih QUALIFIABLE bila field lain terisi. Wajib hak positif yang dapat diverifikasi, rujukan lisensi, identitas penulis dan reviewer terpisah serta bukti ekspor terikat SHA. Digest saja tidak mengesahkan sumber.
5. **F5 sedang, test_menit_salah.** Ganti menit kedua dengan detik ke-30 menit pertama. periksa_m1 menolak tetapi agregasi memberi LENGKAP karena jumlah tetap lima. Cocokkan set menit sesi atau tolak input sebelum agregasi. CLI tetap gagal pada temuan integritas. Jangan konsumsi ringkasan bucket terpisah.

### Batas operasional dari review statis

- pisah memerlukan mandat, zona, tindakan, masa berlaku dan jendela dalam partisi. Untuk data asli perlu flag, referensi tanda tangan dan reviewer berbeda. Nama SINTETIS dan referensi deklaratif tidak membuktikan otoritas. Kustodian harus memvalidasi izin dan mengisolasi input sebelum pemanggilan. Hash membaca seluruh berkas dan decoder dapat membaca melewati batas. Berhenti parsing tidak membatasi paparan byte. periksa-m1 membaca seluruh input tanpa pemeriksaan mandat. Jangan arahkan kedua jalur ke data campuran atau tersegel.
- Sebelum penggunaan nyata, batasi mandat_id ke pengenal berkas tunggal, pastikan tujuan akhir tetap di direktori baru dan publikasi tidak mengganti berkas. Saat ini nama akhir dibentuk dari metadata lalu os.rename. Tinjau ulang hash keluaran terhadap manifest di lokasi privat. Mode verifikasi §7.7 merupakan prosedur pemeriksaan EOF dan identitas byte oleh operator. Exit 0 pisah juga mungkin untuk subset, sehingga belum membuktikan seluruh sumber development.
- §7 mewajibkan flat termasuk batas ±15 menit, FOMC+SEP −30/+60. Rilis terlambat memperpanjang batas, rilis belum terbukti memblokir. Jobless Claims memberi nilai keempat KETATKAN_SL sesuai pengecualian plan. Pisahkan tindakan dari status tri-state dan jangan petakan UNKNOWN ke CLEAR. Tinjau bukti known_at versus aktual, urutan versi dan identitas sumber. Normalisasi hanya memeriksa panjang SHA sumber dan tidak membawa hash serta waktu akuisisi ke Event. Owner perlu membekukan definisi FED_CHAIR sebelum sensus.

## Minimum menuju L5

1. **Owner dan kustodian** menetapkan mandat pemeriksaan development, simbol, SHA, timeframe, zona dan batas UTC [2020-01-01, 2023-01-01). M1 a5d935ee… sudah diputuskan Europe/Athens (#77), bukti 4/4 masih REPORTED. M15 335d2db9… memerlukan bukti sendiri termasuk 2020-W23 dan keputusan tertulis O1. Zona 2023+ tetap pending.
2. **Kustodian dan IQA** memastikan CSV fisik development saja pada checkout bersih terpin, hak pakai dan provenance positif. Kedua ekspor development dilaporkan terpisah. Bila perlu minta ekspor ulang bersih sesuai #97. D-01 menyangkut df7bcb69… validasi 2023–2024 + holdout, bukan prasyarat L5. D-02 diperlukan bila transformasi dipakai, dengan round-trip byte. Gunakan verifikasi independen atau jalur yang sudah diremediasi dan diuji ulang untuk kontrol yang diandalkan. Wajib cek EOF, identitas SHA, batas akhir bar, cakupan dan OHLC. Simpan cekdata otomatis dan eksplisit pada SHA sama. STOP, konflik, drop parse/DST tak terjelaskan atau anomali tanpa disposisi menghentikan proses.
3. **Owner** menetapkan tertulis apakah B19-2021 harus selesai dulu atau boleh ditandai dalam diagnostik. 9 Agustus 01:45 server sama dengan 8 Agustus 22:45 UTC pada kedua kandidat zona. [#99](https://github.com/2013tib-droid/Xauusd/pull/99) `b4a07ee17a8af959daa835bf4e7bc4e70a9a7a46` memberi konteks dokumenter. Untuk penutupan tetap perlu OHLC BID M1 independen, waktu terverifikasi, toleransi disepakati dan disposisi kustodian. B19-2026 tetap tersegel tanpa mandat khusus, di luar L5.
4. **Owner O2** harus mencabut penundaan secara eksplisit dan memberi izin L5 tertulis sesudah review bukti. Batasi ke diagnostik Q10 dengan asumsi biaya, tanpa blackout dan tanpa klaim profitabilitas. Verifikasi ulang diagnostik juga memerlukan izin. Tidak dijalankan di sini.

**Di luar minimum L5.** F1/F2 wajib untuk B3, F3 untuk keandalan checklist, F4/F5 sebelum mengandalkan kontrol terkait. B2/basis data, M5 qualified, B3, D-01 untuk validasi, D-02, lintas sumber, B17, B5 dan re-freeze tetap pekerjaan Phase 04. Perbaikan opsional untuk L5 mencakup otomasi perbandingan manifest lintas host, ringkasan visual gap dan perluasan fixture lintas versi tzdata. Engineering menyerahkan SHA perbaikan dan bukti regresi ke reviewer independen sebelum penutupan Q25.
