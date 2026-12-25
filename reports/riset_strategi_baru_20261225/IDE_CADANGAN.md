# Ide cadangan bila H1 gagal

26 Des 2026 · Status: **daftar kosong DIKUNCI owner pada `21e3bc4`** ([keputusan 26 Des](https://github.com/2013tib-droid/Xauusd/pull/227#issuecomment-8079067703)), menunggu review sesi lain · Dokumen saja: tidak ada kode, backtest, data harga atau grafik harga · Bukan izin menguji apa pun

## 1. Hasil: nol ide

**Tidak ada ide cadangan yang layak diusulkan.** Dua belas calon diperiksa, dan semuanya gugur ([§2](#2-calon-yang-diperiksa)). Urutan ide yang dikunci owner adalah **daftar kosong**.

Artinya, bila H1 gagal di penemuan, belum ada metode lain yang bisa owner jalankan di MT5. Riset berhenti seperti tertulis di [rencana §4.2](RENCANA_RISET_STRATEGI_BARU.md#42-batas-percobaan), dan trading tetap NO-GO.

**Tiga penyebab yang paling sering muncul:**

1. **Jamnya di luar jangkauan.** Pola emas dan futures yang alasannya paling jelas terjadi menjelang bursa tutup, yaitu lewat tengah malam WIB.
2. **Terlalu jarang.** Syarat 200 trade di validasi dan holdout menuntut sinyal hampir setiap hari ([§3](#3-berapa-sering-sebuah-ide-harus-memberi-sinyal)). Pola yang menunggu kejadian luar biasa tidak mencapainya.
3. **Kembali ke keluarga lama.** Sebagian calon ternyata breakout, H1 atau H3 dengan nama lain.

**Kelemahan terbesar dokumen ini:** semua studi hanya dibaca dari **abstrak atau kutipan hasil pencarian. Tidak ada yang dibaca penuh.** Naskah lima studi dicoba dibuka, dan semuanya diblokir jaringan sesi ini. Ide yang bagus bisa saja terlewat, jadi nol di sini berarti "tidak ditemukan", bukan "tidak ada".

## 2. Calon yang diperiksa

Nomor syarat mengikuti permintaan owner: 1 sumber, 2 bukan setelan ulang, 3 batasan owner, 4 TRADING_PLAN, 5 bisa manual, 6 jumlah trade.

| # | Calon | Yang ditemukan | Gugur karena |
|---|---|---|---|
| 1 | Harga ditolak di angka bulat | Di valuta, order ambil untung [menumpuk di angka bulat](https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html) dan harga [relatif sering berbalik di sana](https://www.newyorkfed.org/research/staff_reports/sr150.html). Di emas, angka bulat [memengaruhi rata-rata dan varians harga](https://ideas.repec.org/p/iis/dispap/iiisdp053.html), dan [studi lanjutan](https://research.ucc.ie/en/publications/mind-the-gap-psychological-barriers-in-gold-and-silver-prices/) menemukan batas di angka berakhiran 0 dan 00. | **Kejujuran.** Penyusun terlanjur melihat hasil uji pihak ketiga yang mungkin mencakup periode uji. Lihat [§2.1](#21-calon-yang-paling-dekat-angka-bulat). |
| 2 | Harga menembus angka bulat, lalu diikuti | Order stop menumpuk tepat di luar angka bulat, dan di valuta [efeknya lebih besar dan lebih lama](https://www.newyorkfed.org/research/staff_reports/sr150.html) daripada pembalikannya. | Syarat 2. Ini mengikuti tembusan, satu keluarga dengan breakout, S03 dan S04. Rencana §2.2 mencoret calon lain dengan alasan yang sama. |
| 3 | Arah hari ini berlanjut di 30 menit terakhir bursa | Tercatat di [lebih dari 60 futures](https://pure.eur.nl/en/publications/hedging-demand-and-market-intraday-momentum/), dan [ada pola serupa di ETF emas](https://ideas.repec.org/a/eee/jrpoli/v69y2020ics030142072030862x.html). | Syarat 4. ETF emas tutup pukul 03.00–04.00 WIB. Sudah dicoret di rencana §2.2. |
| 4 | Setengah jam pertama sesi malam Shanghai menebak arah berikutnya | [Ada di futures logam Tiongkok](https://www.econbiz.de/Record/night-trading-and-intraday-return-predictability-evidence-from-chinese-metal-futures-market/10014238341), termasuk emas. Sesinya buka pukul 20.00 WIB sepanjang tahun. | Syarat 1 dan 3. Sumbernya bukan XAUUSD, dan kutipan yang terbaca tidak menyebut jam yang ditebak. Bila jam itu adalah penutupan sesi siang Shanghai (14.00 WIB besoknya), posisi harus menginap. Jam keluar lain berarti dikarang. |
| 5 | Melawan gerak ekstrem kemarin | Emas cenderung [berbalik sehari sesudah gerak abnormal](https://link.springer.com/10.1007/s11408-021-00380-w), 2009–2020. | Syarat 6. Hanya sekitar 110 trade per tahap ([§3](#3-berapa-sering-sebuah-ide-harus-memberi-sinyal)). [Studi lain dari kelompok penulis yang sama](https://bura.brunel.ac.uk/handle/2438/13887?mode=full) justru menemukan strategi melawan gerak tidak untung di komoditas. |
| 6 | Mengikuti gerak ekstrem sampai hari itu selesai | Studi pertama di nomor 5 juga menemukan momentum di hari yang sama. | Syarat 2 dan 6. Ini mengikuti tembusan, dan sama jarangnya. |
| 7 | Reaksi sesudah rilis berita AS, termasuk klaim pengangguran mingguan | Reaksi futures logam [cepat dan besar](https://mountainscholar.org/items/e073c497-6566-4d5b-8e13-b08f1ede2236), dan di pasar futures secara umum [sebagian besar terjadi di menit pertama](https://espace.curtin.edu.au/bitstream/handle/20.500.11937/28039/227202_227202.pdf?sequence=2). | Syarat 1 dan 6. Sesudah blackout 15 menit, tidak ada sumber bahwa geraknya berlanjut. Rilis §7 (±68) ditambah klaim mingguan (±52) hanya memberi sekitar 180 trade per tahap. |
| 8 | Emas terlambat mengikuti euro atau dolar | [Satu artikel trader](https://www.traders.com/Documentation/FEEDbk_docs/2010/11/Trongone.html), dan [satu makalah metode](https://arxiv.org/pdf/1504.06235) dengan jeda sekitar 5–10 menit antarpasar. | Syarat 1 dan 5. Jeda itu lebih pendek dari satu candle M15, dan hasil untuk emas terhadap euro tidak terbaca. |
| 9 | Pembalikan sesudah lelang pagi London atau fixing valuta pukul 16.00 London | Mekanismenya [sama dengan H1](https://www.bankofcanada.ca/2021/10/staff-working-paper-2021-48/), dengan bukti dari valuta. | Syarat 2. Ini H1 di jam lain, dan rencana §4.2 melarang penggantian jam. |
| 10 | Tekanan harga di sekitar lelang obligasi AS | Imbal hasil [naik menjelang lelang lalu berbalik](https://www.newyorkfed.org/research/staff_reports/sr1188.html). | Syarat 1 dan 4. Tidak ada studi emas. Lelang obligasi umumnya ditutup pukul 13.00 New York, atau 00.00–01.00 WIB. |
| 11 | Arah tetap menurut jam | [Tesis mahasiswa](https://research.cbs.dk/en/studentProjects/gold-price-dynamics-around-the-clock/): emas naik di jam Asia dan turun di jam lain. | Syarat 2 dan 3. Tiap jam hanya punya satu arah, dan polanya searah dengan H3 yang sudah dicoret. |
| 12 | Return di jam yang sama berulang di hari berikutnya | [Tercatat di saham AS](https://www.kellogg.northwestern.edu/academics-research/research/detail/2010/intraday-patterns-in-the-cross-section-of-stock-returns). | Syarat 1. Tidak ditemukan studi emas. H2 dicoret karena sumbernya juga tidak ada. |

Pencarian juga mencakup emas terhadap indeks saham, rasio emas dan perak, serta aturan teknikal intraday. Tidak ada pemicu yang bisa dirujuk untuk XAUUSD M15 dari sana. Satu [makalah tentang moving average 5 menit](https://c.mql5.com/forextsd/forum/174/does_technical_analysis_beat_the_market__evidence_from_high_frequency_trading_in_gold_and_silver.pdf) menyebut emas bisa untung, tetapi itu mengikuti tren, sekeluarga dengan trend dan S01.

### 2.1 Calon yang paling dekat: angka bulat

Calon nomor 1 punya alasan ekonomis dan studi di emas, serta tidak gugur oleh jam atau keluarga strategi. Calon ini tetap dicoret:

- **Hasil uji sudah terlihat.** Judul dan ringkasan dua tulisan di MQL5 muncul saat mencari literatur. [Yang pertama](https://www.mql5.com/en/blogs/post/784422) menguji 8.279 sentuhan dan menyebut level $100 tidak lebih kuat sebagai titik balik daripada harga acak. [Yang kedua](https://www.mql5.com/en/blogs/post/775454) menyebut level $20 dihormati. Periodenya tidak diketahui, jadi dianggap mencakup 2023–2026. Jarak level apa pun yang dipilih sekarang akan terpengaruh keduanya.
- **Buktinya tipis untuk target 1,5R.** Studi emas membahas rata-rata dan varians, dan ringkasannya tidak menyebut pembalikan yang bisa diperdagangkan. Bukti pembalikannya dari valuta.
- **Jarak levelnya harus dikarang.** Harga dan gerak emas berubah jauh antara 2010 dan 2026, sehingga satu jarak dalam dolar tidak berarti sama. Tidak ada sumber untuk jarak yang mengikuti volatilitas.

Aturan lengkapnya sengaja tidak ditulis, supaya tidak terbaca sebagai cadangan tidak resmi.

## 3. Berapa sering sebuah ide harus memberi sinyal

Hitungan ini tanpa data harga. Jumlah harinya dari [kalender #222](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078364724), dan anggapan bias H4 dan H1 searah di 80% hari dari rencana §2.6.

| | Validasi | Holdout |
|---|---|---|
| Hari Senin–Kamis sesudah pemanasan | 401 | 381 |
| Dilewati karena libur atau blackout | 42 | 34 |
| Sisa | 359 | 347 |
| Bias searah (80%) | ±287 | ±278 |
| **Sinyal minimum untuk 200 trade** | **±70% hari itu** | **±72% hari itu** |
| Bila Jumat boleh dipakai (×1,25) | ±56% dari ±359 | ±58% dari ±347 |

Ini memakai satu entry per hari dan kalender untuk jam H1. Ide di jam lain punya hari blackout yang berbeda, jadi angkanya perkiraan.

**Contoh, calon nomor 5.** Bila "ekstrem" berarti lebih dari 1 simpangan baku dan return dianggap normal, itu terjadi di sekitar 32% hari. Dengan Jumat pun hasilnya ±114 trade di validasi dan ±110 di holdout. Tanpa filter bias, yang melanggar §4, jumlahnya tetap hanya ±142 dan ±137. Definisi yang dipakai studinya tidak terbaca.

**Contoh, calon nomor 7.** 120 rilis per tahun × 80% memberi ±184 trade di validasi (23 bulan) dan ±176 di holdout (22 bulan), sebelum hari yang terlewat.

## 4. Biaya dan modal

Berlaku untuk ide XAUUSD apa pun yang memakai 0,01 lot, jadi tetap berguna walaupun daftarnya kosong.

**Biaya.** `biaya_stress` adalah $0,68 per oz: spread 0,375, komisi 0,105, dan slippage 0,10 saat masuk dan saat keluar.

| Jarak SL | $6 | $12 | $21 |
|---|---|---|---|
| Biaya per trade | 0,11R | 0,06R | 0,03R |
| Rata-rata sebelum biaya, supaya E > 0,15R | 0,26R | 0,21R | 0,18R |
| Win rate minimum, supaya PF ≥ 1,3 dan E > 0,15R | 51% | 49% | 48% |

Win rate dihitung untuk target 1,5R yang hanya berakhir di SL atau TP, tanpa partial atau breakeven. Harga yang bergerak acak memberi 40% sebelum biaya. Jadi sebuah ide harus menebak arah 8–11 poin persen lebih baik daripada acak. **Tidak ada sumber di §2 yang terbaca menunjukkan keunggulan sebesar itu di emas.**

**Modal minimum pada 0,01 lot,** dengan rumus rencana §5.2, (SL + $0,205) ÷ risiko:

| Jarak SL | $6 | $12 | $21 |
|---|---|---|---|
| Risiko 0,5% | $1.241 | $2.441 | $4.241 |
| Live 0,25% (§8 langkah 3) | $2.482 | $4.882 | $8.482 |

**Akun $1.000 tidak cukup.** SL terbesar yang muat hanya $4,79 pada risiko 0,5% dan $2,29 pada 0,25%. TRADING_PLAN §3.2 menyebut SL wajar $12–21 dan melarang SL disempitkan supaya lot-nya muat. Ini juga berlaku untuk H1. Lolos riset tidak menghapus masalah ini.

## 5. Aturan pemakaian yang diusulkan

### 5.1 Penguncian

1. Owner mengunci daftar ini **sebelum run H1**, dengan isi: nol ide.
2. Sesudah run H1 dimulai, tidak ada ide yang boleh ditambahkan ke daftar ini. Ide yang muncul belakangan tidak boleh disebut cadangan yang sudah direncanakan.
3. Bila H1 gagal, tidak ada run cadangan dan tidak ada ide lain di rencana ini.

**Bila owner ingin daftar ini terisi,** idenya harus ditulis lengkap, direview dan dikunci sebelum run H1. Ide itu hanya boleh diuji bila H1 **gagal di penemuan**, satu run per ide, dengan izin tertulis tersendiri. Jumlahnya tetap paling banyak dua.

**Itu butuh keputusan owner yang baru.** Rencana yang terkunci menulis "Riset berhenti" bila H1 gagal, dan "Hipotesis pengganti: tidak ada di rencana ini". Mengunci dokumen ini tidak mengubah kedua kalimat itu.

### 5.2 Kriteria dan peluang lolos palsu

Kriterianya sama dengan rencana §4.1, dari `biaya_stress` saja: PF ≥ 1,3, max DD ≤ 15%, E > 0,15R dan ≥ 200 trade.

Peluang lolos palsu dihitung dengan cara rencana §4.2: tanpa edge, simpangan 1,1R, 200 trade, percobaan saling bebas.

| Yang diuji | Percobaan | Peluang ada yang lolos palsu |
|---|---|---|
| **H1 saja (usulan ini)** | 1 | **3%** |
| H1 dan satu ide | 2 | 5% |
| H1 dan dua ide | 3 | 8% |
| H1, ditambah breakout, trend dan smc yang sudah diuji | 4 | 10% |

Angka ini untuk satu tahap. Validasi dan holdout menekannya lebih jauh. Dua belas calon di §2 tidak dihitung sebagai percobaan, karena tidak ada yang diuji ke data.

### 5.3 Periode mana yang masih baru

Satu tahap dianggap sudah dibuka sejak run pertamanya dimulai, sama dengan rencana §4.2.

| H1 berakhir di | 2010–2019 | 2023–2024 | 2025–Nov 2026 | Usulan aturan untuk ide mana pun sesudahnya |
|---|---|---|---|---|
| Penemuan | Terlihat | Belum dibuka | Belum dibuka | 2010–2019 hanya boleh dipakai sebagai penyaring, dan jumlah percobaannya ditambah. Lolos di sana bukan bukti baru. Validasi dan holdout masih utuh. |
| Validasi | Terlihat | Terlihat | Belum dibuka | Cadangan tidak berlaku. 2023–2024 tidak boleh lagi disebut validasi, dan holdout tidak boleh dijadikan penggantinya. |
| Holdout | Terlihat | Terlihat | Terlihat | Cadangan tidak berlaku. Tidak ada data lama yang masih baru. |
| Dihentikan karena bug atau run rusak | Menurut rencana §4.2 | Menurut rencana §4.2 | Menurut rencana §4.2 | Bukan "gagal di penemuan", jadi cadangan tidak berlaku. Tahap yang sudah dimulai dianggap terlihat. |

Di baris kedua dan ketiga, bukti baru hanya bisa datang dari data sesudah idenya dikunci. Pada ±120 trade per tahun, 200 trade butuh sekitar **20 bulan**.

2020–2022 tetap tidak dipakai. "Belum dibuka" juga bukan berarti benar-benar buta, lihat rencana §3.3 dan §6 di bawah.

## 6. Yang terlihat saat menyusun dokumen ini

- **Hasil H1: tidak ada.** Per 26 Des 2026, #222 (kode H1) masih draft dengan harga sintetis, dan #224 (prosedur unduh) menulis belum ada data yang diunduh.
- **Uji angka bulat di MQL5.** Hanya judul dan ringkasannya, tidak dibuka. Calonnya dicoret (§2.1).
- **Komentar harian CME 2026.** Muncul tanpa diminta, antara lain: emas berbalik turun sesudah mencapai $5.100 (Feb 2026), berbalik naik sesudah data tenaga kerja (Jul 2026), dan turun saat imbal hasil naik (Mei 2026). Semuanya ada di dalam holdout. Yang pertama menyangkut angka bulat, dan itu menambah alasan mencoret calon nomor 1. Yang kedua menyangkut calon nomor 7, yang gugur karena sumber dan jumlah trade.
- **Tesis pola jam emas.** Searah dengan H3. Periode datanya tidak terbaca di ringkasan. Calon nomor 11 dicoret.
- **Pola Myfxbook.** Berkasnya tidak ada di repo dan tidak dibaca. Tidak ada parameter yang diambil dari sana.
- **Rencana yang terkunci** tidak diubah.

## 7. Keputusan owner

**Dijawab 26 Des 2026, sebelum run H1: pilihan A.** Kata-kata owner: "Kunci daftar kosong, catat keputusan saya di #227" ([catatan](https://github.com/2013tib-droid/Xauusd/pull/227#issuecomment-8079067703)). Ini bukan izin unduh, run atau merge.

☑ **A. Kunci daftar kosong (disarankan).** Bila H1 gagal, riset berhenti sesuai rencana.

☐ **B. Cari sekali lagi sebelum run H1.** Owner membuka akses ke situs studi (`www.newyorkfed.org`, `www.tcd.ie`, `cesifo.org`, `bura.brunel.ac.uk`, `ray.yorksj.ac.uk`), dan satu sesi baru membaca naskah lengkapnya. Run H1 menunggu sampai selesai.

A disarankan karena sebagian besar calon gugur oleh jam, jumlah trade atau keluarga strateginya. Membaca naskah lengkap tidak mengubah itu. Yang mungkin berubah hanya calon yang gugur karena sumbernya tidak terbaca, terutama nomor 4 dan 8. B lebih berguna bila owner juga punya sumber atau ide yang belum ada di §2.
