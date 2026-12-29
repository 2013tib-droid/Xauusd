# Rencana riset H2: tren bulanan XAU/USD

29 Des 2026 · Status: **DRAFT, belum direview, belum dikunci** · Dokumen saja: tidak ada data harga yang dibuka atau diunduh, tidak ada backtest, tidak ada kode yang diubah · Bukan izin kode, unduhan, run, demo atau live

**Dasar.** H1 [gagal di penemuan](https://github.com/2013tib-droid/Xauusd/pull/230) dan [rencana lama](../riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md), terkunci di `5395e35`, berhenti di situ. Owner memilih lanjut dengan rencana baru pada 29 Des 2026, dengan arah trend following harian/mingguan. Rencana lama tidak diubah.

**Soal nama.** "H2" di rencana lama adalah ide real yield yang sudah dicoret. H2 di sini ide lain, dan ide lama itu tidak dihidupkan lagi.

## Isi singkat

- **Ide:** sekali sebulan, ikuti arah emas selama 12 bulan terakhir (**H2-A**). Satu varian, **H2-B**, memakai suara terbanyak dari arah 1, 3 dan 12 bulan. H2-B hanya dijalankan bila H2-A lolos penemuan.
- **Risiko utama: H2 tidak bisa dijalankan dengan akun $1.000.** Pada harga sekarang, SL-nya kira-kira $110–270. Satu trade 0,01 lot berarti risiko 11–27% modal ([§5](#5-lot-minimum-dan-modal)).
- **Peluang lolosnya kecil, walaupun idenya benar.** Bila emas punya keunggulan tren sebesar rata-rata di literatur, peluang lolos penemuan hanya sekitar 2% ([§4.3](#43-seberapa-besar-peluangnya)). Satu pasar memberi terlalu sedikit trade, dan biaya menginap memakan sebagian besar keunggulannya.
- **H2 bertentangan dengan beberapa pasal TRADING_PLAN,** terutama blackout berita §7. Owner memberi pengecualian khusus riset ([§2.5](#25-pertentangan-dengan-trading_plan)).
- **Saran penyusun:** review dokumen ini, lalu tahan. Jangan menulis kode atau menjalankan run sebelum ada akun dengan minimum 0,01 oz yang terbukti ([§8](#8-keputusan-owner)).
- **Keputusan owner 29 Des 2026 atas K0: "Lanjutkan H2".** Saran di atas tidak diikuti.
- **Keputusan owner 29 Des 2026 atas K1: "Izinkan K1 untuk riset".** Pengecualian di [§2.5](#25-pertentangan-dengan-trading_plan) berlaku hanya untuk riset H2.
- **Keputusan owner 29 Des 2026 atas K2–K4: "Setujui K2 sampai K4",** sesuai usulan di [§8](#8-keputusan-owner) dan sebelum review. Review dan penguncian masih menunggu, jadi belum ada izin kode, unduhan atau run.

## 1. Hipotesis dan dasarnya

**Hipotesis.** Arah harga emas selama 12 bulan terakhir cenderung berlanjut satu bulan berikutnya, cukup besar untuk menutup biaya broker ritel.

**Alasan ekonomis** menurut literatur: pasar mula-mula bereaksi terlalu lambat terhadap informasi, lalu bereaksi berlebihan.

| Sumber | Yang dipakai atau diperhatikan |
|---|---|
| Moskowitz, Ooi dan Pedersen (2012), [Time Series Momentum](https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250) | Return berlanjut 1–12 bulan, lalu sebagian berbalik. Sinyalnya 12 bulan, ditahan 1 bulan, pada [58 instrumen, 1985–2009](https://www.aqr.com/insights/datasets/time-series-momentum-original-paper-data). [Semua instrumen positif, 52 di antaranya signifikan](https://research.cbs.dk/files/58851003/time_series_momentum_lasse_heje.pdf). |
| Hurst, Ooi dan Pedersen (2017), [A Century of Evidence on Trend-Following Investing](https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing) | 67 pasar sejak 1880. Rata-rata return positif di setiap pasar, dengan [Sharpe rata-rata sekitar 0,4 per pasar](https://thetabruv.com/risorse/cta/09-hurst-century-of-evidence.pdf). |

**Bukti yang melemahkan H2:**

| Sumber | Akibatnya |
|---|---|
| Huang, Li, Wang dan Zhou (2020), [Is it there?](https://profiles.wustl.edu/en/publications/time-series-momentum-is-it-there/) | Bila tiap aset diuji sendiri, buktinya lemah, di dalam maupun di luar sampel. **H2 menguji tepat satu aset.** |
| Kim, Tse dan Wald (2016), [volatility scaling](https://ideas.repec.org/a/eee/finmar/v30y2016icp103-124.html) | Hasil makalah 2012 sebagian besar berasal dari penskalaan volatilitas. Tanpa itu, hasilnya mirip beli dan tahan. |
| AQR (2019), [You Can't Always Trend When You Want](https://www.aqr.com/Insights/Research/White-Papers/You-Cant-Always-Trend-When-You-Want) | Trend following lemah pada 2010-an, yaitu periode penemuan H2, karena gerak pasar besar lebih jarang. |

Kekuatan trend following di literatur berasal dari puluhan pasar yang digabung. Satu pasar jauh lebih berisik.

**Batas pembacaan.** Semua sumber dibaca dari abstrak dan kutipan hasil pencarian. Naskah lengkapnya diblokir jaringan sesi ini. Gabungan sinyal 1, 3 dan 12 bulan terbaca di ringkasan makalah AQR 2019, tetapi belum terkonfirmasi untuk makalah 2017. IQA perlu mencocokkan parameter §2 dengan naskah asli sebelum dokumen dikunci. Sharpe khusus emas tidak ditemukan.

**Beda dengan strategi yang dipensiunkan.** `trend` M15 dan S01 masuk saat harga kembali ke EMA dan ditahan beberapa jam. H2 tidak memakai EMA, ADX, pola candle atau level tembusan. Pemicunya hanya tanda return 12 bulan, diputuskan sekali sebulan. Keduanya tetap satu ide besar, yaitu mengikuti tren, jadi kegagalan `trend` M15 menambah alasan untuk ragu.

## 2. Aturan

Semua angka di bawah berasal dari literatur, TRADING_PLAN atau spesifikasi broker. Tidak ada yang dicari dari data harga, dan nilai lain tidak diuji.

### 2.1 Sinyal

| Hal | Aturan |
|---|---|
| Candle harian | Disusun dari M15 bid, dari 17.00 sampai 17.00 New York berikutnya, bertanggal hari penutupannya. Sesi Minggu malam masuk ke hari Senin. |
| Close bulanan | Close candle harian terakhir yang tanggalnya masih di bulan itu |
| **H2-A** | R12 = close bulan lalu ÷ close bulanan 12 bulan sebelumnya − 1. R12 > 0 → BUY. R12 < 0 → SELL. |
| **H2-B** | Tanda return 1, 3 dan 12 bulan dengan cara yang sama. Suara terbanyak menentukan arah. |
| Nilai tepat nol | H2-A: tidak ada trade bulan itu. H2-B: suaranya nol, dan bila jumlahnya nol tidak ada trade. |
| N | ATR(20) harian dengan perataan Wilder, sampai candle close bulanan itu |

H2-B menyederhanakan makalah AQR, yang membagi ukuran posisi rata ke tiga sinyal. Di sini hanya arahnya yang dipakai, dengan ukuran penuh. Sinyal memakai return harga, bukan return di atas bunga seperti di makalah.

### 2.2 Entry dan exit

| Hal | Aturan |
|---|---|
| Hari pergantian | Hari Senin–Jumat pertama di bulan baru yang bukan libur bank Inggris atau bursa AS (kalender U3) |
| Tutup posisi lama | Open bar **14.00 WIB** di hari pergantian |
| Entry baru | Open bar **14.15 WIB** di hari yang sama, sesudah candle M15 14.00 tutup. Ini awal sesi London di TRADING_PLAN §2, supaya tidak masuk saat rollover. |
| Arah sama dengan bulan lalu | Tetap ditutup dan dibuka lagi. Tiap bulan satu trade dengan SL, lot dan biaya sendiri. |
| **SL** | Close bar 14.00 WIB ∓ **2 × N**, dipasang bersamaan dengan entry dan tidak digeser. Kelipatan dan periodenya dari aturan Turtle (N 20 hari, stop 2N), yang baru dibaca dari [sumber sekunder](https://www.mql5.com/en/articles/23448). |
| Sesudah SL kena | Tidak ada entry sampai bulan berikutnya |
| TP, partial, breakeven, trailing | Tidak ada. Kedua makalah tidak memakainya. |
| Posisi | Maksimal satu. Tidak ada tambah posisi, grid atau martingale. |

**SL adalah penyimpangan dari literatur.** Setahu penyusun, kedua makalah tidak memakai stop. TRADING_PLAN §3.4 mewajibkannya. Dalam simulasi §4.3, SL 2N kena di sekitar separuh trade, jadi yang diuji bukan strategi makalah yang persis sama.

### 2.3 Bila data atau jamnya tidak biasa

| Keadaan | Aturan |
|---|---|
| Bar 14.00 WIB tidak ada saat harus tutup | Ditutup di open bar pertama sesudahnya, ditandai `tutup_terlambat` |
| Bar 14.15 tidak ada, posisi lama belum tertutup sebelum 14.15, atau 14.15 ada di jendela blackout §7 | Entry dicoba lagi pukul 14.15 WIB di hari berikutnya yang memenuhi syarat, paling banyak sampai hari ke-5. Sesudah itu bulan tersebut dilewati. SL dihitung ulang dari bar 14.00 hari itu, sedangkan arah dan N tetap. |
| SL sudah terlewati di open entry | Tidak ada trade bulan itu |
| Harga melompati SL | Keluar di open bar itu ditambah slippage, jadi rugi bisa lebih dari 1R |
| SL dan jam tutup di bar yang sama | Open sudah melewati SL → SL. Selain itu → jam tutup. |
| Data tahap habis | Ditutup di close bar terakhir |

Batas rugi §3.4 (2R per hari, 4R per minggu) tetap berlaku, tetapi hampir tidak pernah tercapai dengan satu trade per bulan. Risiko dipotong setengah saat DD 10% sampai equity kembali ke puncak lama.

### 2.4 Ukuran posisi dan biaya

- **Risiko 0,5% per trade,** sama dengan rencana lama, dengan pembulatan lot ke bawah. Setup di bawah 0,01 lot dilewati.
- **Akun riset $200.000,** hanya angka hitungan supaya lot minimum tidak ikut menentukan hasil ([§5](#5-lot-minimum-dan-modal)). Owner tidak diminta menyetor.
- **1R** = jarak SL + komisi + slippage keluar. Swap mengurangi hasil tetapi tidak masuk ke 1R, jadi rugi penuh bisa sekitar 1,1R.

| Biaya | `base` | `biaya_stress` |
|---|---|---|
| Spread, komisi per lot, slippage | 0,25 / 7,0 / 0 | 0,375 / 10,5 / 0,10 (sama dengan rencana lama) |
| **Swap BUY per tahun, dari nilai posisi** | suku bunga Fed + 3,2% | suku bunga Fed + 4,8% |
| **Swap SELL per tahun, dari nilai posisi** | 2,5% − suku bunga Fed, minimal 0 | 3,75% − suku bunga Fed, minimal 0 |

- **Asal angka swap.** [Ekspor demo XM 11 Des 2026](../../configs/smallcap_profiles/xm_standard_gold.export_20261211.json): BUY −$74,75 dan SELL +$16,53 per lot per malam pada harga $3.717,55. Itu setara biaya 7,3% dan kredit 1,6% per tahun. Dengan [bunga Fed 4,00–4,25%](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm), selisih broker sekitar 3,2% dan 2,5%. Stress memakai 1,5 kalinya.
- **Kenapa ikut suku bunga.** Swap sekarang terlalu mahal untuk 2010–2019, saat bunga jauh lebih rendah. Swap nol akan terlalu murah. Kredit swap tidak pernah dihitung sebagai untung.
- **Cara menghitung.** Dibebankan pukul 17.00 New York, Rabu tiga kali. Bunga yang dipakai adalah rata-rata *effective federal funds rate* bulan sebelumnya.
- **Kelemahan.** Dasarnya satu ekspor akun demo yang belum dikonfirmasi XM. Swap XM pada 2010–2019 tidak diketahui.

### 2.5 Pertentangan dengan TRADING_PLAN

H2 menahan posisi sampai sebulan, sedangkan rulebook ditulis untuk trade M15 beberapa jam. **TRADING_PLAN tidak diubah oleh dokumen ini.** Riset H2 butuh pengecualian tertulis owner (K1), dan owner memberikannya pada 29 Des 2026, **hanya untuk riset ini**:

| Aturan sekarang | Yang dilakukan H2 |
|---|---|
| **§7: tidak ada posisi terbuka saat rilis penting, tanpa pengecualian** | Posisi tetap terbuka melewati rilis. Larangan **entry** saat blackout tetap dipatuhi. |
| Batasan owner 25 Des: posisi ditutup di hari yang sama | Menginap, termasuk akhir pekan |
| §4: bias H4 dan H1 harus searah | Tidak dipakai. Arah hanya dari §2.1. |
| §5: RR minimum 1,5 | Tidak bisa dihitung, karena tidak ada TP |
| §3.5: partial dan breakeven 1R, time stop 3 jam | Tidak dipakai |

**Kenapa §7 tidak dipatuhi saja.** Kalender U3 mencatat rata-rata 68 rilis dan 21 acara Ketua Fed per tahun pada 2011–2019. Tutup dan buka lagi di setiap acara menambah biaya stress sampai sekitar 0,12R per trade (89 × $0,68 ÷ 12, dengan SL $42). Itu hampir seluruh syarat 0,15R, jadi gagalnya bisa diperkirakan tanpa run.

**Batas pengecualian K1.** Berlaku untuk run riset H2 saja. Demo, live, briefing dan strategi lain tetap mengikuti TRADING_PLAN sepenuhnya, termasuk flat saat blackout. Bila H2 lolos semua tahap, memakainya di demo tetap butuh perubahan TRADING_PLAN tersendiri. Bila pengecualian ini dicabut sebelum run, H2 tidak dijalankan dan tidak ada jatah yang terpakai.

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

**Jumlah trade.** Tiga angka pertama sama dengan rencana lama. Syarat 200 trade tidak mungkin tercapai: ketiga tahap digabung pun hanya 154. Usulannya 90% dari jadwal, dibulatkan ke atas. Ini **mengubah keputusan owner 24 Des** bahwa 200 trade tidak punya pengganti, dan validasi serta holdout juga di bawah batas mutlak 100 trade di `metrics.py`. Owner menyetujuinya khusus untuk rencana ini pada 29 Des 2026 (K2). `metrics.py` dan strategi lain tetap memakai 200.

**Pengganti ketatnya adalah t ≥ 2,0.** Tanpa itu, strategi tanpa keunggulan lolos penemuan 11% dari waktu. Dengan itu peluangnya sekitar 1%, lebih ketat daripada 3% di rencana lama.

**Validasi dan holdout tetap lemah.** Dengan 23–24 trade, strategi tanpa keunggulan lolos sekitar 27% di tiap tahap. Lolos di sana bukan bukti kuat.

**Pembanding "selalu BUY".** Aturan, SL dan biaya sama, tetapi arahnya selalu BUY. Dijalankan bersama setiap run, hanya sebagai keterangan, dan tidak pernah bisa dipilih sebagai strategi. Bila H2 lolos validasi atau holdout tetapi expectancy-nya **tidak lebih tinggi** dari pembanding di `biaya_stress`, statusnya **LOLOS LEMAH**: hasilnya bisa saja hanya kenaikan emas. Status itu tidak otomatis membuka langkah berikutnya, dan perlu keputusan tertulis owner.

### 4.2 Batas percobaan

| Langkah | Run | Bila lolos | Bila gagal |
|---|---|---|---|
| 1 | H2-A, penemuan | Langkah 2 | **H2 berhenti.** H2-B tidak dijalankan. |
| 2 | H2-B, penemuan | Pilih satu | H2-A yang maju |
| 3 | Calon terpilih, validasi | Langkah 4 | **H2 berhenti** |
| 4 | Calon terpilih, holdout | Usul demo | **H2 berhenti** |

- **Memilih:** H2-A maju, kecuali expectancy H2-B lebih tinggi minimal 0,05R **dan** max drawdown-nya tidak lebih besar, dari `biaya_stress` yang belum dibulatkan. Yang tidak terpilih ditutup dan bukan cadangan.
- **Satu run per strategi per tahap,** paling banyak 4 run.
- **Run rusak dan ulangan** mengikuti [§4.2 rencana lama di `5395e35`](https://github.com/2013tib-droid/Xauusd/blob/5395e35/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#42-batas-percobaan), dengan H1 dibaca H2-A dan H1-T6 dibaca H2-B. Holdout tidak pernah diulang.
- Hasil per tahun, BUY dan SELL terpisah, jumlah SL, total swap dan pembanding dilaporkan sebagai keterangan. Bagian yang kebetulan bagus tidak boleh dijadikan strategi.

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

**Modal minimum untuk satu posisi,** (SL + $0,205) × ons minimum ÷ risiko:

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

**Kenapa akun riset $200.000.** Saat risiko dipotong setengah, akun $180.000 masih menampung SL sampai sekitar $450. Akun $10.000 dari rencana lama akan melewatkan banyak setup, sehingga yang teruji adalah lot minimum, bukan idenya. **Bila lolos, hasilnya tidak berlaku untuk akun $1.000.**

## 6. Yang perlu diubah atau ditambah di kode

Hanya daftar. Tidak ada yang ditulis sekarang, dan penulisannya butuh izin tersendiri.

1. Modul riset terpisah untuk H2, seperti `xauusd/riset_h1/`. Strategi lama dan H1 tidak disentuh.
2. Penyusun candle harian 17.00 New York dan close bulanan dari M15, tanpa lookahead.
3. Sinyal H2-A dan H2-B, N 20 hari, dan pembanding "selalu BUY".
4. Jadwal pergantian bulanan dengan kalender U3. Kolom `entry_at` dan `exit_at` yang sudah ada di engine kemungkinan bisa dipakai.
5. Trade tanpa TP. Engine sekarang mewajibkan TP dan RR minimum.
6. Swap berupa persen nilai posisi, berbeda untuk BUY dan SELL, mengikuti suku bunga, pada 17.00 New York dengan DST. Engine sekarang memakai angka dolar tetap, satu nilai untuk dua arah, jam UTC tetap, dan mewajibkan time stop.
7. 1R tanpa swap (§2.4). Engine sekarang memasukkan perkiraan swap ke anggaran risiko.
8. Berkas suku bunga Fed beserta SHA-256 dan sumbernya.
9. Penjaga tahap: periode §3, dengan Des 2021–Des 2022 ditolak untuk trade tetapi diterima untuk pemanasan.
10. Kriteria §4.1: jumlah trade per tahap, t, wajib lolos di dua skenario, dan status LOLOS LEMAH. Ambang bawaan `metrics.py` tidak diubah.
11. Tes dengan data sintetis untuk lookahead, SL yang terlompati, swap Rabu, bar hilang dan DST.
12. Bila engine bersama ikut berubah: fixture web dan `parity.mjs` harus tetap hijau, dan hasil H1 tidak boleh berubah.

## 7. Aturan berhenti

| Keadaan | Akibat |
|---|---|
| Pengecualian §7 atau keputusan lain di §8 ditolak | H2 tidak dijalankan. Tidak ada jatah terpakai. |
| H2-A gagal di penemuan | H2 berhenti. H2-B, validasi dan holdout tidak dibuka. |
| Calon terpilih gagal di validasi | H2 berhenti. Holdout tidak dibuka. |
| Calon terpilih gagal di holdout | H2 berhenti. Tidak ada data lama yang tersisa untuk menguji ide baru. |
| SHA tidak cocok, `cekdata` JANGAN LANJUT, atau ada bar di luar tahap | Berhenti dan lapor sebelum run |

**Sesudah H2 gagal:**

- Tidak ada penyetelan: periode sinyal, kelipatan SL, jam, arah, biaya, risiko, ambang atau periode data.
- Tidak ada varian ketiga, BUY saja, filter tambahan, atau pasar lain sebagai penyelamat.
- Riset strategi XAU/USD berhenti dan trading tetap NO-GO. Memulai lagi butuh keputusan owner, dokumen baru, dan data penemuan yang belum pernah dipakai. 2010–2019 tidak boleh dipakai lagi.
- Hasil gagal dilaporkan lengkap, dan direview seketat hasil lolos.

**Lolos juga bukan izin trading.** Langkah berikutnya hanya usul forward test demo dan pasal baru di TRADING_PLAN.

## 8. Keputusan owner

**K0 dijawab 29 Des 2026: lanjut** (kata-kata owner: "Lanjutkan H2", disampaikan di sesi kerja). Risiko di [§5](#5-lot-minimum-dan-modal) tidak berubah karenanya. **K1 dijawab 29 Des 2026: diizinkan** ("Izinkan K1 untuk riset"), untuk semua baris di tabel §2.5, dengan batas yang tertulis di sana. **K2–K4 dijawab 29 Des 2026: disetujui sesuai usulan** ("Setujui K2 sampai K4").

Persetujuan ini diberikan **sebelum review**. Bila review mengubah angka atau aturan di K1–K4, bagian yang berubah perlu disetujui owner lagi. Kelima jawaban ini belum mengunci dokumen.

| # | Pertanyaan | Usulan di dokumen ini |
|---|---|---|
| **K0** ☑ | Lanjut, tahan atau berhenti? **Dijawab: lanjut.** | Tahan sesudah review, sampai akun minimum 0,01 oz terbukti. Bila lolos sekarang pun, H2 tidak bisa dijalankan dengan $1.000. |
| **K1** ☑ | Pengecualian khusus riset untuk pasal di §2.5, terutama menahan posisi melewati berita dan akhir pekan? **Dijawab: diizinkan.** | Perlu, kalau tidak H2 tidak dijalankan |
| **K2** ☑ | Jumlah trade minimum 97 / 22 / 21, ditambah t ≥ 2,0, menggantikan 200? **Dijawab: disetujui.** | Ya |
| **K3** ☑ | 2010–2019 dipakai sekali lagi, dan Des 2021–Des 2022 hanya untuk pemanasan? **Dijawab: disetujui.** | Ya, dengan syarat §3 |
| **K4** ☑ | Risiko 0,5% dengan akun hitungan $200.000 dan model swap §2.4? **Dijawab: disetujui.** | Ya |

## 9. Urutan izin

Persetujuan satu langkah bukan izin untuk langkah berikutnya.

1. Review dokumen ini oleh sesi lain, termasuk mencocokkan parameter dengan naskah asli.
2. Keputusan K0–K4 **sudah dijawab 29 Des**. Sesudah review: persetujuan ulang bila ada yang berubah, lalu izin penguncian yang menyebut SHA. Sejak itu §2–§5 dan §7 tidak boleh diubah.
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
