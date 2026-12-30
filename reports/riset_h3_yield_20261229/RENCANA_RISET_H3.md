# Rencana riset H3: arah emas mengikuti perubahan imbal hasil riil AS

> **30 Des 2026: H3 DITUTUP owner sebelum ada run.** 23,4% angka DFII10 terlambat, padahal batasnya 10% ([laporan](https://github.com/2013tib-droid/Xauusd/pull/238#issuecomment-8206801204)). Idenya tidak pernah diuji. Rincian di [§8](#8-keputusan-owner). Teks di bawah adalah rencana yang dikunci, disimpan sebagai arsip.

29 Des 2026 · Status saat dikunci: **[TERKUNCI owner](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179991831) 29 Des 2026 pada `ace315d`,** sesudah sempat [ditahan](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8178616858) lalu dibuka lagi di hari yang sama. §2–§5 dan §7 tidak boleh diubah. Dua review independen atas `670d9da`, keduanya PASS WITH CONDITIONS: [Y1–Y6](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8177473043) dan [R1–R7](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8177514637). Syaratnya sudah dikerjakan, dan [pemeriksaan ulang](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8177584621) atas `b6dc97a` memberi PASS. [Pemeriksaan ulang kedua](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179951440) PASS di `8075958`. [Cek terakhir](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179977462) PASS di `ace315d` · Dokumen saja: tidak ada data harga atau data imbal hasil yang dibuka atau diunduh, tidak ada backtest, tidak ada kode yang diubah · Bukan izin kode, unduhan, run, demo atau live

## Yang harus dibaca dulu

1. **Risiko utama: H3 tidak muat di akun $1.000.** Pada ATR M15 $8–14 (TRADING_PLAN §3.2), satu posisi 1 oz merugi sekitar **$12–22** bila SL kena, dan **sampai $26** bila harga open menjauh dari SL sebesar batas gap. 1% dari $1.000 hanya **$10**. Setup baru pasti muat bila ATR M15 di bawah sekitar $4,9. Modal minimumnya sekitar $1.210–2.630 pada risiko 1%, dan dua kalinya pada 0,5% ([§5](#5-lot-minimum-dan-modal)).
2. **Ide ini dihidupkan lagi tanpa sumber, atas keputusan owner 29 Des 2026.** Ide serupa pernah menjadi "H2" di [rencana lama](../riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#24-h2--dicoret) dan dicoret 25 Des, karena tidak ditemukan penelitian yang menunjukkan gerak emas yang tertunda. Alasan pencoretan itu masih berlaku. Yang berubah hanya keputusan owner, dan keputusan itu menggantikan tiga catatan lama ([§3.3](#33-yang-sudah-diketahui-sebelum-run)).
3. **Ini menambah satu percobaan di data yang sudah dipakai.** 2010–2019 sudah dipakai H1, yang gagal. Makin banyak ide dicoba di data yang sama, makin besar peluang ada yang lolos karena kebetulan ([§3](#3-data)).
4. **Peluang lolosnya kecil.** Dalam simulasi acak dengan SL $6, arah 3 jam sesudah entry harus benar sekitar 64% dari waktu, padahal menebak acak memberi 50% ([§4.3](#43-seberapa-kuat-idenya-harus-bekerja)).

**Keputusan terakhir owner, 29 Des 2026:** H3 dibuka lagi, dengan menyadari poin 1 sampai 3 di atas, dan D2–D5 dijawab sesuai usulan. Penyusun menyarankan tahan. Owner lalu mengunci dokumen ini, dan sesudah itu kodenya pada [`e81f9fb`](https://github.com/2013tib-droid/Xauusd/pull/235#issuecomment-8182093427). Belum ada izin unduhan DFII10 atau run. Rinciannya ada di [§8](#8-keputusan-owner).

**Soal nama.** "H2" di rencana lama adalah asal ide ini. "H2" di [#232](../riset_h2_tren_20261229/RENCANA_RISET_H2.md) adalah tren bulanan, dan DITAHAN owner. "H3" di rencana lama adalah pembalikan gerak Asia, yang tetap dicoret. Di dokumen ini, **H3 hanya berarti ide imbal hasil riil**. Rencana lama dan #232 tidak diubah.

## Isi singkat

- **H3-A:** imbal hasil riil 10 tahun AS (DFII10) yang terakhir terbit turun minimal 0,02 poin persen → BUY, naik minimal 0,02 → SELL.
- **Jam:** entry 09.00 London, SL 1,5 × ATR M15, target 1,5 kali jarak SL, tutup paling lambat 12.00 London di hari yang sama. Tidak ada posisi yang direncanakan menginap.
- **H3-B:** satu-satunya varian, memakai perubahan 5 angka terbit. Hanya dijalankan bila H3-A lolos penemuan.
- **Kriteria:** sama dengan rencana lama, ditambah dua syarat di penemuan. Kedua syarat itu hampir tidak mengubah peluang lolos ([§4.1](#41-kriteria)). Paling banyak 4 run.

## 1. Hipotesis dan dasarnya

**Hipotesis.** Sesudah imbal hasil riil AS berubah, harga emas masih bergerak ke arah sebaliknya di sesi London berikutnya, cukup besar untuk menutup biaya broker ritel.

**Alasan ekonomis (dugaan).** Emas tidak memberi bunga, jadi biaya memegangnya naik bila imbal hasil riil naik. H3 menduga sebagian investor baru menyesuaikan posisi satu sampai dua hari kemudian.

| Yang diketahui | Akibatnya untuk H3 |
|---|---|
| Hubungan terbalik emas dan imbal hasil riil [terdokumentasi](https://www.pimco.com/gbl/en/resources/education/understanding-gold-prices) | Itu hubungan **di waktu yang sama**. Tidak menunjukkan ada sisa gerak yang bisa diperdagangkan sesudahnya. |
| **Tidak ditemukan sumber untuk gerak yang tertunda.** Pencarian singkat 29 Des juga tidak menemukannya. | H3 adalah dugaan. Pasar emas buka hampir 24 jam, jadi kemungkinan besar harga sudah menyesuaikan sebelum entry. |
| Ada laporan bahwa hubungannya [melemah sejak 2022](https://www.rbcwealthmanagement.com/en-us/insights/golds-regime-change) | Lolos di 2010–2019 pun belum tentu berlaku di validasi dan holdout. |

**Kenapa turun → BUY.** Arah ini mengikuti alasan ekonomis di atas dan sama dengan aturan lama di `735cfc7`. Arah sebaliknya tidak dijalankan, juga sebagai pembanding.

**Batas pembacaan.** Sumber di dokumen ini hanya dibaca dari ringkasan hasil pencarian, bukan naskah lengkapnya.

## 2. Aturan

Aturan dasarnya diambil dari [H2 lama di `735cfc7`](https://github.com/2013tib-droid/Xauusd/blob/735cfc79e6012f8adeb18450c792b2d47f2b9c7a/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md), yang ditulis sebelum data 2010–2019 dibuka. Jadi ambang, jam, SL dan TP tidak dipilih sesudah melihat hasil H1. Yang berubah hanya sumber data, waktu terbit ([§2.2](#22-mencegah-kebocoran-waktu)), rincian keadaan khusus, dan varian H3-B.

### 2.1 Sinyal

| Hal | Aturan |
|---|---|
| Data | DFII10 dari FRED: imbal hasil riil 10 tahun AS, harian, dalam persen dengan dua desimal |
| Satuan hitung | Angka diubah ke basis poin bulat (0,01 poin persen = 1) sebelum dibandingkan |
| Tanggal D | Tanggal pengamatan terbaru yang **sudah boleh dipakai** menurut §2.2 |
| **H3-A** | Δ = angka D − angka pengamatan tepat sebelumnya. Syarat: \|Δ\| ≥ 2 basis poin. |
| **H3-B** | Δ = angka D − angka lima pengamatan sebelumnya. Syarat: \|Δ\| ≥ 5 basis poin. |
| Arah | **Δ negatif (turun) → BUY. Δ positif (naik) → SELL.** |
| **Angka pembanding** | Semua angka yang dipakai di Δ, bukan hanya D, harus sudah boleh dipakai pada saat entry menurut §2.2. H3-B juga mensyaratkan itu untuk keempat pengamatan di antaranya. Bila ada satu yang belum, atau versinya tidak diketahui, tidak ada trade. Angka itu tidak diganti pengamatan lain. |
| **Umur D** | Paling banyak 6 hari kalender sebelum hari entry. Lebih tua dari itu, tidak ada trade. |
| Angka kosong di FRED | Bukan pengamatan. Tidak diisi dan tidak dihitung nol. |
| Pengamatan terlalu berjauhan | Tidak ada trade bila jaraknya lebih dari 5 hari kalender (H3-A) atau 12 hari kalender (H3-B) |
| Satu angka, satu kesempatan | Angka D hanya boleh dipakai di 09.00 London pertama (Senin–Jumat) sesudah boleh dipakai. Bila hari itu dilewati karena sebab apa pun, angkanya hangus. |
| Dua angka baru sekaligus | Dipakai yang terbaru saja |
| Bias §4 | Trade hanya bila bias H4 dan H1 **sama dan tidak netral** (EMA 50, batas candle UTC), dibaca dari `htf_bias` engine **di bar 08.45**. Candle H1 atau H4 yang tutup tepat 09.00 London belum dipakai. Arah bias tidak harus sama dengan arah trade. Aturan ini sama dengan rencana lama. |

**Kenapa 5 basis poin untuk H3-B.** Bila perubahan harian saling bebas, simpangan 5 hari adalah √5 kali simpangan harian: 2 × √5 = 4,5, dibulatkan ke atas menjadi 5. **Alasan variannya:** bila investor menyesuaikan posisi perlahan, perubahan beberapa hari seharusnya lebih berisi daripada perubahan satu hari.

### 2.2 Mencegah kebocoran waktu

**Tanggal di FRED adalah tanggal pengamatan, bukan tanggal terbit.** Memasangkan angka tanggal D dengan harga tanggal D adalah kebocoran.

| Waktu | Kejadian |
|---|---|
| Hari D, sekitar 15.30 New York | [Harga acuan diambil](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology) |
| Hari D, sore atau malam New York | US Treasury menerbitkan angkanya. Rencana lama mencatat "biasanya sebelum 18.00". |
| Hari kerja berikutnya (D+1), 16.15 New York | Fed menerbitkan H.15, sumber DFII10. [Pengumuman Fed](https://www.federalreserve.gov/feeds/h15.html) mendukung bahwa isinya sampai hari kerja sebelumnya: angka 17 Sep 2018 seharusnya ada di H.15 yang terbit 18 Sep. Jam 16.15 tertulis sejak 11 Okt 2016. |
| **D+1, 18.00 New York** | **Paling cepat boleh dipakai H3** (23.00 London, atau 22.00 saat DST AS dan Inggris berbeda) |
| Hari Senin–Jumat berikutnya, 09.00 London | Entry, sekitar 10 jam sesudahnya |

Contoh minggu biasa: angka Senin terbit di H.15 Selasa sore dan dipakai Rabu pagi London. Angka Jumat dipakai Selasa berikutnya.

Tautan pengumuman Fed di atas memuat beberapa angka koreksi suku bunga lama. Angka itu tidak dipakai di sini.

**Aturan yang mengikat:**

1. Setiap angka boleh dipakai mulai **yang lebih lambat** dari dua waktu ini: 18.00 New York di hari terbit H.15 pertama sesudah tanggalnya, atau 18.00 New York di tanggal angka itu pertama kali muncul di [ALFRED](https://alfred.stlouisfed.org/help) (arsip versi data FRED).
2. Hari terbit dihitung dari kalender libur federal AS. Itu saja tidak cukup, karena H.15 juga pernah tidak terbit saat [kantor Fed tutup mendadak](https://www.federalreserve.gov/feeds/h15.html), misalnya 8–9 Feb 2010 dan 10 Des 2013. Tanggal ALFRED menangkap kasus itu.
3. **Revisi:** yang dipakai selalu **angka pertama yang tidak kosong** menurut ALFRED, dengan tanggal munculnya angka itu. Revisi sesudahnya diabaikan, walaupun sudah terbit saat entry.
4. **Versi tidak diketahui:** bila ALFRED tidak punya versi pertama sebuah tanggal, angkanya **tidak pernah dipakai**, baik sebagai D maupun pembanding. Ini termasuk semua tanggal yang sudah ada di versi tertua arsip, karena waktu munculnya tidak terlihat. Angka FRED sekarang tidak menjadi pengganti.
5. **Syarat ketersediaan:** berhenti dan lapor **sebelum berkas harga dibuka** bila tanggal yang versinya tidak diketahui **ditambah** tanggal yang muncul di ALFRED sesudah hari terbit menurut jadwal melebihi 10% dari tanggal pengamatan di satu tahap. Yang dilaporkan hanya jumlah per tahun, bukan angka atau arahnya. Akibatnya ada di [§7](#7-aturan-berhenti).

**Kenapa ALFRED wajib.** Jadwal saja terbukti bisa salah. Angka Treasury 17 Sep 2018, 1 Agu 2023 dan 12 Sep 2023 [tertinggal dari H.15 yang seharusnya memuatnya](https://www.federalreserve.gov/feeds/h15.html), dan dua yang terakhir ada di periode validasi.

**Yang sudah dan belum terbukti tentang 2010–2019.** Pengumuman Fed sebelum 2016 menyebut *daily update* di samping rilis mingguan, jadi H.15 bukan hanya mingguan. Sesi peninjau lalu memeriksa daftar tanggal versi DFII10 di ALFRED atas izin D5, hanya untuk 2010–2019 dan tanpa angkanya. Penyusun mencatat hasilnya dari laporan peninjau dan tidak memeriksanya sendiri:

| Hal | Hasil |
|---|---|
| Tanggal versi | 2.449, dari 4 Jan 2010 sampai 31 Des 2019, 242–248 per tahun. **Terbitnya harian, bukan mingguan.** |
| Hari pengamatan yang punya versi tepat di hari jadwal | 2.441 dari 2.497. Jumlah harinya diperkirakan dari kalender (hari kerja tanpa libur federal dan Jumat Agung), bukan dari daftar pengamatan DFII10. |
| Yang tidak | 56 (**sekitar 2,2%**), semuanya menyusul dalam 1–5 hari. Batasnya 10%. |
| Celah terpanjang | 6 hari: 6–12 Sep 2011 dan 21–27 Jan 2016 |

**Batasnya:** daftar itu tidak menunjukkan angka tanggal mana yang muncul di tiap versi, dan tidak memuat jam. Jadi 2,2% hanya perkiraan, dan angka sebenarnya bisa lebih tinggi atau lebih rendah. Butir 5 tetap harus dihitung per tanggal saat datanya diunduh dengan izin tersendiri.

**Akibat sumber ini: sinyalnya lebih tua.** US Treasury menerbitkan angka yang sama sehari lebih cepat, dan aturan lama memakainya. Owner menyebut DFII10, jadi H3 memakai jadwal FRED yang lebih aman. Harganya, gerak yang dicari punya satu hari lagi untuk habis sebelum entry. **Owner memilih jadwal FRED/H.15 di D2** ([§8](#8-keputusan-owner)). Versi Treasury tidak boleh diuji.

**Perubahan metode.** Treasury [mengganti cara menghitung kurvanya pada 6 Des 2021](https://home.treasury.gov/policy-issues/financing-the-government/yield-curve-methodology-change-information-sheet). Itu jatuh di luar ketiga tahap, jadi tidak ada Δ yang melintasinya. Metode penemuan tetap berbeda dari validasi dan holdout.

### 2.3 Entry, SL dan exit

| Hal | Aturan |
|---|---|
| Bar | M15, OHLC bid. "Bar 08.45" dibuka pukul 08.45 dan tutup 09.00. Jam London mengikuti DST. |
| Hari | Senin–Jumat, kecuali hari yang dilewati di bawah |
| Bar sinyal | Bar **08.45 London**. ATR(14) M15 diambil dari bar ini. |
| Entry | Open bar **09.00 London** (15.00 WIB musim panas, 16.00 WIB musim dingin). Paling banyak satu per hari. |
| Batas gap | Dilewati bila \|open bar 09.00 − close bar 08.45\| > 0,3 × ATR |
| **SL** | Close bar 08.45 ∓ **1,5 × ATR**, dipasang bersamaan dengan entry. Hanya boleh bergerak ke arah profit. |
| TP | 1,5 × jarak SL dari harga entry sebenarnya, dengan rumus `plan_entry` di engine |
| Manajemen posisi | Partial 50% di 1R bila lot cukup, lalu SL ke breakeven sesudah bar itu tutup. Trailing baru mulai di 2R, jadi tidak pernah aktif. |
| **Exit paling lambat** | Open bar **12.00 London** (12 bar atau 3 jam), dihitung dari jam, bukan jumlah bar |
| Posisi | Maksimal satu. Tidak ada tambah posisi, entry ulang, grid atau martingale. |
| Batas rugi | 2R per hari, 4R per minggu, risiko dipotong setengah saat DD 10% sampai equity kembali ke puncak lama |
| Pemanasan | 30 hari kalender pertama tiap tahap tanpa trade |

**Hari yang dilewati:** libur bank Inggris, libur dan tutup lebih awal bursa AS, 24 dan 31 Des, dan hari ketika jendela blackout §7 menyentuh 09.00–12.00 London, termasuk tepat di batasnya. Jendelanya 15 menit sebelum dan sesudah, atau 30 dan 60 menit untuk FOMC. Pidato atau kesaksian Ketua Fed yang jamnya tidak tercatat membuat seluruh harinya dilewati. Acara mendadak diperlakukan sama dengan rencana lama.

**Bila datanya tidak biasa:**

| Keadaan | Aturan |
|---|---|
| Bar 08.45 atau 09.00 London tidak ada | Tidak ada trade. Entry tidak pindah ke bar lain. |
| SL sudah terlewati di open entry | Tidak ada trade |
| Setup di bawah 0,01 lot | Dilewati dan dihitung |
| Bar lain hilang saat posisi terbuka | Posisi tetap terbuka dengan SL dan TP yang sama, diperiksa lagi di bar berikutnya yang ada |
| Bar 12.00 London tidak ada | Ditutup di open bar pertama sesudahnya, ditandai `tutup_terlambat`, dan swap dibebankan bila melewati pergantian hari broker. Posisi ini bisa masuk ke jendela berita §7. Jumlahnya dilaporkan, termasuk yang terkena berita. |
| Data tahap habis | Ditutup di close bar terakhir |
| Nilai tepat di ambang | Diterima: Δ tepat 2 atau 5 basis poin, dan gap tepat 0,3 × ATR |

**Urutan exit di setiap bar** sama dengan engine sekarang dan rencana lama §2.1: SL di open, partial di open, TP di open, jam tutup di open, lalu di dalam bar SL, partial, TP. **SL menang** bila SL dan TP tersentuh di bar yang sama.

### 2.4 Hubungan dengan TRADING_PLAN

| Pasal | H3 |
|---|---|
| §2 jam, §3.4 batas rugi, §5 RR 1,5 dan entry di candle tertutup, §8 minimum 200 trade | Dipatuhi |
| §7 blackout | Dipatuhi, kecuali posisi `tutup_terlambat` yang terbawa ke jendela berita karena bar 12.00 London hilang |
| §4 bias | Dipatuhi dengan tafsiran rencana lama: H4 dan H1 harus searah dan tidak netral |
| §3.5 manajemen posisi | Dipatuhi, dengan breakeven seperti di engine |
| §0 dan §5: hanya strategi A, B dan C yang aktif | H3 bukan salah satunya, dan tidak menjadi strategi aktif karena riset ini |

H3 **tidak merencanakan** posisi yang melewati berita, jadi tidak butuh pengecualian luas seperti K1 di #232, dan K1 tidak berlaku untuk H3. Satu-satunya sisa adalah kasus `tutup_terlambat` di tabel, yang dimintakan persetujuan di D4. Pengecualian feature freeze 25 Des hanya mencakup rencana lama, jadi menulis kode H3 butuh izin owner tersendiri.

### 2.5 Ukuran posisi dan biaya

- **Risiko 0,5% per trade dengan akun hitungan $10.000,** sama dengan H1. Lot dibulatkan ke bawah, dan setup di bawah 0,01 lot dilewati. Owner tidak diminta menyetor.
- **1R** = jarak SL dari harga entry sebenarnya + komisi + slippage keluar, sama dengan engine. Perkiraan swap di 1R adalah nol malam, karena jendela 09.00–12.00 London tidak melewati pergantian hari broker.

| Biaya | `base` | `biaya_stress` |
|---|---|---|
| Spread, **penemuan** (USD per oz) | 0,25 | 0,375 |
| Spread, **validasi dan holdout** | **0,55** | **0,825** |
| Komisi per lot pulang-pergi | 7,0 | 10,5 |
| Slippage per oz, masuk dan keluar | 0 | 0,10 |
| **Swap per lot per malam, BUY dan SELL** | **−$74,84** | **−$112,26** |

**Swap XM GOLD dari ekspor owner:**

| Tanggal | BUY | SELL | Sumber |
|---|---|---|---|
| 11 Des 2026 | −74,75 | +16,53 | [Ekspor](../../configs/smallcap_profiles/xm_standard_gold.export_20261211.json) |
| 14 Des 2026 | −74,84 | +17,79 | [Probe laptop](../XAUUSD_NATIVE_ACCELERATION_VPS_TRANSITION_20261214.md) |

- Yang dipakai adalah debit terbesar dari kedua ekspor, untuk **kedua arah**. Kredit SELL tidak pernah dihitung sebagai untung. Stress memakai 1,5 kalinya. Rabu dihitung tiga malam. Pergantian hari broker adalah 17.00 New York. Engine memakai jam UTC tetap; dengan 21.00 UTC, pergantian di musim dingin dihitung satu jam lebih awal, sehingga swap tidak pernah kurang dibebankan.
- **Swap yang direncanakan nol,** karena posisi ditutup di hari yang sama. Swap hanya muncul bila bar tutup hilang dan posisi terbawa ke hari berikutnya. Untuk 1 oz itu $0,75 per malam di `base` dan $1,12 di `biaya_stress`.
- Untuk 2010–2019 angka ini terlalu mahal, karena bunga dan harga emas waktu itu lebih rendah. Ini berbeda dari model swap #232, yang mengikuti suku bunga karena posisinya menginap sebulan. Di H3 pengaruhnya hampir nol, jadi dipakai cara yang lebih sederhana dan lebih mahal.
- **Kenapa spread validasi dan holdout lebih besar.** Kedua ekspor XM mencatat spread **$0,55**, lebih besar daripada `biaya_stress` rencana lama. Itu dua titik waktu sekitar 14.30 UTC (yang 14 Des sebenarnya 0,55–0,56), bukan rata-rata dan **bukan jam entry H3**. Penemuan memakai angka lama supaya sebanding dengan H1. Terhadap harga, $0,25 pada emas $1.300 (asumsi #232) sudah lebih mahal daripada $0,55 pada $3.700.
- Komisi dan slippage XM belum diketahui (B17), dan angka di atas tetap asumsi.

## 3. Data

| Tahap | Periode (UTC) | Status |
|---|---|---|
| Penemuan | 2010-01-01 s.d. sebelum 2020-01-01 | Harga sudah dibuka oleh H1. DFII10 belum pernah dibuka di proyek ini. |
| Tidak dipakai | 2020–2022 | Tidak pernah, juga untuk pemanasan |
| Validasi | 2023-01-01 s.d. sebelum 2025-01-01 | **Terkunci** sampai satu calon lolos penemuan |
| Holdout | 2025-01-01 s.d. sebelum 2026-12-01 | **Terkunci** sampai calon itu lolos validasi, sekali saja |

DFII10 mengikuti kunci yang sama. Berkasnya diunduh **per tahap dengan batas tanggal**, supaya angka 2020 ke atas tidak ikut terbuka saat penemuan.

### 3.1 Bolehkah 2010–2019 dipakai lagi?

**Boleh sebagai penyaring, bukan sebagai bukti baru.** Hasil H1 berasal dari pembalikan sesudah lelang London sore. Itu tidak memberi tahu apakah arah imbal hasil bekerja di pagi London. Syaratnya:

1. Berkas harga yang sama persis: SHA-256 `81d3ece636afeff2a0a1a1b7184636b68dca0d21facedda90eb185f6062775ef`. Pengecualian 36 bar ditulis lagi di laporan.
2. Syarat tambahan di [§4.1](#41-kriteria): **t ≥ 3,0**, dan kedua paruh periode harus untung. **Keduanya hampir tidak menambah keketatan.** Pengaman yang sebenarnya adalah expectancy > 0,15R pada lebih dari 1.000 trade.
3. H3-A dicatat sebagai percobaan ke-2 di data ini, sesudah H1. H3-B, bila dijalankan, ke-3.
4. Tidak ada parameter yang diubah karena sesuatu yang terlihat di periode ini, termasuk dari hasil H1.
5. Sesudah H3, periode ini ditutup untuk ide baru. Pengecualian yang mungkin hanya H2 di #232 ([§3.2](#32-supaya-tidak-bentrok-dengan-232)).

**Periode lain yang dipertimbangkan: 2003–2009.** Data itu belum pernah dipakai, tetapi tidak diusulkan:

- Harga emas waktu itu jauh lebih rendah, jadi biaya tetap dalam dolar memakan porsi jauh lebih besar dari SL yang lebih sempit. H3 kemungkinan gagal karena biaya, bukan karena idenya.
- Ketersediaannya di Dukascopy belum terbukti, dan kalender U3 baru mulai 2010.

### 3.2 Supaya tidak bentrok dengan #232

#232 menulis bahwa H2 adalah **pemakaian terakhir** 2010–2019. Itu disusun sebelum ada H3. H2 ditahan, belum dikunci, dan belum memakai data. Aturan berikut disetujui owner di D3:

| Keadaan | Aturan |
|---|---|
| H3-A dijalankan lebih dulu | H2, bila suatu saat dibuka lagi, bukan lagi percobaan ke-2. Dokumennya harus disesuaikan dan direview ulang, dengan syarat t minimal sama dengan H3 (3,0, bukan 2,0). |
| H2 ternyata dijalankan lebih dulu | Aturan #232 berlaku: 2010–2019 habis, dan **H3 tidak dijalankan** |
| Salah satu membuka validasi | Rencana yang lain tidak boleh menganggap 2023–2024 masih bersih. Memakainya lagi butuh keputusan owner dan ambang lebih ketat. |
| Salah satu membuka holdout | **Holdout habis untuk semua rencana.** |
| H3 gagal di penemuan | Validasi dan holdout tetap terkunci dan tidak tersentuh |
| Pemanasan Des 2021–Des 2022 (K3 di #232) | Hanya untuk H2. H3 tidak memakainya. |

Tidak boleh ada run H2 dan H3 yang berjalan bersamaan. Mengubah #232 butuh PR dan persetujuan owner sendiri (D3).

### 3.3 Yang sudah diketahui sebelum run

- **Hasil H1** di 2010–2019 sudah terlihat, termasuk ruginya di tiap tahun. Aturan H3-A sudah tertulis di `735cfc7` sebelum itu.
- **Catatan lama yang digantikan keputusan owner 29 Des:**
  - Rencana lama §2.5 menulis H2 dan H3 lama "tidak bisa dihidupkan lagi di rencana ini, termasuk bila H1 gagal". H3 karena itu memakai dokumen baru.
  - Dokumen H2 di #232 menulis "ide lama itu tidak dihidupkan lagi".
  - [Daftar ide cadangan](../riset_strategi_baru_20261225/IDE_CADANGAN.md) dikunci owner **kosong** sebelum run H1. Jadi H3 bukan cadangan yang direncanakan, melainkan ide yang dipilih **sesudah** H1 gagal. Calon nomor 12 di sana gugur dengan standar yang tidak dipenuhi H3.
- **Dokumen repo yang menyebut imbal hasil riil:** `docs/BRIEFING.md`, `docs/MACRO_FED_WARSH.md` dan `news/2026-12-07-gold.md`. Isinya tidak dibuka untuk rencana ini, supaya angkanya tidak terlihat. Dua yang terakhir membahas 2026. Brief 7 Des ada sesudah batas holdout, tetapi isinya mungkin menyinggung bulan-bulan di dalam holdout. Tidak ada yang dipakai untuk memilih aturan.
- **Garis besar sejarahnya diketahui umum:** imbal hasil riil naik dan emas jatuh pada 2013, keduanya sering berlawanan arah pada 2010-an, dan emas naik kuat pada 2024–2026. H3 hanya bisa untung dari sisa gerak sesudah entry, tetapi pengetahuan ini berarti pilihannya tidak sepenuhnya buta.
- Karena itu holdout hanya konfirmasi. Uji yang benar-benar baru tetap forward test demo.

### 3.4 Data yang diperlukan

Tiap baris butuh izin owner sendiri. Belum ada yang diunduh.

| Data | Kapan |
|---|---|
| **Daftar tanggal** versi DFII10 2010–2019 di ALFRED, tanpa angkanya (D5) | **Sudah diperiksa 29 Des** (§2.2) |
| DFII10 2010–2019, dengan tanggal terbit dan angka pertama dari ALFRED | Sesudah kode dikunci |
| Libur federal AS 2010–2026 (bukan data harga) | Sebelum kode dikunci |
| GOLD M15 XM 2023–2024 dan DFII10 2023–2024 | Hanya bila lolos penemuan |
| GOLD M15 XM 2025–Nov 2026 dan DFII10 periode itu | Hanya bila lolos validasi |

**Syarat sebelum validasi,** terbawa dari rencana lama dan #232: owner memutuskan zona waktu berkas XM (B18-2023 dan B18-M15 masih PENDING), dan pembukaan 2023–2024 dicatat di Phase 04.

### 3.5 Perkiraan jumlah trade

Hari yang tersisa dihitung dari kalender U3 di repo, tanpa data harga. Hari berbias searah diasumsikan 74%, yaitu yang tercatat di [run H1](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8142114364) (1.167 dari 1.576 hari, di jam lain). Sekitar 9–10 hari per tahun tidak punya angka baru. Simpangan harian DFII10 diasumsikan 4–5,5 basis poin.

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Senin–Jumat sesudah pemanasan | 2.587 | 501 | 477 |
| Dilewati menurut kalender U3 | 204 | 33 | 29 |
| Sisa | 2.383 | 468 | 448 |
| **Perkiraan trade H3-A** | **± 1.200–1.330** | **± 235–260** | **± 225–250** |
| **Perkiraan trade H3-B** | ± 1.040–1.210 | ± 205–235 | **± 195–225** |

**Cadangannya tipis,** terutama di holdout, dan H3-B bisa jatuh di bawah 200. Angka ini belum dikurangi batas gap, bar hilang, lot minimum dan angka DFII10 yang tidak boleh dipakai. Tahap yang menghasilkan kurang dari 200 trade gagal, dan ambangnya tidak diturunkan.

## 4. Kriteria lolos dan batas percobaan

### 4.1 Kriteria

Semua harus terpenuhi, di `base` **dan** `biaya_stress`, dari angka yang belum dibulatkan:

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Profit factor | ≥ 1,3 | ≥ 1,3 | ≥ 1,3 |
| Max drawdown | ≤ 15% | ≤ 15% | ≤ 15% |
| Expectancy | > 0,15R | > 0,15R | > 0,15R |
| Jumlah trade | ≥ 200 | ≥ 200 | ≥ 200 |
| **t** = rata-rata R ÷ (simpangan baku sampel R, pembagi n − 1, ÷ √jumlah trade) | **≥ 3,0** | dilaporkan | dilaporkan |
| **Expectancy 2010–2014 dan 2015–2019, masing-masing,** menurut waktu entry (UTC) | **> 0R** | — | — |

Empat baris pertama sama dengan rencana lama. Rencana lama menilai dari `biaya_stress` saja. Di sini `base` juga wajib lolos.

**Kenapa t ≥ 3,0.** [Harvey, Liu dan Zhu (2016)](https://econpapers.repec.org/RePEc:oup:rfinst:v:29:y:2016:i:1:p:5-68.) menyarankan batas 3,0 untuk temuan baru, karena terlalu banyak ide diuji di data yang sama. Itu cocok untuk ide tanpa sumber.

**Kedua syarat tambahan hampir tidak berpengaruh.** Pada sekitar 1.300 trade, syarat expectancy > 0,15R sendiri sudah setara t di atas 5. Dalam simulasi penyusun dan [peninjau](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8177514637), peluang lolos penemuan sama persis dengan dan tanpa kedua syarat itu. Syarat t baru menentukan bila jumlah trade di bawah sekitar 400, dan syarat dua paruh hanya menangkap keunggulan yang berubah antarperiode. Keduanya dipertahankan untuk itu saja, dan **bukan alasan kuat** untuk memakai ulang 2010–2019.

**Pembanding "selalu BUY".** Harinya hanya hari yang punya sinyal H3. Jam, jarak SL dan biaya sama, tetapi arahnya selalu BUY. Dijalankan di dalam run yang sama, dan tidak pernah bisa dipilih. Di validasi dan holdout, hasil yang memenuhi semua kriteria tetap berstatus **LOLOS LEMAH** kecuali expectancy-nya minimal 0,05R di atas pembanding di `biaya_stress`. LOLOS LEMAH berarti H3 berhenti. Aturan ini sama dengan #232.

### 4.2 Batas percobaan

| Langkah | Run | Bila lolos | Bila gagal |
|---|---|---|---|
| 1 | H3-A, penemuan | Langkah 2 | **H3 berhenti.** H3-B tidak dijalankan. |
| 2 | H3-B, penemuan | Pilih satu | H3-A yang maju |
| 3 | Calon terpilih, validasi | Langkah 4 | **H3 berhenti,** juga bila LOLOS LEMAH |
| 4 | Calon terpilih, holdout | Usul demo | **H3 berhenti,** juga bila LOLOS LEMAH |

- **Memilih:** H3-A maju, kecuali expectancy H3-B lebih tinggi minimal 0,05R **dan** max drawdown-nya tidak lebih besar, dari `biaya_stress`. Yang tidak terpilih ditutup dan bukan cadangan.
- **Satu run per strategi per tahap: paling banyak 4 run** (2 penemuan, 1 validasi, 1 holdout). Satu run mencakup kedua skenario biaya dan pembandingnya.
- **Batas mutlak termasuk ulangan karena bug: 7 run** (4 penemuan, 2 validasi, 1 holdout). Yang dihitung adalah run yang angkanya terlihat.
- Hasil per tahun, BUY dan SELL terpisah, dan jumlah setup terlewat dilaporkan sebagai keterangan. Bagian yang kebetulan bagus tidak boleh dijadikan strategi.

**Run rusak dan ulangan.** Yang menentukan adalah apakah angka hasil **sudah terlihat** oleh siapa pun. Angka hasil berarti semua keluaran kinerja, termasuk jumlah dan daftar trade. Bila ragu, dianggap sudah terlihat. Bila dua baris berlaku, yang lebih ketat dipakai.

| Keadaan | Yang boleh dilakukan |
|---|---|
| Berhenti **sebelum** ada angka yang terlihat | Diulang satu kali dengan SHA yang sama, dan dicatat. Bila berhenti lagi, butuh izin tertulis baru. |
| Angka penemuan atau validasi **sudah** terlihat | Tidak diulang, kecuali IQA dari sesi lain membuktikan kode atau data tidak sesuai aturan yang dikunci. Butuh izin tertulis baru, dicatat sebagai percobaan tambahan, paling banyak satu kali per run. Validasi hanya bila bug itu tidak menyentuh penemuan dan holdout belum dibuka. |
| Angka holdout **sudah** terlihat | **Tidak pernah diulang.** Bila ada bug, hasilnya tidak sah dan H3 tidak lolos. |
| Bug di tahap sebelumnya ditemukan sesudah tahap berikutnya dibuka | Tidak diulang. Hasilnya tidak sah dan H3 ditutup. |
| Bug H3-A ditemukan sesudah H3-B jalan, sebelum validasi | Hasil keduanya tidak sah. Dimulai lagi dari H3-A dengan izin baru, hanya bila keduanya belum pernah diulang. |
| Jatah ulangan habis, lalu ada bug lagi | Hasilnya tidak sah dan H3 berhenti |

Satu tahap dianggap dibuka sejak run pertamanya dimulai. **Angka DFII10 yang salah tanggal adalah bug** menurut tabel ini.

### 4.3 Seberapa kuat idenya harus bekerja

Simulasi acak **tanpa data harga dan tanpa data imbal hasil**, dengan aturan exit §2.3 dan `biaya_stress` penemuan. SL $3–6 dipakai untuk 2010–2019 seperti tabel biaya rencana lama. SL $15 kira-kira keadaan sekarang.

| Arah benar, 3 jam sesudah entry | Expectancy, SL $3 | Expectancy, SL $6 | Expectancy, SL $15 | Lolos penemuan, SL $6 |
|---|---|---|---|---|
| 50% (tanpa keunggulan) | −0,17R | −0,10R | −0,03R | < 0,1% |
| ± 55% | −0,09R | 0,00R | +0,06R | < 0,1% |
| ± 59% | 0,00R | +0,07R | +0,13R | < 0,1% |
| ± 64% | +0,08R | +0,17R | +0,22R | ± 60–77% |
| ± 67% | +0,16R | +0,25R | +0,30R | > 99% |

Expectancy adalah hasil simulasi penyusun. Simulasi peninjau memberi angka yang mirip, dengan selisih sampai 0,03R. Rentang 60–77% berasal dari kedua simulasi, jadi peluangnya peka terhadap cara menghitung. Kolom SL $15 memakai spread 0,375. Dengan 0,825 seperti di validasi dan holdout, expectancy-nya turun sekitar 0,02–0,03R.

**Artinya:** arah harus benar sekitar 64% dari waktu pada SL $6, atau 67% pada SL $3. Itu tuntutan yang sangat tinggi untuk informasi yang sudah berumur sehari lebih. **Gagal adalah hasil yang paling mungkin.**

**Lolos palsu.** Untuk strategi yang tepat 0R sesudah biaya, peluangnya di bawah 0,1% di penemuan dan sekitar 0,7–0,9% di validasi dan 0,8–1,1% di holdout, dengan jumlah trade di §3.5.

**Asumsi:** gerak acak dengan volatilitas tetap dan ekor normal, 20 langkah per bar, trade saling bebas, 1.425, 280 dan 268 trade, biaya sisi BUY, 20.000 trade per baris. Syarat biaya `base`, pembanding, batas gap dan pembulatan lot tidak disimulasikan. Pasar nyata lebih liar, jadi peluang aslinya bisa berbeda. Skripnya tidak disimpan di repo, karena tugas ini hanya mengizinkan dokumen.

## 5. Lot minimum dan modal

XM Standard: minimum 0,01 lot = 1 oz. Pada akun $1.000 dengan risiko 1%, rugi penuh per trade paling besar $10. Dihitung dari ATR yang tertulis di TRADING_PLAN §3.2, tanpa membuka data harga, dengan spread XM $0,55:

| ATR M15 | SL 1,5 × ATR | Rugi 1 oz, `base` | `biaya_stress` | **Terbesar, dengan gap 0,3 × ATR** | Risiko di akun $1.000 | Muat di 1%? |
|---|---|---|---|---|---|---|
| $4,9 | $7,35 | $7,42–7,97 | $7,65–8,48 | $9,95 | 0,7–1,0% | Ya |
| $6 | $9,00 | $9,07–9,62 | $9,31–10,13 | $11,93 | 0,9–1,2% | **Tidak selalu** |
| **$8** | $12,00 | $12,07–12,62 | $12,31–13,13 | **$15,53** | **1,2–1,6%** | **Tidak** |
| $10 | $15,00 | $15,07–15,62 | $15,31–16,13 | $19,13 | 1,5–1,9% | **Tidak** |
| **$14** | $21,00 | $21,07–21,62 | $21,31–22,13 | **$26,33** | **2,1–2,6%** | **Tidak** |

- Kolom `base` dan `biaya_stress` menganggap open 09.00 sama dengan close 08.45. Rentangnya SELL sampai BUY: pada BUY, spread ikut menambah jarak dari entry ke SL.
- Aturan gap mengizinkan open bergeser sampai 0,3 × ATR. Bila menjauh dari SL, jaraknya menjadi 1,8 × ATR (kolom "Terbesar", BUY di `biaya_stress`). Bila mendekat, ruginya lebih kecil.

**Kesimpulan: tidak muat.** ATR yang **pasti** muat hanya sampai **$4,9**, jauh di bawah kisaran $8–14. Tanpa gap batasnya $5,9–6,6. Hari yang tenang mungkin muat, tetapi seberapa sering belum diketahui. Memilih hari tenang saja akan menjadi strategi lain.

| Modal minimum untuk 1 oz | ATR $8 | ATR $14 |
|---|---|---|
| Risiko 1% | $1.207–1.553 | $2.107–2.633 |
| Risiko 0,5% (dipakai riset ini) | $2.414–3.106 | $4.214–5.266 |
| Risiko 0,25% (live tahap awal, §8) | $4.828–6.212 | $8.428–10.532 |

- **Yang dilarang:** mempersempit SL supaya muat (§3.2), atau tetap masuk dengan risiko di atas 1%.
- Dengan 0,01 lot, partial 50% di 1R tidak bisa dijalankan. Untuk itu modalnya perlu dua kali tabel di atas.
- **Dibanding H2 di #232,** yang butuh SL $110–270, H3 jauh lebih dekat ke modal kecil. Tetap saja, bila lolos, hasilnya **tidak berlaku untuk akun $1.000**.
- Produk minimum 0,1 oz atau lebih kecil akan menyelesaikan ini, tetapi [belum ada yang terbukti untuk owner](../XAUUSD_SMALL_CAPITAL_FEASIBILITY_20261214.md).
- **Kenapa akun hitungan $10.000.** Jarak entry ke SL terbesar yang muat adalah $49,79 pada risiko 0,5%. Saat DD 10%, ekuitasnya $9.000 dan risikonya 0,25%, jadi hanya **$22,29**. Pada ATR $14 sebagian setup akan terlewat saat itu. Dengan akun $1.000, yang teruji adalah lot minimum, bukan idenya.

## 6. Yang perlu diubah atau ditambah di kode

Hanya daftar. Tidak ada yang ditulis sekarang.

1. **Modul riset terpisah untuk H3,** seperti `xauusd/riset_h1/`. H1 dan strategi lama tidak disentuh.
2. **Pemuat DFII10:** membaca tanggal pengamatan, tanggal terbit pertama dan angka pertama, mengubah ke basis poin bulat, menolak tanggal ganda, format salah dan tanggal di luar tahap, serta mencatat SHA-256 dan sumbernya.
3. **Penghitung waktu boleh pakai (§2.2):** jadwal H.15, libur federal AS, DST New York, dan tanggal ALFRED. Pemuat tidak boleh memberi angka sebelum waktunya, dan tidak pernah memberi angka yang versinya tidak diketahui.
4. **Laporan ketersediaan** sebelum harga dibuka: jumlah tanggal, versi tidak diketahui dan angka terlambat per tahun, tanpa mencetak angka atau arahnya.
5. **Sinyal H3-A dan H3-B** dengan aturan satu angka satu kesempatan, dan pembanding "selalu BUY". Kolom `entry_at` dan `exit_at` di engine kemungkinan bisa dipakai.
6. **Kalender:** pemeriksaan blackout untuk jendela 09.00–12.00 London. Jendela H1 sekarang tertulis tetap di `riset_h1/kalender.py`.
7. **Biaya per tahap** (§2.5), termasuk swap. Engine sudah punya swap tetap per malam dengan debit dua arah, jadi cukup diatur dari konfigurasi dengan jam 21.00 UTC (§2.5).
8. **Penjaga tahap** untuk harga dan DFII10, urutan run §4.2, dan catatan percobaan.
9. **Penilai §4.1:** dua skenario, t, dua paruh periode dan LOLOS LEMAH. Ambang di `metrics.py` tidak diubah.
10. **Tes dengan data sintetis:** angka yang terbit sesudah entry harus diabaikan, baik D maupun pembandingnya, versi tertua arsip, angka kosong yang diisi kemudian, umur D, kantor Fed tutup mendadak, revisi tidak mengubah sinyal, libur federal, minggu DST berbeda, angka kosong, angka hangus, bar hilang, dan swap saat `tutup_terlambat`.
11. **Pagar:** modul H3 tidak boleh diimpor oleh briefing (`xauusd.now`), CLI utama (`xauusd.run`), forward test atau web, dengan tes yang gagal bila itu terjadi.
12. **Bila engine bersama ikut berubah:** fixture web dan `parity.mjs` harus tetap hijau, dan hasil H1 tidak boleh berubah.

## 7. Aturan berhenti

| Keadaan | Akibat |
|---|---|
| Owner menolak salah satu keputusan §8 | H3 tidak dijalankan. Tidak ada jatah terpakai. |
| Syarat ketersediaan DFII10 (§2.2 butir 5) tidak terpenuhi | **H3 di dokumen ini tidak dijalankan.** Tidak ada jatah terpakai. Ambang 10% tidak dilonggarkan. Pindah ke Treasury atau sumber lain butuh dokumen baru, review ulang dan keputusan owner. |
| H3-A gagal di penemuan | **H3 berhenti.** H3-B, validasi dan holdout tidak dibuka. |
| Calon gagal atau LOLOS LEMAH di validasi | **H3 berhenti.** Holdout tidak dibuka. |
| Calon gagal atau LOLOS LEMAH di holdout | **H3 berhenti.** Tidak ada data lama yang tersisa untuk ide baru. |
| SHA tidak cocok, `cekdata` JANGAN LANJUT, atau ada data di luar tahap | Berhenti dan lapor sebelum run |

**Sesudah H3 gagal:**

- Tidak ada penyetelan: ambang, lama perubahan, jam, SL, TP, arah, bias, biaya, risiko atau periode.
- Tidak ada varian ketiga, BUY saja, SELL saja, arah dibalik, atau filter penyelamat.
- **Seluruh ide "arah emas dari perubahan imbal hasil AS yang sudah terjadi" ditutup:** riil maupun nominal, tenor, sumber, jeda atau lama tahan apa pun, termasuk versi Treasury di D2 dan data 2003–2009.
- **Tidak boleh dihidupkan lagi seperti kali ini.** Membukanya butuh sumber penelitian tentang gerak yang tertunda **dan** data yang belum pernah dipakai, bukan keputusan owner saja.
- Riset strategi berhenti, 2010–2019 ditutup untuk ide baru, dan H2 tetap ditahan menurut #232.
- Hasil gagal dilaporkan lengkap dan direview seketat hasil lolos.

**Lolos juga bukan izin trading.** Langkah berikutnya hanya usul forward test demo dan perubahan TRADING_PLAN, masing-masing dengan keputusan owner.

## 8. Keputusan owner

**Keadaan sekarang: H3 DITUTUP.** Kata-kata owner di sesi peninjau, 30 Des 2026: "Tutup H3, syarat ketersediaan DFII10 tidak terpenuhi".

- **Dasarnya:** 585 dari 2.500 pengamatan (23,4%) terlambat, dengan batas 10% (§2.2 butir 5). Hitungannya dari dua skrip sesi peninjau, bukan kode terkunci, yang menolak berkasnya karena T5 ([laporan](https://github.com/2013tib-droid/Xauusd/pull/238#issuecomment-8206801204)). [Sesi data mencocokkannya](https://github.com/2013tib-droid/Xauusd/pull/241#issuecomment-8211241278): sama persis.
- **Tidak ada run,** tidak ada data harga yang dibuka, dan tidak ada jatah percobaan yang terpakai. Idenya belum terbukti benar atau salah.
- **Membukanya lagi** butuh dokumen baru, review ulang dan keputusan tertulis owner (§7).

**Keputusan sebelumnya: H3 dikunci.** Kata-kata owner di sesi peninjau, 29 Des 2026: "Kunci H3 pada ace315d" ([catatan](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179991831)).

- **Yang dikunci:** dokumen ini pada commit `ace315d68fc5ddcc2e7b0bc88b16a468dc6e8784`, SHA-256 berkas `42c9c86bdf744ad08df3d7c6ef65c81306b74cd5ddbcd7e92123f969675bac97`.
- Commit sesudahnya hanya mencatat status dan izin. Kode kemudian diizinkan, dan dikunci owner pada [`e81f9fb`](https://github.com/2013tib-droid/Xauusd/pull/235#issuecomment-8182093427). Kode dikunci ulang pada [`da89128`](https://github.com/2013tib-droid/Xauusd/pull/238#issuecomment-8204411218) lalu [`8823c5a`](https://github.com/2013tib-droid/Xauusd/pull/240#issuecomment-8210519557) (#240, tidak masuk `main`) 30 Des, dan DFII10 2010–2019 diunduh dengan izin owner di hari yang sama. Run tidak pernah diizinkan.

**Keputusan sebelumnya: H3 dibuka lagi.** Keputusan owner 29 Des 2026, ditulis di sesi peninjau atas head `cbbe63f`:

> H3 saya buka lagi dari status DITAHAN. Ini menggantikan jawaban D1 "tahan". Saya sadar H3 tidak muat di akun $1.000 dengan 1 oz, tidak punya sumber untuk gerak yang tertunda, dan menjadi percobaan ke-2 di data 2010–2019.
>
> - D2: pakai jadwal terbit FRED/H.15.
> - D3: ya, 2010–2019 dipakai sekali lagi untuk H3 dengan syarat §3.1 dan §3.2. Saya terima bahwa syarat t H2 naik ke 3,0 bila H2 dibuka lagi.
> - D4: ya, risiko 0,5%, akun hitungan $10.000, biaya §2.5, dan posisi tutup_terlambat boleh terbawa ke jendela berita §7 dalam hitungan riset saja, jumlahnya dilaporkan.
> - D5: ya, pemeriksaan daftar tanggal versi DFII10 di ALFRED hanya untuk 2010–2019, tanpa membuka halaman atau berkas yang menampilkan angkanya.
>
> Ini bukan izin penguncian, kode, unduhan DFII10 atau run. Masing-masing menunggu izin tertulis tersendiri yang menyebut SHA.

- Belum ada data harga atau angka DFII10 yang dibuka, dan tidak ada jatah percobaan yang terpakai.
- Dokumen H2 (#232) tidak diubah. Kenaikan syarat t-nya baru dikerjakan bila H2 dibuka lagi.
- **Riwayat D1:** sebelumnya di hari yang sama dijawab "Tahan H3, catat keputusan saya di #234" ([catatan](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8178616858)).

| # | Pertanyaan | Usulan |
|---|---|---|
| **D1** ☑ | Lanjut, tahan atau berhenti, dengan mengetahui bahwa H3 tidak muat di akun $1.000 dan tidak punya sumber? **Dijawab: tahan, lalu diganti "buka lagi".** | Tahan sampai ada modal atau produk yang muat ([§5](#5-lot-minimum-dan-modal)) |
| **D2** ☑ | Memakai jadwal terbit FRED/H.15 (dipakai Rabu untuk angka Senin), atau jadwal US Treasury (sehari lebih cepat, tetapi waktu terbit lamanya belum terbukti)? | FRED/H.15, karena lebih aman dari kebocoran |
| **D3** ☑ | 2010–2019 dipakai sekali lagi untuk H3, dengan syarat §3.1 dan aturan §3.2? **Artinya:** syarat tambahan H3 hampir tidak menambah keketatan (§4.1), dan bila H2 di #232 dibuka lagi, syarat t-nya **naik dari 2,0 ke 3,0** dan dokumennya direview ulang. | Ya, bila D1 dijawab lanjut |
| **D4** ☑ | Risiko 0,5%, akun hitungan $10.000, dan biaya §2.5 termasuk spread 0,55 dan 0,825 di validasi dan holdout? Spread itu belum diukur di jam entry H3. **Termasuk juga:** posisi `tutup_terlambat` boleh terbawa ke jendela berita §7 dalam hitungan riset ini saja, dan jumlahnya dilaporkan. | Ya |
| **D5** ☑ | Mengizinkan pemeriksaan daftar tanggal versi DFII10 di ALFRED, **hanya untuk 2010–2019** dan tanpa membuka halaman atau berkas yang menampilkan angkanya? Periode validasi dan holdout menunggu tahapnya. | Ya, bila D1 dijawab lanjut |

## 9. Urutan izin

Persetujuan satu langkah bukan izin untuk langkah berikutnya.

1. Review dokumen ini oleh sesi lain: **dua review selesai 29 Des, PASS WITH CONDITIONS di `670d9da`.** [Pemeriksaan ulang](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8177584621) PASS di `b6dc97a`. [Pemeriksaan ulang kedua](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179951440) PASS di `8075958`. [Cek terakhir](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179977462) PASS di `ace315d`.
2. Keputusan membuka H3 lagi, jawaban D2–D5 dan pemeriksaan daftar tanggal ALFRED: **selesai 29 Des**. **Dikunci owner 29 Des pada `ace315d`** ([izin](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179991831)). Sejak itu §2–§5 dan §7 tidak boleh diubah.
3. Izin menulis kode: **diberikan owner 29 Des** di sesi kerja ("Izinkan tulis kode H3 setelah merge"). Daftar libur federal AS diizinkan hari yang sama ("Izinkan PR dan daftar"). Kode hanya diuji dengan data sintetis ([dokumen kode](KODE_H3_DAN_DAFTAR_PERIKSA.md)). Owner mengecualikan kode ini dari feature freeze ("Kecualikan kode H3 dari feature freeze"). **Kode dikunci owner 29 Des pada `e81f9fbd171626c093809e989e6363100ac1c6e4`** ([izin](https://github.com/2013tib-droid/Xauusd/pull/235#issuecomment-8182093427)). **Dikunci ulang 30 Des pada `da8912850f8e4e20a115187ad4e2eb92b71a5998`** ([izin](https://github.com/2013tib-droid/Xauusd/pull/238#issuecomment-8204411218)), lalu pada `8823c5a155a70bf59868a83ae39859fdac13cc71` ([izin](https://github.com/2013tib-droid/Xauusd/pull/240#issuecomment-8210519557)). Kode kedua itu ada di #240, yang ditutup tanpa merge.
4. Izin mengunduh DFII10 2010–2019, lalu laporan ketersediaan: **selesai 30 Des, syarat tidak terpenuhi** ([izin dan laporan](https://github.com/2013tib-droid/Xauusd/pull/238#issuecomment-8206801204)). **H3 ditutup owner. Langkah 5 dan 6 tidak dijalankan.**
5. Izin tertulis run H3-A yang menyebut SHA dokumen, kode dan kedua data. Tabel di bawah diisi sebelum run.
6. Run, laporan dan review. H3-B, validasi dan holdout masing-masing butuh izin sendiri.

**Catatan percobaan.** Baris tidak boleh dihapus.

| Strategi | Tahap | Percobaan ke- di data itu | Run | SHA dokumen / kode / data | Izin owner | Hasil |
|---|---|---|---|---|---|---|
| H1 (rencana lama) | Penemuan 2010–2019 | 1 | 1 | lihat rencana lama §4.3 | ada | GAGAL |
| H3-A | Penemuan 2010–2019 | 2 | 0 dari 1 | — | — | Tidak dijalankan: H3 ditutup owner 30 Des, ketersediaan DFII10 tidak terpenuhi |
| H3-B (hanya bila H3-A lolos) | Penemuan 2010–2019 | 3 | 0 dari 1 | — | — | — |
| Calon terpilih | Validasi | 1 | 0 dari 1 | — | — | — |
| Calon terpilih | Holdout | 1 | 0 dari 1 | — | — | — |

## 10. Di luar dokumen ini

Feature freeze, TRADING_PLAN, engine, briefing, rencana lama, #232 dan semua safety gate tidak berubah. B22d, S15, V0a, L8 dan pilot tetap HOLD. Trading tetap NO-GO.
