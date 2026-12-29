# Rencana riset H3: arah emas mengikuti perubahan imbal hasil riil AS

29 Des 2026 · Status: **DRAFT, belum direview, belum dikunci** · Dokumen saja: tidak ada data harga atau data imbal hasil yang dibuka atau diunduh, tidak ada backtest, tidak ada kode yang diubah · Bukan izin kode, unduhan, run, demo atau live

## Yang harus dibaca dulu

1. **Risiko utama: H3 tidak muat di akun $1.000.** Pada ATR M15 $8–14 (TRADING_PLAN §3.2), satu posisi 1 oz merugi sekitar **$12–22** bila SL kena, sedangkan 1% dari $1.000 hanya **$10**. Setup baru muat bila ATR M15 di bawah sekitar $6. Modal minimumnya sekitar $1.210–2.210 pada risiko 1%, dan dua kalinya pada 0,5% ([§5](#5-lot-minimum-dan-modal)).
2. **Ide ini dihidupkan lagi tanpa sumber, atas keputusan owner 29 Des 2026.** Ide serupa pernah menjadi "H2" di [rencana lama](../riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#24-h2--dicoret) dan dicoret 25 Des, karena tidak ditemukan penelitian yang menunjukkan gerak emas yang tertunda. Alasan pencoretan itu masih berlaku. Yang berubah hanya keputusan owner.
3. **Ini menambah satu percobaan di data yang sudah dipakai.** 2010–2019 sudah dipakai H1, yang gagal. Makin banyak ide dicoba di data yang sama, makin besar peluang ada yang lolos karena kebetulan ([§3](#3-data)).
4. **Peluang lolosnya kecil.** Dalam simulasi acak dengan SL $6, arah 3 jam sesudah entry harus benar sekitar 64% dari waktu, padahal menebak acak memberi 50% ([§4.3](#43-seberapa-kuat-idenya-harus-bekerja)).

**Saran penyusun:** jangan lanjut ke kode sebelum owner menerima keempat hal di atas. Keputusannya ada di [§8](#8-keputusan-owner).

**Soal nama.** "H2" di rencana lama adalah asal ide ini. "H2" di [#232](../riset_h2_tren_20261229/RENCANA_RISET_H2.md) adalah tren bulanan, dan DITAHAN owner. "H3" di rencana lama adalah pembalikan gerak Asia, yang tetap dicoret. Di dokumen ini, **H3 hanya berarti ide imbal hasil riil**. Rencana lama dan #232 tidak diubah.

## Isi singkat

- **H3-A:** imbal hasil riil 10 tahun AS (DFII10) yang terakhir terbit turun minimal 0,02 poin persen → BUY, naik minimal 0,02 → SELL.
- **Jam:** entry 09.00 London, SL 1,5 × ATR M15, target 1,5 kali jarak SL, tutup paling lambat 12.00 London di hari yang sama. Tidak ada posisi yang direncanakan menginap.
- **H3-B:** satu-satunya varian, memakai perubahan 5 angka terbit. Hanya dijalankan bila H3-A lolos penemuan.
- **Kriteria:** sama dengan rencana lama, ditambah syarat penemuan yang lebih ketat. Paling banyak 4 run.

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
| Angka kosong di FRED | Bukan pengamatan. Tidak diisi dan tidak dihitung nol. |
| Pengamatan terlalu berjauhan | Tidak ada trade bila jaraknya lebih dari 5 hari kalender (H3-A) atau 12 hari kalender (H3-B) |
| Satu angka, satu kesempatan | Angka D hanya boleh dipakai di 09.00 London pertama (Senin–Jumat) sesudah boleh dipakai. Bila hari itu dilewati karena sebab apa pun, angkanya hangus. |
| Dua angka baru sekaligus | Dipakai yang terbaru saja |
| Bias §4 | Trade hanya bila bias H4 dan H1 **sama dan tidak netral** (EMA 50, periode terakhir yang sudah tutup, batas candle UTC). Arah bias tidak harus sama dengan arah trade. Aturan ini sama dengan rencana lama. |

**Kenapa 5 basis poin untuk H3-B.** Bila perubahan harian saling bebas, simpangan 5 hari adalah √5 kali simpangan harian: 2 × √5 = 4,5, dibulatkan ke atas menjadi 5. **Alasan variannya:** bila investor menyesuaikan posisi perlahan, perubahan beberapa hari seharusnya lebih berisi daripada perubahan satu hari.

### 2.2 Mencegah kebocoran waktu

**Tanggal di FRED adalah tanggal pengamatan, bukan tanggal terbit.** Memasangkan angka tanggal D dengan harga tanggal D adalah kebocoran.

| Waktu | Kejadian |
|---|---|
| Hari D, sekitar 15.30 New York | [Harga acuan diambil](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology) |
| Hari D, sore atau malam New York | US Treasury menerbitkan angkanya. Rencana lama mencatat "biasanya sebelum 18.00". |
| Hari kerja berikutnya (D+1), 16.15 New York | Fed menerbitkan [H.15](https://www.federalreserve.gov/releases/h15/), sumber DFII10. Jadwal 16.15 terkonfirmasi. Bahwa isinya sampai hari kerja sebelumnya adalah pemahaman penyusun dan **harus dibuktikan** sebelum dokumen dikunci. |
| **D+1, 18.00 New York** | **Paling cepat boleh dipakai H3** (23.00 London, atau 22.00 saat DST AS dan Inggris berbeda) |
| Hari Senin–Jumat berikutnya, 09.00 London | Entry, sekitar 10 jam sesudahnya |

Contoh minggu biasa: angka Senin terbit di H.15 Selasa sore dan dipakai Rabu pagi London. Angka Jumat dipakai Selasa berikutnya.

**Aturan yang mengikat:**

1. Angka D boleh dipakai mulai **yang lebih lambat** dari dua waktu ini: 18.00 New York di hari terbit H.15 pertama sesudah D, atau 18.00 New York di tanggal D pertama kali muncul di [ALFRED](https://alfred.stlouisfed.org/help) (arsip versi data FRED).
2. H.15 [tidak terbit di hari libur atau saat kantor Fed tutup](https://www.federalreserve.gov/releases/h15/). Hari terbit dihitung dari kalender libur federal AS, bukan hanya libur bursa.
3. **Revisi:** yang dipakai selalu **angka pertama yang terbit** menurut ALFRED. Revisi sesudahnya diabaikan untuk D maupun pembandingnya, walaupun revisi itu sudah terbit saat entry.
4. Bila ALFRED tidak punya versi pertama untuk sebuah tanggal, dipakai angka FRED sekarang dengan jadwal butir 1, dan ditandai `versi_tidak_diketahui`. Jumlahnya dilaporkan.
5. **Berhenti dan lapor sebelum berkas harga dibuka** bila lebih dari 10% tanggal di satu tahap berstatus `versi_tidak_diketahui`, atau lebih dari 10% baru muncul di ALFRED sesudah hari terbit menurut jadwal. Yang dilaporkan hanya jumlah tanggal, bukan angka atau arahnya.

**Kenapa butir 5 perlu.** Versi arsip 2012 dari situs Fed menyebut H.15 waktu itu [terbit mingguan, Senin 14.30](https://webarchive.library.unt.edu/web/20120916003536/http://www.federalreserve.gov/releases/h15). Apakah DFII10 di FRED diperbarui harian pada masa itu belum terbukti. Bila mingguan, sebagian besar sinyal hangus dan 200 trade bisa tidak tercapai.

**Akibat sumber ini: sinyalnya lebih tua.** US Treasury menerbitkan angka yang sama sehari lebih cepat, dan aturan lama memakainya. Owner menyebut DFII10, jadi H3 memakai jadwal FRED yang lebih aman. Harganya, gerak yang dicari punya satu hari lagi untuk habis sebelum entry. Pilihannya ada di D2 ([§8](#8-keputusan-owner)) dan harus diputuskan sebelum dokumen dikunci. Keduanya tidak boleh diuji.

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
| Bar 12.00 London tidak ada | Ditutup di open bar pertama sesudahnya, ditandai `tutup_terlambat`, dan swap dibebankan bila melewati pergantian hari broker |
| Data tahap habis | Ditutup di close bar terakhir |
| Nilai tepat di ambang | Diterima: Δ tepat 2 atau 5 basis poin, dan gap tepat 0,3 × ATR |

**Urutan exit di setiap bar** sama dengan engine sekarang dan rencana lama §2.1: SL di open, partial di open, TP di open, jam tutup di open, lalu di dalam bar SL, partial, TP. **SL menang** bila SL dan TP tersentuh di bar yang sama.

### 2.4 Hubungan dengan TRADING_PLAN

| Pasal | H3 |
|---|---|
| §2 jam, §3.4 batas rugi, §5 RR 1,5 dan entry di candle tertutup, §7 blackout, §8 minimum 200 trade | Dipatuhi |
| §4 bias | Dipatuhi dengan tafsiran rencana lama: H4 dan H1 harus searah dan tidak netral |
| §3.5 manajemen posisi | Dipatuhi, dengan breakeven seperti di engine |
| §0 dan §5: hanya strategi A, B dan C yang aktif | H3 bukan salah satunya, dan tidak menjadi strategi aktif karena riset ini |

H3 **tidak** membutuhkan pengecualian §7 seperti K1 di #232, dan K1 tidak berlaku untuk H3. Pengecualian feature freeze 25 Des hanya mencakup rencana lama, jadi menulis kode H3 butuh izin owner tersendiri.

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

- Yang dipakai adalah debit terbesar dari kedua ekspor, untuk **kedua arah**. Kredit SELL tidak pernah dihitung sebagai untung. Stress memakai 1,5 kalinya. Rabu dihitung tiga malam.
- **Swap yang direncanakan nol,** karena posisi ditutup di hari yang sama. Swap hanya muncul bila bar tutup hilang dan posisi terbawa ke hari berikutnya. Untuk 1 oz itu $0,75 per malam di `base` dan $1,12 di `biaya_stress`.
- Untuk 2010–2019 angka ini terlalu mahal, karena bunga dan harga emas waktu itu lebih rendah. Ini berbeda dari model swap #232, yang mengikuti suku bunga karena posisinya menginap sebulan. Di H3 pengaruhnya hampir nol, jadi dipakai cara yang lebih sederhana dan lebih mahal.
- **Kenapa spread validasi dan holdout lebih besar.** Kedua ekspor XM mencatat spread **$0,55**, lebih besar daripada `biaya_stress` rencana lama. Itu dua titik waktu, bukan rata-rata. Penemuan memakai angka lama supaya sebanding dengan H1. Terhadap harga, $0,25 pada emas $1.300 (asumsi #232) sudah lebih mahal daripada $0,55 pada $3.700.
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
2. Ambang tambahan di [§4.1](#41-kriteria): **t ≥ 3,0**, dan kedua paruh periode harus untung.
3. H3-A dicatat sebagai percobaan ke-2 di data ini, sesudah H1. H3-B, bila dijalankan, ke-3.
4. Tidak ada parameter yang diubah karena sesuatu yang terlihat di periode ini, termasuk dari hasil H1.
5. Sesudah H3, periode ini ditutup untuk ide baru. Pengecualian yang mungkin hanya H2 di #232 ([§3.2](#32-supaya-tidak-bentrok-dengan-232)).

**Periode lain yang dipertimbangkan: 2003–2009.** Data itu belum pernah dipakai, tetapi tidak diusulkan:

- Harga emas waktu itu jauh lebih rendah, jadi biaya tetap dalam dolar memakan porsi jauh lebih besar dari SL yang lebih sempit. H3 kemungkinan gagal karena biaya, bukan karena idenya.
- Ketersediaannya di Dukascopy belum terbukti, dan kalender U3 baru mulai 2010.

### 3.2 Supaya tidak bentrok dengan #232

#232 menulis bahwa H2 adalah **pemakaian terakhir** 2010–2019. Itu disusun sebelum ada H3. H2 ditahan, belum dikunci, dan belum memakai data. Aturan usulan:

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
- **Garis besar sejarahnya diketahui umum:** imbal hasil riil naik dan emas jatuh pada 2013, keduanya sering berlawanan arah pada 2010-an, dan emas naik kuat pada 2024–2026. H3 hanya bisa untung dari sisa gerak sesudah entry, tetapi pengetahuan ini berarti pilihannya tidak sepenuhnya buta.
- Karena itu holdout hanya konfirmasi. Uji yang benar-benar baru tetap forward test demo.

### 3.4 Data yang diperlukan

Tiap baris butuh izin owner sendiri. Belum ada yang diunduh.

| Data | Kapan |
|---|---|
| DFII10 2010–2019, dengan tanggal terbit dan angka pertama dari ALFRED | Sesudah kode dikunci |
| Libur federal AS 2010–2026 (bukan data harga) | Sebelum kode dikunci |
| GOLD M15 XM 2023–2024 dan DFII10 2023–2024 | Hanya bila lolos penemuan |
| GOLD M15 XM 2025–Nov 2026 dan DFII10 periode itu | Hanya bila lolos validasi |

**Syarat sebelum validasi,** terbawa dari rencana lama dan #232: owner memutuskan zona waktu berkas XM (B18-2023 dan B18-M15 masih PENDING), dan pembukaan 2023–2024 dicatat di Phase 04.

### 3.5 Perkiraan jumlah trade

Hari yang tersisa dihitung dari kalender U3 di repo, tanpa data harga. Perkiraan trade memakai asumsi rencana lama: 80% hari biasnya searah, dan sekitar 78% perubahan harian mencapai 2 basis poin (simpangan 5,5 basis poin).

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Senin–Jumat sesudah pemanasan | 2.587 | 501 | 477 |
| Dilewati menurut kalender U3 | 204 | 33 | 29 |
| Sisa | 2.383 | 468 | 448 |
| **Perkiraan trade,** sesudah dikurangi sekitar 10–20 hari per tahun tanpa angka baru | **± 1.360–1.430** | **± 270–280** | **± 260–270** |

Belum dikurangi batas gap, bar hilang dan lot minimum. Tahap yang menghasilkan kurang dari 200 trade gagal, dan ambangnya tidak diturunkan.

## 4. Kriteria lolos dan batas percobaan

### 4.1 Kriteria

Semua harus terpenuhi, di `base` **dan** `biaya_stress`, dari angka yang belum dibulatkan:

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Profit factor | ≥ 1,3 | ≥ 1,3 | ≥ 1,3 |
| Max drawdown | ≤ 15% | ≤ 15% | ≤ 15% |
| Expectancy | > 0,15R | > 0,15R | > 0,15R |
| Jumlah trade | ≥ 200 | ≥ 200 | ≥ 200 |
| **t** = rata-rata R ÷ (simpangan baku R ÷ √jumlah trade) | **≥ 3,0** | dilaporkan | dilaporkan |
| **Expectancy 2010–2014 dan 2015–2019, masing-masing** | **> 0R** | — | — |

Empat baris pertama sama dengan rencana lama. Rencana lama menilai dari `biaya_stress` saja. Di sini `base` juga wajib lolos.

**Kenapa t ≥ 3,0.** [Harvey, Liu dan Zhu (2016)](https://econpapers.repec.org/RePEc:oup:rfinst:v:29:y:2016:i:1:p:5-68.) menyarankan batas 3,0 untuk temuan baru, karena terlalu banyak ide diuji di data yang sama. Itu cocok untuk ide tanpa sumber.

**Batas kejujurannya:** pada sekitar 1.400 trade, syarat expectancy > 0,15R sendiri sudah setara t sekitar 6. Syarat t baru menentukan bila jumlah trade di bawah sekitar 400. Tambahan yang selalu bekerja adalah syarat dua paruh periode.

**Pembanding "selalu BUY".** Hari, jam, SL dan biaya sama, tetapi arahnya selalu BUY. Dijalankan di dalam run yang sama, dan tidak pernah bisa dipilih. Di validasi dan holdout, hasil yang memenuhi semua kriteria tetap berstatus **LOLOS LEMAH** kecuali expectancy-nya minimal 0,05R di atas pembanding di `biaya_stress`. LOLOS LEMAH berarti H3 berhenti. Aturan ini sama dengan #232.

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
| ± 64% | +0,08R | +0,17R | +0,22R | ± 77% |
| ± 67% | +0,16R | +0,25R | +0,30R | > 99% |

**Artinya:** arah harus benar sekitar 64% dari waktu pada SL $6, atau 67% pada SL $3. Itu tuntutan yang sangat tinggi untuk informasi yang sudah berumur sehari lebih. **Gagal adalah hasil yang paling mungkin.**

**Lolos palsu.** Untuk strategi yang tepat 0R sesudah biaya, peluangnya di bawah 0,1% di penemuan dan sekitar 0,3–0,5% di validasi atau holdout.

**Asumsi:** gerak acak dengan volatilitas tetap dan ekor normal, 20 langkah per bar, trade saling bebas, 1.425, 280 dan 268 trade, biaya sisi BUY, 20.000 trade per baris. Syarat biaya `base`, pembanding, batas gap dan pembulatan lot tidak disimulasikan. Pasar nyata lebih liar, jadi peluang aslinya bisa berbeda. Skripnya tidak disimpan di repo.

## 5. Lot minimum dan modal

XM Standard: minimum 0,01 lot = 1 oz. Pada akun $1.000 dengan risiko 1%, rugi penuh per trade paling besar $10. Dihitung dari ATR yang tertulis di TRADING_PLAN §3.2, tanpa membuka data harga, dengan spread XM $0,55:

| ATR M15 | SL 1,5 × ATR | Rugi 1 oz bila SL kena, `base` | `biaya_stress` | Risiko di akun $1.000 | Muat di 1%? |
|---|---|---|---|---|---|
| $6 | $9,00 | $9,07–9,62 | $9,31–10,13 | 0,9–1,0% | Pas di batas |
| **$8** | $12,00 | $12,07–12,62 | $12,31–13,13 | **1,2–1,3%** | **Tidak** |
| $10 | $15,00 | $15,07–15,62 | $15,31–16,13 | 1,5–1,6% | **Tidak** |
| **$14** | $21,00 | $21,07–21,62 | $21,31–22,13 | **2,1–2,2%** | **Tidak** |

Rentang rugi adalah SELL sampai BUY: pada BUY, spread ikut menambah jarak dari entry ke SL.

**Kesimpulan: tidak muat.** ATR terbesar yang masih muat sekitar **$5,9–6,6**, di bawah kisaran $8–14. Hari yang tenang mungkin muat, tetapi seberapa sering belum diketahui. Memilih hari tenang saja akan menjadi strategi lain.

| Modal minimum untuk 1 oz | ATR $8 | ATR $14 |
|---|---|---|
| Risiko 1% | $1.207–1.313 | $2.107–2.213 |
| Risiko 0,5% (dipakai riset ini) | $2.414–2.626 | $4.214–4.426 |
| Risiko 0,25% (live tahap awal, §8) | $4.828–5.252 | $8.428–8.852 |

- **Yang dilarang:** mempersempit SL supaya muat (§3.2), atau tetap masuk dengan risiko di atas 1%.
- Dengan 0,01 lot, partial 50% di 1R tidak bisa dijalankan. Untuk itu modalnya perlu dua kali tabel di atas.
- **Dibanding H2 di #232,** yang butuh SL $110–270, H3 jauh lebih dekat ke modal kecil. Tetap saja, bila lolos, hasilnya **tidak berlaku untuk akun $1.000**.
- Produk minimum 0,1 oz atau lebih kecil akan menyelesaikan ini, tetapi [belum ada yang terbukti untuk owner](../XAUUSD_SMALL_CAPITAL_FEASIBILITY_20261214.md).
- **Kenapa akun hitungan $10.000.** SL terbesar yang muat sekitar $49 pada risiko 0,5% dan $24 saat risiko dipotong. Dengan akun $1.000, yang teruji adalah lot minimum, bukan idenya.

## 6. Yang perlu diubah atau ditambah di kode

Hanya daftar. Tidak ada yang ditulis sekarang.

1. **Modul riset terpisah untuk H3,** seperti `xauusd/riset_h1/`. H1 dan strategi lama tidak disentuh.
2. **Pemuat DFII10:** membaca tanggal pengamatan, tanggal terbit pertama dan angka pertama, mengubah ke basis poin bulat, menolak tanggal ganda, format salah dan tanggal di luar tahap, serta mencatat SHA-256 dan sumbernya.
3. **Penghitung waktu boleh pakai (§2.2):** jadwal H.15, libur federal AS, DST New York, dan tanggal ALFRED. Pemuat tidak boleh memberi angka sebelum waktunya.
4. **Laporan ketersediaan** sebelum harga dibuka: jumlah tanggal, `versi_tidak_diketahui` dan angka terlambat, tanpa mencetak angka atau arahnya.
5. **Sinyal H3-A dan H3-B** dengan aturan satu angka satu kesempatan, dan pembanding "selalu BUY". Kolom `entry_at` dan `exit_at` di engine kemungkinan bisa dipakai.
6. **Kalender:** pemeriksaan blackout untuk jendela 09.00–12.00 London. Jendela H1 sekarang tertulis tetap di `riset_h1/kalender.py`.
7. **Biaya per tahap** (§2.5), termasuk swap. Engine sudah punya swap tetap per malam dengan debit dua arah, jadi kemungkinan cukup diatur dari konfigurasi.
8. **Penjaga tahap** untuk harga dan DFII10, urutan run §4.2, dan catatan percobaan.
9. **Penilai §4.1:** dua skenario, t, dua paruh periode dan LOLOS LEMAH. Ambang di `metrics.py` tidak diubah.
10. **Tes dengan data sintetis:** angka yang terbit sesudah entry harus diabaikan, revisi tidak mengubah sinyal, libur federal, minggu DST berbeda, angka kosong, angka hangus, bar hilang, dan swap saat `tutup_terlambat`.
11. **Pagar:** modul H3 tidak boleh diimpor oleh briefing (`xauusd.now`), CLI utama (`xauusd.run`), forward test atau web, dengan tes yang gagal bila itu terjadi.
12. **Bila engine bersama ikut berubah:** fixture web dan `parity.mjs` harus tetap hijau, dan hasil H1 tidak boleh berubah.

## 7. Aturan berhenti

| Keadaan | Akibat |
|---|---|
| Owner menolak salah satu keputusan §8 | H3 tidak dijalankan. Tidak ada jatah terpakai. |
| Syarat ketersediaan DFII10 (§2.2 butir 5) tidak terpenuhi | Berhenti dan lapor sebelum harga dibuka |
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

Keputusan 29 Des 2026 (disampaikan di sesi kerja) hanya untuk menyusun dokumen ini. Belum ada yang dijawab di bawah.

| # | Pertanyaan | Usulan |
|---|---|---|
| **D1** | Lanjut, tahan atau berhenti, dengan mengetahui bahwa H3 tidak muat di akun $1.000 dan tidak punya sumber? | Tahan sampai ada modal atau produk yang muat ([§5](#5-lot-minimum-dan-modal)) |
| **D2** | Memakai jadwal terbit FRED/H.15 (dipakai Rabu untuk angka Senin), atau jadwal US Treasury (sehari lebih cepat, tetapi waktu terbit lamanya belum terbukti)? | FRED/H.15, karena lebih aman dari kebocoran |
| **D3** | 2010–2019 dipakai sekali lagi untuk H3, dengan syarat §3.1 dan aturan §3.2, sehingga #232 kelak perlu disesuaikan? | Ya, bila D1 dijawab lanjut |
| **D4** | Risiko 0,5%, akun hitungan $10.000, dan biaya §2.5 termasuk spread 0,55 dan 0,825 di validasi dan holdout? | Ya |

## 9. Urutan izin

Persetujuan satu langkah bukan izin untuk langkah berikutnya.

1. Review dokumen ini oleh sesi lain, lalu perbaikan.
2. Jawaban owner untuk D1–D4, bukti isi dan jadwal H.15 (§2.2), lalu izin penguncian yang menyebut SHA. Sejak itu §2–§5 dan §7 tidak boleh diubah.
3. Izin menulis kode. Kode hanya diuji dengan data sintetis, lalu direview dan dikunci.
4. Izin mengunduh DFII10 2010–2019, lalu laporan ketersediaan.
5. Izin tertulis run H3-A yang menyebut SHA dokumen, kode dan kedua data. Tabel di bawah diisi sebelum run.
6. Run, laporan dan review. H3-B, validasi dan holdout masing-masing butuh izin sendiri.

**Catatan percobaan.** Baris tidak boleh dihapus.

| Strategi | Tahap | Percobaan ke- di data itu | Run | SHA dokumen / kode / data | Izin owner | Hasil |
|---|---|---|---|---|---|---|
| H1 (rencana lama) | Penemuan 2010–2019 | 1 | 1 | lihat rencana lama §4.3 | ada | GAGAL |
| H3-A | Penemuan 2010–2019 | 2 | 0 dari 1 | — | — | — |
| H3-B (hanya bila H3-A lolos) | Penemuan 2010–2019 | 3 | 0 dari 1 | — | — | — |
| Calon terpilih | Validasi | 1 | 0 dari 1 | — | — | — |
| Calon terpilih | Holdout | 1 | 0 dari 1 | — | — | — |

## 10. Di luar dokumen ini

Feature freeze, TRADING_PLAN, engine, briefing, rencana lama, #232 dan semua safety gate tidak berubah. B22d, S15, V0a, L8 dan pilot tetap HOLD. Trading tetap NO-GO.
