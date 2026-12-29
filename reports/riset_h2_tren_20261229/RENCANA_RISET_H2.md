# Rencana riset H2: tren bulanan XAU/USD

29 Des 2026 · Status: **DITAHAN owner, DRAFT, belum dikunci** · Dokumen saja: tidak ada data harga yang dibuka atau diunduh, tidak ada backtest, tidak ada kode yang diubah · Bukan izin kode, unduhan, run, demo atau live

**Dasar.** H1 [gagal di penemuan](https://github.com/2013tib-droid/Xauusd/pull/230) dan [rencana lama](../riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md), terkunci di `5395e35`, berhenti di situ. Owner memilih lanjut dengan rencana baru pada 29 Des 2026, dengan arah trend following harian/mingguan. Rencana lama tidak diubah.

**Soal nama.** "H2" di rencana lama adalah ide real yield yang sudah dicoret. H2 di sini ide lain, dan ide lama itu tidak dihidupkan lagi.

**Status sesudah review.** [Review independen](https://github.com/2013tib-droid/Xauusd/pull/232#issuecomment-8171818103) atas `94d57c2`: PASS WITH CONDITIONS. Syarat W1–W10 dikerjakan di versi ini, dan belum diperiksa ulang oleh sesi lain. Owner lalu memilih **"Perbaiki lalu tahan H2"** (29 Des 2026). Selama ditahan, tidak ada penguncian, kode, unduhan atau run.

| Syarat | Dikerjakan di |
|---|---|
| W1, W2 (hari tutup awal, keadaan entry) | [§2.2](#22-entry-dan-exit), [§2.3](#23-bila-data-atau-jamnya-tidak-biasa) |
| W3 (candle harian) | [§2.1](#21-sinyal) |
| W4 (swap dan 1R) | [§2.4](#24-ukuran-posisi-dan-biaya) |
| W5, W6 (ketat atau tidak, LOLOS LEMAH) | [§4.1](#41-kriteria), [§4.3](#43-seberapa-besar-peluangnya) |
| W7 (tabel pengecualian, pagar kode) | [§2.5](#25-pertentangan-dengan-trading_plan), [§6](#6-yang-perlu-diubah-atau-ditambah-di-kode) |
| W8 (jumlah run, aturan berhenti) | [§4.2](#42-batas-percobaan), [§7](#7-aturan-berhenti) |
| W9 (zona waktu XM, Phase 04) | [§3.4](#34-data-yang-masih-diperlukan) |
| W10 (literatur) | [§1](#1-hipotesis-dan-dasarnya), [§2.2](#22-entry-dan-exit) |

## Isi singkat

- **Ide:** sekali sebulan, ikuti arah emas selama 12 bulan terakhir (**H2-A**). Satu varian, **H2-B**, memakai suara terbanyak dari arah 1, 3 dan 12 bulan. H2-B hanya dijalankan bila H2-A lolos penemuan.
- **Risiko utama: H2 tidak bisa dijalankan dengan akun $1.000.** Pada harga sekarang, SL-nya kira-kira $110–270. Satu trade 0,01 lot berarti risiko 11–27% modal ([§5](#5-lot-minimum-dan-modal)).
- **Peluang lolosnya kecil, walaupun idenya benar.** Bila emas punya keunggulan tren sebesar rata-rata di literatur, peluang lolos penemuan hanya sekitar 2–4% ([§4.3](#43-seberapa-besar-peluangnya)). Satu pasar memberi terlalu sedikit trade, dan biaya menginap memakan sebagian besar keunggulannya.
- **H2 bertentangan dengan beberapa pasal TRADING_PLAN,** terutama blackout berita §7. Owner memberi pengecualian khusus riset ([§2.5](#25-pertentangan-dengan-trading_plan)).
- **Saran penyusun:** tahan. Jangan menulis kode atau menjalankan run sebelum ada akun dengan minimum 0,01 oz yang terbukti ([§8](#8-keputusan-owner)).
- **Keputusan owner 29 Des 2026 atas K0:** sebelum review "Lanjutkan H2", sesudah review **"Perbaiki lalu tahan H2"**. Yang berlaku adalah yang terakhir.
- **Keputusan owner 29 Des 2026 atas K1: "Izinkan K1 untuk riset".** Pengecualian di [§2.5](#25-pertentangan-dengan-trading_plan) berlaku hanya untuk riset H2. Tabelnya bertambah sesudah review, jadi K1 perlu disetujui ulang.
- **Keputusan owner 29 Des 2026 atas K2–K4: "Setujui K2 sampai K4",** sebelum review. K2 dan K4 berubah sesudah review dan perlu disetujui ulang. K3 tidak berubah.

## 1. Hipotesis dan dasarnya

**Hipotesis.** Arah harga emas selama 12 bulan terakhir cenderung berlanjut satu bulan berikutnya, cukup besar untuk menutup biaya broker ritel.

**Alasan ekonomis** menurut literatur: pasar mula-mula bereaksi terlalu lambat terhadap informasi, lalu bereaksi berlebihan.

| Sumber | Yang dipakai atau diperhatikan |
|---|---|
| Moskowitz, Ooi dan Pedersen (2012), [Time Series Momentum](https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250) | Return berlanjut 1–12 bulan, lalu sebagian berbalik. Sinyalnya 12 bulan, ditahan 1 bulan, pada [58 instrumen, 1985–2009](https://www.aqr.com/insights/datasets/time-series-momentum-original-paper-data). [Semua instrumen positif, 52 di antaranya signifikan](https://research.cbs.dk/files/58851003/time_series_momentum_lasse_heje.pdf). |
| Hurst, Ooi dan Pedersen (2017), [A Century of Evidence on Trend-Following Investing](https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing) | 67 pasar sejak 1880. Rata-rata return positif di setiap pasar, dengan [Sharpe rata-rata sekitar 0,4 per pasar](https://thetabruv.com/risorse/cta/09-hurst-century-of-evidence.pdf). Angka itu **sebelum biaya transaksi dan fee**, untuk gabungan 1/3/12 bulan dengan posisi berskala volatilitas, 1880–2016. Jadi bukan angka untuk H2-A. |

**Bukti yang melemahkan H2:**

| Sumber | Akibatnya |
|---|---|
| Huang, Li, Wang dan Zhou (2020), [Is it there?](https://profiles.wustl.edu/en/publications/time-series-momentum-is-it-there/) | Bila tiap aset diuji sendiri, buktinya lemah, di dalam maupun di luar sampel. **H2 menguji tepat satu aset.** |
| Kim, Tse dan Wald (2016), [volatility scaling](https://ideas.repec.org/a/eee/finmar/v30y2016icp103-124.html) | Hasil makalah 2012 sebagian besar berasal dari penskalaan volatilitas. Tanpa itu, hasilnya mirip beli dan tahan. |
| AQR (2019), [You Can't Always Trend When You Want](https://www.aqr.com/Insights/Research/White-Papers/You-Cant-Always-Trend-When-You-Want) | Trend following lemah pada 2010-an, yaitu periode penemuan H2, karena gerak pasar besar lebih jarang. |
| Hurst, Ooi dan Pedersen (2017), Exhibit 2 | Sharpe kotor portofolio per sinyal pada 2010–2016: 0,06 (1 bulan), 0,30 (3 bulan) dan 0,73 (12 bulan). Di seluruh sampel: 1,38, 1,19 dan 1,32. **Dua dari tiga suara H2-B lemah di periode penemuan.** |

Kekuatan trend following di literatur berasal dari puluhan pasar yang digabung. Satu pasar jauh lebih berisik.

**Batas pembacaan.** Penyusun hanya membaca abstrak dan kutipan pencarian. [Review](https://github.com/2013tib-droid/Xauusd/pull/232#issuecomment-8171818103) membaca naskah 2017: gabungan rata 1, 3 dan 12 bulan serta Sharpe 0,4 terkonfirmasi. Untuk makalah 2012, halaman data AQR mengonfirmasi 58 instrumen, sinyal 12 bulan, tahan 1 bulan dan 1985–2009. **Belum terverifikasi:** 52 instrumen signifikan, dan apakah makalah 2012 memakai stop. Makalah lain di tabel tidak dicocokkan. Sharpe khusus emas tidak dicari.

**Beda dengan strategi yang dipensiunkan.** `trend` M15 dan S01 masuk saat harga kembali ke EMA dan ditahan beberapa jam. H2 tidak memakai EMA, ADX, pola candle atau level tembusan. Pemicunya hanya tanda return 12 bulan, diputuskan sekali sebulan. Keduanya tetap satu ide besar, yaitu mengikuti tren, jadi kegagalan `trend` M15 menambah alasan untuk ragu.

## 2. Aturan

Semua angka di bawah berasal dari literatur, TRADING_PLAN atau spesifikasi broker. Tidak ada yang dicari dari data harga, dan nilai lain tidak diuji.

### 2.1 Sinyal

| Hal | Aturan |
|---|---|
| Candle harian | Disusun dari M15 bid, dari 17.00 sampai 17.00 New York berikutnya, bertanggal hari penutupannya. Sesi Minggu malam masuk ke hari Senin. |
| Bar sesudah Jumat 17.00 New York | Digabung ke candle Senin, sama seperti sesi Minggu malam. Tidak ada candle bertanggal Sabtu atau Minggu. |
| Candle dengan sedikit bar, misalnya hari libur | Tetap satu candle, berapa pun jumlah barnya |
| Hari tanpa bar | Tidak ada candle dan tidak diisi. True range berikutnya memakai close candle terakhir yang ada. |
| Jam 17.00–18.00 New York | Terisi di berkas 2010–2012 dan kosong sejak 2013 ([IQA U1](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8092428035)). Dipakai apa adanya. |
| Close bulanan | Close candle harian terakhir yang tanggalnya masih di bulan itu |
| **H2-A** | R12 = close bulan lalu ÷ close bulanan 12 bulan sebelumnya − 1. R12 > 0 → BUY. R12 < 0 → SELL. |
| **H2-B** | Tanda return 1, 3 dan 12 bulan dengan cara yang sama. Suara terbanyak menentukan arah. |
| Nilai tepat nol | H2-A: tidak ada trade bulan itu. H2-B: suaranya nol, dan bila jumlahnya nol tidak ada trade. |
| N | ATR(20) harian dengan perataan Wilder, sampai candle close bulanan itu. Dimulai dari true range candle pertama di data pemanasan, sama dengan `indicators.atr`. |

H2-B menyederhanakan makalah AQR, yang membagi ukuran posisi rata ke tiga sinyal. Di sini hanya arahnya yang dipakai, dengan ukuran penuh. Sinyal memakai return harga, bukan return di atas bunga seperti di makalah.

### 2.2 Entry dan exit

| Hal | Aturan |
|---|---|
| Hari pergantian | Hari Senin–Jumat pertama di bulan baru yang bukan libur bank Inggris, bukan libur bursa AS, dan **bukan hari bursa AS tutup lebih awal** (`BURSA_AS_TUTUP_AWAL` di kalender U3), sama dengan rencana lama |
| Tutup posisi lama | Open bar **14.00 WIB** di hari pergantian |
| Entry baru | Open bar **14.15 WIB** di hari yang sama, sesudah candle M15 14.00 tutup. Ini awal sesi London di TRADING_PLAN §2, supaya tidak masuk saat rollover. |
| Arah sama dengan bulan lalu | Tetap ditutup dan dibuka lagi. Tiap bulan satu trade dengan SL, lot dan biaya sendiri. |
| **SL** | Close bar 14.00 WIB ∓ **2 × N**, dipasang bersamaan dengan entry dan tidak digeser. Kelipatan dan periodenya dari aturan Turtle (N 20 hari, stop 2N), yang baru dibaca dari [sumber sekunder](https://www.mql5.com/en/articles/23448). |
| Sesudah SL kena | Tidak ada entry sampai bulan berikutnya |
| TP, partial, breakeven, trailing | Tidak ada. Naskah 2017 tidak menyebutnya; naskah 2012 belum terverifikasi. |
| Posisi | Maksimal satu. Tidak ada tambah posisi, grid atau martingale. |

**SL adalah penyimpangan dari literatur.** Kata "stop" tidak ada di naskah 2017. Untuk makalah 2012 hal itu belum terverifikasi. TRADING_PLAN §3.4 mewajibkannya. Dalam simulasi §4.3, SL 2N kena di sekitar separuh trade, jadi yang diuji bukan strategi makalah yang persis sama.

### 2.3 Bila data atau jamnya tidak biasa

| Keadaan | Aturan |
|---|---|
| Bar 14.00 WIB tidak ada saat harus tutup | Ditutup di open bar pertama sesudahnya, ditandai `tutup_terlambat` |
| Entry tertunda: bar 14.00 atau 14.15 tidak ada, posisi lama belum tertutup sebelum 14.15, atau 14.15 ada di jendela blackout §7 (termasuk tepat di batasnya) | Dicoba lagi pukul 14.15 WIB di hari berikutnya yang memenuhi syarat. Paling banyak **lima hari yang memenuhi syarat**, dengan hari pergantian sebagai hari ke-1. Sesudah itu bulan tersebut dilewati. SL dihitung ulang dari bar 14.00 hari itu, sedangkan arah dan N tetap. |
| Pidato atau kesaksian Ketua Fed yang jam mulainya tidak tercatat | Tidak ada entry di hari itu, dicoba lagi menurut baris di atas. Di jadwal, ini terjadi pada 1 Mar 2012. |
| Sudah ada entry di bulan itu, atau SL sudah terlewati di open entry | Semua percobaan ulang bulan itu batal, juga bila SL kena di minggu yang sama |
| Bar lain hilang saat posisi terbuka | Posisi tetap terbuka dengan SL yang sama, dan diperiksa lagi di bar berikutnya yang ada. Swap tetap dihitung menurut jam. |
| SL sudah terlewati di open entry | Tidak ada trade bulan itu |
| Harga melompati SL | Keluar di open bar itu ditambah slippage, jadi rugi bisa lebih dari 1R |
| SL dan jam tutup di bar yang sama | Open sudah melewati SL → SL. Selain itu → jam tutup. |
| Data tahap habis | Ditutup di close bar terakhir |

Batas rugi §3.4 (2R per hari, 4R per minggu) tetap berlaku, tetapi hampir tidak pernah tercapai dengan satu trade per bulan. Risiko dipotong setengah saat DD 10% sampai equity kembali ke puncak lama.

### 2.4 Ukuran posisi dan biaya

- **Risiko 0,5% per trade,** sama dengan rencana lama, dengan pembulatan lot ke bawah. Setup di bawah 0,01 lot dilewati.
- **Akun riset $200.000,** hanya angka hitungan supaya lot minimum tidak ikut menentukan hasil ([§5](#5-lot-minimum-dan-modal)). Owner tidak diminta menyetor.
- **1R** = jarak SL dari harga entry sebenarnya (termasuk spread dan slippage entry, seperti di engine) + komisi + slippage keluar + **perkiraan swap** dari entry sampai hari pergantian berikutnya. Perkiraan itu memakai harga entry dan bunga yang sudah diketahui saat entry, dan ikut menentukan lot.
- **Kenapa swap masuk 1R.** Versi yang direview mengeluarkannya. Menurut simulasi review, itu membuat expectancy positif terlihat sekitar 15% lebih tinggi.

| Biaya | `base` | `biaya_stress` |
|---|---|---|
| Spread, komisi per lot, slippage | 0,25 / 7,0 / 0 | 0,375 / 10,5 / 0,10 (sama dengan rencana lama) |
| **Swap BUY per tahun, dari nilai posisi** | suku bunga Fed + 3,2% | suku bunga Fed + 4,8% |
| **Swap SELL per tahun, dari nilai posisi** | 2,5% − suku bunga Fed, minimal 0 | 3,75% − suku bunga Fed, minimal 0 |

- **Asal angka swap.** [Ekspor demo XM 11 Des 2026](../../configs/smallcap_profiles/xm_standard_gold.export_20261211.json): BUY −$74,75 dan SELL +$16,53 per lot per malam pada harga $3.717,55. Itu setara biaya 7,3% dan kredit 1,6% per tahun. Dengan [bunga Fed 4,00–4,25%](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm), selisih broker sekitar 3,2% dan 2,5%. Stress memakai 1,5 kalinya.
- **Kenapa ikut suku bunga.** Swap sekarang terlalu mahal untuk 2010–2019, saat bunga jauh lebih rendah. Swap nol akan terlalu murah. Kredit swap tidak pernah dihitung sebagai untung.
- **Cara menghitung.** Per malam = tarif tahunan ÷ 365 × ons × bid terakhir sebelum 17.00 New York. Dibebankan pukul 17.00 New York Senin–Jumat, Rabu tiga kali, juga di hari libur. Bunga yang dipakai adalah rata-rata *effective federal funds rate* bulan sebelumnya.
- **Kelemahan.** Dasarnya satu ekspor akun demo yang belum dikonfirmasi XM. Swap XM pada 2010–2019 tidak diketahui. Ekspornya dua hari sesudah Fed menaikkan bunga; bila XM belum menyesuaikan, selisihnya sekitar 3,5% dan 2,3%.

### 2.5 Pertentangan dengan TRADING_PLAN

H2 menahan posisi sampai sebulan, sedangkan rulebook ditulis untuk trade M15 beberapa jam. **TRADING_PLAN tidak diubah oleh dokumen ini.** Riset H2 butuh pengecualian tertulis owner (K1), dan owner memberikannya pada 29 Des 2026, **hanya untuk riset ini**. Baris bertanda † ditambahkan sesudah review dan **belum disetujui owner**:

| Aturan sekarang | Yang dilakukan H2 |
|---|---|
| **§7: tidak ada posisi terbuka saat rilis penting, tanpa pengecualian** | Posisi tetap terbuka melewati rilis. Larangan **entry** saat blackout tetap dipatuhi. |
| Batasan owner 25 Des: posisi ditutup di hari yang sama | Menginap, termasuk akhir pekan |
| §4: bias H4 dan H1 harus searah | Tidak dipakai. Arah hanya dari §2.1. |
| §5: RR minimum 1,5 | Tidak bisa dihitung, karena tidak ada TP |
| §3.5: partial dan breakeven 1R, time stop 3 jam | Tidak dipakai |
| † §3.5: trailing di 2R, tutup sisa di 3R, tutup atau breakeven menjelang blackout | Tidak dipakai |
| † §0, §2, §5: hanya strategi A, B dan C yang aktif | H2 bukan salah satunya |
| † §2: zona terlarang, misalnya 23.00–07.00 WIB | Posisi tetap terbuka. Entry tetap di luar zona itu. |
| † §8: minimum 200 trade | Diganti [§4.1](#41-kriteria) (K2) |

**Kenapa §7 tidak dipatuhi saja.** Kalender U3 mencatat rata-rata 68 rilis dan 21 acara Ketua Fed per tahun pada 2011–2019. Tutup dan buka lagi di setiap acara menambah biaya stress sampai sekitar 0,12R per trade (89 × $0,68 ÷ 12, dengan SL $42). Itu hampir seluruh syarat 0,15R, jadi gagalnya bisa diperkirakan tanpa run.

**Batas pengecualian K1.** Berlaku untuk run riset H2 saja. Demo, live, briefing dan strategi lain tetap mengikuti TRADING_PLAN sepenuhnya, termasuk flat saat blackout. Kode H2 dipisah dari jalur itu ([§6](#6-yang-perlu-diubah-atau-ditambah-di-kode)). Bila H2 lolos semua tahap, memakainya di demo tetap butuh perubahan TRADING_PLAN tersendiri. Bila pengecualian ini dicabut sebelum run, H2 tidak dijalankan dan tidak ada jatah yang terpakai.

## 3. Data

| Tahap | Trade | Pemanasan | Jadwal trade | Status |
|---|---|---|---|---|
| Penemuan | Feb 2011–Des 2019 | Jan 2010–Jan 2011 | 107 | Sudah dibuka oleh H1 |
| Validasi | 2023–2024 | Des 2021–Des 2022 | 24 | **Terkunci** |
| Holdout | Jan 2025–Nov 2026 | Dari data validasi | 23 | **Terkunci** |

### 3.1 Bolehkah 2010–2019 dipakai lagi?

**Boleh sebagai penyaring, bukan sebagai bukti baru.** Hasil H1 berasal dari pembalikan 1–2 jam sesudah lelang London, dan tidak memberi tahu apakah tren 12 bulan bekerja. Periode ini juga di luar sampel makalah 2012 yang menjadi dasar H2-A, walaupun masih masuk sampel AQR. Syaratnya:

1. Berkas yang sama persis: SHA-256 `81d3ece636afeff2a0a1a1b7184636b68dca0d21facedda90eb185f6062775ef`, tanpa ekspor ulang. Pengecualian 36 bar ditulis lagi di laporan.
2. Ambang lebih ketat: selain kriteria lama, **t ≥ 2,0** ([§4.1](#41-kriteria)).
3. H2 dicatat sebagai percobaan berikutnya di data yang sama, sesudah H1.
4. Parameter tidak boleh diubah atas dasar apa pun yang terlihat di periode ini.
5. **Ini pemakaian terakhir.** Sesudah H2, 2010–2019 tidak dipakai lagi untuk penemuan.

**Pilihan lain yang tidak diusulkan:** data 2003–2009. Data itu berada di dalam sampel makalah 2012, ketersediaannya di Dukascopy belum dibuktikan, dan perlu izin unduh baru.

### 3.2 Pemanasan validasi

Sinyal Januari 2023 butuh close bulanan sejak Desember 2021, padahal rencana lama melarang 2020–2022 dipakai untuk apa pun. Tanpa itu, validasi tinggal 12 trade. **Disetujui owner 29 Des 2026 (K3):** data Des 2021–Des 2022 dipakai hanya untuk menghitung sinyal dan ATR. Tidak ada trade atau hasil dari periode itu. Data 2020 sampai November 2021 tetap tidak dipakai.

### 3.3 Yang sudah diketahui sebelum run

- **Garis besar harga emas diketahui umum,** termasuk oleh penyusun: naik sampai 2011, turun tajam 2013, naik lagi 2019, dan naik besar 2024 sampai awal 2026. Strategi tren kemungkinan terlihat bagus di validasi dan holdout hanya karena emas naik. Aturan "lolos lemah" di §4.1 dibuat untuk itu.
- **Terlihat saat mencari literatur:** ringkasan [satu preprint](https://arxiv.org/html/2511.08571v1) yang mengklaim hasil sangat baik untuk futures emas 2015–2025, dengan metode yang jauh lebih rumit, dan [uji market timing emas](https://quantpedia.com/an-extensive-test-of-market-timing-strategies-in-the-gold-market/) tanpa angka hasil. Keduanya tidak dibuka dan tidak dipakai untuk memilih parameter.
- Holdout karena itu hanya konfirmasi. Uji yang benar-benar baru tetap forward test demo.

### 3.4 Data yang masih diperlukan

Tiap baris butuh izin owner sendiri. Belum ada yang diunduh.

| Data | Kapan |
|---|---|
| Suku bunga *effective federal funds rate* bulanan 2010–2026 dari situs Fed (bukan data harga) | Sebelum kode dikunci |
| GOLD M15 XM Des 2021–2024 dalam satu berkas tanpa holdout | Hanya bila lolos penemuan |
| GOLD M15 XM 2025–Nov 2026 | Hanya bila lolos validasi |

**Syarat sebelum validasi,** dari rencana lama:

- Owner memutuskan zona waktu XM untuk 2023 ke atas (B18-2023, masih PENDING).
- Pembukaan 2023–2024 dicatat di Phase 04, yang memakai periode itu untuk S01–S05.

## 4. Kriteria lolos dan batas percobaan

### 4.1 Kriteria

Semua harus terpenuhi, di `base` **dan** `biaya_stress`:

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Profit factor | ≥ 1,3 | ≥ 1,3 | ≥ 1,3 |
| Max drawdown | ≤ 15% | ≤ 15% | ≤ 15% |
| Expectancy | > 0,15R | > 0,15R | > 0,15R |
| **Jumlah trade minimum** | **97** | **22** | **21** |
| **t = rata-rata R ÷ (simpangan baku R ÷ √jumlah trade)** | **≥ 2,0** | dilaporkan | dilaporkan |

**Jumlah trade.** Tiga angka pertama sama dengan rencana lama. Syarat 200 trade tidak mungkin tercapai: ketiga tahap digabung pun hanya 154. Usulannya 90% dari jadwal, dibulatkan ke atas. Ini **mengubah keputusan owner 24 Des** bahwa 200 trade tidak punya pengganti, dan validasi serta holdout juga di bawah batas mutlak 100 trade di `metrics.py`. Owner menyetujuinya khusus untuk rencana ini pada 29 Des 2026 (K2), sebelum review. `metrics.py` dan strategi lain tetap memakai 200.

**Pengganti ketatnya adalah t ≥ 2,0.** Tanpa itu, strategi tanpa keunggulan lolos penemuan 11% dari waktu. Dengan itu peluangnya sekitar 1–1,5%, lebih ketat daripada 3% di rencana lama. **Itu hanya berlaku di penemuan.**

**Validasi dan holdout tetap lemah.** Dengan 23–24 trade, strategi tanpa keunggulan lolos sekitar 27–28% di tiap tahap. Lolos di sana bukan bukti kuat. **Seluruh rangkaian H2 jauh lebih longgar daripada rencana lama:** peluang lolos palsu di ketiga tahap sekitar 0,1%, dibanding sekitar 0,002%.

**Pembanding "selalu BUY".** Aturan, SL dan biaya sama, tetapi arahnya selalu BUY. Dijalankan bersama setiap run, hanya sebagai keterangan, dan tidak pernah bisa dipilih sebagai strategi. Bila H2 lolos validasi atau holdout tetapi expectancy-nya **tidak minimal 0,05R di atas** pembanding di `biaya_stress` (angka belum dibulatkan), statusnya **LOLOS LEMAH**: hasilnya bisa saja hanya kenaikan emas.

- LOLOS LEMAH di validasi: **H2 berhenti,** dan holdout tidak dibuka.
- LOLOS LEMAH di holdout: H2 berhenti, dan hasilnya tidak bisa menjadi dasar usul demo.

### 4.2 Batas percobaan

| Langkah | Run | Bila lolos | Bila gagal |
|---|---|---|---|
| 1 | H2-A, penemuan | Langkah 2 | **H2 berhenti.** H2-B tidak dijalankan. |
| 2 | H2-B, penemuan | Pilih satu | H2-A yang maju |
| 3 | Calon terpilih, validasi | Langkah 4 | **H2 berhenti,** juga bila LOLOS LEMAH |
| 4 | Calon terpilih, holdout | Usul demo | **H2 berhenti,** juga bila LOLOS LEMAH |

- **Memilih:** H2-A maju, kecuali expectancy H2-B lebih tinggi minimal 0,05R **dan** max drawdown-nya tidak lebih besar, dari `biaya_stress` yang belum dibulatkan. Yang tidak terpilih ditutup dan bukan cadangan.
- **Satu run per strategi per tahap,** paling banyak 4 run: 2 penemuan, 1 validasi dan 1 holdout. Pembanding ikut di run yang sama dan tidak dihitung sendiri.
- Hasil per tahun, BUY dan SELL terpisah, jumlah SL, total swap dan pembanding dilaporkan sebagai keterangan. Bagian yang kebetulan bagus tidak boleh dijadikan strategi.

**Run rusak dan ulangan.** Isinya sama dengan [§4.2 rencana lama](https://github.com/2013tib-droid/Xauusd/blob/5395e35/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#42-batas-percobaan), dan tabel ini yang berlaku. Angka hasil berarti semua keluaran kinerja, termasuk jumlah trade. Bila ragu, angka dianggap sudah terlihat.

| Keadaan | Yang boleh dilakukan |
|---|---|
| Run berhenti sebelum ada angka yang terlihat | Diulang satu kali dengan SHA yang sama, dicatat, dan tidak masuk hitungan. Bila berhenti lagi, perlu izin tertulis baru. |
| Angka penemuan atau validasi sudah terlihat | Tidak diulang, kecuali IQA dari sesi lain membuktikan ada bug. Perlu izin tertulis dan SHA baru, paling banyak satu kali per run. Validasi hanya boleh diulang bila bug itu tidak menyentuh penemuan **dan** holdout belum dibuka. |
| Angka holdout sudah terlihat | Tidak pernah diulang. Bila ada bug, hasilnya tidak sah dan H2 tidak lolos. |
| Bug penemuan ditemukan sesudah validasi atau holdout dibuka, atau bug validasi sesudah holdout dibuka | Tidak diulang. Hasilnya tidak sah dan H2 berhenti. |
| Bug H2-A ditemukan sesudah H2-B jalan, sebelum validasi | Hasil keduanya tidak sah. Mulai lagi dari H2-A dengan izin baru, hanya bila keduanya belum pernah diulang. |
| Jatah ulangan habis, lalu ada bug lagi | Hasilnya tidak sah dan H2 berhenti |

- Satu tahap dianggap dibuka sejak run pertamanya dimulai. Perbaikan bug tidak boleh mengubah aturan.
- **Batas mutlak termasuk ulangan karena bug: 7 run** (4 penemuan, 2 validasi, 1 holdout). Tanpa bug yang terbukti, batasnya tetap 4.

### 4.3 Seberapa besar peluangnya

Simulasi acak **tanpa data harga**, dengan aturan §2 dan `biaya_stress`. Sharpe adalah keunggulan tahunan di atas bunga, sebelum biaya broker.

| Keunggulan sebenarnya | Expectancy | Lolos penemuan tanpa syarat t | **Lolos penemuan** | Lolos ketiga tahap |
|---|---|---|---|---|
| Tidak ada (Sharpe 0) | −0,13R | 2% | 0,1% | < 0,1% |
| Impas sesudah biaya (0,32) | −0,01R | 11% | 1% | 0,1% |
| **Rata-rata literatur (0,4)** | **+0,03R** | **16%** | **2%** | **0,2%** |
| 0,6 | +0,11R | 34% | 8% | 1% |
| 0,8 | +0,18R | 53% | 18% | 4% |
| 1,0 | +0,29R | 76% | 39% | 15% |

**Simulasi kedua, dari [review](https://github.com/2013tib-droid/Xauusd/pull/232#issuecomment-8171818103),** dengan kode dan asumsi volatilitas sendiri. SL 2N-nya rata-rata $30–36, bukan $42.

| Keunggulan sebenarnya | Lolos penemuan | Lolos ketiga tahap |
|---|---|---|
| Tidak ada (Sharpe 0) | 0,1–0,3% | ≤ 0,01% |
| Tepat 0R sesudah biaya | 1,4–1,5% | ± 0,1% |
| **Rata-rata literatur (0,4)** | **3–4%** | **0,3–0,5%** |
| 0,6 | 9–11% | 2% |
| 0,8 | 22–31% | 6–10% |
| 1,0 | 42–54% | 16–25% |

Kedua simulasi memakai 1R tanpa swap. Menurut review, memasukkan swap ke 1R hampir tidak mengubah peluang lolos penemuan (diuji pada Sharpe 0,4 dan 0,8). Angka literatur 0,4 juga sebelum biaya transaksi.

**Artinya:** H2 baru punya peluang wajar bila tren emas lebih dari dua kali sekuat rata-rata pasar di literatur. **Gagal di sini tidak membuktikan idenya salah,** dan lolos pun belum bukti kuat. Penyebabnya jumlah trade yang sedikit dan biaya broker, terutama swap, yang bersama-sama memakan sekitar 0,3 Sharpe. Melonggarkan syarat t tidak menolong: expectancy yang diharapkan pun jauh di bawah 0,15R.

**Asumsi simulasi:** gerak harian rata-rata 1% dengan volatilitas berubah-ubah dan ekor tebal, 21 hari per bulan, 24 langkah per hari, 60 hari pemanasan ATR, bulan saling bebas, biaya $0,68 pada harga $1.300, dan selisih swap 4,3% per tahun (rata-rata BUY dan SELL). 60.000 trade per baris dan 40.000 riwayat per tahap. "Lolos ketiga tahap" adalah hasil kali ketiganya. Skripnya tidak disimpan di repo, dan IQA sebaiknya membuat hitungan sendiri.

## 5. Lot minimum dan modal

Pada [rerun 25 Des](../riset_diagnostik_m15_20261223/HASIL_RUN_ULANGAN_20261225.md) (akun $1.000, risiko 1%), lot minimum melewatkan 18 setup breakout, 235 trend dan 47 smc di `biaya_stress`. Stop harian jauh lebih lebar daripada stop M15 di sana.

**Perkiraan lebar SL (2N), tanpa membuka data harga:**

| Cara | N harian | SL 2N |
|---|---|---|
| ATR M15 $8–14 dari TRADING_PLAN §3.2 × √92 bar per hari | $77–134 | **$153–269** |
| Harga $3.717,55 (11 Des 2026, di luar periode holdout), volatilitas 15–30% per tahun, N ≈ 1,6 × gerak harian | $56–112 | **$112–225** |
| Asumsi 2010–2019: harga $1.300, volatilitas 16% | ± $21 | ± $42 |

**Modal minimum untuk satu posisi,** (SL + $0,205) × ons minimum ÷ risiko. **Belum termasuk perkiraan swap,** yang sejak revisi ini masuk 1R. Untuk BUY di harga sekarang itu menambah sekitar $23 per ons, jadi modalnya 8–21% lebih besar:

| Produk, minimum | Risiko | SL $110 | SL $150 | SL $200 | SL $270 |
|---|---|---|---|---|---|
| **XM Standard, 1 oz** | 1% | $11.021 | $15.021 | $20.021 | $27.021 |
| | 0,5% | $22.041 | $30.041 | $40.041 | $54.041 |
| | 0,25% (live tahap awal, §8) | $44.082 | $60.082 | $80.082 | $108.082 |
| 0,1 oz | 0,5% | $2.204 | $3.004 | $4.004 | $5.404 |
| | 0,25% | $4.408 | $6.008 | $8.008 | $10.808 |
| 0,01 oz | 0,5% | $220 | $300 | $400 | $540 |
| | 0,25% | $441 | $601 | $801 | $1.081 |

**Modal yang direncanakan.** Repo tidak mencatat angka modal pilot tersendiri. Yang ada: akun di bawah $1.000 di TRADING_PLAN dan contoh $1.000 di [panduan forward test](../../docs/FORWARD_TEST.md). SL terbesar yang muat di $1.000 dengan 1 oz:

| Risiko 1% | 0,5% | 0,25% |
|---|---|---|
| $9,79 | $4,79 | $2,29 |

**Kesimpulan: tidak bisa. Ini risiko utama H2.**

- Semua setup akan terlewat di akun $1.000. Memaksa 0,01 lot berarti risiko sekitar 11–27% modal per trade, yang dilarang.
- Mempersempit SL supaya muat juga tidak boleh (§3.2), dan akan mengubah strateginya.
- Akun demo $10.000 pun tidak cukup: SL terbesarnya $49,79 pada risiko 0,5%.
- **Satu-satunya jalan dengan modal sekitar $1.000 adalah produk minimum 0,01 oz.** Produk itu [belum terbukti](../XAUUSD_SMALL_CAPITAL_FEASIBILITY_20261214.md), dan [demo Micro tidak tersedia di portal XM owner](../XAUUSD_OWNER_EXECUTION_20261209.md). Spread dan swap-nya juga bisa lebih mahal.

**Swap pada harga sekarang.** BUY 0,01 lot membayar sekitar $23 per bulan. Dengan SL $200 itu 0,11R per trade, atau sekitar tiga perempat syarat expectancy.

**Waktu validasi.** §8 meminta 30 trade di demo, lalu 30 trade live 0,25%. Dengan satu trade per bulan, itu sekitar **2,5 tahun untuk tiap langkah**.

**Kenapa akun riset $200.000.** Saat risiko dipotong setengah, akun $180.000 masih menampung SL sampai sekitar $450, atau sekitar $420 sesudah perkiraan swap BUY di `biaya_stress`. Pembulatan lot tetap terasa di harga sekarang: SL $200 hanya memakai sekitar 80% risiko, jadi DD terlihat lebih kecil daripada seharusnya. Akun $10.000 dari rencana lama akan melewatkan banyak setup, sehingga yang teruji adalah lot minimum, bukan idenya. **Bila lolos, hasilnya tidak berlaku untuk akun $1.000.**

## 6. Yang perlu diubah atau ditambah di kode

Hanya daftar. Tidak ada yang ditulis sekarang, dan penulisannya butuh izin tersendiri.

1. Modul riset terpisah untuk H2, seperti `xauusd/riset_h1/`. Strategi lama dan H1 tidak disentuh.
2. Penyusun candle harian 17.00 New York dan close bulanan dari M15, tanpa lookahead.
3. Sinyal H2-A dan H2-B, N 20 hari, dan pembanding "selalu BUY".
4. Jadwal pergantian bulanan dengan kalender U3. Kolom `entry_at` dan `exit_at` yang sudah ada di engine kemungkinan bisa dipakai.
5. Trade tanpa TP. Engine sekarang mewajibkan TP dan RR minimum.
6. Swap berupa persen nilai posisi, berbeda untuk BUY dan SELL, mengikuti suku bunga, pada 17.00 New York dengan DST. Engine sekarang memakai angka dolar tetap, satu nilai untuk dua arah, jam UTC tetap, dan mewajibkan time stop.
7. Perkiraan swap di 1R sampai hari pergantian berikutnya (§2.4). Engine sekarang menghitungnya dari jendela time stop.
8. Berkas suku bunga Fed beserta SHA-256 dan sumbernya.
9. Penjaga tahap: periode §3. `periksa_bar` H1 menolak semua bar di luar tahap, jadi H2 butuh versi sendiri, dengan Des 2021–Des 2022 ditolak untuk trade tetapi diterima untuk pemanasan.
10. Kriteria §4.1: jumlah trade per tahap, t, wajib lolos di dua skenario, dan status LOLOS LEMAH. Ambang bawaan `metrics.py` tidak diubah.
11. Tes dengan data sintetis untuk lookahead, SL yang terlompati, swap Rabu, bar hilang dan DST.
12. Bila engine bersama ikut berubah: fixture web dan `parity.mjs` harus tetap hijau, dan hasil H1 tidak boleh berubah.
13. Status per bulan untuk percobaan ulang (§2.3): batal begitu ada entry atau SL terlewati.
14. Partial, breakeven, trailing dan time stop dimatikan. `metrics.passes()` tidak dipakai, karena menolak di bawah 200 trade.
15. **Pagar K1:** briefing, forward test dan CLI utama tidak boleh mengimpor modul H2, dan ada tes yang mengunci itu.
16. Harga, arah dan hasil dari periode pemanasan tidak dicetak.

## 7. Aturan berhenti

| Keadaan | Akibat |
|---|---|
| Pengecualian §7 atau keputusan lain di §8 ditolak | H2 tidak dijalankan. Tidak ada jatah terpakai. |
| LOLOS LEMAH di validasi atau holdout | H2 berhenti ([§4.1](#41-kriteria)). |
| H2-A gagal di penemuan | H2 berhenti. H2-B, validasi dan holdout tidak dibuka. |
| Calon terpilih gagal di validasi | H2 berhenti. Holdout tidak dibuka. |
| Calon terpilih gagal di holdout | H2 berhenti. Tidak ada data lama yang tersisa untuk menguji ide baru. |
| SHA tidak cocok, `cekdata` JANGAN LANJUT, atau ada bar di luar tahap | Berhenti dan lapor sebelum run |

**Sesudah H2 gagal:**

- Tidak ada penyetelan: periode sinyal, kelipatan SL, jam, arah, biaya, risiko, ambang atau periode data.
- Tidak ada varian ketiga, BUY saja, filter tambahan, atau pasar lain sebagai penyelamat.
- **Seluruh ide tren bulanan XAU/USD ditutup,** yaitu arah dari return 1–12 bulan yang ditahan sekitar sebulan, dengan nama, SL, sumber atau periode data apa pun. Itu termasuk data 2003–2009 di [§3.1](#31-bolehkah-20102019-dipakai-lagi).
- Riset strategi XAU/USD berhenti dan trading tetap NO-GO. Memulai lagi dengan **ide lain** butuh keputusan owner, dokumen baru, dan data penemuan yang belum pernah dipakai. 2010–2019 tidak boleh dipakai lagi.
- Hasil gagal dilaporkan lengkap, dan direview seketat hasil lolos.

**Lolos juga bukan izin trading.** Langkah berikutnya hanya usul forward test demo dan pasal baru di TRADING_PLAN.

## 8. Keputusan owner

**Keputusan terakhir, 29 Des 2026 sesudah [review](https://github.com/2013tib-droid/Xauusd/pull/232#issuecomment-8171818103): "Perbaiki lalu tahan H2".** Ini menggantikan jawaban K0 sebelumnya ("Lanjutkan H2"). H2 ditahan sampai owner memutuskan lain. Usulan penyusun: sampai akun minimum 0,01 oz terbukti.

K1–K4 dijawab **sebelum review** ("Izinkan K1 untuk riset", "Setujui K2 sampai K4"). Review mengubah isi K1, K2 dan K4, jadi ketiganya **menunggu persetujuan ulang**. "Perbaiki lalu tahan H2" tidak dibaca sebagai persetujuan ulang itu. Persetujuannya baru diperlukan bila H2 dibuka lagi.

| # | Pertanyaan | Usulan di dokumen ini |
|---|---|---|
| **K0** ☑ | Lanjut, tahan atau berhenti? **Dijawab: tahan.** | Tahan sampai akun minimum 0,01 oz terbukti. Bila lolos sekarang pun, H2 tidak bisa dijalankan dengan $1.000. |
| **K1** ☐ ulang | Pengecualian khusus riset untuk pasal di §2.5, terutama menahan posisi melewati berita dan akhir pekan? **Dijawab sebelum review: diizinkan.** | Perlu, kalau tidak H2 tidak dijalankan. **Berubah:** empat baris † di §2.5. |
| **K2** ☐ ulang | Jumlah trade minimum 97 / 22 / 21, ditambah t ≥ 2,0, menggantikan 200? **Dijawab sebelum review: disetujui.** | Ya. **Berubah:** diketahui bahwa seluruh rangkaian lebih longgar daripada rencana lama, dan aturan LOLOS LEMAH diperketat (§4.1). |
| **K3** ☑ | 2010–2019 dipakai sekali lagi, dan Des 2021–Des 2022 hanya untuk pemanasan? **Dijawab: disetujui.** | Ya, dengan syarat §3 |
| **K4** ☐ ulang | Risiko 0,5% dengan akun hitungan $200.000 dan model swap §2.4? **Dijawab sebelum review: disetujui.** | Ya. **Berubah:** perkiraan swap masuk 1R, dan rumus swap per malam ditulis lengkap. |

## 9. Urutan izin

Persetujuan satu langkah bukan izin untuk langkah berikutnya.

**Sekarang ditahan.** Langkah 2 dan seterusnya baru berjalan bila owner membuka H2 lagi.

1. Review oleh sesi lain: [selesai atas `94d57c2`](https://github.com/2013tib-droid/Xauusd/pull/232#issuecomment-8171818103), PASS WITH CONDITIONS. Perbaikan W1–W10 masih perlu diperiksa sesi yang bukan penulisnya.
2. Owner membuka H2 lagi dan menyetujui ulang K1, K2 dan K4, lalu memberi izin penguncian yang menyebut SHA. Sejak itu §2–§5 dan §7 tidak boleh diubah.
3. Izin menulis kode dan mengunduh suku bunga Fed. Kode hanya diuji dengan data sintetis, lalu direview dan dikunci.
4. Izin tertulis run H2-A yang menyebut SHA dokumen, kode dan data. Tabel di bawah diisi sebelum run.
5. Run, laporan dan review. H2-B, validasi dan holdout masing-masing butuh izin sendiri.

**Catatan percobaan.** Baris tidak boleh dihapus.

| Strategi | Tahap | Percobaan | SHA dokumen / kode / data | Izin owner | Hasil |
|---|---|---|---|---|---|
| H1 (rencana lama) | Penemuan 2010–2019 | 1 | lihat rencana lama §4.3 | ada | GAGAL |
| H2-A | Penemuan 2010–2019 | 0 dari 1 | — | — | — |
| H2-B (hanya bila H2-A lolos) | Penemuan 2010–2019 | 0 dari 1 | — | — | — |
| Calon terpilih | Validasi | 0 dari 1 | — | — | — |
| Calon terpilih | Holdout | 0 dari 1 | — | — | — |

## 10. Di luar dokumen ini

Feature freeze, TRADING_PLAN, engine, briefing dan semua safety gate tidak berubah. B22d, S15, V0a, L8 dan pilot tetap HOLD. Trading tetap NO-GO.
