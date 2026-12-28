# Rencana riset strategi baru XAUUSD M15

25 Des 2026 · Status: **TERKUNCI pada `5395e35`** ([izin owner](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8067763705)), §2–§5 tidak boleh diubah sesudah data dilihat · [review IQA atas `b8c9837`](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8061302817): PASS WITH CONDITIONS, W1–W7 sudah dikerjakan · [review ulang atas `659504c`](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8065972466): PASS WITH CONDITIONS, K1–K6 sudah dikerjakan · pemeriksaan K1–K6 atas `5395e35`: PASS dari [dua](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066899140) [sesi](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066943205) · run penemuan H1 selesai 28 Des 2026: **GAGAL**, dan run-nya [SAH menurut IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8142717665) · riset berhenti menurut §4.2, sampai owner memutuskan lain

**Keputusan owner 25 Des 2026** (disampaikan di sesi kerja, dicatat di sini):

- breakout, trend dan smc **dipensiunkan** sesudah gagal di #217, dan tidak boleh disetel ulang.
- Pengecualian feature freeze dibuka **hanya untuk riset strategi baru**. Infrastruktur dan pilot tetap freeze, B22d dan L8 tetap HOLD.

**Tambahan owner 25 Des 2026** (kutipan utuh):

> Baca riset/myfxbook-xauusd-pola-2026-12-25.md di folder proyek (18 akun Myfxbook, hanya membaca, aturan entry tidak terlihat, ada bias penyintas). Pakai sebagai bahan, bukan bukti.
>
> Batasan desain wajib untuk semua hipotesis:
> - stop keras di setiap posisi
> - risiko tetap per trade, tidak pernah menambah posisi sesudah rugi, tanpa grid atau martingale
> - dua arah (buy dan sell), posisi ditutup di hari yang sama
> - risiko per trade dipilih supaya DD ≤ 15% (akun pembanding pun DD 20–33%), dan dikunci sebelum run
>
> Hipotesis utama yang dievaluasi pertama: intraday dua arah dengan stop dan target yang mengikuti volatilitas (misalnya ATR), ditutup hari itu juga. Jelaskan bedanya dengan breakout dan trend yang sudah gagal. Filter sesi London/NY dan time stop boleh jadi varian, tapi dihitung sebagai percobaan terpisah dalam batas jumlah percobaan.

