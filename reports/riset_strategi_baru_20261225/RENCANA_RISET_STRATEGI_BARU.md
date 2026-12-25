# Rencana riset strategi baru XAUUSD M15

25 Des 2026 · Status: **DRAFT, menunggu review IQA dan izin owner** · Dokumen saja: tidak ada kode, run, atau data yang dibuka atau diunduh

**Keputusan owner 25 Des 2026** (disampaikan di sesi kerja, dicatat di sini):

- breakout, trend dan smc **dipensiunkan** sesudah gagal di #217, dan tidak boleh disetel ulang.
- Pengecualian feature freeze dibuka **hanya untuk riset strategi baru**. Infrastruktur dan pilot tetap freeze, B22d dan L8 tetap HOLD.

**Isi singkat.** Ada tiga hipotesis dengan aturan yang sudah lengkap. Masing-masing diuji satu kali per tahap: 2010–2019, lalu 2023–2024, lalu 2025–2026. Gagal di satu tahap berarti hipotesis itu ditutup. Peluang ketiganya gagal cukup besar, dan itu hasil yang sah.

**Yang diputuskan owner sebelum dokumen ini dikunci:** ukuran akun ([§5](#5-ukuran-akun-dan-lot-minimum)).

## 1. Pelajaran dari #208 dan #217

Sumbernya [laporan #208](../riset_diagnostik_m15_20261223/LAPORAN_IQA_DIAGNOSTIK_M15_2020_2022.md) dan [laporan #217 di `22c5fca`](https://github.com/2013tib-droid/Xauusd/blob/22c5fcadcebb450330c49452c5d5be129b1bda00/reports/riset_diagnostik_m15_20261223/HASIL_RUN_ULANGAN_20261225.md). #217 masih draft dan belum direview independen. Tidak ada analisis ulang di sini.

| `biaya_stress`, 2020–2022 | Trade (≥ 200) | PF (≥ 1,3) | Max DD (≤ 15%) | E (> 0,15R) | Terlewat karena lot minimum |
|---|---|---|---|---|---|
| breakout | 49 ✗ | 0,47 ✗ | 7,2% ✓ | −0,201R ✗ | 18 |
| trend | 152 ✗ | 0,50 ✗ | 19,7% ✗ | −0,282R ✗ | 235 |
| smc | 51 ✗ | 0,39 ✗ | 11,0% ✓ | −0,262R ✗ | 47 |

| Yang tercatat di laporan | Akibatnya untuk rencana ini |
|---|---|
| Ketiganya rugi per trade. Di #217, skenario `base` yang biayanya lebih ringan pun hanya mencapai PF 0,72. Jadi biaya memperburuk hasil, tetapi bukan satu-satunya sebab. | Hipotesis baru harus punya alasan ekonomis, bukan perbaikan dari aturan lama. |
| Breakout dan smc terlalu jarang. Ditambah semua setup yang terlewat karena lot minimum pun, jumlahnya hanya 67 dan 98 dalam tiga tahun. | Jumlah trade diperkirakan sebelum run ([§2.5](#25-perkiraan-jumlah-trade)). |
| Lot minimum membuang lebih banyak setup trend (235) daripada yang diambil (152). | Ukuran akun diputuskan sebelum run ([§5](#5-ukuran-akun-dan-lot-minimum)). |
| #208 terkena bug target harga, sehingga data yang sama dipakai dua kali. | Kode direview dengan data sintetis **sebelum** data asli diunduh ([§6](#6-urutan-izin)). |
| Blackout berita §7 tidak diterapkan karena kalender belum qualified (B3). | Jam trading dipilih di luar jadwal rilis utama AS ([§2.1](#21-aturan-bersama)). |

Laporan itu tidak menjelaskan sebab kerugian per setup, jadi dokumen ini juga tidak menebaknya.

## 2. Tiga hipotesis

Belum ada bukti satu pun menguntungkan. Semua angka ambang di bawah ditetapkan dari aturan yang sudah ada dan hitungan jumlah trade, bukan dari data harga.

### 2.1 Aturan bersama

Berlaku untuk ketiganya, dan dikunci bersama dokumen ini.

| Hal | Aturan |
|---|---|
| Bar | M15, OHLC bid. "Bar 15.00" berarti bar yang dibuka pukul 15.00 dan tutup 15.15. Jam London dan New York mengikuti DST masing-masing (`Europe/London`, `America/New_York`). |
| Entry | Di open bar sesudah bar sinyal tutup. Maksimal satu entry per hari per hipotesis. BUY dan SELL memakai aturan yang simetris. |
| Bias §4 | Bila bias H4 dan H1 berlawanan (harga terhadap EMA 50, periode yang sudah tutup), tidak ada trade. §4 hanya mengecualikan smc, jadi hipotesis baru tidak ikut dikecualikan. |
| ATR | ATR(14) M15 pada bar sinyal. |
| SL dasar | 1,5 × ATR dari close bar sinyal (jarak wajar menurut §3.2). |
| TP | 1,5 × jarak SL, dihitung dari harga entry sebenarnya. |
| Batas gap | Dilewati bila \|open bar entry − close bar sinyal\| > 0,3 × ATR, sama dengan keputusan owner 24 Des. |
| Manajemen posisi | Sama dengan #217: partial 50% di 1R bila lot cukup, breakeven di 1R, tutup sesudah 12 bar (3 jam). Trailing baru mulai di 2R, jadi tidak pernah aktif. |
| Batas rugi | 2R per hari, 4R per minggu, risiko setengah saat drawdown 10%. |
| Tutup paksa | Semua posisi ditutup paling lambat 13.30 New York. |
| Hari tanpa trade | Hari libur bank Inggris, 24 dan 31 Des, serta hari dengan bar yang hilang di jendela sinyal. Daftar tanggalnya dikunci di PR kode. |
| Pemanasan | 30 hari kalender pertama tiap tahap hanya untuk indikator, tanpa trade. Data 2022 tidak dipakai untuk memanaskan 2023. |

**Soal blackout §7.** H2 dan H3 selesai sebelum rilis 08.30 New York. H1 masuk sesudah rilis itu dan selesai sebelum blackout FOMC 14.00. Dua celah tersisa untuk H1:

- Sebagian pernyataan FOMC sekitar 2011–2012 terbit sebelum 14.00. Hari seperti itu dilewati. Tanggal dan jamnya diambil dari situs Fed dan dicek sebelum run.
- Pidato Ketua Fed belum punya kalender yang qualified. Untuk ini hasil H1 bisa lebih optimis daripada kenyataan, dan laporan wajib menyebutnya.

### 2.2 H1 · Pembalikan sesudah lelang emas London sore

**Alasan ekonomis.** Harga acuan emas dunia ditetapkan lewat [lelang pukul 15.00 London](https://www.lbma.org.uk/prices-and-data/lbma-gold-price/lbma-gold-price). Produsen, dana dan bank yang harus bertransaksi di harga itu menumpuk order di sekitarnya. Dealer yang menampung order tersebut menanggung risiko dan meminta imbalan, sehingga harga terdorong sementara lalu kembali.

**Bukti yang ada.** Di pasar valuta, pola naik-lalu-balik di sekitar jam fixing tercatat selama 21 tahun dan dijelaskan lewat risiko persediaan dealer ([Krohn, Mueller dan Whelan, 2024](https://www.bankofcanada.ca/2021/10/staff-working-paper-2021-48/)). Di emas, volume dan volatilitas melonjak saat fixing sore ([Caminschi dan Heaney, 2014](https://ideas.repec.org/a/wly/jfutmk/v34y2014i11p1003-1039.html)).

**Kelemahan.** Pembalikan harga emas sesudah lelang adalah kesimpulan dari pasar valuta, bukan temuan di emas. Mekanisme lelang juga berganti pada [20 Maret 2015](https://www.lbma.org.uk/articles/the-new-lbma-gold-price-successfully-launched-on-20th-march-2015), dan tidak ditemukan studi emas sesudah itu. Selain itu, pukul 15.00 London biasanya sama dengan 10.00 New York, saat data AS seperti ISM terbit. Gerak karena data berisi informasi dan bisa tidak kembali. Rilis itu tidak ada di daftar blackout §7, jadi harinya tidak dilewati.

| Aturan | Isi |
|---|---|
| Hari | Senin–Kamis. Jumat tidak, karena jam entry-nya lewat 21.00 WIB (§2). |
| Dorongan (M) | Close bar 14.45 dikurangi open bar 14.00 London |
| Syarat | \|M\| ≥ 0,25 × ATR |
| Bar sinyal | Bar 15.00 London |
| Arah | M naik → SELL. M turun → BUY. |
| Entry | Open bar 15.15 London (21.15 WIB musim panas, 22.15 WIB musim dingin) |
| SL | Yang lebih jauh dari dua ini: SL dasar, atau ujung harga 14.00–15.15 London + 0,3 × ATR |
| Exit | SL, TP, partial/breakeven, 12 bar, atau 13.30 New York, mana yang lebih dulu |

**Catatan untuk owner.** Di musim dingin posisi H1 bisa terbuka sampai 01.15 WIB. Kalau itu tidak bisa dijalankan manual, coret H1 sekarang. Jamnya tidak boleh digeser sesudah hasil terlihat.

### 2.3 H2 · Lanjutan sehari sesudah real yield AS berubah

**Alasan ekonomis.** Emas tidak memberi bunga, jadi biaya memegangnya naik bila real yield AS naik. Sebagian investor, seperti pemegang ETF dan pengelola dana, menyesuaikan posisi pada hari berikutnya, bukan seketika. Bila benar, arah kemarin masih berlanjut di sesi London hari ini.

**Bukti yang ada.** Hubungan terbalik antara emas dan real yield terdokumentasi ([PIMCO](https://www.pimco.com/gbl/en/resources/education/understanding-gold-prices)).

**Kelemahan.** Bukti itu tentang gerak di waktu yang sama. Tidak ditemukan bukti untuk gerak yang tertunda, dan ada tulisan blog yang menyebut [hubungannya melemah sejak 2022](https://note.com/dean_ediburgh/n/nf1267f03f71a?hl=en). Dasar H2 paling lemah di antara ketiganya.

| Aturan | Isi |
|---|---|
| Data | [Par real yield 10 tahun](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=real) dari US Treasury, harian. [Biasanya terbit sebelum 18.00 New York](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology), jadi sudah diketahui sebelum London buka esok harinya. |
| Perubahan (Δy) | Angka hari kerja AS terakhir dikurangi angka terbit sebelumnya |
| Syarat | \|Δy\| ≥ 0,02 poin persen. Tidak ada trade bila hari kerja AS terakhir tidak punya angka. |
| Hari | Senin–Jumat |
| Bar sinyal | Bar 08.45 London |
| Arah | Δy naik → SELL. Δy turun → BUY. |
| Entry | Open bar 09.00 London (15.00 WIB musim panas, 16.00 WIB musim dingin) |
| SL | SL dasar |
| Exit | SL, TP, partial/breakeven, atau 12 bar (12.00 London), mana yang lebih dulu |

### 2.4 H3 · Pembalikan gerak Asia saat London buka

**Alasan ekonomis.** Pasar Asia lebih tipis, sehingga order besar menggeser harga lebih jauh. Pihak yang menampung order itu meminta imbalan ([Grossman dan Miller, 1988](https://www.nber.org/papers/w2641.pdf); [Nagel, 2012](https://www.nber.org/papers/w17653)). Saat likuiditas London masuk, sebagian geseran itu seharusnya kembali.

**Bukti yang ada.** Pola balik dari sesi tutup ke sesi buka tercatat di saham, tetapi [jauh lebih lemah di futures](https://www.cxoadvisory.com/technical-trading/overnightintraday-return-reversal-trading/). Ini dari ringkasan pihak ketiga, bukan makalah aslinya.

**Kelemahan.** Gerak Asia bisa juga berisi informasi, dan gerak seperti itu tidak akan kembali.

| Aturan | Isi |
|---|---|
| Dorongan (A) | Close bar terakhir sebelum 08.00 London dikurangi open bar 07.00 WIB |
| Syarat | \|A\| ≥ 1,0 × ATR |
| Hari | Senin–Jumat |
| Bar sinyal | Bar 08.00 London |
| Arah | A naik → SELL. A turun → BUY. |
| Entry | Open bar 08.15 London (14.15 WIB musim panas, 15.15 WIB musim dingin) |
| SL | Yang lebih jauh dari dua ini: SL dasar, atau ujung harga dari 07.00 WIB sampai 08.15 London + 0,3 × ATR |
| Exit | SL, TP, partial/breakeven, atau 12 bar (11.15 London), mana yang lebih dulu |

**Bedanya dengan yang sudah dipensiunkan.** Pemicunya jam dan gerak bersih satu sesi. smc butuh sweep, MSS dan FVG. Breakout dan S04 mengikuti arah tembusan, sedangkan H3 melawan gerak Asia tanpa melihat range.

### 2.5 Perkiraan jumlah trade

Hitungan teoretis dengan asumsi harga bergerak acak, **bukan dari data**. Bias H4 dan H1 diperkirakan searah pada 80% hari, dan simpangan harian real yield diasumsikan 5–6 basis poin.

| Hipotesis | Per tahun | Validasi (23 bulan dinilai) | Holdout (22 bulan dinilai) |
|---|---|---|---|
| H1 | ±130 | ±250 | ±240 |
| H2 | ±150 | ±285–300 | ±275–285 |
| H3 | ±150 | ±290 | ±275 |

Ketiganya bisa mencapai 200 trade, tetapi cadangannya tipis dan belum dikurangi setup yang terlewat karena lot minimum. Kalau hasilnya di bawah 200, itu gagal. Ambang tidak diturunkan dan periode tidak diperpanjang.

### 2.6 Yang tidak diusulkan, dan kaitannya dengan #218

[Memo #218](https://github.com/2013tib-droid/Xauusd/pull/218) mencatat tiga ide. Rencana ini meneruskannya, bukan membuat daftar baru dari nol.

| Ide | Di rencana ini |
|---|---|
| Jam tetap (London PM fix) | Menjadi **H1**, dengan aturan lengkap |
| Antarpasar (DXY/US10Y M15) | Menjadi **H2** memakai real yield harian, karena data M15 yang sinkron belum ada |
| Pascarilis | **Tidak diusulkan.** FOMC, CPI, NFP, PPI, Retail Sales dan PCE hanya sekitar 68 rilis per tahun, atau 136 dalam dua tahun, jadi 200 trade tidak tercapai. Kalendernya (B3) juga belum qualified. |
| S01–S05 | Tidak diusulkan. S01–S04 berbasis pola harga, dan S05 hanya memilih di antara keempatnya. |

## 3. Pembagian data

| Tahap | Periode (UTC) | Status sekarang | Dibuka bila |
|---|---|---|---|
| Penemuan | 2010-01-01 s.d. sebelum 2020-01-01 | Belum ada berkas yang siap dipakai | §6 langkah 1–4 selesai |
| **Tidak dipakai** | 2020–2022 | Sudah dipakai dua kali | Tidak pernah, termasuk untuk pemanasan |
| Validasi | 2023-01-01 s.d. sebelum 2025-01-01 | Hanya ada di berkas campuran yang juga berisi holdout | Hipotesis itu lolos penemuan |
| Holdout | 2025-01-01 s.d. sebelum 2026-12-01 | Terkunci, batasnya sama dengan protokol Phase 04 | Hipotesis itu lolos validasi, sekali saja |

### 3.1 Apakah data 2010–2019 tersedia?

Diperiksa dari laporan yang ada di repo dan halaman publik, tanpa mengunduh data harga.

| Sumber | Cakupan 2010–2019 | Masalah |
|---|---|---|
| **XM MT5** | Hanya sebagian. Cache M1 di laptop owner [mulai 2016, itu pun parsial](../XAUUSD_OWNER_EXECUTION_20261209.md), dan belum pernah dibaca. | 2010–2015 tidak terlihat. Terlalu pendek untuk tahap penemuan. |
| **Dukascopy JForex** (disarankan) | [Terdaftar sejak 2003](../PHASE_02B_HDR_PROVIDER_DISCOVERY.md) menurut pihak ketiga. Belum dibuktikan. | Perlu akun demo. Hak pakai belum dikonfirmasi. Skrip ekspor di repo menolak tanggal sebelum 2020. |
| Market Data Lab (GitHub) | [Januari 2010–Oktober 2026](../PHASE_02B_ALT2_SOURCE_DISCOVERY_REPORT.md), M1 bid dan ask | [Hak pakai belum jelas](../PHASE_02B_ALT2_LICENSE_REPORT.md), dan ada [bar datar di hari Sabtu](../PHASE_02B_ALT2_DATA_QUALITY_REPORT.md) |
| HistData | [Sejak 2009](../PHASE_02B_HISTDATA_LICENSE_REPORT.md), M1 bid | Hak pakai dan asal harga belum jelas |

**Kesimpulan:** datanya kemungkinan besar ada, tetapi tidak bisa dari XM saja.

### 3.2 Yang perlu diunduh

Setiap baris butuh izin owner sendiri. Belum ada yang diunduh.

| # | Data | Kapan | Perkiraan ukuran |
|---|---|---|---|
| U1 | XAU/USD M15 bid 2010–2019 dari Dukascopy, lewat ekspor resmi di aplikasi JForex | Penemuan | ±15 MB (dihitung dari ukuran berkas #208) |
| U2 | Real yield 10 tahun US Treasury 2010–2019, hanya untuk H2 | Penemuan | < 1 MB |
| U3 | Tanggal dan jam FOMC, serta hari libur bank Inggris, 2010–2026 (bukan data harga) | Sebelum PR kode dikunci | < 1 MB |
| U4 | GOLD M15 XM 2023–2024 dalam berkas bersih tanpa holdout ([D-01](../XAUUSD_HISTORICAL_ACCELERATION_20261214.md)), dan real yield 2023–2024 | Validasi | ±3 MB |
| U5 | GOLD M15 XM dan real yield 2025–Nov 2026 | Holdout | ±3 MB |

Sebelum dipakai, setiap berkas harga harus lolos `cekdata`, dan zona waktu serta SHA-256-nya dicatat. Zona waktu XM untuk 2023 ke atas masih perlu keputusan owner (B18). Data yang rusak tidak ditambal.

Penemuan memakai harga Dukascopy, sedangkan validasi dan holdout memakai XM, broker yang dipakai owner. Selisih antarsumber adalah bagian dari ujian, bukan alasan mengulang.

### 3.3 Seberapa bersih data ini?

- **2010–2019.** Tidak ada catatan data harganya pernah dibuka di proyek ini. Namun studi yang mendasari H1 sebagian memakai periode itu, jadi lolos penemuan saja belum cukup.
- **2023–2024.** Pernah dicek kualitas datanya saja: `cekdata` atas ekspor XM, dan [audit arsip publik](../PHASE_02B_ALT2_DATA_QUALITY_REPORT.md) yang mencakup periode ini. Tidak ditemukan hasil backtest-nya di repo.
- **Perlu konfirmasi owner.** Master Log v1.25 menulis "owner task 5 *ran* `xauusd.run` on the full MT5 export", sedangkan [laporan v1.25](../XAUUSD_CONSOLIDATED_REMEDIATION_V125.md) menulis tugas itu "*akan* membuka" holdout. Kalau owner pernah melihat hasil backtest 2023–2026, itu harus dicatat sebelum validasi.
- **2025–2026.** Tidak sepenuhnya buta. Audit kualitas yang sama mencakup sebagian besar periode ini, kenaikan emas periode itu diketahui umum, dan TRADING_PLAN §1 ditulis dari kondisi 2026.
- **Pengungkapan untuk H3.** Saat mencari literatur untuk dokumen ini, muncul [ringkasan broker](https://www.forex.com/en-us/news-and-analysis/gold-outlook-asia-buys-the-dip-us-hammers-the-rip/) bahwa pada 2026 emas cenderung naik di jam Asia dan turun di jam Eropa. Itu searah dengan H3. Aturannya tetap simetris dan tidak diubah karenanya, tetapi IQA boleh mencoret H3 karena alasan ini.

Karena itu holdout hanya berfungsi sebagai konfirmasi. Uji yang benar-benar baru tetap forward test demo (§8 langkah 2).

**Kaitan dengan Phase 04.** Protokolnya memakai 2023–2024 sebagai validasi bergulir untuk S01–S05. Begitu periode itu dibuka di sini, pemakaiannya wajib dicatat di Phase 04. Lolos di rencana ini bukan kelulusan Phase 04.

## 4. Kriteria lolos dan batas percobaan

### 4.1 Kriteria

Sama di ketiga tahap, dinilai dari **`biaya_stress`** saja (spread 0,375, komisi 10,5 per lot, slippage 0,10), dan semuanya harus terpenuhi:

| Profit factor | Max drawdown | Expectancy | Jumlah trade |
|---|---|---|---|
| ≥ 1,3 | ≤ 15% | > 0,15R | ≥ 200 |

Skenario `base`, hasil per tahun, BUY dan SELL terpisah, serta H1 sebelum dan sesudah 20 Maret 2015 dilaporkan sebagai keterangan saja. Bagian yang kebetulan bagus tidak boleh dijadikan strategi.

**Biaya akan terasa lebih berat di 2010–2019.** Total `biaya_stress` sekitar $0,68 per oz untuk trade yang keluar di SL atau time stop. Angkanya tetap, padahal harga dan gerak emas waktu itu lebih kecil:

| Jarak SL | $3 | $6 | $12 | $21 |
|---|---|---|---|---|
| Biaya per trade | 0,23R | 0,11R | 0,06R | 0,03R |

Jadi hipotesis bisa gagal di penemuan terutama karena biaya. Itu tetap dihitung gagal, dan biaya tidak dikecilkan supaya lolos.

### 4.2 Batas percobaan

| Aturan | Isi |
|---|---|
| Jatah | **Satu run per hipotesis per tahap.** Tidak ada variasi parameter, jadi paling banyak 3 run penemuan. |
| Gagal | Hipotesis ditutup. Tidak ada penyetelan, pembalikan arah, penggantian jam, atau penggabungan antarhipotesis. |
| Run rusak | Boleh diulang satu kali bila tidak menghasilkan angka, atau bila IQA membuktikan ada bug. Hasil lama tetap dilaporkan dan jatahnya tercatat terpakai. Rusak lagi berarti ditutup. |
| Hipotesis pengganti | Tidak ada di rencana ini. Ide baru butuh dokumen dan izin baru. |
| Semua gagal | Riset strategi berhenti (opsi A di #218), sampai owner memutuskan lain. |

**Kenapa dibatasi satu.** Untuk strategi tanpa edge (rata-rata 0R sesudah biaya, simpangan 1,1R, 200 trade), peluang E > 0,15R muncul karena kebetulan:

| Jumlah percobaan | 1 | 3 (rencana ini) | 10 | 30 |
|---|---|---|---|---|
| Peluang ada yang lolos palsu | 3% | 8% | 24% | 56% |

Ini hitungan sederhana dengan percobaan yang dianggap saling bebas. Validasi dan holdout menekan peluang itu lebih jauh.

### 4.3 Catatan percobaan

Diisi sebelum dan sesudah tiap run. Baris tidak boleh dihapus.

| Strategi | Tahap | Percobaan | SHA dokumen / kode / data | Izin owner | Hasil |
|---|---|---|---|---|---|
| breakout, trend, smc | 2020–2022 | 1 (#208) | lihat laporan | ada | GAGAL |
| breakout, trend, smc | 2020–2022 | 2 (#217) | lihat laporan | ada | GAGAL, dipensiunkan |
| H1 | Penemuan | 0 dari 1 | — | — | — |
| H2 | Penemuan | 0 dari 1 | — | — | — |
| H3 | Penemuan | 0 dari 1 | — | — | — |

## 5. Ukuran akun dan lot minimum

**Diputuskan sebelum run, berlaku sama untuk semua hipotesis dan tahap, dan tidak diganti sesudah hasil terlihat.** Risiko tetap 1%, dan setup yang tidak terjangkau dilewati.

Modal minimum untuk 0,01 lot (1 oz) adalah (SL + $0,205) ÷ 1%. ATR M15 menurut TRADING_PLAN §3.2 adalah $8–14, jadi SL 1,5 × ATR sekitar $12–21:

| Jarak SL | $6 | $12 | $21 | $42 |
|---|---|---|---|---|
| Modal minimum, risiko 1% | $621 | $1.221 | $2.121 | $4.221 |
| Saat risiko dipotong setengah, atau supaya partial bisa jalan | $1.241 | $2.441 | $4.241 | $8.441 |

| Pilihan | SL terbesar yang muat | Akibat |
|---|---|---|
| **A. $1.000, lot minimum 0,01** | $9,79 | Sama dengan #217 dan sesuai modal sekarang. Setup terlewat begitu ATR melewati sekitar $6. Dengan ATR $8–14 itu berarti hampir semuanya, jadi risiko terbesar di holdout adalah kurang dari 200 trade. Kalau begitu, kita tidak akan tahu apakah idenya bagus. |
| **B. $5.000, lot minimum 0,01** (disarankan) | $49,79 | Menguji idenya, bukan ukuran akunnya. **Kalau lolos, hasilnya tidak berlaku untuk akun $1.000.** Modal harus memenuhi tabel di atas sebelum strategi dipakai. |
| C. $1.000 di akun micro | Praktis tidak terbatas | Paling cocok untuk modal kecil, tetapi [tidak tersedia di portal XM owner](../XAUUSD_OWNER_EXECUTION_20261209.md) dan spesifikasinya belum terbukti. |

Pilihan B di luar tangga modal riset yang sudah ada, yang berhenti di $2.000 ([Amandemen 01](../XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md)), jadi perlu keputusan baru. Pilihan ini tidak meminta owner menyetor dana dan tidak mengubah batas risiko.

**Jawaban owner:** ☐ A, $1.000 · ☐ B, $5.000 · ☐ C, tunggu akun micro terbukti

## 6. Urutan izin

Tiap langkah menunggu langkah sebelumnya. Persetujuan satu langkah bukan izin untuk langkah berikutnya.

| # | Langkah | Oleh |
|---|---|---|
| 1 | Review dokumen ini, termasuk kelayakan tiap hipotesis | IQA, sesi lain |
| 2 | Pilih ukuran akun (§5), jawab konfirmasi §3.3, lalu izin tertulis yang menyebut SHA dokumen. Sejak itu aturan §2–§5 terkunci. | Owner |
| 3 | PR kode dan tes dengan data sintetis, lalu review independen | Engineering, lalu IQA |
| 4 | Izin unduh U1–U2, lalu `cekdata` dan pencatatan SHA-256 | Owner, lalu pelaksana |
| 5 | Izin tertulis untuk satu run penemuan per hipotesis, menyebut SHA kode dan data | Owner |
| 6 | Run, laporan, lalu review | Pelaksana, lalu IQA |
| 7 | Hanya untuk yang lolos: izin U4 dan satu run validasi, lalu review | Owner, pelaksana, IQA |
| 8 | Hanya untuk yang lolos lagi: izin U5 dan satu run holdout, lalu review | Owner, pelaksana, IQA |
| 9 | Hanya untuk yang lolos semuanya: usul forward test demo (§8 langkah 2) dan pasal baru di TRADING_PLAN | Owner |

Kode baru yang diperlukan di langkah 3 (belum ditulis): tiga hipotesis di atas, penutupan posisi pada jam tertentu, pembacaan daftar hari libur dan real yield, serta penjaga tanggal yang menolak periode di luar tahap yang diizinkan. Penjaga sekarang hanya menolak data mulai 2023, dan belum menolak 2020–2022.

**Berhenti dan lapor, tanpa mengulang run,** bila SHA tidak cocok, `cekdata` memberi JANGAN LANJUT, ada bar di luar tahap yang diizinkan, atau verifikasi ulang tidak cocok.

## 7. Di luar dokumen ini

- `docs/TRADING_PLAN.md` belum diubah. §5 masih memuat ketiga strategi lama sebagai strategi aktif, dan penyelarasannya butuh keputusan owner sendiri.
- Briefing (`/brief`, [#216](https://github.com/2013tib-droid/Xauusd/pull/216)) masih memakai ketiga strategi itu. Keluarannya tetap tidak boleh dipakai untuk order.
- B22d, S15, V0a, L8 dan pilot tetap HOLD. Trading tetap NO-GO.
