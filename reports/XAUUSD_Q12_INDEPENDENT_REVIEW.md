# Q12 — Kualifikasi independen simulator modal kecil

**11 Desember 2026. Verdict independen: FAIL** pada `a2c1f48fbedab52a78e252d1a3b31f6b468ca140` (`origin/main` saat fetch). Q3-F1/F2/F3/F5 terverifikasi dalam cakupan sintetis. Q3-F4 terverifikasi pada saldo awal dan tetap terbuka pada ambang setelah compounding. Q12-F1 memblokir kualifikasi dan Q12-F2 dapat mengubah keputusan eksekusi.

PR #70 sudah merge pada SHA yang diperiksa, dengan head PR `36ed70615022eef9f9728d358bcbd5b08c22308d`. PR #68 sudah merge sebagai `e60791bf2ad02138824a786094f30157e51cbcb6`. Perbandingan dari baseline bukti Q3 `5d316887427553fe26e962736ed242903fe957ee` menunjukkan delapan dekorator xfail dilepas dan badan assertion dipertahankan. Bukti hosted [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/runs/48714290624) sukses pada SHA merge #70. Angka CI pada deskripsi #70 berasal dari head engineering sebelumnya. Review ini dari sesi terpisah dari C10.

## Matriks temuan

| ID | Status pada SHA review | Bukti dan batas |
|---|---|---|
| Q3-F1 | Terverifikasi sintetis | Duplikasi ENTRY, EXIT, trade dan REJECTED ditolak. Rekonsiliasi waktu, arah, identitas sinyal, fold dan digest berhasil. Offset WIB yang ekuivalen dan quote setelah exit mempertahankan hasil. Validasi batas fold historis masih memerlukan sumber independen. |
| Q3-F2 | Terverifikasi untuk evaluator forward | Referensi tanpa metadata, klaim palsu DEVELOPMENT, HOLDOUT dan API langsung ditolak. Kontrol C10 dengan gerbang 03C dipaksa terbuka tetap menolak referensi. Acuan forward operasional memerlukan keputusan dan trust root independen. |
| Q3-F3 | Terverifikasi sintetis | Duplikasi, overlap dan fill parsial ditolak. Oracle long/short dengan financing kredit dan debit cocok. Loss yang ditutup Senin mengaktifkan batas hari dan minggu Senin. Audit ulang idempoten dan risiko memakai saldo berjalan. Keaslian fill dan biaya eksternal tetap perlu bukti. |
| Q3-F4 | Parsial. Terbuka pada saldo berjalan | Anggaran di bawah, tepat dan di atas dua langkah diuji. Oracle desimal memeriksa lot maksimum 0,0995 yang dibulatkan turun ke 0,099. Di bawah minimum menghasilkan skip. Q12-F2 mereproduksi skip yang keliru pada ambang setelah trade sebelumnya. |
| Q3-F5 | Terverifikasi sintetis | Carry debit ikut anggaran dan kredit tidak memperbesar anggaran. Rollover triple diuji di kedua sisi batas waktu. Overrun debit ditandai censored. Verifikasi biaya meliputi spread, komisi dua sisi, slippage, margin, stop-out dan gap dalam model. Tarif tak diketahui tetap memerlukan bukti. |
| Q12-F1 | **Terbuka, HIGH untuk integritas penelitian** | API `smallcap.run.evaluate` dan CLI yang memakainya menerima `qualified=True` dan manifest buatan pemanggil dengan hash unit/spec yang benar. Fixture buatan masuk jalur `QUALIFIED INPUT` walau gerbang historis 03C masih tertutup. Hash mengikat payload dengan klaim, sedangkan independensi reviewer dan otorisasi hanya berupa teks. Perbaikan di commit terpisah memerlukan QA ulang oleh sesi lain. |
| Q12-F2 | **Terbuka, sizing setelah compounding** | Dengan saldo awal USD 100, risiko 2% dan P&L eksak USD 10, anggaran berikutnya tepat USD 2,20. Pengurangan harga fill dalam float menghasilkan saldo USD 109,99999999999977 dan secara keliru melewatkan lot minimum yang berbiaya USD 2,20. Oracle bootstrap B16 lama juga berbeda pada median ekuitas (7.852,57 vs 7.820,635 pada fixture 80 jalur). Oracle lama memakai epsilon promosi, sehingga selisih penuh tersebut tidak dapat diatribusikan ke satu sebab. |