**Berkas Myfxbook: belum dibaca.** Berkas itu tidak ada di repo dan tidak bisa dibuka dari sesi penyusun. Tidak ada isinya yang dipakai atau ditebak di sini. Periode akunnya dicatat dari jawaban owner ([§3.3](#33-seberapa-bersih-data-ini)).

**Isi singkat.** Hanya ada satu hipotesis: **H1**, pembalikan sesudah lelang emas London sore, dengan satu varian (H1-T6) yang baru dijalankan bila H1 lolos penemuan. H2 dan H3 **dicoret owner** 25 Des 2026 sebelum ada data yang dibuka ([§2.4](#24-h2--dicoret), [§2.5](#25-h3--dicoret)). Paling banyak ada 2 run penemuan, 1 run validasi dan 1 run holdout, dan sesudah angkanya terlihat, ulangan hanya mungkin bila ada bug yang terbukti ([§4.2](#42-batas-percobaan)). **Bila H1 gagal, riset ini berhenti.** Dasar H1 di emas lemah dan peluang gagalnya besar. Itu hasil yang sah.

**Keputusan owner 25 Des 2026 atas usulan di dokumen ini:**

> Setuju risiko 0,5%, akun $10.000, dan tutup paling lambat 23.45 WIB

Ini menetapkan angka di [§5](#5-risiko-per-trade-ukuran-akun-dan-lot-minimum) dan batas jam di [§2.1](#21-aturan-bersama). Persetujuan ini sendiri tidak mengunci dokumen dan bukan izin kode, unduhan atau run ([§6](#6-urutan-izin)). Penguncian diberikan terpisah, di bawah.

**Jawaban owner 25 Des 2026** atas dua konfirmasi di [§3.3](#33-seberapa-bersih-data-ini):

1. Owner **belum pernah melihat** hasil backtest periode 2023–2026.
2. Akun di berkas Myfxbook **sebagian besar 2024–2026**, dan tidak ada akun emas yang mencakup 2010–2019. Pola itu hanya sumber hipotesis, **bukan dasar memilih parameter**.

**Keputusan owner 25 Des 2026 atas saran IQA:**

> Coret H2 dan H3, lalu kerjakan W1–W6 di #219

| Syarat [review IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8061302817) | Dikerjakan di |
|---|---|
| W1, bukti yang melemahkan H1 | [§2.3](#23-h1--pembalikan-sesudah-lelang-emas-london-sore) |
| W2, keadaan yang belum punya aturan | [§2.1](#21-aturan-bersama), tabel "Bila data atau jamnya tidak biasa" dan "Urutan exit" |
| W3, rilis berita di jam H1 | [§2.1](#21-aturan-bersama), "Blackout §7" |
| W4, celah run tambahan | [§4.2](#42-batas-percobaan) |
| W5 dan W6, H3 dan H2 | [§2.4](#24-h2--dicoret) dan [§2.5](#25-h3--dicoret) |
| W7, status #217 | [§1](#1-pelajaran-dari-208-dan-217) |

**[Review ulang IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8065972466) atas `659504c`: PASS WITH CONDITIONS.** Enam syaratnya dikerjakan di sini:

| Syarat | Dikerjakan di |
|---|---|
| K1 dan K2, hitungan run dan ulangan | [§4.2](#42-batas-percobaan) |
| K3, jam pidato dan kesaksian Ketua Fed | [§2.1](#21-aturan-bersama), "Blackout §7" |
| K4, bar 16.45 London yang hilang | [§2.1](#21-aturan-bersama), "Bila data atau jamnya tidak biasa" |
| K5, kalimat lama tentang bias | [§2.2](#22-hipotesis-utama-h0-diisi-h1), baris Filter |
| K6, izin unduh U3 | [§6](#6-urutan-izin), langkah 2b |

**[Keputusan owner 25 Des 2026](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066101543) atas review ulang:**

1. Bila bar 23.45 WIB hilang dari data, posisi ditutup di open bar pertama sesudahnya, ditandai `tutup_terlambat`, dan jumlahnya dilaporkan. Batas 23.45 WIB selain itu tidak berubah.
2. Hari berbias netral, libur AS (termasuk tutup lebih awal) dan hari yang bentrok dengan blackout §7 dilewati.

Keputusan ini sendiri bukan izin mengunci dokumen, menulis kode, mengunduh data atau menjalankan run.

**[Izin penguncian owner, 25 Des 2026](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8067763705)**, sesudah pemeriksaan K1–K6 atas `5395e35` PASS dari [dua](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066899140) [sesi](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066943205):

> Izin owner, 25 Des 2026: saya mengunci RENCANA_RISET_STRATEGI_BARU.md (#219) pada commit 5395e35, sesudah review ulang IQA PASS atas SHA yang sama. Sejak ini aturan §2–§5 terkunci dan tidak boleh diubah sesudah data dilihat.
>
> Izin ini hanya untuk mengunci dokumen. Belum ada izin untuk mengunduh data atau menjalankan run. PR kode H1 (langkah 3 §6) boleh disiapkan dengan data sintetis saja, dan tetap menunggu review independen.

- **Ketentuan tambahan** dari [izin penguncian yang lebih awal di hari yang sama](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066957449): "Bila dua baris §4.2 berlaku bersamaan, yang lebih ketat yang dipakai."
- **Soal kode:** izin yang lebih awal itu belum mencakup kode. Izin di atas membolehkan PR kode H1 disiapkan, hanya dengan data sintetis.
- **Isi yang mengikat** adalah §2–§5 di `5395e35`. Commit sesudahnya hanya mencatat status dan izin, dan isi §2–§5 tidak berubah.

## 1. Pelajaran dari #208 dan #217

Sumbernya [laporan #208](../riset_diagnostik_m15_20261223/LAPORAN_IQA_DIAGNOSTIK_M15_2020_2022.md) dan [laporan #217 di `22c5fca`](https://github.com/2013tib-droid/Xauusd/blob/22c5fcadcebb450330c49452c5d5be129b1bda00/reports/riset_diagnostik_m15_20261223/HASIL_RUN_ULANGAN_20261225.md). #217 sudah [direview independen](https://github.com/2013tib-droid/Xauusd/pull/217#issuecomment-8053127627) (sah dengan syarat, kedua syaratnya sudah dikerjakan) dan masuk `main` di `9863170`. Angka di bawah sama dengan versi di `main`. Tidak ada analisis ulang di sini.

| `biaya_stress`, 2020–2022 | Trade (≥ 200) | PF (≥ 1,3) | Max DD (≤ 15%) | E (> 0,15R) | Terlewat karena lot minimum |
|---|---|---|---|---|---|
| breakout | 49 ✗ | 0,47 ✗ | 7,2% ✓ | −0,201R ✗ | 18 |
| trend | 152 ✗ | 0,50 ✗ | 19,7% ✗ | −0,282R ✗ | 235 |
| smc | 51 ✗ | 0,39 ✗ | 11,0% ✓ | −0,262R ✗ | 47 |

| Yang tercatat di laporan | Akibatnya untuk rencana ini |
|---|---|
| Ketiganya rugi per trade. Di #217, skenario `base` yang biayanya lebih ringan pun hanya mencapai PF 0,72. Jadi biaya memperburuk hasil, tetapi bukan satu-satunya sebab. | Hipotesis baru harus punya alasan ekonomis, bukan perbaikan dari aturan lama. |
| Breakout dan smc terlalu jarang. Ditambah semua setup yang terlewat karena lot minimum pun, jumlahnya hanya 67 dan 98 dalam tiga tahun. | Jumlah trade diperkirakan sebelum run ([§2.6](#26-perkiraan-jumlah-trade)). |
| Lot minimum membuang lebih banyak setup trend (235) daripada yang diambil (152). | Risiko dan ukuran akun diputuskan sebelum run ([§5](#5-risiko-per-trade-ukuran-akun-dan-lot-minimum)). |
| #208 terkena bug target harga, sehingga data yang sama dipakai dua kali. | Kode direview dengan data sintetis **sebelum** data asli diunduh ([§6](#6-urutan-izin)). |
| Blackout berita §7 tidak diterapkan karena kalender belum qualified (B3). | Jam trading dipilih di luar jadwal rilis utama AS ([§2.1](#21-aturan-bersama)). |

Laporan itu tidak menjelaskan sebab kerugian per setup, jadi dokumen ini juga tidak menebaknya.

## 2. Hipotesis

Belum ada bukti H1 menguntungkan. Semua angka di bawah ditetapkan dari aturan yang sudah ada dan hitungan teoretis, bukan dari data harga.

### 2.1 Aturan bersama

Berlaku untuk H1 dan H1-T6, dan dikunci bersama dokumen ini.

**Batasan desain dari owner:**

| Batasan | Aturan di rencana ini |
|---|---|
| Stop keras | SL dipasang bersamaan dengan entry dan hanya boleh bergerak ke arah profit. Harga bisa melompati SL, jadi satu trade tetap bisa rugi sedikit lebih dari 1R. |
| Risiko tetap | Persentase yang sama untuk H1, H1-T6 dan semua tahap ([§5](#5-risiko-per-trade-ukuran-akun-dan-lot-minimum)). |
| Tidak menambah posisi | Maksimal satu posisi dan satu entry per hari. Tidak ada averaging, grid, martingale, atau entry ulang sesudah SL. |
| Dua arah | Aturan BUY dan SELL simetris. |
| Hari yang sama | **Hari dihitung menurut tanggal WIB** (`Asia/Jakarta`, UTC+7, tanpa DST). Posisi yang masih terbuka ditutup di open bar **23.45 WIB**. |

**Risiko dipotong setengah saat DD 10%** (TRADING_PLAN §3.4) tetap berlaku sampai equity kembali ke puncak lama. Ini mengecilkan trade berikutnya sesudah rugi, jadi arahnya kebalikan dari martingale dan tidak menambah posisi. §3.4 menulis "turun jadi 0,5%" untuk risiko awal 1%. Di sini yang dipakai adalah setengah dari risiko awal, sama dengan perilaku engine sekarang.

**Kenapa tanggal WIB.** Trade dijalankan manual dari WIB, dan engine menghitung batas rugi harian menurut tanggal WIB. Jam 23.45 menyisakan satu bar sebelum hari berganti.

**Hasil pemeriksaan H1:**

| | Jam posisi terbuka paling lama (WIB, musim panas / dingin) | Stop, risiko, satu posisi, dua arah | Hari yang sama |
|---|---|---|---|
| H1 | 21.15–23.45 / 22.15–23.45 | ✓ | **Tadinya melanggar**: bisa berakhir 00.15 atau 01.15 WIB. Sekarang dipotong di 23.45. |

**Aturan lain:**

| Hal | Aturan |
|---|---|
| Bar | M15, OHLC bid. "Bar 15.00" berarti bar yang dibuka pukul 15.00 dan tutup 15.15. Jam London dan New York mengikuti DST masing-masing (`Europe/London`, `America/New_York`). |
| Entry | Di open bar sesudah bar sinyal tutup. Maksimal satu entry per hari. BUY dan SELL memakai aturan yang simetris. |
| Bias §4 | Trade hanya bila bias H4 dan H1 **sama dan tidak netral** (close terhadap EMA 50, periode terakhir yang sudah tutup). Batas candle H4 dan H1 memakai UTC (00.00, 04.00, dan seterusnya), sama dengan `htf_bias` di engine. §4 hanya mengecualikan smc, jadi H1 tidak ikut dikecualikan. |
| ATR | ATR(14) M15 pada bar sinyal. |
| SL dasar | 1,5 × ATR dari close bar sinyal (jarak wajar menurut §3.2). |
| TP | 1,5 × jarak SL, dihitung dari harga entry sebenarnya. |
| Batas gap | Dilewati bila \|open bar entry − close bar sinyal\| > 0,3 × ATR, sama dengan keputusan owner 24 Des. |
| Manajemen posisi | Sama dengan #217: partial 50% di 1R bila lot cukup, breakeven di 1R. Batas 12 bar tidak pernah tercapai karena 23.45 WIB datang lebih dulu. Trailing baru mulai di 2R, jadi tidak pernah aktif. |
| Batas rugi | 2R per hari, 4R per minggu, risiko dipotong setengah saat drawdown 10%. |
| Tutup paksa | Open bar 23.45 WIB. Di New York itu pukul 12.45, atau 11.45 bila AS dan Inggris sama-sama di waktu musim dingin. |
| Hari tanpa trade | Hari libur bank Inggris, 24 dan 31 Des, **hari libur bursa AS (CME) termasuk hari tutup lebih awal**, dan hari yang bertabrakan dengan blackout (di bawah). Daftar tanggalnya diambil dari kalender resmi dan dikunci di PR kode, sebelum data harga dibuka. |
| Pemanasan | 30 hari kalender pertama tiap tahap hanya untuk indikator, tanpa trade. Data 2022 tidak dipakai untuk memanaskan 2023. |

**Bila data atau jamnya tidak biasa.** Semua batas waktu dihitung dari **jam**, bukan dari jumlah baris data.

| Keadaan | Aturan |
|---|---|
| Salah satu bar 14.00, 14.15, 14.30, 14.45 atau 15.00 London tidak ada | Tidak ada trade hari itu. |
| Bar entry 15.15 London tidak ada | Tidak ada trade. Entry **tidak** pindah ke bar berikutnya, walaupun engine sekarang memakai baris data berikutnya. |
| SL sudah terlewati di open bar entry | Tidak ada trade, sama dengan `plan_entry`. |
| Ada bar yang hilang saat posisi terbuka | Posisi tetap terbuka dengan SL dan TP yang sama, dan diperiksa lagi di bar berikutnya yang ada. |
| Bar 23.45 WIB tidak ada, padahal hari itu tidak ada di daftar libur | Ditutup di open bar pertama yang ada sesudahnya, dengan slippage. Trade tetap dihitung, ditandai `tutup_terlambat`, dan jumlahnya dilaporkan. Harga sebelum 23.45 tidak dipakai, karena saat itu belum diketahui bahwa bar-nya akan hilang. Pengecualian ini disetujui owner 25 Des. |
| H1-T6: bar 16.45 London tidak ada | Aturannya sama: ditutup di open bar pertama yang ada sesudahnya, dengan slippage, ditandai dan dilaporkan. Batas 23.45 WIB tetap berlaku. |
| Data tahap habis saat posisi terbuka | Ditutup di close bar terakhir, sama dengan engine. |
| Minggu ketika DST AS dan Inggris berbeda | Jam London yang dipakai, jadi entry tetap 15.15 London (22.15 WIB, 11.15 New York). Tidak ada penyesuaian lain. |
| Nilai tepat di ambang | \|M\| tepat 0,25 × ATR diterima, dan gap tepat 0,3 × ATR diterima. Semua perbandingan memakai angka yang belum dibulatkan. |

**Urutan exit di setiap bar,** sama dengan engine sekarang. Yang pertama terpenuhi yang berlaku:

| # | Saat | Kejadian | Harga |
|---|---|---|---|
| 1 | Open bar | Open sudah di SL atau melewatinya | Open, ditambah slippage |
| 2 | Open bar | Open sudah di 1R: partial 50%, lalu lanjut ke nomor 3 | Harga 1R |
| 3 | Open bar | Open sudah di TP atau melewatinya | Harga TP |
| 4 | Open bar | Jam tutup tiba: 23.45 WIB, atau batas H1-T6 | Open, ditambah slippage |
| 5 | Dalam bar | SL tersentuh. **SL menang** bila 1R atau TP juga tersentuh di bar yang sama. | Harga SL, ditambah slippage |
| 6 | Dalam bar | 1R tersentuh: partial 50%, lalu lanjut ke nomor 7 | Harga 1R |
| 7 | Dalam bar | TP tersentuh | Harga TP |

SL baru pindah ke breakeven sesudah bar tutup, jadi berlaku mulai bar berikutnya. "Ditambah slippage" selalu berarti ke arah yang merugikan. Bar entry sendiri ikut diperiksa.

**Blackout §7.** H1 tidak trading bila jendela blackout menyentuh waktu dari entry (15.15 London) sampai 23.45 WIB, **termasuk tepat di batasnya**. Jendelanya mengikuti §7: 15 menit sebelum dan sesudah, atau 30 dan 60 menit untuk FOMC.

| Event §7 | Jam yang dipakai | Akibatnya untuk H1 |
|---|---|---|
| CPI, NFP, PPI, Retail Sales, PCE | **Jam rilis yang sebenarnya**, dari kalender resmi BLS, Census dan BEA | Biasanya 08.30 New York dan sudah lewat. PCE kadang terbit pukul 10.00, misalnya [Rabu 27 Nov 2024](https://www.bea.gov/news/2024/personal-income-and-outlays-october-2024). Blackout-nya berakhir 10.15, tepat di jam entry, jadi **hari itu dilewati**. |
| FOMC | Tanggal dan jam dari situs Fed | Pukul 14.00 New York tidak bertabrakan. Sebagian pernyataan sekitar 2011–2012 terbit lebih awal, dan hari yang bertabrakan dilewati. |
| Pidato dan kesaksian Ketua Fed | Kalender dan arsip di situs Fed | Blackout dihitung dari **jam mulai** acara: 15 menit sebelum sampai 15 menit sesudahnya. Dilewati bila bertabrakan. Bila tanggalnya ada tetapi jam mulainya tidak tercatat, hari itu **juga dilewati**. |

- Acara mendadak tidak dilewati, karena saat itu owner juga tidak akan mengetahuinya. Acara dianggap mendadak hanya bila sumber resmi menunjukkan bahwa acara itu baru diumumkan di hari yang sama. **Bila tidak jelas kapan diumumkan, acara dianggap sudah diumumkan**, jadi harinya dilewati bila bertabrakan. Jumlah keduanya dilaporkan.
- Daftar ini disusun dan dikunci di PR kode, tanpa melihat data harga. Jumlah hari yang dilewati dilaporkan ke owner **sebelum** izin run.
- **Sisa celah:** pidato, kesaksian dan tanya jawabnya bisa masih berjalan sesudah blackout berakhir. Contohnya, kesaksian yang mulai 09.30 New York hanya memblokir sampai 09.45, jadi H1 tetap bisa masuk pukul 10.15. Hasil H1 bisa lebih optimis karena itu. Tanggal pidato lama juga bisa tidak lengkap. Keduanya disebut di laporan. ISM dan rilis lain pukul 10.00 New York tidak ada di daftar §7, jadi harinya tidak dilewati.

### 2.2 Hipotesis utama (H0) diisi H1

Owner meminta strategi intraday dua arah, dengan stop dan target mengikuti volatilitas, yang ditutup hari itu juga. Itu mengatur **exit**, belum mengatur kapan masuk. Pemicu yang diperiksa:

| Calon pemicu | Bukti yang ditemukan | Putusan |
|---|---|---|
| Arah hari ini berlanjut di 30 menit terakhir sebelum bursa tutup | Tercatat di [lebih dari 60 futures, termasuk komoditas](https://pure.eur.nl/en/publications/hedging-demand-and-market-intraday-momentum/), dan [ada pola serupa di ETF emas](https://ideas.repec.org/a/eee/jrpoli/v69y2020ics030142072030862x.html) | **Dicoret.** Yang bisa ditebak adalah 30 menit terakhir. ETF emas tutup pukul 16.00 New York, atau 03.00–04.00 WIB. Itu di luar jam trading §2. |
| Harga keluar dari rentang gerak normal pada jam itu, lalu diikuti | [Diteliti di ETF saham S&P 500](https://ssrn.com/abstract=4824172). Tidak ditemukan studi emas. | **Dicoret.** Ini tetap mengikuti tembusan, satu keluarga dengan breakout, S03 dan S04. Yang berganti hanya cara menghitung batasnya. |
| Arah sesi London diikuti saat New York buka | Tidak ditemukan | **Dicoret.** Tidak ada sumber, jadi alasannya akan dikarang. |
| Dorongan menjelang lelang London sore, lalu dilawan | Lihat [§2.3](#23-h1--pembalikan-sesudah-lelang-emas-london-sore) | **Dipilih.** Ini sama dengan H1. |
| Gerak sesi Asia, lalu dilawan | Lihat [§2.5](#25-h3--dicoret) | **Dicoret** owner 25 Des. Sebelumnya ini H3. |

**Jadi H0 adalah H1, bukan hipotesis tambahan.** H1 sudah memenuhi bentuk yang diminta: dua arah, SL minimal 1,5 × ATR, TP mengikuti jarak SL, dan ditutup hari itu juga. Nama H0 tidak dipakai lagi di bawah ini supaya tidak terhitung dua kali. H1 dipilih karena alasannya paling masuk akal di antara calon yang ada, bukan karena sudah terbukti. Bukti di emas sendiri justru melemahkannya (§2.3).

Batas pencarian ini: studi di tabel hanya dibaca dari abstrak dan ringkasan pencarian, karena berkas lengkapnya tidak bisa dibuka dari sesi penyusun.

**Beda H1 dengan strategi yang gagal** (dibaca dari `xauusd/strategies/` di `e2d5946`). "TF" berarti timeframe, supaya TF H1 tidak tertukar dengan hipotesis H1:

| | Breakout | Trend | H1 |
|---|---|---|---|
| Pemicu | Close menembus range 8 bar yang sempit, dengan body dan range candle besar | Harga menyentuh zona EMA 20–50, lalu muncul pin bar atau engulfing | Jam lelang 15.00 London, sesudah harga terdorong selama satu jam |
| Arah | Mengikuti tembusan | Mengikuti tren TF H4 dan TF H1 | **Melawan** dorongan, tidak mengikuti tren |
| Filter | Bias TF H1, jarak ke high/low hari itu, jam 14.00–15.30 dan 19.30–21.00 WIB | TF H4 dan TF H1 searah, ADX ≥ 20, struktur utuh, sesi London dan NY | TF H4 dan TF H1 sama dan tidak netral, Senin–Kamis, satu jam tetap |
| SL | Sisi lain range + 0,3 × ATR | Swing terakhir + 0,3 × ATR | Minimal 1,5 × ATR, atau ujung harga sekitar lelang + 0,3 × ATR |
| TP | 1,5R | 1,5R atau swing sebelumnya, yang lebih jauh | 1,5R |
| Exit lain | Harga kembali ke dalam range, 12 bar | Close menembus EMA 50, 12 bar | 23.45 WIB |

**Yang sama tidak dihitung sebagai pembeda:** ATR, buffer 0,3 × ATR, target 1,5R, partial dan breakeven di 1R, dan sifat intraday. Bedanya ada di pemicu dan arah. Breakout dan trend mengikuti gerak yang terlihat di chart, sedangkan H1 melawan tekanan order di satu jam yang sudah diketahui.

| Strategi riset | Pemicu | Beda dengan H1 |
|---|---|---|
| S01 | Harga kembali ke sisi EMA cepat, searah tren TF H1 | Mengikuti tren |
| S02 | Harga kembali ke dalam Bollinger Band saat ADX TF H1 ≤ 20 | **Paling mirip**, karena sama-sama melawan gerak. S02 bisa menyala kapan saja dari pola harga. H1 hanya di jam lelang, tanpa melihat band atau ADX. |
| S03 | Close menembus Donchian sesudah volatilitas menyempit | Mengikuti tembusan |
| S04 | Close menembus range Asia | Mengikuti tembusan |
| S05 | Memilih di antara S01–S04 menurut kondisi pasar | Tidak punya pemicu sendiri |

S01–S05 juga memakai SL 1,5 × ATR, dengan target 2R dan batas tahan 120 menit. SL yang sama bukan pembeda. **Kesimpulan:** H1 bukan setelan ulang, jadi tidak dicoret. Itu hanya berarti idenya berbeda, bukan bahwa hasilnya akan lebih baik.

### 2.3 H1 · Pembalikan sesudah lelang emas London sore

**H1 adalah dugaan yang diuji, bukan pola yang sudah punya dasar di emas.**

**Alasan ekonomis.** Harga acuan emas dunia ditetapkan lewat [lelang pukul 15.00 London](https://www.lbma.org.uk/prices-and-data/lbma-gold-price/lbma-gold-price). Produsen, dana dan bank yang harus bertransaksi di harga itu menumpuk order di sekitarnya. Dealer yang menampung order tersebut menanggung risiko dan meminta imbalan. **Dugaannya:** harga terdorong sementara, lalu kembali.

**Bukti tidak langsung, dari valuta.** [Krohn, Mueller dan Whelan (2024)](https://www.bankofcanada.ca/2021/10/staff-working-paper-2021-48/) mencatat selama 21 tahun bahwa dolar naik menjelang jam fixing lalu turun sesudahnya, dan menjelaskannya lewat risiko persediaan dealer. Pola itu soal **arah dolar yang selalu sama**, bukan pembalikan yang tergantung arah harga sebelumnya. H1 menguji hal yang berbeda: melawan arah satu jam terakhir. Jadi studi ini mendukung mekanismenya, bukan aturan H1.

**Bukti di emas, yang melemahkan H1:**

| Studi | Yang ditemukan | Akibatnya untuk H1 |
|---|---|---|
| [Caminschi dan Heaney (2014)](https://research-repository.uwa.edu.au/en/publications/fixing-a-leaky-fixing-short-term-market-reactions-to-the-london-p/), futures dan ETF emas, 2007–2012 | Volume dan volatilitas melonjak begitu fixing sore mulai. Informasi hasilnya bocor sebelum terbit. **Tidak ada return berarti sesudah hasilnya terbit.** | Dorongan itu bisa berisi informasi, sehingga harga tidak perlu kembali. Pembalikan yang dicari H1 tidak terlihat di studi ini. |
| [Nilsson (2015)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2657767), perubahan mekanisme 2014–2015 | Tidak ada tekanan harga yang jelas menuju lelang selama jam aktif AS, dan tidak ada perubahan berarti pada pola harga dan volume. | Lelang sore jatuh di jam aktif AS, jadi dorongan yang menjadi pemicu H1 pun belum tentu ada. |
| [Crain, Hoelscher dan Jones (2020)](https://bearworks.missouristate.edu/articles-cob/566/), sebelum dan sesudah perubahan mekanisme | Membahas perubahan harga dan volatilitas perak dan emas. Tidak ditemukan pernyataan tentang pembalikan sesudah lelang. | Tidak mendukung dan tidak membantah H1. |

**Kelemahan lain:**

- H1 baru masuk pukul 15.15 London. Bila pembalikannya terjadi dalam beberapa menit pertama lelang, H1 terlambat.
- Mekanisme lelang berganti pada [20 Maret 2015](https://www.lbma.org.uk/articles/the-new-lbma-gold-price-successfully-launched-on-20th-march-2015), jadi temuan sebelum itu belum tentu berlaku sesudahnya.
- Pukul 15.00 London biasanya sama dengan 10.00 New York, saat data AS seperti ISM terbit. Gerak karena data berisi informasi dan bisa tidak kembali.

**Batas pembacaan.** Semua studi di atas hanya dibaca dari abstrak dan kutipan hasil pencarian. Isi lengkapnya tidak bisa dibuka dari sesi penyusun maupun sesi IQA.

| Aturan | Isi |
|---|---|
| Hari | Senin–Kamis. Jumat tidak, karena jam entry-nya lewat 21.00 WIB (§2). |
| Dorongan (M) | Close bar 14.45 dikurangi open bar 14.00 London |
| Syarat | \|M\| ≥ 0,25 × ATR |
| Bar sinyal | Bar 15.00 London |
| Arah | M naik → SELL. M turun → BUY. |
| Entry | Open bar 15.15 London (21.15 WIB musim panas, 22.15 WIB musim dingin) |
| SL | Yang lebih jauh dari dua ini: SL dasar, atau ujung harga 14.00–15.15 London + 0,3 × ATR |
| Exit | SL, TP, partial/breakeven, atau 23.45 WIB, menurut [urutan exit](#21-aturan-bersama) |

**Akibat batas 23.45 WIB.** Batas ini selalu datang sebelum 12 bar (3 jam). H1 paling lama terbuka 10 bar di musim panas (2,5 jam) dan 6 bar di musim dingin (1,5 jam). Di musim dingin TP lebih sulit tercapai, dan lebih banyak trade akan berakhir di jam tutup.

**Diputuskan owner 25 Des.** TRADING_PLAN §2 menyebut 23.00–07.00 WIB zona terlarang. Di sini, seperti di engine sekarang, itu dibaca sebagai larangan **membuka** posisi. Owner menyetujui batas 23.45 WIB, jadi posisi H1 yang sudah terbuka boleh melewati 23.00 dan H1 tetap diuji. Ini hanya berlaku untuk riset ini, dan TRADING_PLAN tidak berubah. Jamnya tidak boleh digeser sesudah hasil terlihat.

**Varian H1-T6.** Sama persis dengan H1, tetapi ditutup di open bar **16.45 London** (1,5 jam atau 6 bar sesudah entry). Alasannya, bila harga terdorong karena persediaan dealer, pembalikannya seharusnya cepat. Di musim dingin jam itu sama dengan 23.45 WIB, jadi aturannya persis sama dengan H1. Yang diuji hanya musim panas. Kapan varian ini boleh dijalankan diatur di [§4.2](#42-batas-percobaan).

**Filter sesi London/NY tidak menjadi varian.** H1 sudah masuk di satu jam tetap di sesi NY, jadi filter itu tidak mengubah apa pun. Jumlah percobaannya nol.

### 2.4 H2 · Dicoret

H2 adalah lanjutan sehari sesudah real yield AS berubah. **Dicoret owner 25 Des 2026** atas saran IQA, sebelum ada data yang dibuka. Alasannya, tidak ditemukan sumber untuk gerak yang tertunda sehari. Bukti yang ada hanya tentang gerak di waktu yang sama. Calon lain di §2.2 juga dicoret karena tidak punya sumber, jadi standarnya kini sama.

### 2.5 H3 · Dicoret

H3 adalah pembalikan gerak Asia saat London buka. **Dicoret owner 25 Des 2026** atas saran IQA, sebelum ada data yang dibuka. Alasannya, penyusun sudah melihat ringkasan tentang pola 2026 yang searah dengan H3, dan 2026 ada di dalam holdout ([§3.3](#33-seberapa-bersih-data-ini)). Selain itu, sumbernya sendiri menyebut efeknya jauh lebih lemah di futures.

Aturan lengkap H2 dan H3 tersimpan di [versi `735cfc7`](https://github.com/2013tib-droid/Xauusd/blob/735cfc79e6012f8adeb18450c792b2d47f2b9c7a/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md). Keduanya **tidak bisa dihidupkan lagi di rencana ini**, termasuk bila H1 gagal.

### 2.6 Perkiraan jumlah trade

Hitungan teoretis dengan asumsi harga bergerak acak, **bukan dari data**. Bias H4 dan H1 diperkirakan searah pada 80% hari, dan syarat |M| lolos pada sekitar 86% hari.

| | Per tahun | Validasi (23 bulan dinilai) | Holdout (22 bulan dinilai) |
|---|---|---|---|
| Sebelum libur AS dan blackout tambahan | ±130 | ±250 | ±240 |
| **Sesudahnya**, dengan perkiraan 15 hari dilewati per tahun | **±120** | **±230** | **±220** |

Angka 15 hari itu perkiraan kasar. Jumlah sebenarnya dihitung dari kalender di PR kode, tanpa data harga, dan dilaporkan ke owner sebelum izin run.

**Cadangannya tipis.** Holdout hanya sekitar 10% di atas 200, dan itu belum dikurangi setup yang terlewat karena lot minimum atau bar yang hilang. Kalau hasilnya di bawah 200, itu gagal. Ambang tidak diturunkan dan periode tidak diperpanjang.

### 2.7 Yang tidak diusulkan, dan kaitannya dengan #218

[Memo #218](https://github.com/2013tib-droid/Xauusd/pull/218) mencatat tiga ide. Rencana ini meneruskannya, bukan membuat daftar baru dari nol.

| Ide | Di rencana ini |
|---|---|
| Jam tetap (London PM fix) | Menjadi **H1**, dengan aturan lengkap |
| Antarpasar (DXY/US10Y M15) | Sempat menjadi H2 memakai real yield harian, lalu **dicoret** (§2.4) |
| Pascarilis | **Tidak diusulkan.** FOMC, CPI, NFP, PPI, Retail Sales dan PCE hanya sekitar 68 rilis per tahun, atau 136 dalam dua tahun, jadi 200 trade tidak tercapai. Kalendernya (B3) juga belum qualified. |
| S01–S05 | Tidak diusulkan. S01–S04 berbasis pola harga, dan S05 hanya memilih di antara keempatnya. |

## 3. Pembagian data

| Tahap | Periode (UTC) | Status sekarang | Dibuka bila |
|---|---|---|---|
| Penemuan | 2010-01-01 s.d. sebelum 2020-01-01 | Belum ada berkas yang siap dipakai | §6 langkah 1–4 selesai |
| **Tidak dipakai** | 2020–2022 | Sudah dipakai dua kali | Tidak pernah, termasuk untuk pemanasan |
| Validasi | 2023-01-01 s.d. sebelum 2025-01-01 | Hanya ada di berkas campuran yang juga berisi holdout | Ada satu calon yang lolos penemuan (§4.2) |
| Holdout | 2025-01-01 s.d. sebelum 2026-12-01 | Terkunci, batasnya sama dengan protokol Phase 04 | Calon itu lolos validasi, sekali saja |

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
| U2 | Dibatalkan. Real yield US Treasury hanya dipakai H2, yang sudah dicoret. | — | — |
| U3 | Kalender 2010–2026, bukan data harga: tanggal dan jam semua event §7 (termasuk pidato dan kesaksian Ketua Fed), libur bank Inggris, serta libur dan tutup lebih awal bursa AS | Sebelum PR kode dikunci | < 1 MB |
| U4 | GOLD M15 XM 2023–2024 dalam berkas bersih tanpa holdout ([D-01](../XAUUSD_HISTORICAL_ACCELERATION_20261214.md)) | Validasi | ±3 MB |
| U5 | GOLD M15 XM 2025–Nov 2026 | Holdout | ±3 MB |

Sebelum dipakai, setiap berkas harga harus lolos `cekdata`, dan zona waktu serta SHA-256-nya dicatat. Zona waktu XM untuk 2023 ke atas masih perlu keputusan owner (B18). Data yang rusak tidak ditambal.

Penemuan memakai harga Dukascopy, sedangkan validasi dan holdout memakai XM, broker yang dipakai owner. Selisih antarsumber adalah bagian dari ujian, bukan alasan mengulang.

### 3.3 Seberapa bersih data ini?

- **2010–2019.** Tidak ada catatan data harganya pernah dibuka di proyek ini. Namun studi yang dirujuk H1 sebagian memakai periode itu, jadi lolos penemuan saja belum cukup.
- **2023–2024.** Pernah dicek kualitas datanya saja: `cekdata` atas ekspor XM, dan [audit arsip publik](../PHASE_02B_ALT2_DATA_QUALITY_REPORT.md) yang mencakup periode ini. Tidak ditemukan hasil backtest-nya di repo.
- **Sudah dikonfirmasi owner 25 Des 2026: belum pernah melihat hasil backtest 2023–2026.** Ini ditanyakan karena catatan lama ambigu. Master Log v1.25 menulis "owner task 5 *ran* `xauusd.run` on the full MT5 export", sedangkan [laporan v1.25](../XAUUSD_CONSOLIDATED_REMEDIATION_V125.md) menulis tugas itu "*akan* membuka" holdout. Jawaban itu pernyataan owner. Catatan di repo sendiri tidak cukup untuk memastikan apakah tugas itu pernah dijalankan.
- **2025–2026.** Tidak sepenuhnya buta. Audit kualitas yang sama mencakup sebagian besar periode ini, kenaikan emas periode itu diketahui umum, dan TRADING_PLAN §1 ditulis dari kondisi 2026.
- **Pengungkapan untuk H3.** Saat mencari literatur untuk dokumen ini, muncul [ringkasan broker](https://www.forex.com/en-us/news-and-analysis/gold-outlook-asia-buys-the-dip-us-hammers-the-rip/) bahwa pada 2026 emas cenderung naik di jam Asia dan turun di jam Eropa. Itu searah dengan H3. **Karena itu H3 dicoret.** H1 tidak memakai pola tersebut.
- **Berkas Myfxbook.** Penyusun belum membacanya. Menurut owner (25 Des 2026), periode akunnya **sebagian besar 2024–2026**, dan tidak ada akun emas yang mencakup 2010–2019. Jadi periode penemuan tidak tersentuh oleh akun emas di berkas itu. Yang tumpang tindih adalah tahun 2024 di validasi dan seluruh holdout. "Sebagian besar" berarti 2023 belum bisa dianggap bersih. Ide yang diambil dari sana sudah terpengaruh kedua periode itu, sehingga lolos di sana lebih lemah sebagai bukti. Akun yang terlihat juga hanya yang bertahan. **Pola itu hanya sumber hipotesis, dan tidak dipakai untuk memilih parameter.**
- **Bagian H1 yang berasal dari sana.** Pemicu, arah dan SL/TP H1 tidak berasal dari sana. Semuanya sudah tertulis di `baa1324`, sebelum tambahan owner. Bentuk umum yang diminta owner (dua arah, exit mengikuti volatilitas, tutup hari itu) mungkin terinspirasi dari berkas itu. Permintaan tersebut ikut menentukan H1 diuji pertama dan ditutup 23.45 WIB, jadi pengaruhnya tidak nol.
- **Pengungkapan dari pencarian pemicu.** Muncul ringkasan uji pihak ketiga yang menyebut strategi momentum intraday tidak lolos di XAUUSD, dengan periode yang tidak diketahui. Muncul juga analisis tak direview bahwa emas cenderung turun antara lelang pagi dan sore. Keduanya tidak dipakai sebagai alasan di §2.2, tetapi sudah terlihat oleh penyusun.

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

**Maksimum 2 run penemuan, 1 run validasi dan 1 run holdout untuk seluruh rencana.** Urutannya:

| Langkah | Run penemuan | Bila lolos | Bila gagal |
|---|---|---|---|
| 1 | H1 | Lanjut ke langkah 2 | **Riset berhenti.** H1-T6 tidak dijalankan. |
| 2 | H1-T6 | Pilih salah satu dengan aturan di bawah | H1 yang maju |

| Aturan | Isi |
|---|---|
| Jatah | **Satu run per strategi per tahap.** Satu-satunya variasi parameter adalah H1-T6, dan itu dihitung sebagai percobaan sendiri. Nilai lain tidak diuji. |
| H1 dan H1-T6 lolos | H1 yang maju. H1-T6 menggantikannya hanya bila expectancy-nya lebih tinggi minimal 0,05R **dan** max drawdown-nya tidak lebih besar. Perbandingan memakai angka yang belum dibulatkan. |
| Yang tidak terpilih | Ditutup, dan tidak menjadi cadangan bila yang terpilih gagal di tahap berikutnya. |
| Gagal | Strategi ditutup. Tidak ada penyetelan, pembalikan arah, penggantian jam, atau varian penyelamat. |
| Laporan | Semua run dilaporkan lengkap, termasuk yang gagal, yang rusak dan yang tidak terpilih. |
| Hipotesis pengganti | Tidak ada di rencana ini. Ide baru butuh dokumen dan izin baru. |
| Semua gagal | Riset strategi berhenti (opsi A di #218), sampai owner memutuskan lain. |

**Run rusak dan ulangan.** Yang menentukan adalah apakah angka hasil **sudah terlihat** oleh siapa pun. Angka hasil berarti **semua keluaran kinerja**, termasuk jumlah dan daftar trade, setup yang terlewat, win rate, laba/rugi, equity, PF, drawdown dan expectancy. **Bila ragu, angka dianggap sudah terlihat.**

| Keadaan | Yang boleh dilakukan |
|---|---|
| Run berhenti **sebelum** ada angka yang terlihat | Boleh diulang satu kali dengan SHA kode dan data yang sama, tanpa izin baru, dan dicatat. Berlaku di semua tahap, termasuk holdout. Run yang berhenti ini **tidak masuk hitungan batas**, karena tidak ada hasil yang terlihat. Bila berhenti lagi, tidak dijalankan lagi tanpa izin tertulis owner yang baru. |
| Angka penemuan atau validasi **sudah** terlihat | Tidak diulang, kecuali IQA dari sesi lain membuktikan ada bug: kode atau data tidak sesuai aturan yang sudah dikunci. Ulangan butuh **izin tertulis owner yang baru** dengan SHA baru, dan dicatat sebagai **percobaan tambahan**. Paling banyak satu kali per run. Validasi hanya boleh diulang bila bug itu tidak menyentuh hasil penemuan **dan holdout belum dibuka**. |
| Angka holdout **sudah** terlihat | **Tidak pernah diulang.** Bila terbukti ada bug, hasilnya tidak sah dan strateginya tidak lolos di rencana ini. |
| Bug yang menyentuh hasil penemuan ditemukan sesudah validasi atau holdout dibuka | Penemuan tidak diulang. Hasilnya tidak sah dan strateginya ditutup. |
| Bug yang menyentuh hasil validasi ditemukan sesudah holdout dibuka | Validasi tidak diulang. Hasilnya tidak sah dan strateginya ditutup. |
| Bug H1 ditemukan sesudah H1-T6 jalan, sebelum validasi | Hasil keduanya tidak sah. Urutannya dimulai lagi dari H1 dengan izin baru, dan keduanya dihitung sebagai percobaan tambahan. Ini hanya boleh bila H1 dan H1-T6 belum pernah diulang karena bug. |
| Jatah ulangan karena bug sudah habis, lalu ditemukan bug lagi | Tidak ada ulangan. Hasilnya tidak sah dan **riset berhenti**. |

- Satu tahap dianggap **dibuka** sejak run pertamanya dimulai, walaupun run itu berhenti tanpa angka.
- Perbaikan bug hanya menyesuaikan kode dengan aturan yang dikunci. Aturannya sendiri tidak boleh diubah.
- Review sesudah run sama ketatnya untuk hasil lolos dan gagal, dan daftar periksanya ditetapkan di PR kode.
- `--verify` hanya mencocokkan hasil dengan SHA yang sama. Itu pemeriksaan, bukan run baru, dan tidak boleh menghasilkan angka yang berbeda.
- **Batas mutlak termasuk ulangan karena bug:** 4 run penemuan, 2 validasi dan 1 holdout. Tanpa bug yang terbukti, batasnya tetap 2, 1 dan 1. Yang dihitung adalah run yang angkanya terlihat.

**Kenapa jumlahnya dibatasi.** Untuk strategi tanpa edge (rata-rata 0R sesudah biaya, simpangan 1,1R, 200 trade), peluang E > 0,15R muncul karena kebetulan:

| Jumlah percobaan | 1 (rencana ini) | 3 | 6 | 10 | 30 |
|---|---|---|---|---|---|
| Peluang ada yang lolos palsu | 3% | 8% | 15% | 24% | 56% |

H1-T6 tidak menambah angka 3% itu, karena hanya dijalankan sesudah H1 lolos. Ulangan karena bug menambahnya sedikit, dan itu sebabnya ulangan dicatat sebagai percobaan tambahan. Ini hitungan sederhana dengan percobaan yang dianggap saling bebas. Validasi dan holdout menekan peluang itu lebih jauh.

### 4.3 Catatan percobaan

Diisi sebelum dan sesudah tiap run. Baris tidak boleh dihapus.

| Strategi | Tahap | Percobaan | SHA dokumen / kode / data | Izin owner | Hasil |
|---|---|---|---|---|---|
| breakout, trend, smc | 2020–2022 | 1 (#208) | lihat laporan | ada | GAGAL |
| breakout, trend, smc | 2020–2022 | 2 (#217) | lihat laporan | ada | GAGAL, dipensiunkan |
| H1 | Penemuan | 1 dari 1, dijalankan 28 Des 06:53:34Z | dokumen `5395e35` / kode `3f05bb00cc35499325d4f9acb8b55dd7424ec4f8` / data `81d3ece636afeff2a0a1a1b7184636b68dca0d21facedda90eb185f6062775ef` | [izin 28 Des](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8141932253) | **GAGAL** (`biaya_stress`): PF 0,589, max DD 41,66%, E −0,181R, 1.166 trade. Digest `633a487ab420962932af14d76fac7d19a38cd677c784b05719380f1973436ec7`. [Catatan run](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8142114364), [IQA: SAH](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8142717665) |
| H1-T6 (hanya bila H1 lolos) | Penemuan | 0 dari 1 | — | — | Tidak dijalankan, karena H1 gagal (§4.2) |
| H2 | Dicoret 25 Des sebelum data dibuka | 0 run | — | — | DICORET |
| H3 | Dicoret 25 Des sebelum data dibuka | 0 run | — | — | DICORET |
| Calon terpilih | Validasi | 0 dari 1 | — | — | Tidak dibuka |
| Calon terpilih | Holdout | 0 dari 1 | — | — | Tidak dibuka |

## 5. Risiko per trade, ukuran akun dan lot minimum

**Diputuskan sebelum run, berlaku sama untuk H1, H1-T6 dan semua tahap, dan tidak diganti sesudah hasil terlihat.** Setup yang tidak terjangkau dilewati.

### 5.1 Risiko per trade: 0,5%

Peluang max drawdown melewati 15%, dari simulasi acak **tanpa data harga** dan tanpa memakai hasil #208 atau #217:

| Risiko per trade | E 0,15R, 10 tahun | E 0,15R, 2 tahun | Tanpa edge (0R), 10 tahun | Tanpa edge (0R), 2 tahun | Rugi 0,1R per trade, 2 tahun |
|---|---|---|---|---|---|
| 0,25% | < 1% | < 1% | 7% | < 1% | < 1% |
| **0,5% (dipilih)** | **< 1%** | **< 1%** | **54%** | **2%** | **23%** |
| 0,75% | 3% | < 1% | 85% | 17% | 63% |
| 1% | 15% | 2% | 97% | 36% | 82% |

E 0,15R adalah batas minimum §8, jadi dua kolom pertama menggambarkan strategi yang **baru saja layak lolos**.

**Asumsi:**

- 1.400 trade untuk 10 tahun dan 240 untuk 2 tahun, dari perkiraan sebelum revisi §2.6. Jumlah trade H1 sekarang diperkirakan lebih sedikit, jadi peluang DD di tabel cenderung sedikit terlalu tinggi. Angkanya tidak dihitung ulang.
- Tiap trade menghasilkan −1R, 0R atau +1,5R, dengan simpangan 1,1R. Pada E 0,15R peluangnya 40%, 23% dan 37%. Pada 0R peluangnya 48%, 19% dan 32%. Pada −0,1R peluangnya 55%, 15% dan 30%.
- Risiko dipotong setengah mulai DD 10% sampai equity kembali ke puncak.
- Trade saling bebas. Pembulatan lot dan rugi yang belum direalisasi tidak dihitung.
- 10.000 jalur per kotak, jadi angkanya bisa meleset sekitar 1 poin persen. Skripnya tidak disimpan di repo.

**Rugi beruntun terpanjang dalam 10 tahun:** biasanya 7 kali pada E 0,15R, dan 10 kali di 5% kasus terburuk. Tanpa edge angkanya 9 dan 13 kali. Sepuluh rugi beruntun memakan sekitar 5% modal pada risiko 0,5%, dan 10% pada risiko 1%.

**Kenapa 0,5%.** Ini risiko terbesar di tabel yang peluangnya tetap di bawah 5% bagi strategi yang baru saja layak lolos, juga bila rugi agak menggerombol. Dengan peluang 10% bahwa hasil trade mengulang hasil sebelumnya, angka 10 tahunnya menjadi < 1% (0,5%), 7% (0,75%) dan 29% (1%).

**Yang tidak dijanjikan:**

- DD tidak pasti ≤ 15%. Kalau strateginya tidak punya edge, DD 15% lebih mungkin terlewati daripada tidak dalam 10 tahun. Kalau rata-ratanya rugi 0,1R, hampir pasti terlewati. Pasar nyata juga bisa lebih buruk daripada asumsi ini.
- Risiko kecil **tidak membuat strategi lebih bagus**. Profit factor dan expectancy dalam R hampir tidak berubah. Yang menjadi lebih mudah hanya syarat DD, sehingga pada tahap 2 tahun penyaring utamanya adalah PF dan expectancy.
- Ambang §8 tetap berlaku penuh: DD > 15% berarti gagal, berapa pun risikonya.

Angka 0,5% ada di bawah batas 1% TRADING_PLAN. Tahap live 0,25% di §8 tidak berubah.

### 5.2 Akibatnya untuk modal

Modal minimum untuk 0,01 lot (1 oz) adalah (SL + $0,205) ÷ risiko. ATR M15 menurut TRADING_PLAN §3.2 adalah $8–14, jadi SL 1,5 × ATR sekitar $12–21. SL H1 bisa lebih lebar dari itu.

| Jarak SL | $6 | $12 | $21 | $42 |
|---|---|---|---|---|
| Risiko 1% (pembanding) | $621 | $1.221 | $2.121 | $4.221 |
| **Risiko 0,5%** | $1.241 | $2.441 | $4.241 | $8.441 |
| Risiko 0,5%, supaya partial bisa jalan (0,02 lot) | $2.482 | $4.882 | $8.482 | $16.882 |
| Risiko 0,25%, saat risiko dipotong setengah | $2.482 | $4.882 | $8.482 | $16.882 |

SL terbesar yang masih muat pada risiko 0,5%:

| Pilihan | Normal | Saat DD 10% | Akibat |
|---|---|---|---|
| **A. $1.000, lot minimum 0,01** | $4,79 | $2,04 | Sesuai modal sekarang, tetapi pada ATR $8–14 **semua setup terlewat**. Holdout hampir pasti gagal karena jumlah trade. |
| **B. $5.000, lot minimum 0,01** | $24,79 | $11,04 | Muat saat normal bila ATR sampai sekitar $16. Begitu DD 10%, setup dengan ATR di atas sekitar $7 terlewat, sehingga equity sulit pulih dan 200 trade kemungkinan tidak tercapai. |
| **B2. $10.000, lot minimum 0,01** (dipilih) | $49,79 | $22,29 | Menampung SL yang sama dengan pilihan B lama pada risiko 1%. Saat DD 10%, SL dasar pada ATR $8–14 masih muat, tetapi sebagian SL yang lebih lebar terlewat. |
| C. $1.000 di akun micro | ± $49,79 | ± $22,29 | Paling cocok untuk modal kecil. Angkanya memakai [spesifikasi sementara](../XAUUSD_OWNER_EXECUTION_20261209.md) (minimum 0,1 oz) yang belum terbukti, dan akun ini tidak tersedia di portal XM owner. |

**Yang dipakai: risiko 0,5% dengan akun $10.000 (B2).** Tujuannya menguji ide tanpa terganggu lot minimum. Konsekuensinya:

- **Kalau lolos, hasilnya tidak berlaku untuk akun $1.000.** Dengan 0,01 lot dan SL $12–21, risiko 0,5% butuh modal $2.441–4.241, dan sekitar dua kalinya supaya partial jalan atau saat risiko dipotong. Pilihan lain adalah akun micro yang sudah terbukti.
- Ini tidak meminta owner menyetor dana.
- B dan B2 di luar tangga modal riset yang ada, yang berhenti di $2.000 ([Amandemen 01](../XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md)). Keputusan owner di bawah membolehkan B2 khusus untuk riset ini.

**Jawaban owner, 25 Des 2026**

- Risiko per trade: ☑ **0,5%**
- Ukuran akun: ☑ **B2, $10.000**
- Tutup paling lambat 23.45 WIB: ☑ **ya**

## 6. Urutan izin

Tiap langkah menunggu langkah sebelumnya. Persetujuan satu langkah bukan izin untuk langkah berikutnya.

| # | Langkah | Oleh |
|---|---|---|
| 1 | Review dokumen ini, termasuk kelayakan tiap hipotesis. [Review pertama](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8061302817) atas `b8c9837`: PASS WITH CONDITIONS. [Review ulang](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8065972466) atas `659504c`: PASS WITH CONDITIONS. W1–W7 dan K1–K6 sudah dikerjakan. Pemeriksaan K1–K6 atas `5395e35`: PASS dari [dua](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066899140) [sesi](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8066943205). **Selesai 25 Des.** | IQA, sesi lain |
| 2 | Risiko, ukuran akun dan batas 23.45 WIB: **sudah diputuskan 25 Des**. Konfirmasi §3.3: **sudah dijawab 25 Des**. [Izin penguncian](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8067763705) pada `5395e35`: **sudah diberikan 25 Des**. Sejak itu aturan §2–§5 terkunci. **Selesai 25 Des.** | Owner |
| 2b | Izin unduh **U3** (kalender, bukan data harga). Diperlukan sebelum PR kode dikunci. [Izin owner](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8068809525) **diberikan 25 Des**; kalendernya ada di [#222](https://github.com/2013tib-droid/Xauusd/pull/222). **Selesai.** | Owner, lalu pelaksana |
| 3 | PR kode dan tes dengan data sintetis, lalu review independen. **Boleh disiapkan sejak 25 Des**, hanya dengan data sintetis. Kode H1 dan kalender U3 disiapkan dan direview di [#222](https://github.com/2013tib-droid/Xauusd/pull/222); status pengunciannya dicatat di sana. | Engineering, lalu IQA |
| 4 | Laporan jumlah hari yang dilewati (§2.1) ke owner: [diterima 26 Des](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078364724). Izin unduh U1, lalu `cekdata` dan pencatatan SHA-256: `cekdata` [BOLEH LANJUT 28 Des](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8141156773), SHA-256 tercatat di sana. **Selesai 28 Des.** | Owner, lalu pelaksana |
| 5 | Izin tertulis untuk run penemuan H1, lalu izin tersendiri untuk H1-T6 bila H1 lolos, masing-masing menyebut SHA kode dan data. Izin run H1 [**diberikan 28 Des**](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8141932253); izin H1-T6 tidak diberikan, karena H1 gagal. **Selesai 28 Des.** | Owner |
| 6 | Run, laporan, lalu review. [Run H1](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8142114364) dan [review IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8142717665) **selesai 28 Des**: SAH, **GAGAL**. Riset berhenti menurut §4.2. | Pelaksana, lalu IQA |
| 7 | Hanya untuk calon terpilih: izin U4 dan satu run validasi, lalu review | Owner, pelaksana, IQA |
| 8 | Hanya bila lolos lagi: izin U5 dan satu run holdout, lalu review | Owner, pelaksana, IQA |
| 9 | Hanya bila lolos semuanya: usul forward test demo (§8 langkah 2) dan pasal baru di TRADING_PLAN | Owner |

Kode baru yang diperlukan di langkah 3 (ditulis di [#222](https://github.com/2013tib-droid/Xauusd/pull/222)): H1 dan varian H1-T6, entry hanya di bar yang jamnya tepat, penutupan posisi menurut jam (23.45 WIB dan 16.45 London), pembacaan daftar libur dan blackout, serta penjaga tanggal yang menolak periode di luar tahap yang diizinkan. Sebelum #222, penjaga hanya menolak data mulai 2023, dan belum menolak 2020–2022.

**Berhenti dan lapor** (ulangan hanya menurut "Run rusak dan ulangan" di §4.2) bila SHA tidak cocok, `cekdata` memberi JANGAN LANJUT, ada bar di luar tahap yang diizinkan, atau verifikasi ulang tidak cocok.

## 7. Di luar dokumen ini

- `docs/TRADING_PLAN.md` belum diubah. §5 masih memuat ketiga strategi lama sebagai strategi aktif, dan penyelarasannya butuh keputusan owner sendiri.
- Briefing (`/brief`, [#216](https://github.com/2013tib-droid/Xauusd/pull/216)) masih memakai ketiga strategi itu. Keluarannya tetap tidak boleh dipakai untuk order.
- B22d, S15, V0a, L8 dan pilot tetap HOLD. Trading tetap NO-GO.
