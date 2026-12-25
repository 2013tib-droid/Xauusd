# Rencana riset strategi baru XAUUSD M15

25 Des 2026 · Status: **DRAFT, belum dikunci** · [review IQA atas `b8c9837`](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8061302817): PASS WITH CONDITIONS, syarat W1–W6 belum dikerjakan · menunggu review ulang IQA dan izin owner · Dokumen saja: tidak ada kode, run, atau data yang dibuka atau diunduh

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

**Isi singkat.** Hipotesis utama (H0) diisi oleh **H1**, pembalikan sesudah lelang emas London sore. Tidak ditemukan pemicu lain yang beralasan untuk bentuk yang diminta owner ([§2.2](#22-hipotesis-utama-h0-diisi-h1)). H1 diuji lebih dulu. H2 dan H3 hanya diuji bila H1 gagal di tahap penemuan. Paling banyak ada 3 run penemuan, 1 run validasi dan 1 run holdout. Peluang semuanya gagal cukup besar, dan itu hasil yang sah.

**Keputusan owner 25 Des 2026 atas usulan di dokumen ini:**

> Setuju risiko 0,5%, akun $10.000, dan tutup paling lambat 23.45 WIB

Ini menetapkan angka di [§5](#5-risiko-per-trade-ukuran-akun-dan-lot-minimum) dan batas jam di [§2.1](#21-aturan-bersama). Persetujuan ini **belum mengunci dokumen** dan bukan izin kode, unduhan atau run ([§6](#6-urutan-izin)).

**Jawaban owner 25 Des 2026** atas dua konfirmasi di [§3.3](#33-seberapa-bersih-data-ini):

1. Owner **belum pernah melihat** hasil backtest periode 2023–2026.
2. Akun di berkas Myfxbook **sebagian besar 2024–2026**, dan tidak ada akun emas yang mencakup 2010–2019. Pola itu hanya sumber hipotesis, **bukan dasar memilih parameter**.

**Yang masih perlu sebelum dokumen dikunci:** syarat W1–W6 dari [review IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8061302817), termasuk keputusan owner apakah H2 dan H3 dicoret, lalu review ulang atas perubahannya. Jawaban di atas tidak mengubah satu pun aturan §2–§5.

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

## 2. Tiga hipotesis

Belum ada bukti satu pun menguntungkan. Semua angka di bawah ditetapkan dari aturan yang sudah ada dan hitungan teoretis, bukan dari data harga.

### 2.1 Aturan bersama

Berlaku untuk ketiganya dan variannya, dan dikunci bersama dokumen ini.

**Batasan desain dari owner:**

| Batasan | Aturan di rencana ini |
|---|---|
| Stop keras | SL dipasang bersamaan dengan entry dan hanya boleh bergerak ke arah profit. Harga bisa melompati SL, jadi satu trade tetap bisa rugi sedikit lebih dari 1R. |
| Risiko tetap | Persentase yang sama untuk semua hipotesis dan tahap ([§5](#5-risiko-per-trade-ukuran-akun-dan-lot-minimum)). |
| Tidak menambah posisi | Maksimal satu posisi dan satu entry per hari. Tidak ada averaging, grid, martingale, atau entry ulang sesudah SL. |
| Dua arah | Aturan BUY dan SELL simetris. |
| Hari yang sama | **Hari dihitung menurut tanggal WIB** (`Asia/Jakarta`, UTC+7, tanpa DST). Posisi yang masih terbuka ditutup di open bar **23.45 WIB**. |

**Risiko dipotong setengah saat DD 10%** (TRADING_PLAN §3.4) tetap berlaku sampai equity kembali ke puncak lama. Ini mengecilkan trade berikutnya sesudah rugi, jadi arahnya kebalikan dari martingale dan tidak menambah posisi. §3.4 menulis "turun jadi 0,5%" untuk risiko awal 1%. Di sini yang dipakai adalah setengah dari risiko awal, sama dengan perilaku engine sekarang.

**Kenapa tanggal WIB.** Trade dijalankan manual dari WIB, dan engine menghitung batas rugi harian menurut tanggal WIB. Jam 23.45 menyisakan satu bar sebelum hari berganti.

**Hasil pemeriksaan H1–H3:**

| | Jam posisi terbuka paling lama (WIB, musim panas / dingin) | Stop, risiko, satu posisi, dua arah | Hari yang sama |
|---|---|---|---|
| H1 | 21.15–23.45 / 22.15–23.45 | ✓ | **Tadinya melanggar**: bisa berakhir 00.15 atau 01.15 WIB. Sekarang dipotong di 23.45. |
| H2 | 15.00–18.00 / 16.00–19.00 | ✓ | ✓ |
| H3 | 14.15–17.15 / 15.15–18.15 | ✓ | ✓ |

**Aturan lain:**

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
| Batas rugi | 2R per hari, 4R per minggu, risiko dipotong setengah saat drawdown 10%. |
| Tutup paksa | Open bar 23.45 WIB (12.45 New York di musim panas, 11.45 di musim dingin). Menggantikan batas 13.30 New York di versi sebelumnya. |
| Hari tanpa trade | Hari libur bank Inggris, 24 dan 31 Des, serta hari dengan bar yang hilang di jendela sinyal. Daftar tanggalnya dikunci di PR kode. |
| Pemanasan | 30 hari kalender pertama tiap tahap hanya untuk indikator, tanpa trade. Data 2022 tidak dipakai untuk memanaskan 2023. |

**Soal blackout §7.** H2 dan H3 selesai sebelum rilis 08.30 New York. H1 masuk sesudah rilis itu dan selesai sebelum blackout FOMC 14.00. Dua celah tersisa untuk H1:

- Sebagian pernyataan FOMC sekitar 2011–2012 terbit sebelum 14.00. Hari seperti itu dilewati. Tanggal dan jamnya diambil dari situs Fed dan dicek sebelum run.
- Pidato Ketua Fed belum punya kalender yang qualified. Untuk ini hasil H1 bisa lebih optimis daripada kenyataan, dan laporan wajib menyebutnya.

### 2.2 Hipotesis utama (H0) diisi H1

Owner meminta strategi intraday dua arah, dengan stop dan target mengikuti volatilitas, yang ditutup hari itu juga. Itu mengatur **exit**, belum mengatur kapan masuk. Pemicu yang diperiksa:

| Calon pemicu | Bukti yang ditemukan | Putusan |
|---|---|---|
| Arah hari ini berlanjut di 30 menit terakhir sebelum bursa tutup | Tercatat di [lebih dari 60 futures, termasuk komoditas](https://pure.eur.nl/en/publications/hedging-demand-and-market-intraday-momentum/), dan [ada pola serupa di ETF emas](https://ideas.repec.org/a/eee/jrpoli/v69y2020ics030142072030862x.html) | **Dicoret.** Yang bisa ditebak adalah 30 menit terakhir. ETF emas tutup pukul 16.00 New York, atau 03.00–04.00 WIB. Itu di luar jam trading §2. |
| Harga keluar dari rentang gerak normal pada jam itu, lalu diikuti | [Diteliti di ETF saham S&P 500](https://ssrn.com/abstract=4824172). Tidak ditemukan studi emas. | **Dicoret.** Ini tetap mengikuti tembusan, satu keluarga dengan breakout, S03 dan S04. Yang berganti hanya cara menghitung batasnya. |
| Arah sesi London diikuti saat New York buka | Tidak ditemukan | **Dicoret.** Tidak ada sumber, jadi alasannya akan dikarang. |
| Dorongan menjelang lelang London sore, lalu dilawan | Lihat [§2.3](#23-h1--pembalikan-sesudah-lelang-emas-london-sore) | **Dipilih.** Ini sama dengan H1. |
| Gerak sesi Asia, lalu dilawan | Lihat [§2.5](#25-h3--pembalikan-gerak-asia-saat-london-buka) | Sama dengan H3. Tidak didahulukan karena mungkin terkontaminasi (§3.3). |

**Jadi H0 bukan hipotesis keempat.** H1 sudah memenuhi bentuk yang diminta: dua arah, SL minimal 1,5 × ATR, TP mengikuti jarak SL, dan ditutup hari itu juga. Nama H0 tidak dipakai lagi di bawah ini supaya tidak terhitung dua kali. H1 dipilih karena alasannya paling kuat di antara ketiganya, bukan karena sudah terbukti.

Batas pencarian ini: studi di tabel hanya dibaca dari abstrak dan ringkasan pencarian, karena berkas lengkapnya tidak bisa dibuka dari sesi penyusun.

**Beda H1 dengan strategi yang gagal** (dibaca dari `xauusd/strategies/` di `e2d5946`). "TF" berarti timeframe, supaya TF H1 tidak tertukar dengan hipotesis H1:

| | Breakout | Trend | H1 |
|---|---|---|---|
| Pemicu | Close menembus range 8 bar yang sempit, dengan body dan range candle besar | Harga menyentuh zona EMA 20–50, lalu muncul pin bar atau engulfing | Jam lelang 15.00 London, sesudah harga terdorong selama satu jam |
| Arah | Mengikuti tembusan | Mengikuti tren TF H4 dan TF H1 | **Melawan** dorongan, tidak mengikuti tren |
| Filter | Bias TF H1, jarak ke high/low hari itu, jam 14.00–15.30 dan 19.30–21.00 WIB | TF H4 dan TF H1 searah, ADX ≥ 20, struktur utuh, sesi London dan NY | TF H4 dan TF H1 tidak berlawanan, Senin–Kamis, satu jam tetap |
| SL | Sisi lain range + 0,3 × ATR | Swing terakhir + 0,3 × ATR | Minimal 1,5 × ATR, atau ujung harga sekitar lelang + 0,3 × ATR |
| TP | 1,5R | 1,5R atau swing sebelumnya, yang lebih jauh | 1,5R |
| Exit lain | Harga kembali ke dalam range, 12 bar | Close menembus EMA 50, 12 bar | 12 bar atau 23.45 WIB |

**Yang sama tidak dihitung sebagai pembeda:** ATR, buffer 0,3 × ATR, target 1,5R, partial dan breakeven di 1R, time stop 12 bar, dan sifat intraday. Bedanya ada di pemicu dan arah. Breakout dan trend mengikuti gerak yang terlihat di chart, sedangkan H1 melawan tekanan order di satu jam yang sudah diketahui.

| Strategi riset | Pemicu | Beda dengan H1 |
|---|---|---|
| S01 | Harga kembali ke sisi EMA cepat, searah tren TF H1 | Mengikuti tren |
| S02 | Harga kembali ke dalam Bollinger Band saat ADX TF H1 ≤ 20 | **Paling mirip**, karena sama-sama melawan gerak. S02 bisa menyala kapan saja dari pola harga. H1 hanya di jam lelang, tanpa melihat band atau ADX. |
| S03 | Close menembus Donchian sesudah volatilitas menyempit | Mengikuti tembusan |
| S04 | Close menembus range Asia | Mengikuti tembusan |
| S05 | Memilih di antara S01–S04 menurut kondisi pasar | Tidak punya pemicu sendiri |

S01–S05 juga memakai SL 1,5 × ATR, dengan target 2R dan batas tahan 120 menit. SL yang sama bukan pembeda. **Kesimpulan:** H1 bukan setelan ulang, jadi tidak dicoret. Itu hanya berarti idenya berbeda, bukan bahwa hasilnya akan lebih baik.

### 2.3 H1 · Pembalikan sesudah lelang emas London sore

**Alasan ekonomis.** Harga acuan emas dunia ditetapkan lewat [lelang pukul 15.00 London](https://www.lbma.org.uk/prices-and-data/lbma-gold-price/lbma-gold-price). Produsen, dana dan bank yang harus bertransaksi di harga itu menumpuk order di sekitarnya. Dealer yang menampung order tersebut menanggung risiko dan meminta imbalan, sehingga harga terdorong sementara lalu kembali.

**Bukti yang ada.** Di pasar valuta, pola naik-lalu-balik di sekitar jam fixing tercatat selama 21 tahun dan dijelaskan lewat risiko persediaan dealer ([Krohn, Mueller dan Whelan, 2024](https://www.bankofcanada.ca/2021/10/staff-working-paper-2021-48/)). Di emas, volume dan volatilitas melonjak saat fixing sore ([Caminschi dan Heaney, 2014](https://ideas.repec.org/a/wly/jfutmk/v34y2014i11p1003-1039.html)).

**Kelemahan.** Pembalikan harga emas sesudah lelang adalah kesimpulan dari pasar valuta, bukan temuan di emas. Caminschi dan Heaney justru menemukan [informasi lelang bocor ke pasar sebelum hasilnya terbit](https://research-repository.uwa.edu.au/en/publications/fixing-a-leaky-fixing-short-term-market-reactions-to-the-london-p/). Bila dorongan itu berisi informasi, harga tidak perlu kembali. Mekanisme lelang juga berganti pada [20 Maret 2015](https://www.lbma.org.uk/articles/the-new-lbma-gold-price-successfully-launched-on-20th-march-2015), dan tidak ditemukan studi emas sesudah itu. Selain itu, pukul 15.00 London biasanya sama dengan 10.00 New York, saat data AS seperti ISM terbit. Gerak karena data berisi informasi dan bisa tidak kembali. Rilis itu tidak ada di daftar blackout §7, jadi harinya tidak dilewati.

| Aturan | Isi |
|---|---|
| Hari | Senin–Kamis. Jumat tidak, karena jam entry-nya lewat 21.00 WIB (§2). |
| Dorongan (M) | Close bar 14.45 dikurangi open bar 14.00 London |
| Syarat | \|M\| ≥ 0,25 × ATR |
| Bar sinyal | Bar 15.00 London |
| Arah | M naik → SELL. M turun → BUY. |
| Entry | Open bar 15.15 London (21.15 WIB musim panas, 22.15 WIB musim dingin) |
| SL | Yang lebih jauh dari dua ini: SL dasar, atau ujung harga 14.00–15.15 London + 0,3 × ATR |
| Exit | SL, TP, partial/breakeven, 12 bar, atau 23.45 WIB, mana yang lebih dulu |

**Akibat batas 23.45 WIB.** Batas ini selalu datang sebelum 12 bar. H1 paling lama terbuka 10 bar di musim panas (2,5 jam) dan 6 bar di musim dingin (1,5 jam). Di musim dingin TP lebih sulit tercapai, dan lebih banyak trade akan berakhir di jam tutup.

**Diputuskan owner 25 Des.** TRADING_PLAN §2 menyebut 23.00–07.00 WIB zona terlarang. Di sini, seperti di engine sekarang, itu dibaca sebagai larangan **membuka** posisi. Owner menyetujui batas 23.45 WIB, jadi posisi H1 yang sudah terbuka boleh melewati 23.00 dan H1 tetap diuji. Ini hanya berlaku untuk riset ini, dan TRADING_PLAN tidak berubah. Jamnya tidak boleh digeser sesudah hasil terlihat.

**Varian H1-T6.** Sama persis dengan H1, tetapi ditutup sesudah **6 bar** (1,5 jam). Alasannya, bila harga terdorong karena persediaan dealer, pembalikannya seharusnya cepat. Di musim dingin hasilnya hampir sama dengan H1, jadi yang diuji praktis hanya musim panas. Kapan varian ini boleh dijalankan diatur di [§4.2](#42-batas-percobaan).

**Filter sesi London/NY tidak menjadi varian.** Ketiga hipotesis sudah masuk di satu jam tetap di sesi London atau NY, jadi filter itu tidak mengubah apa pun. Jumlah percobaannya nol.

### 2.4 H2 · Lanjutan sehari sesudah real yield AS berubah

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

### 2.5 H3 · Pembalikan gerak Asia saat London buka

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

### 2.6 Perkiraan jumlah trade

Hitungan teoretis dengan asumsi harga bergerak acak, **bukan dari data**. Bias H4 dan H1 diperkirakan searah pada 80% hari, dan simpangan harian real yield diasumsikan 5–6 basis poin.

| Hipotesis | Per tahun | Validasi (23 bulan dinilai) | Holdout (22 bulan dinilai) |
|---|---|---|---|
| H1 | ±130 | ±250 | ±240 |
| H2 | ±150 | ±285–300 | ±275–285 |
| H3 | ±150 | ±290 | ±275 |

Ketiganya bisa mencapai 200 trade, tetapi cadangannya tipis dan belum dikurangi setup yang terlewat karena lot minimum. Kalau hasilnya di bawah 200, itu gagal. Ambang tidak diturunkan dan periode tidak diperpanjang.

### 2.7 Yang tidak diusulkan, dan kaitannya dengan #218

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
| U2 | Real yield 10 tahun US Treasury 2010–2019, hanya untuk H2 | Penemuan, hanya bila H1 gagal | < 1 MB |
| U3 | Tanggal dan jam FOMC, serta hari libur bank Inggris, 2010–2026 (bukan data harga) | Sebelum PR kode dikunci | < 1 MB |
| U4 | GOLD M15 XM 2023–2024 dalam berkas bersih tanpa holdout ([D-01](../XAUUSD_HISTORICAL_ACCELERATION_20261214.md)), dan real yield 2023–2024 bila calonnya H2 | Validasi | ±3 MB |
| U5 | GOLD M15 XM 2025–Nov 2026, dan real yield bila calonnya H2 | Holdout | ±3 MB |

Sebelum dipakai, setiap berkas harga harus lolos `cekdata`, dan zona waktu serta SHA-256-nya dicatat. Zona waktu XM untuk 2023 ke atas masih perlu keputusan owner (B18). Data yang rusak tidak ditambal.

Penemuan memakai harga Dukascopy, sedangkan validasi dan holdout memakai XM, broker yang dipakai owner. Selisih antarsumber adalah bagian dari ujian, bukan alasan mengulang.

### 3.3 Seberapa bersih data ini?

- **2010–2019.** Tidak ada catatan data harganya pernah dibuka di proyek ini. Namun studi yang mendasari H1 sebagian memakai periode itu, jadi lolos penemuan saja belum cukup.
- **2023–2024.** Pernah dicek kualitas datanya saja: `cekdata` atas ekspor XM, dan [audit arsip publik](../PHASE_02B_ALT2_DATA_QUALITY_REPORT.md) yang mencakup periode ini. Tidak ditemukan hasil backtest-nya di repo.
- **Sudah dikonfirmasi owner 25 Des 2026: belum pernah melihat hasil backtest 2023–2026.** Ini ditanyakan karena catatan lama ambigu. Master Log v1.25 menulis "owner task 5 *ran* `xauusd.run` on the full MT5 export", sedangkan [laporan v1.25](../XAUUSD_CONSOLIDATED_REMEDIATION_V125.md) menulis tugas itu "*akan* membuka" holdout. Jawaban itu pernyataan owner. Catatan di repo sendiri tidak cukup untuk memastikan apakah tugas itu pernah dijalankan.
- **2025–2026.** Tidak sepenuhnya buta. Audit kualitas yang sama mencakup sebagian besar periode ini, kenaikan emas periode itu diketahui umum, dan TRADING_PLAN §1 ditulis dari kondisi 2026.
- **Pengungkapan untuk H3.** Saat mencari literatur untuk dokumen ini, muncul [ringkasan broker](https://www.forex.com/en-us/news-and-analysis/gold-outlook-asia-buys-the-dip-us-hammers-the-rip/) bahwa pada 2026 emas cenderung naik di jam Asia dan turun di jam Eropa. Itu searah dengan H3. Aturannya tetap simetris dan tidak diubah karenanya, tetapi IQA boleh mencoret H3 karena alasan ini.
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

**Maksimum 3 run penemuan, 1 run validasi dan 1 run holdout untuk seluruh rencana.** Urutannya:

| Langkah | Run penemuan | Bila lolos | Bila gagal |
|---|---|---|---|
| 1 | H1 | Lanjut ke 2a | Lanjut ke 2b. **H1-T6 tidak dijalankan.** |
| 2a | H1-T6 | Pilih salah satu dengan aturan di bawah | H1 yang maju |
| 2b | H2 dan H3 | Pilih salah satu dengan aturan di bawah | Riset berhenti |

Jadi jalur 2a memakai 2 run dan jalur 2b memakai 3 run. Bila H1 lolos penemuan, H2 dan H3 tidak dijalankan di rencana ini, termasuk bila H1 kemudian gagal di validasi atau holdout.

| Aturan | Isi |
|---|---|
| Jatah | **Satu run per hipotesis atau varian per tahap.** Satu-satunya variasi parameter adalah H1-T6, dan itu dihitung sebagai percobaan sendiri. Nilai lain tidak diuji. |
| H1 dan H1-T6 lolos | H1 yang maju. H1-T6 menggantikannya hanya bila expectancy-nya lebih tinggi minimal 0,05R **dan** max drawdown-nya tidak lebih besar. |
| H2 dan H3 lolos | Yang expectancy-nya lebih tinggi. Bila selisihnya kurang dari 0,05R, yang max drawdown-nya lebih kecil. |
| Yang tidak terpilih | Ditutup, dan tidak menjadi cadangan bila yang terpilih gagal di tahap berikutnya. |
| Gagal | Hipotesis ditutup. Tidak ada penyetelan, pembalikan arah, penggantian jam, penggabungan antarhipotesis, atau varian penyelamat. |
| Laporan | Semua run dilaporkan lengkap, termasuk yang gagal dan yang tidak terpilih. |
| Run rusak | Boleh diulang satu kali bila tidak menghasilkan angka, atau bila IQA membuktikan ada bug. Hasil lama tetap dilaporkan dan jatahnya tercatat terpakai. Rusak lagi berarti ditutup. |
| Hipotesis pengganti | Tidak ada di rencana ini. Ide baru butuh dokumen dan izin baru. |
| Semua gagal | Riset strategi berhenti (opsi A di #218), sampai owner memutuskan lain. |

**Kenapa jumlahnya dibatasi.** Untuk strategi tanpa edge (rata-rata 0R sesudah biaya, simpangan 1,1R, 200 trade), peluang E > 0,15R muncul karena kebetulan:

| Jumlah percobaan | 1 | 3 (rencana ini) | 6 | 10 | 30 |
|---|---|---|---|---|---|
| Peluang ada yang lolos palsu | 3% | 8% | 15% | 24% | 56% |

H1-T6 tidak menambah angka 8% itu, karena hanya dijalankan sesudah H1 lolos. Ini hitungan sederhana dengan percobaan yang dianggap saling bebas. Validasi dan holdout menekan peluang itu lebih jauh.

### 4.3 Catatan percobaan

Diisi sebelum dan sesudah tiap run. Baris tidak boleh dihapus.

| Strategi | Tahap | Percobaan | SHA dokumen / kode / data | Izin owner | Hasil |
|---|---|---|---|---|---|
| breakout, trend, smc | 2020–2022 | 1 (#208) | lihat laporan | ada | GAGAL |
| breakout, trend, smc | 2020–2022 | 2 (#217) | lihat laporan | ada | GAGAL, dipensiunkan |
| H1 | Penemuan | 0 dari 1 | — | — | — |
| H1-T6 (hanya bila H1 lolos) | Penemuan | 0 dari 1 | — | — | — |
| H2 (hanya bila H1 gagal) | Penemuan | 0 dari 1 | — | — | — |
| H3 (hanya bila H1 gagal) | Penemuan | 0 dari 1 | — | — | — |
| Calon terpilih | Validasi | 0 dari 1 | — | — | — |
| Calon terpilih | Holdout | 0 dari 1 | — | — | — |

## 5. Risiko per trade, ukuran akun dan lot minimum

**Diputuskan sebelum run, berlaku sama untuk semua hipotesis dan tahap, dan tidak diganti sesudah hasil terlihat.** Setup yang tidak terjangkau dilewati.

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

- 1.400 trade untuk 10 tahun dan 240 untuk 2 tahun, dibulatkan dari §2.6.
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

Modal minimum untuk 0,01 lot (1 oz) adalah (SL + $0,205) ÷ risiko. ATR M15 menurut TRADING_PLAN §3.2 adalah $8–14, jadi SL 1,5 × ATR sekitar $12–21. SL H1 dan H3 bisa lebih lebar dari itu.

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
| 1 | Review dokumen ini, termasuk kelayakan tiap hipotesis. [Review pertama](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8061302817) atas `b8c9837`: PASS WITH CONDITIONS. **Belum selesai:** W1–W6 dikerjakan, lalu perubahannya direview. | IQA, sesi lain |
| 2 | Risiko, ukuran akun dan batas 23.45 WIB: **sudah diputuskan 25 Des**. Konfirmasi §3.3: **sudah dijawab 25 Des**. Masih perlu: izin tertulis yang menyebut SHA dokumen, sesudah langkah 1 selesai. Sejak itu aturan §2–§5 terkunci. | Owner |
| 3 | PR kode dan tes dengan data sintetis, lalu review independen | Engineering, lalu IQA |
| 4 | Izin unduh U1 (U2 hanya bila H1 gagal), lalu `cekdata` dan pencatatan SHA-256 | Owner, lalu pelaksana |
| 5 | Izin tertulis untuk run penemuan H1, lalu izin tersendiri untuk langkah 2a atau 2b di §4.2, masing-masing menyebut SHA kode dan data | Owner |
| 6 | Run, laporan, lalu review | Pelaksana, lalu IQA |
| 7 | Hanya untuk calon terpilih: izin U4 dan satu run validasi, lalu review | Owner, pelaksana, IQA |
| 8 | Hanya bila lolos lagi: izin U5 dan satu run holdout, lalu review | Owner, pelaksana, IQA |
| 9 | Hanya bila lolos semuanya: usul forward test demo (§8 langkah 2) dan pasal baru di TRADING_PLAN | Owner |

Kode baru yang diperlukan di langkah 3 (belum ditulis): tiga hipotesis dan varian H1-T6, penutupan posisi pada 23.45 WIB, pembacaan daftar hari libur dan real yield, serta penjaga tanggal yang menolak periode di luar tahap yang diizinkan. Penjaga sekarang hanya menolak data mulai 2023, dan belum menolak 2020–2022.

**Berhenti dan lapor, tanpa mengulang run,** bila SHA tidak cocok, `cekdata` memberi JANGAN LANJUT, ada bar di luar tahap yang diizinkan, atau verifikasi ulang tidak cocok.

## 7. Di luar dokumen ini

- `docs/TRADING_PLAN.md` belum diubah. §5 masih memuat ketiga strategi lama sebagai strategi aktif, dan penyelarasannya butuh keputusan owner sendiri.
- Briefing (`/brief`, [#216](https://github.com/2013tib-droid/Xauusd/pull/216)) masih memakai ketiga strategi itu. Keluarannya tetap tidak boleh dipakai untuk order.
- B22d, S15, V0a, L8 dan pilot tetap HOLD. Trading tetap NO-GO.