## Bukti yang dapat diulang

Gunakan Python 3.12 dan dependensi CI dari `requirements-data.txt`. Pada worktree sementara baseline `5d316887427553fe26e962736ed242903fe957ee`, jalankan `python -m pytest -q --runxfail tests/test_q3_independent.py`. Hasil **36 lulus, 9 gagal** pada assertion Q3 yang sudah tercatat.

Pada SHA `main` yang direview, jalankan:

```sh
python -m pytest -q tests/test_q3_independent.py tests/test_q3_remediation.py \
  tests/test_smallcap.py tests/test_forward.py tests/test_phase04_bridge.py
```

Hasil **202 lulus**. Termasuk 45 tes Q3, 14 probe C10 dan lima kontrol mutasi yang dipertahankan Q3 (ceil, komisi, saldo tetap, penggantian drawdown maksimum dan overlap). Untuk tes Q12, gunakan `tests/test_q12_independent.py` dari commit review di cabang Q12 pada kode SHA yang direview. Jalankan `python -m pytest -q --runxfail tests/test_q12_independent.py`. Hasil **24 lulus, 1 gagal**, yaitu `test_manifest_yang_dibuat_sendiri_ditolak` dengan `DID NOT RAISE PermissionError`. Fixture baru memakai timestamp dan harga buatan. Tes tidak memanggil broker atau mengakses data historis maupun holdout.

Probe lanjutan: `python -m pytest -q --runxfail tests/test_q12_independent.py -k compounding_di_ambang` mereproduksi lot `[0.01, 0.0]` untuk kasus dua trade, seharusnya `[0.01, 0.01]`. Pada SHA review, `python -m pytest -q scripts/b16_review/test_b16_reporting.py -k independent_recount` mereproduksi selisih median, dengan dua probe lain lulus. Jalankan reproduksi dua trade dari commit audit `64af699` pada kode SHA review untuk melihat kegagalan awal.

### USD 100, lot sintetis

Asumsi bersama untuk matriks: harga mid USD 2.000/oz, lot minimum 0,01, step 0,001, maksimum 0,0995, leverage 1:1.000, biaya rencana stop USD 0,30/oz, tanpa komisi atau carry. Ukuran kontrak Standard/Micro/Cent dibuat khusus untuk sensitivitas. Risiko 5% dan 7% hanya skenario riset. Fixed dan adaptive memakai anggaran yang sama pada entry pertama karena drawdown awal nol. Tanda «skip» berarti MIN_LOT.

| Profil sintetis (oz/lot) | Stop USD/oz | 0,5% | 1% | 2% | 3% | 5% | 7% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard (100) | 12 | skip | skip | skip | skip | skip | skip |
| Standard (100) | 21 | skip | skip | skip | skip | skip | skip |
| Micro (10) | 12 | skip | skip | 0,016 | 0,024 | 0,040 | 0,056 |
| Micro (10) | 21 | skip | skip | skip | 0,014 | 0,023 | 0,032 |
| Cent (1) | 12 | 0,040 | 0,081 | 0,099 | 0,099 | 0,099 | 0,099 |
| Cent (1) | 21 | 0,023 | 0,046 | 0,093 | 0,099 | 0,099 | 0,099 |

Probe mengulang perhitungan di USD 100/250/500/1.000/2.000. Pemilihan rung penelitian menunggu spesifikasi berkualifikasi dan distribusi stop DEVELOPMENT. Oracle Q3 menguji compounding setelah menang/kalah, drawdown mark-to-market dan perubahan sizing adaptive. Regresi mencakup floor 30, reset ekuitas per fold dan kontinuitas terpisah. Probe 10.000 jalur menguji bootstrap melingkar panjang 5 dalam segmen, seed deterministik, stop-out/ruin, ambang 50%, penghentian akun dan interval Wilson. Regresi Q3 menguji batas probabilitas untuk jalur censored. Model menyusun ekstrem favorable lalu adverse secara konservatif. Harga dan urutan likuidasi broker nyata serta jalur stress dengan mark ambigu masih memerlukan bukti berkualifikasi.

