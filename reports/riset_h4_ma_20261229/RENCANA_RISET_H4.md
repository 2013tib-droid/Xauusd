# Rencana riset H4: BUY emas hanya di atas rata-rata 10 bulan

29 Des 2026 · Status: **DITAHAN owner 29 Des 2026 (K1). DRAFT, belum direview dan belum dikunci** · Dokumen saja: tidak ada data harga yang dibuka atau diunduh, tidak ada backtest, tidak ada kode yang diubah · Bukan izin kode, unduhan, run, demo atau live

## Yang harus dibaca dulu

1. **Risiko utama: akun $1.000 tidak cukup untuk H4.** Posisi terkecil di XM adalah 1 oz, senilai sekitar $3.718, atau 3,7 kali modal. Dalam simulasi acak dua tahun, drawdown 1 oz yang wajar adalah **$750–1.410**, dan modal $1.000 habis di **6–32%** kasus. Modal minimal kasarnya **$6.500–10.000** supaya drawdown sekitar 15%, dan **$83.000–89.000** supaya mematuhi batas risiko 1% per trade ([§5](#5-lot-minimum-dan-modal)).
2. **Swap memakan sekitar $273 per oz per tahun.** Itu 7,3% dari harga emas, atau **27% dari modal $1.000**, walaupun harga tidak bergerak. Skenario stress: sekitar $410.

   | Swap BUY XM GOLD | Per lot per malam | Per oz per malam | Per oz per tahun |
   |---|---|---|---|
   | [Ekspor 11 Des](../../configs/smallcap_profiles/xm_standard_gold.export_20261211.json) | −$74,75 | −$0,75 | −$272,84 |
   | [Probe 14 Des](../XAUUSD_NATIVE_ACCELERATION_VPS_TRANSITION_20261214.md) | −$74,84 | −$0,75 | **−$273,17** |
   | Stress, 1,5 × 14 Des | −$112,26 | −$1,12 | −$409,75 |

   Hitungannya: Senin–Jumat dengan Rabu tiga malam = 7 malam per minggu, atau 365 per tahun. 1 oz = 0,01 lot. Persentasenya memakai bid $3.717,55 dari ekspor 11 Des.
3. **H4 menambah satu percobaan di data 2010–2019,** yang sudah dipakai H1 dan sudah dipesan H3. Akibatnya **syarat t minimal 3,0 berlaku untuk semua hipotesis yang tersisa** ([§3.2](#32-percobaan-tambahan-dan-syarat-t)). Dokumen H3 yang terkunci juga menulis bahwa periode itu ditutup untuk ide baru sesudah H3, jadi H4 butuh keputusan owner yang menyimpang dari kalimat itu (K2).
4. **Peluang lolosnya sangat kecil,** sekitar 2% di penemuan bila kekuatannya sebesar rata-rata literatur tren ([§4.4](#44-seberapa-besar-peluangnya)).
5. **Lolos pun tidak membuka jalan ke live.** H4 menghasilkan kira-kira satu trade per tahun. Syarat 30 trade demo di TRADING_PLAN §8 berarti sekitar **27 tahun**.

**Keputusan owner, 29 Des 2026: H4 DITAHAN** ([§8](#8-keputusan-yang-perlu-diambil-owner)), sesuai saran penyusun. Alasannya sama seperti H2: tidak muat di modal owner.

**Status rencana lain saat ini ditulis.** H3 sudah [dikunci owner](https://github.com/2013tib-droid/Xauusd/pull/234#issuecomment-8179991831) pada `ace315d` dan #234 sudah masuk `main` (`289e4a6`), jadi bukan draft lagi. H3 belum pernah dijalankan. H2 tetap DITAHAN. [H2](../riset_h2_tren_20261229/RENCANA_RISET_H2.md), [H3](../riset_h3_yield_20261229/RENCANA_RISET_H3.md) dan [rencana lama](../riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md) (`5395e35`) tidak diubah.

## 1. Hipotesis dan dasarnya

**Hipotesis.** Memegang emas hanya saat close bulanannya di atas rata-rata 10 bulan mengurangi drawdown secara nyata, tanpa kehilangan sebagian besar return beli-dan-tahan.

**Alasan ekonomis (dugaan).** Penurunan besar emas biasanya berlangsung berbulan-bulan. Aturan lambat bisa keluar di tengahnya. Harganya: terlambat masuk lagi, dan rugi berulang saat harga bolak-balik di sekitar rata-rata.

| Sumber | Akibatnya untuk H4 |
|---|---|
| Faber (2007), [A Quantitative Approach to Tactical Asset Allocation](https://www.scribd.com/doc/116881446/SSRN-id962461) | Asal aturan 10 bulan, dicek sebulan sekali. Klaimnya return mirip saham dengan drawdown mirip obligasi, untuk **gabungan beberapa kelas aset**, bukan emas saja. |
| Zakamulin (2014), [The Real-Life Performance of Market Timing](https://link.springer.com/article/10.1057/jam.2014.25) | **Melemahkan.** Hasil market timing yang dilaporkan sangat dilebih-lebihkan, karena data mining dan biaya yang diabaikan. |
| Zakamulin, [A Comprehensive Look](https://papers.ssrn.com/abstract=2677212) | **Melemahkan.** Pada 155 tahun data saham, tidak ada bukti berarti bahwa aturan ini mengalahkan pasar di paruh kedua sampel. |
| Bukti yang melemahkan H2 ([§1](../riset_h2_tren_20261229/RENCANA_RISET_H2.md#1-hipotesis-dan-dasarnya)) | Berlaku juga di sini, terutama bahwa buktinya lemah bila tiap aset diuji sendiri. |

**Batas pembacaan.** Semua sumber hanya dibaca dari ringkasan hasil pencarian. Naskah lengkapnya tidak dibuka.

**Kemiripan dengan H2.** H2 bertanya "apakah harga lebih tinggi daripada 12 bulan lalu", dan H4 bertanya "apakah harga di atas rata-rata 10 bulan". Jawabannya akan sering sama. Bedanya, H4 tidak pernah SELL, memegang posisi selama syaratnya terpenuhi, dan dinilai dari pengurangan drawdown. **Keduanya satu ide besar,** jadi nasibnya diikat di [§7](#7-aturan-berhenti).

## 2. Aturan

### 2.1 Kenapa MA 10 bulan, bukan 200 hari

**Aturan utama (H4-A): MA 10 bulan dari close bulanan.** Alasannya, ditulis sebelum data dibuka:

1. Itu aturan asli di sumbernya. Angka 10 tidak dicari di data emas.
2. Dicek 12 kali setahun, bukan sekitar 260 kali. Lebih sedikit keluar-masuk palsu, dan bisa dijalankan manual.
3. Jadwal dan candle-nya sama dengan H2, jadi lebih sedikit aturan baru yang bisa salah.

**Kelemahannya:** harga bisa jatuh sampai sebulan penuh sebelum aturan bereaksi, dan jumlah trade-nya sangat sedikit.

**Satu-satunya varian (H4-B): MA 200 hari dari close harian.** Hanya dijalankan bila H4-A lolos penemuan. Panjang MA lain, pita toleransi atau MA eksponensial tidak diuji.

### 2.2 Sinyal

| Hal | Aturan |
|---|---|
| Candle harian dan close bulanan | Sama persis dengan H2 §2.1: dari M15 bid, 17.00 sampai 17.00 New York, close bulanan = close candle harian terakhir yang tanggalnya di bulan itu |
| **H4-A** | MA = rata-rata sederhana 10 close bulanan terakhir, **termasuk bulan yang baru selesai**. Close > MA → pegang BUY. Selain itu → kosong. |
| **H4-B** | MA = rata-rata sederhana 200 close harian terakhir, termasuk hari yang baru selesai. Aturannya sama. |
| Close tepat sama dengan MA | Kosong |
| SELL | **Tidak pernah** |
| Hari tanpa bar | Tidak ada candle dan tidak diisi |
| Bulan tanpa candle sama sekali | Berhenti dan lapor sebelum run |
| Kas saat kosong | Hasilnya 0%. Bunga tidak dihitung. |

**Mencegah kebocoran waktu:**

- Sinyal hanya memakai candle yang sudah tutup pukul 17.00 New York. Order paling cepat pukul 14.15 WIB di hari berikutnya yang memenuhi syarat, sedikitnya 9 jam kemudian.
- Bulan atau hari yang masih berjalan tidak pernah masuk MA.
- Harga di antara close dan jam order tidak mengubah keputusan, termasuk bila harga sudah kembali melewati MA.
- Suku bunga untuk swap adalah rata-rata bulan sebelumnya.

### 2.3 Entry, exit dan SL

| Hal | Aturan |
|---|---|
| Hari yang memenuhi syarat | Sama dengan H2 §2.2: Senin–Jumat, bukan libur bank Inggris, bukan libur atau tutup lebih awal bursa AS |
| Kapan dicek, H4-A | Hari pertama yang memenuhi syarat di bulan baru |
| Kapan dicek, H4-B | Setiap hari yang memenuhi syarat, dari candle harian terakhir yang sudah tutup |
| **Jam entry dan exit** | Open bar M15 **14.15 WIB** |
| Harga | BUY di open bid + spread + slippage. Tutup di open bid − slippage. |
| Sudah BUY dan sinyal tetap BUY | Posisi diteruskan. Tidak ditutup-buka, tidak ditambah. |
| **SL keras** | **15% di bawah harga entry,** dipasang bersamaan dengan entry dan tidak digeser |
| Kapan SL kena | Bid *low* ≤ SL, diperiksa di setiap bar M15 |
| Sesudah SL kena | Kosong sampai pengecekan bulan berikutnya, untuk H4-A maupun H4-B. BUY lagi hanya bila sinyalnya BUY saat itu. |
| TP, partial, breakeven, trailing, time stop | Tidak ada |
| Posisi | Maksimal satu. Tidak ada tambah posisi, grid atau martingale. |

**Kenapa ada SL.** Aturan aslinya tidak punya SL, tetapi TRADING_PLAN §3.4 dan batasan owner 25 Des mewajibkannya. Angka 15% kira-kira satu simpangan setahun pada volatilitas 16% (asumsi H2), dan sama dengan batas drawdown §8. SL ini rem darurat, bukan sinyal: dalam simulasi hanya kena di sekitar 0,4–3% trade.

**Gap dan data yang tidak biasa:**

| Keadaan | Aturan |
|---|---|
| Gap antara close sinyal dan open 14.15 WIB, termasuk gap akhir pekan | Tidak membatalkan order. Batas gap 0,3 × ATR M15 di rencana lama tidak dipakai, karena terlalu kecil dibanding posisi berbulan-bulan. Selisihnya masuk ke hasil apa adanya. |
| Harga melompati SL | Keluar di open bar itu dikurangi slippage. Rugi bisa lebih dari 1R. |
| Open 14.15 sudah di bawah SL di hari exit | Dihitung sebagai SL di harga open yang sama |
| Bar 14.15 tidak ada saat harus keluar | Keluar di open bar pertama sesudahnya, ditandai `tutup_terlambat` |
| Bar 14.15 tidak ada, atau jam itu ada di blackout §7, saat harus masuk | Dicoba lagi pukul 14.15 WIB di hari berikutnya yang memenuhi syarat. Untuk H4-A paling banyak lima hari, dengan hari pengecekan sebagai hari ke-1, lalu bulan itu dilewati. Exit tidak ditunda oleh blackout. |
| Bar lain hilang saat posisi terbuka | Posisi tetap terbuka, dan SL diperiksa di bar berikutnya yang ada |
| Data tahap habis | Ditutup di close bar terakhir dan dihitung sebagai trade |

### 2.4 Biaya

| Biaya | `base` | `biaya_stress` |
|---|---|---|
| Spread per oz, penemuan | 0,25 | 0,375 |
| Spread per oz, validasi dan holdout | 0,55 | 0,825 |
| Komisi per lot pulang-pergi | 7,0 | 10,5 |
| Slippage per oz, masuk dan keluar | 0 | 0,10 |
| **Swap BUY per tahun, dari nilai posisi** | **suku bunga Fed + 3,2%** | **suku bunga Fed + 4,8%** |

- Spread, komisi dan slippage sama dengan H3. Rumus swap dan cara membebankannya sama dengan H2 §2.4: 17.00 New York, Rabu tiga malam, dibagi 365.
- **Rumus itu cocok dengan ekspor XM.** Pada bunga 4,00–4,25% hasilnya sekitar 7,3% per tahun, atau $272 per oz.
- **Kenapa bukan $74,84 tetap untuk semua tahun.** Pada emas $1.300 (asumsi H2), $273 per tahun berarti 21% dari harga, padahal bunga waktu itu jauh lebih rendah. Swap XM pada 2010–2019 tidak diketahui.
- **Kelemahan:** dasarnya dua potret akun demo yang belum dikonfirmasi XM. Komisi dan slippage XM juga belum diketahui (B17).

### 2.5 Dua cara menghitung

| Hitungan | Isi | Dipakai untuk |
|---|---|---|
| **R per trade** | 1R = 15% dari harga entry + komisi + slippage keluar + **perkiraan swap 12 bulan** saat entry. Swap yang benar-benar terjadi dikurangkan dari hasil. | Profit factor, expectancy |
| **Akun risiko 0,5%** | Risiko 0,5% per trade seperti rencana lama. Lot tidak dibulatkan, supaya yang teruji idenya, bukan lot minimum. | Syarat DD 15% rencana lama |
| **Indeks 1×** | Posisi senilai 100% modal, tanpa leverage tambahan. Return harian = perubahan close bid dikurangi swap dan biaya hari itu, lalu dimajemukkan. | Perbandingan dengan beli-dan-tahan |

Swap dimasukkan ke 1R supaya expectancy tidak terlihat lebih bagus daripada sebenarnya, sama dengan alasan di H2.

### 2.6 Pertentangan dengan TRADING_PLAN

TRADING_PLAN tidak diubah. H4 butuh pengecualian tertulis **khusus riset** (K3). Izin K1 untuk H2 tidak berlaku otomatis di sini.

| Aturan | Yang dilakukan H4 |
|---|---|
| **§7: flat saat rilis penting, tanpa pengecualian** | Posisi tetap terbuka melewati semua rilis. Larangan **entry** saat blackout dipatuhi. |
| Batasan owner 25 Des: dua arah, tutup di hari yang sama | Hanya BUY, dan menginap berbulan-bulan |
| §2 zona terlarang, §4 bias H4/H1 | Posisi melewati jam terlarang, dan bias tidak dipakai |
| §0 dan §5: RR 1,5, dan hanya strategi A, B, C | Tidak ada TP, dan H4 bukan strategi aktif |
| §3.5: partial, breakeven, trailing, time stop | Tidak dipakai |
| §8: 200 trade | Tidak mungkin tercapai, diganti di [§4.2](#42-lebih-longgar-atau-tidak) (K4) |

Pengecualian hanya untuk hitungan riset. Demo, live, briefing dan strategi lain tetap mengikuti TRADING_PLAN sepenuhnya.

## 3. Data

| Tahap | Dinilai | Bulan | Pemanasan | Status |
|---|---|---|---|---|
| Penemuan | Feb 2011–Des 2019 | 107 | Jan 2010–Jan 2011 | Harga sudah dibuka oleh H1 |
| Tidak dipakai | 2020–Feb 2022 | — | — | Tidak pernah |
| Validasi | 2023–2024 | 24 | **Mar–Des 2022** | **Terkunci** |
| Holdout | Jan 2025–Nov 2026 | 23 | Dari data validasi | **Terkunci** |

- Periode penilaian sama dengan H2, dan batas tiap tahap sama dengan rencana lama dan H3. **2025–2026 tetap holdout terkunci.**
- **Berkas penemuan harus sama persis:** SHA-256 `81d3ece636afeff2a0a1a1b7184636b68dca0d21facedda90eb185f6062775ef`, dengan pengecualian 36 bar ditulis lagi di laporan.
- **Pemanasan 2022 butuh izin (K5).** Rencana lama melarang 2020–2022 untuk apa pun, dan izin K3 di #232 hanya untuk H2. H4 butuh 10 close bulanan, jadi Mar–Des 2022, hanya untuk menghitung MA. Tidak ada trade, harga atau hasil periode itu yang dicetak. Tanpa izin ini validasi tinggal 14–15 bulan, dan H4 tidak dijalankan.
- **Syarat sebelum validasi,** terbawa dari rencana lama: owner memutuskan zona waktu berkas XM (B18-2023, B18-M15), dan pembukaan 2023–2024 dicatat di Phase 04.

### 3.1 Supaya tidak bentrok dengan H2 dan H3

| Keadaan | Aturan |
|---|---|
| H3 belum selesai | **H4 menunggu.** H3 sudah terkunci lebih dulu. H4 baru boleh dijalankan sesudah H3 berhenti atau dibatalkan tertulis oleh owner. |
| H3 selesai, gagal di penemuan | Dokumen H3 menutup 2010–2019 untuk ide baru, kecuali H2. H4 hanya boleh jalan bila K2 dijawab ya. |
| H3 sudah membuka validasi | 2023–2024 tidak bersih lagi. H4 tidak boleh membukanya tanpa keputusan owner dan ambang yang lebih ketat, sesuai H3 §3.2. |
| H3 sudah membuka holdout | Holdout habis untuk semua rencana. H4 tidak dijalankan. |
| H4 dijalankan | H2 tidak lagi "pemakaian terakhir" atau "percobaan ke-2". Bila dibuka lagi, dokumennya disesuaikan dan direview ulang. |
| H2 sudah dijalankan dan gagal | H4 ikut ditutup, karena H2 §7 menutup semua ide yang arahnya dari return satu bulan atau lebih |
| Dua rencana sekaligus | Tidak boleh ada run yang berjalan bersamaan |

### 3.2 Percobaan tambahan dan syarat t

**H4 dijalankan di data yang sudah dipakai H1 dan dipesan H3.** Makin banyak ide diuji di data yang sama, makin besar peluang ada yang lolos karena kebetulan. Bila semua rencana dijalankan, jumlahnya sampai **7 percobaan**:

| Hipotesis | Percobaan | Syarat t di penemuan | Akibat H4 |
|---|---|---|---|
| H1 | 1 | Tidak ada | Tidak berubah: sudah GAGAL. |
| H3-A, H3-B | 2 | ≥ 3,0 (terkunci) | **Tetap 3,0.** Dokumennya tidak perlu diubah. |
| H4-A, H4-B | 2 | **≥ 3,0** | Tidak boleh 2,0 seperti usulan awal H2. |
| H2-A, H2-B (ditahan) | 2 | ≥ 2,0 tertulis | **Menjadi minimal 3,0** bila dibuka lagi. Owner sudah menerimanya bila H3 jalan lebih dulu. H4 membuatnya berlaku juga tanpa H3. |

**Kenapa 3,0 masih cukup.** Kebetulan melewati t 3,0 sekitar 0,17% per percobaan, jadi paling banyak sekitar **1,2%** untuk 7 percobaan. Dengan t 2,0 angkanya bisa sampai sekitar 17%. Perkiraan ini mengandaikan t mengikuti sebaran normalnya. **Percobaan ke-8 dan seterusnya di 2010–2019 tidak boleh memakai 3,0 lagi** tanpa hitungan baru dan keputusan owner.

### 3.3 Yang sudah diketahui sebelum run

**H4 paling tidak buta di antara semua rencana,** karena aturannya lambat dan garis besar harga emas diketahui umum:

- **Penemuan:** emas naik sampai 2011, turun tajam 2013, dan naik lagi 2019. Aturan yang keluar saat turun panjang mudah terlihat bagus di sini. MA 10 bulan dan 200 hari juga aturan populer yang sudah sering diuji orang di emas.
- **Validasi:** emas naik kuat pada 2024. H4 mungkin hampir selalu BUY, sehingga hampir sama dengan beli-dan-tahan dan **gagal di validasi** walaupun untung.
- **Holdout:** TRADING_PLAN §1 mencatat rekor $5.598 pada Januari 2026, lalu sekitar $4.070 pada Agustus. Penurunan sebesar itu menguntungkan aturan yang bisa keluar. Karena itu **holdout bukan bukti buta untuk H4,** dan lolos di sana hanya konfirmasi lemah.
- **Saat mencari literatur** terlihat ringkasan drawdown portofolio Faber 1973–2011. Tidak ada hasil untuk emas yang terlihat, dan tidak ada angka yang dipakai memilih parameter.

Uji yang benar-benar baru tetap forward test demo.

### 3.4 Data yang diperlukan

Tiap baris butuh izin owner sendiri. Belum ada yang diunduh.

| Data | Kapan |
|---|---|
| *Effective federal funds rate* bulanan 2010–2019 dari situs Fed (bukan data harga) | Sebelum kode dikunci |
| GOLD M15 XM Mar 2022–Des 2024 tanpa holdout, dan suku bunga periode itu | Hanya bila lolos penemuan |
| GOLD M15 XM 2025–Nov 2026, dan suku bunga periode itu | Hanya bila lolos validasi |

## 4. Tolok ukur, kriteria dan batas percobaan

### 4.1 Kriteria

Semua harus terpenuhi di `base` **dan** `biaya_stress`, dari angka yang belum dibulatkan. Satu saja gagal berarti H4 gagal.

**A. Syarat rencana lama**

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Profit factor, dari R | ≥ 1,3 | ≥ 1,3 | ≥ 1,3 |
| Expectancy | > 0,15R | > 0,15R | > 0,15R |
| Max drawdown, akun risiko 0,5% | ≤ 15% | ≤ 15% | ≤ 15% |

**B. Syarat berguna: dibanding beli-dan-tahan (BT)**

BT membeli di open 14.15 WIB pada hari pertama yang memenuhi syarat di tahap itu, memegang sampai akhir tahap tanpa SL, dan membayar **spread, komisi, slippage dan swap yang sama**. Semuanya dihitung di indeks 1×.

| | Ketiga tahap |
|---|---|
| Max drawdown H4 | **≤ 2/3 dari max drawdown BT** (turun minimal sepertiga) |
| Return per tahun H4 | **> 0%** |
| Bila return BT positif | Return per tahun H4 **≥ 70% dari return BT** |
| Bila return BT nol atau negatif | Cukup H4 > 0%, karena "70% dari angka negatif" tidak berarti |

**C. Syarat bukan sekadar posisi lebih kecil**

Drawdown juga bisa dikurangi dengan membeli emas lebih sedikit, dan H4 membayar swap lebih sedikit hanya karena sering kosong. Karena itu ada **pembanding setara**: BT dengan ukuran w = jumlah malam H4 memegang posisi ÷ jumlah malam di tahap itu (Rabu dihitung tiga). Return hariannya w × return harian BT.

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Return per tahun H4 | > pembanding setara | sama | sama |
| Max drawdown H4 | ≤ pembanding setara | sama | sama |
| **t** | **≥ 3,0** | **≥ 2,0** | **≥ 2,0** |

- **t** = rata-rata x ÷ (simpangan baku sampel x ÷ √jumlah bulan), dengan x = return bulanan H4 − w × return bulanan BT. Jumlah bulannya 107, 24 dan 23.
- Bila H4 selalu BUY, x hampir nol. Bila simpangannya nol, t dianggap 0 dan H4 gagal.
- Profit factor tanpa satu pun trade rugi dianggap memenuhi, selama ada trade yang untung.
- Max drawdown dihitung dari close harian, termasuk rugi yang belum ditutup.

**Hanya laporan, tidak menentukan:** jumlah trade, lama tahan, total swap, jumlah SL, return per tahun kalender, t dari return H4 sendiri, dan BT tanpa swap seperti emas fisik.

### 4.2 Lebih longgar atau tidak

| Syarat rencana lama | Di H4 |
|---|---|
| PF, expectancy | Sama angkanya. Rencana lama hanya menilai `biaya_stress`; H4 mewajibkan `base` juga. |
| DD ≤ 15% | Sama, tetapi **hampir otomatis terpenuhi**: risiko 0,5% dengan SL 15% berarti posisi hanya sekitar 2% modal. Rem yang sebenarnya adalah syarat B dan C. |
| **≥ 200 trade** | **Tidak mungkin.** Simulasi memberi sekitar 5–14 trade di penemuan dan 1–5 di validasi. Diganti syarat t dan hitungan bulan (K4). |

**Ukuran ketatnya adalah peluang lolos palsu.** Rencana lama memberi sekitar 3% per tahap. Untuk H4 tanpa kemampuan memilih waktu, simulasi memberi:

| | Penemuan | Validasi | Holdout |
|---|---|---|---|
| Hanya syarat A | 9% | 18–20% | 18–19% |
| Syarat A, bila emas naik 10% per tahun di atas bunga | 56–60% | 47–50% | 46–50% |
| **Semua syarat** | **± 0,1%** | **± 0,5%** | **± 0,5%** |

Jadi secara keseluruhan H4 **tidak lebih longgar**, tetapi hanya karena syarat B dan C. **Bila syarat t dibuang atau diturunkan, itu tidak benar lagi.**

### 4.3 Batas percobaan

| Langkah | Run | Bila lolos | Bila gagal |
|---|---|---|---|
| 1 | H4-A, penemuan | Langkah 2 | **H4 berhenti.** H4-B tidak dijalankan. |
| 2 | H4-B, penemuan | Pilih satu | H4-A yang maju |
| 3 | Calon terpilih, validasi | Langkah 4 | **H4 berhenti** |
| 4 | Calon terpilih, holdout | Usul ke owner | **H4 berhenti** |

- **Memilih:** H4-A maju, kecuali return per tahun H4-B di `biaya_stress` lebih tinggi minimal 0,5 poin persen **dan** max drawdown-nya tidak lebih besar. Yang tidak terpilih ditutup dan bukan cadangan.
- **Paling banyak 4 run** (2 penemuan, 1 validasi, 1 holdout). Satu run mencakup kedua skenario biaya dan kedua pembanding.
- **Batas mutlak termasuk ulangan karena bug: 7 run** (4 penemuan, 2 validasi, 1 holdout).
- **Run rusak dan ulangan:** tabel dan penjelasan di H3 §4.2 pada `ace315d` berlaku kata demi kata, dengan H3 dibaca H4. Suku bunga yang salah bulan adalah bug. Bila dua baris berlaku, yang lebih ketat dipakai. Angka holdout yang sudah terlihat tidak pernah diulang.

### 4.4 Seberapa besar peluangnya

Simulasi acak **tanpa data harga**, dengan aturan H4-A dan `biaya_stress`. "Kekuatan" adalah Sharpe emas di atas bunga saat harga di atas MA, dan minus angka yang sama saat di bawahnya.

| Kekuatan sebenarnya | Syarat A saja | Tanpa syarat t | **Lolos penemuan** | Lolos validasi | Lolos holdout |
|---|---|---|---|---|---|
| 0 (tidak ada) | 9% | 4–5% | **0,1%** | 0,5–0,6% | 0,4–0,6% |
| 0,4 (rata-rata literatur di H2) | 34–35% | 25–26% | **2%** | 2% | 2% |
| 0,6 | 49–52% | 41–42% | **6–8%** | 3–4% | 3% |
| 1,0 | 74–75% | 67–69% | **30–33%** | 7% | 6% |

**Artinya:** lolos ketiga tahap hampir mustahil, sekitar 0,1% bahkan pada kekuatan 1,0. Validasi dan holdout terlalu pendek untuk membuktikan aturan selambat ini. **Gagal adalah hasil yang paling mungkin, dan tidak membuktikan idenya salah.** Melonggarkan syarat supaya H4 bisa lolos berarti melanggar syarat "tidak lebih longgar dari rencana lama".

**Asumsi:** volatilitas rata-rata sekitar 16% per tahun yang berubah-ubah di tiga tingkat, ekor tebal, 21 hari per bulan, SL diperiksa sekali sehari, bunga 0,7%, 5,1% dan 4,1%, dan 10.000 riwayat per baris. Order dianggap terisi di close sinyal, jadi gap dan blackout tidak disimulasikan. Syarat `base` dan DD akun 0,5% juga tidak. Angkanya kasar, dan skripnya tidak disimpan di repo.

## 5. Lot minimum dan modal

XM Standard: minimum 0,01 lot = 1 oz. Harga acuan $3.717,55 (ekspor 11 Des 2026, sesudah batas holdout).

**Ayunan 1 oz yang wajar,** satu simpangan baku dengan volatilitas 15–30% per tahun (asumsi H2):

| Jangka | Ayunan 1 oz | Dari modal $1.000 |
|---|---|---|
| 1 hari | $35–70 | 4–7% |
| 1 bulan | $161–322 | 16–32% |
| 1 tahun | $558–1.115 | 56–112% |

**Drawdown 1 oz, simulasi acak termasuk swap 7,3%,** emas naik setara bunga:

| Volatilitas | Drawdown H4 dalam 2 tahun, biasa / 1 dari 10 kasus | Modal $1.000 habis: H4, 1 tahun | H4, 2 tahun | Beli-dan-tahan, 2 tahun |
|---|---|---|---|---|
| 15% | $750 / $1.141 | 0,3% | **6%** | 27% |
| 20% | $972 / $1.488 | 2% | **15%** | 42% |
| 30% | $1.414 / $2.223 | 12% | **32%** | 61% |

**Contoh nyata:** turun dari $5.598 ke $4.070 (TRADING_PLAN §1) berarti rugi **$1.528 per oz**, lebih besar daripada seluruh modal. H4 mungkin keluar di tengah jalan, tetapi tidak ada jaminan sebelum modal habis.

**Bisakah akun $1.000 bertahan? Tidak dengan aman.**

- Margin 1 oz hanya sekitar $3,72 pada leverage 1:1000. Jadi broker **mengizinkan** posisi ini, dan akun baru ditutup paksa saat modal hampir habis. Itu bukan tanda bahwa posisinya aman.
- Modal habis bila harga turun sekitar **27%** sejak entry. Sesudah setahun membayar swap, cukup turun **20%**.
- SL 15% merugikan **$558**, atau 56% modal, belum termasuk swap. Batas TRADING_PLAN 1% adalah $10, atau gerak harga 0,27%. Itu lebih kecil daripada ayunan harian biasa.
- Mempersempit SL supaya muat dilarang (§3.2) dan mengubah strateginya.

**Modal minimal kasar untuk 1 oz:**

| Patokan | Modal |
|---|---|
| Drawdown biasa sampai 1 dari 10 kasus tetap 15%, volatilitas 20%, 2 tahun | **$6.500–10.000** |
| **Risiko 1% per trade (TRADING_PLAN)** | **$83.000–89.000** |
| Risiko 0,5% (dipakai riset ini) | $166.000–178.000 |
| Risiko 0,25% (live tahap awal, §8) | $332.000–356.000 |

Tiga baris terakhir memakai 1R sekitar $830 (`base`) sampai $890 (`biaya_stress`): SL $558 ditambah swap setahun $272–332. **Yang mengikat adalah batas risiko, bukan baris pertama.** Dengan minimum 0,01 oz, modalnya seperseratus: sekitar $830–890 pada risiko 1%. Produk itu [belum terbukti ada untuk owner](../XAUUSD_SMALL_CAPITAL_FEASIBILITY_20261214.md), dan dokumen ini tidak menyarankan broker lain. **Bila lolos, hasil H4 tidak berlaku untuk akun $1.000.**

## 6. Yang perlu diubah atau ditambah di kode

Hanya daftar. Tidak ada yang ditulis sekarang.

1. Modul riset terpisah untuk H4, seperti `xauusd/riset_h1/`. H1 dan strategi lama tidak disentuh.
2. Penyusun candle harian 17.00 New York dan close bulanan, tanpa lookahead.
3. Sinyal MA 10 bulan dan MA 200 hari, hanya BUY atau kosong.
4. Jadwal pengecekan 14.15 WIB dengan kalender U3, termasuk percobaan ulang dan blackout untuk entry.
5. Posisi tanpa TP, partial, breakeven, trailing dan time stop. Engine sekarang mewajibkan TP dan RR minimum.
6. SL berupa persen harga entry, dan 1R yang memuat swap 12 bulan.
7. Swap berupa persen nilai posisi yang mengikuti suku bunga, pada 17.00 New York dengan DST. Engine sekarang memakai dolar tetap dan jam UTC tetap.
8. Berkas suku bunga Fed per tahap, dengan SHA-256 dan sumbernya.
9. Indeks 1×, beli-dan-tahan, dan pembanding setara.
10. Penilai §4.1 sendiri. Ambang 200 trade di `metrics.py` tidak diubah.
11. Penjaga tahap yang menerima Mar–Des 2022 hanya untuk pemanasan, menolak trade di sana, dan menjaga urutan run.
12. Tes dengan data sintetis: lookahead bulan berjalan, close tepat di MA, SL terlompati, swap Rabu, DST, bar hilang, return BT negatif, dan H4 yang selalu BUY.
13. Pagar: modul H4 tidak boleh diimpor oleh `xauusd.now`, `xauusd.run`, forward test atau web, dengan tes yang gagal bila itu terjadi.
14. Bila engine bersama ikut berubah: fixture web dan `parity.mjs` tetap hijau, dan hasil H1 tidak berubah.

## 7. Aturan berhenti

| Keadaan | Akibat |
|---|---|
| Owner menolak salah satu dari K1–K6 | H4 tidak dijalankan. Tidak ada jatah terpakai. |
| H4-A gagal di penemuan | **H4 berhenti.** H4-B, validasi dan holdout tidak dibuka. |
| Calon gagal di validasi | **H4 berhenti.** Holdout tidak dibuka. |
| Calon gagal di holdout | **H4 berhenti.** Tidak ada data lama yang tersisa untuk ide baru. |
| SHA tidak cocok, `cekdata` JANGAN LANJUT, atau ada bar di luar tahap | Berhenti dan lapor sebelum run |

**Sesudah H4 gagal:**

- Tidak ada penyetelan: panjang MA, jenis MA, hari atau jam cek, SL, biaya, ukuran, ambang atau periode.
- Tidak ada varian ketiga, SELL, filter tambahan, leverage, atau pasar lain sebagai penyelamat.
- **Seluruh ide "pegang emas menurut tren lambat" ditutup:** MA, return atau tembusan berjangka satu bulan atau lebih, dengan data apa pun, termasuk 2003–2009. **H2 ikut ditutup** bila owner menyetujui K7.
- 2010–2019 ditutup untuk semua ide baru.
- Hasil gagal dilaporkan lengkap, dan direview seketat hasil lolos.

**Lolos juga bukan izin trading.** Langkah berikutnya hanya usul ke owner, dan syarat 30 trade di §8 harus dibahas lebih dulu.

## 8. Keputusan yang perlu diambil owner

**Keadaan sekarang: H4 DITAHAN.** Kata-kata owner di sesi kerja, 29 Des 2026:

> H4 saya tahan (K1 = tahan), sesuai saran penyusun. Draft tetap terbuka, jangan di-merge, tidak ada kode, unduhan atau run untuk H4.

- Tidak ada data yang dibuka dan tidak ada jatah percobaan yang terpakai. H4 belum menjadi percobaan di 2010–2019.
- K2–K7 belum dijawab. H4 hanya bisa dibuka lagi dengan keputusan tertulis owner. Sesudah itu dokumen direview, dan K2–K7 dijawab sebelum dikunci.

| # | Pertanyaan | Usulan |
|---|---|---|
| **K1** ☑ | Lanjut, tahan atau berhenti, dengan mengetahui bahwa H4 tidak aman di akun $1.000 dan peluang lolosnya sekitar 2%? **Dijawab: tahan.** | **Tahan** sampai ada modal atau produk yang muat |
| **K2** ☐ | 2010–2019 dipakai lagi untuk H4, **menyimpang dari kalimat di H3 yang menutupnya untuk ide baru**, dengan H4 menunggu H3 selesai? Artinya syarat t menjadi minimal 3,0 untuk H2, H3 dan H4. | Ya, bila K1 dijawab lanjut |
| **K3** ☐ | Pengecualian TRADING_PLAN khusus riset di §2.6, terutama menahan posisi melewati berita dan hanya BUY? | Perlu, kalau tidak H4 tidak dijalankan |
| **K4** ☐ | Syarat 200 trade diganti hitungan bulan dengan t ≥ 3,0 / 2,0 / 2,0? | Ya |
| **K5** ☐ | Mar–Des 2022 dipakai hanya untuk menghitung MA? | Ya |
| **K6** ☐ | Angka-angka ini: drawdown turun minimal sepertiga, return minimal 70% dari beli-dan-tahan, SL 15%, dan model swap §2.4? | Ya |
| **K7** ☐ | Bila H4 gagal, H2 ikut ditutup? | Ya, karena keduanya satu ide |

## 9. Urutan izin

**Tidak ada langkah yang berjalan selama H4 ditahan.** Persetujuan satu langkah bukan izin untuk langkah berikutnya.

1. Review dokumen ini oleh sesi lain, lalu perbaikan.
2. Jawaban owner atas K1–K7, lalu izin penguncian yang menyebut SHA. Sejak itu §2–§5 dan §7 tidak boleh diubah.
3. H3 selesai atau dibatalkan tertulis ([§3.1](#31-supaya-tidak-bentrok-dengan-h2-dan-h3)).
4. Izin menulis kode dan mengunduh suku bunga Fed 2010–2019. Kode hanya diuji dengan data sintetis, lalu direview dan dikunci.
5. Izin tertulis run H4-A yang menyebut SHA dokumen, kode dan data. Tabel di bawah diisi sebelum run.
6. Run, laporan dan review. H4-B, validasi dan holdout masing-masing butuh izin sendiri.

**Catatan percobaan.** Baris tidak boleh dihapus.

| Strategi | Tahap | Percobaan ke- di data itu | Run | SHA dokumen / kode / data | Izin owner | Hasil |
|---|---|---|---|---|---|---|
| H1 (rencana lama) | Penemuan 2010–2019 | 1 | 1 | lihat rencana lama §4.3 | ada | GAGAL |
| H3-A, lalu H3-B bila lolos | Penemuan 2010–2019 | 2, lalu 3 | 0 | lihat H3 §9 | belum ada izin run | — |
| H4-A | Penemuan 2010–2019 | Berikutnya sesudah H3: 3 atau 4 | 0 dari 1 | — | — | — |
| H4-B (hanya bila H4-A lolos) | Penemuan 2010–2019 | Sesudah H4-A | 0 dari 1 | — | — | — |
| Calon terpilih | Validasi | 1, bila belum dibuka rencana lain | 0 dari 1 | — | — | — |
| Calon terpilih | Holdout | 1, bila belum dibuka rencana lain | 0 dari 1 | — | — | — |

## 10. Di luar dokumen ini

Feature freeze, TRADING_PLAN, engine, briefing, rencana lama, H2, H3 dan semua safety gate tidak berubah. B22d, S15, V0a, L8 dan pilot tetap HOLD. Trading tetap NO-GO.