## Kandidat engineering

Commit `0c169a9b9778fb9bce90335a1c7f4d2516f48183` memakai gerbang historis 03C dan memblokir keluaran non-sintetis sampai otorisasi dan manifest dapat diverifikasi secara independen. CLI menolak sebelum membuka input non-sintetis. Probe API menguji juga keadaan gerbang 03C dipaksa terbuka. Probe mekanika lama yang memerlukan jalur positif tetap berjalan dengan gerbang operasional diisolasi di fixture sintetis. Sesi penulis patch menjalankan regresi kandidat.

Commit `41a08f5567c4b248f8348b72693c45d56cb6f8e6` merekonsiliasi saldo secara rasional dari lot yang sudah dieksekusi, harga dan biaya unit ketika ukuran lot dekat batas grid. Path yang masih aktif hanya bisa memiliki exit biasa sebelumnya, karena stop-out mematikan path. Float tetap dipakai untuk jalur umum dan mark-to-market. Probe membandingkan saldo sedikit di bawah, tepat pada dan di atas ambang. Kedua patch menunggu review oleh sesi lain. Verdict independen untuk SHA review tetap FAIL.

Pada pohon kandidat, **281 tes terfokus lulus**, termasuk 30 probe Q12 dan oracle median bootstrap B16 yang gagal di baseline. Regresi memakai lima modul baseline di atas ditambah `tests/test_q12_independent.py`, `tests/test_smallcap_kelayakan.py`, `scripts/b16_review/test_b16_gate.py` dan `scripts/b16_review/test_b16_reporting.py`. Paritas JS/Python cocok pada 9 kasus dan 420 trade, 4.308 pemeriksaan tanpa lookahead lulus, dan regenerasi fixture cocok.

Kontrol mutasi pada worktree terpisah menghapus panggilan `_require_historical_qualification()` dari API dan CLI serta mengganti `exact_balance(i, t)` dengan `_fraction(eq[i])`. Jalankan `python -m pytest -q tests/test_q12_independent.py -k 'dibuat_sendiri or membaca_input or compounding_di_ambang'`. Tiga probe gerbang dan satu probe ambang eksak gagal pada mutasi. Dua kontrol di sisi ambang lulus.

Uji end-to-end memakai `make_units(n=64, stop_mean=16.5, stop_sd=2.25, spread=.2, segments=2, folds=1)` dan `evaluate(units, spec, paths=10000, synthetic=True)`. Spec memakai `ILLUSTRATIVE_SPEC` dengan kontrak 100/10/1 oz per lot, leverage 1:1.000, lot step 0,001 dan maksimum 0,0995. Standard 0/12, Micro 8/12 dan Cent 12/12 arm mencapai floor pada fixture ini. Setiap arm eligible menjalankan enam konfigurasi biaya, termasuk baseline dan stress gabungan.

## Keputusan dan bukti yang masih memerlukan owner

- **B17 dan Amandemen 01.** Sediakan ekspor akun/simbol Standard dan Micro/Cent yang tersedia, termasuk mata uang, kontrak, grid, margin, stop-out, spread, komisi dan swap efektif. Konfirmasi D6 dan kriteria fallback 20% yang masih usulan.
- **D-B16-1–3.** Putuskan aturan agregasi probabilitas antar-fold, persetujuan peta skip 03C dan urutan skip akun. Ajukan acuan forward independen untuk disetujui bersama mekanisme provenance.
- **B2/B3 dan B5.** Data bid/ask serta kalender point-in-time harus qualified. Otorisasi tertulis Phase 04 terpisah dari penerimaan engineering.
- **Review dan merge.** Owner memutuskan penerimaan setelah QA independen atas kandidat Q12-F1. Kandidat engineering dan review ulang dapat dikerjakan di cloud.

Q12 memperpendek jalur Phase 04 dengan mempersempit pekerjaan ulang Q3 dan mengisolasi dua temuan baru. B16 tetap terbuka. Phase 04 **BLOCKED**, pilot realtime **NO-GO**, data historis **NOT QUALIFIED**, profitabilitas **UNKNOWN**.
